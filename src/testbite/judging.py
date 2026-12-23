"""Runs tests against one mutant after another, with several workers at once."""

from __future__ import annotations

import queue
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, replace

from testbite.model import Mutant, Result, Status
from testbite.process import Cancelled
from testbite.reach import ENOUGH_CHANCES, Reach
from testbite.runners.base import Runner, Selection, Verdict
from testbite.schedule import Schedule
from testbite.workspace import Box, Workspace


@dataclass(frozen=True)
class Case:
    mutant: Mutant
    selection: Selection


class Judges:
    """Workers with a box each. Results come back to the caller, who learns from them in between."""

    def __init__(
        self,
        space: Workspace,
        runner: Runner,
        reach: Reach,
        sources: Mapping[str, bytes],
        *,
        workers: int,
        probe: bool,
        stop: threading.Event,
        out_of_time: Callable[[], bool],
    ) -> None:
        self.workers = min(workers, runner.max_workers)
        self._space = space
        self._runner = runner
        self._reach = reach
        self._sources = sources
        self._probe = probe
        self._stop = stop
        self._out_of_time = out_of_time
        self._logs = space.folder("logs")
        self._lock = threading.Lock()

    def judge(self, mutants: list[Mutant]) -> Iterator[Result]:
        """Results for the mutants in question, the most informative ones first."""
        schedule, unproven = Schedule(mutants), set(self._reach.order)

        def next_case() -> Case | None:
            mutant = schedule.next()
            selection = self._reach.select(mutant, unproven) if mutant else None
            return Case(mutant, selection) if mutant and selection else None

        for result in self._run(next_case, len(mutants), probe=self._probe):
            with self._lock:
                schedule.learn(result)
                self._reach.learn(result)
                if not self._reach.patient:
                    unproven.difference_update(result.failed)
            yield result

    def question(self, tests: Iterable[str], mutants: Iterable[Mutant]) -> Iterator[Result]:
        """More changes to the functions that silent tests call, until each test has failed once.

        Calling a test toothless is only fair after it had every chance. A test may be about lines
        that did not change, or about a guard whose other side is normally left to other tests.
        """
        silent, attempts = set(tests), Counter[str]()
        useful = [m for m in mutants if not silent.isdisjoint(self._reach.chances(m))]
        ordered = iter(sorted(useful, key=lambda m: (m.rank, m.path, m.start)))

        def next_case() -> Case | None:
            for mutant in ordered:
                asked = [
                    name
                    for name in sorted(self._reach.chances(mutant) & silent)
                    if attempts[name] < ENOUGH_CHANCES
                ]
                if asked:
                    attempts.update(asked)
                    return Case(mutant, Selection(tuple(asked), unproven=frozenset(asked)))
            return None

        for result in self._run(next_case, len(useful), probe=False):
            with self._lock:
                silent.difference_update(result.failed)
            yield result

    def _run(
        self, next_case: Callable[[], Case | None], cases: int, *, probe: bool
    ) -> Iterator[Result]:
        finished: queue.Queue[Result | Exception | None] = queue.Queue()

        def work(box: Box) -> None:
            try:
                while not self._out_of_time():
                    with self._lock:
                        case = next_case()
                    if case is None:
                        break
                    finished.put(self._judge_one(box, case, probe))
            except Cancelled:
                pass
            except Exception as error:
                finished.put(error)
            finally:
                finished.put(None)

        active = min(self.workers, cases)
        self._space.prepare(active)
        for index in range(active):
            threading.Thread(target=work, args=(self._space.box(index),), daemon=True).start()
        interrupted = False
        while active:
            try:
                item = finished.get(timeout=0.2)  # without a timeout Ctrl-C is ignored on Windows
            except queue.Empty:
                continue
            except KeyboardInterrupt:
                self._stop.set()
                interrupted = True
                continue
            if item is None:
                active -= 1
            elif isinstance(item, Exception):
                self._stop.set()
                raise item
            else:
                yield item
        if interrupted:
            raise KeyboardInterrupt

    def _judge_one(self, box: Box, case: Case, probe: bool) -> Result:
        mutant, source = case.mutant, self._sources[case.mutant.path]
        started = time.monotonic()
        box.write(mutant.path, mutant.apply(source))
        verdict = Verdict(Status.SURVIVED)
        first_try = self._reach.shortcut(mutant, case.selection)
        for part in (first_try, case.selection) if first_try else (case.selection,):
            found = self._hear(box, mutant, part.without(verdict.ran))
            verdict = replace(found, ran=verdict.ran + found.ran)
            if verdict.status is not Status.SURVIVED:
                break
        box.write(mutant.path, source)
        direct = self._reach.tests_on(mutant)
        result = Result(
            mutant,
            verdict.status,
            ran=verdict.ran,
            reaching=tuple(name for name in verdict.ran if name in direct),
            failed=verdict.failed,
            seconds=time.monotonic() - started,
            detail=verdict.detail,
        )
        if verdict.status is Status.SURVIVED and probe:
            return self._runner.probe(box, self._logs, result, self._out_of_time)
        return result

    def _hear(self, box: Box, mutant: Mutant, selection: Selection) -> Verdict:
        """Run the selected tests, and those again that lost their turn to a crash or a hang."""
        path, unproven = mutant.path, selection.unproven
        verdict = self._runner.judge(box, self._logs, path, selection, self._out_of_time)
        for _ in range(3):
            left = tuple(n for n in selection.reaching if n in unproven - {*verdict.ran})
            died = verdict.detail in ("crash", "timeout")
            if not (left and died and self._runner.single_tests):
                break
            again = Selection(left, unproven=frozenset(left))
            more = self._runner.judge(box, self._logs, path, again, self._out_of_time)
            if not more.ran:
                break
            verdict = replace(
                verdict, ran=verdict.ran + more.ran, failed=verdict.failed + more.failed
            )
        return verdict
