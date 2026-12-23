"""Which tests get to judge a mutant, in which order, and what each test has achieved so far."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable, Iterable

from testbite.model import Mutant, Result, Status, Teeth
from testbite.runners.base import Baseline, Selection

_CONFIRMING_SECONDS = 5.0
"""How much extra test time a survivor may cost to make sure that it is one."""
_SLOW_TEST = 1.0
"""A test slower than this does not run again after another test has caught the mutant."""
_CROWD = 30
"""Code that more tests than this run through is infrastructure to them, not what they test."""
_SHORTCUT_SECONDS = 1.5
"""From this much test time on it pays to try a few promising tests first."""
_PROMISING = 8
ENOUGH_CHANCES = 40
"""A test that has let this many changes pass is not going to notice the next one either."""


class Reach:
    """Coverage of both baseline runs, turned around: from a line to the tests that execute it.

    The runs go in opposite order. A line that only runs once per process, such as the body of a
    cached function, is thereby credited to both the first and the last test that needs it.
    """

    def __init__(self, *runs: Baseline) -> None:
        first = runs[0]
        self.known: dict[str, set[int]] = {}
        self.code: dict[str, dict[int, int]] = {}
        self.spots: dict[str, Callable[[Mutant], set[int]]] = {}
        self.loaded_by: dict[str, set[str]] = {}
        self.order = {name: i for i, name in enumerate(first.tests)}
        self.duration = {name: test.duration for name, test in first.tests.items()}
        self.files = {name: test.file for name, test in first.tests.items()}
        self.calls: dict[str, dict[str, set[int] | None]] = defaultdict(dict)
        """Per test, what it calls itself. See `TestInfo.calls`."""
        self.imported: dict[str, set[int]] = defaultdict(set)
        self.together: set[str] = set()
        """Test files whose tests depend on each other and have to run as a whole."""
        self.asked: set[str] | None = None
        """The tests that were changed or named, when there are any: their teeth are in question."""
        self.patient = False
        """Whether every test gets to run against every mutant it reaches."""
        self._breadth: Counter[str] = Counter()
        """How many lines each test executes. A narrow test is about those lines."""
        self._catches: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
        """Per function, how many of its mutants each test has caught."""
        self._by_line: dict[tuple[str, int], set[str]] = defaultdict(set)
        self._by_file: dict[str, set[str]] = defaultdict(set)
        for run in runs:
            self.known |= run.known
            self.code |= run.code
            self.spots |= run.spots
            self.loaded_by |= run.loaded_by
            for path, lines in run.imported.items():
                self.imported[path] |= lines
            for name, test in run.tests.items():
                if name not in self.order:
                    continue
                for path, starts in test.calls.items():
                    known = self.calls[name].get(path, set())
                    vague = known is None or starts is None
                    self.calls[name][path] = None if vague else known | starts
                for path, lines in test.lines.items():
                    self._by_file[path].add(name)
                    self._breadth[name] += len(lines)
                    for line in lines:
                        self._by_line[path, line].add(name)

    def forget(self, names: Iterable[str]) -> None:
        """Take tests out that turned out not to be fit to judge."""
        gone = set(names)
        self.order = {name: i for name, i in self.order.items() if name not in gone}
        self.files = {name: file for name, file in self.files.items() if name not in gone}
        for tests in (*self._by_line.values(), *self._by_file.values()):
            tests -= gone

    def lines_of(self, mutant: Mutant) -> set[int]:
        """The lines whose execution counts as reaching this mutant."""
        if mutant.path in self.spots:
            return self.spots[mutant.path](mutant)
        known = self.known.get(mutant.path, set())
        own = known.intersection(range(mutant.line, mutant.end_line + 1))
        first, last = mutant.statement
        return own or known.intersection(range(first, last + 1))

    def tests_on(self, mutant: Mutant) -> set[str]:
        """Tests that execute the changed line themselves."""
        found: set[str] = set()
        for line in self.lines_of(mutant):
            found |= self._by_line.get((mutant.path, line), set())
        return found

    def runs_while_loading(self, mutant: Mutant) -> bool:
        """True for constants, defaults and other code that no single test can be credited with."""
        return mutant.import_time or not self.lines_of(mutant).isdisjoint(
            self.imported.get(mutant.path, ())
        )

    def chances(self, mutant: Mutant) -> set[str]:
        """The tests about which this mutant can say something when they do not notice it.

        Usually a test has to call the changed function itself. One that only gets there through
        other code may have good reasons not to look at the details.
        """
        direct = self.tests_on(mutant)
        if mutant.import_time and mutant.definition[1]:
            # A default value is read once, when the function is made, but calls depend on it.
            direct = {name for name in self.order if self._calls_into(name, mutant)}
        if self.asked is not None:
            direct &= self.asked
        if self.patient:
            return direct
        if self.asked is None and len(direct) > _CROWD:
            return set()
        return {name for name in direct if self._calls_into(name, mutant)}

    def _calls_into(self, name: str, mutant: Mutant) -> bool:
        if mutant.path not in self.calls[name]:
            return False
        starts, (first, last) = self.calls[name][mutant.path], mutant.definition
        return starts is None or not last or any(first <= line <= last for line in starts)

    def learn(self, result: Result) -> None:
        self._catches[result.mutant.path, result.mutant.function].update(result.failed)

    def shortcut(self, mutant: Mutant, selection: Selection) -> Selection | None:
        """A few tests that will probably settle the matter, when running all of them takes long."""
        judges = selection.reaching
        if sum(self.duration[name] for name in judges) < _SHORTCUT_SECONDS or self.together:
            return None
        catches = self._catches[mutant.path, mutant.function]
        promising = sorted(judges, key=lambda name: (-catches[name], self._breadth[name]))
        chosen = dict.fromkeys(promising[:_PROMISING])
        chosen |= dict.fromkeys(name for name in judges if name in selection.unproven)
        if len(chosen) > len(judges) / 2:
            return None
        return Selection(tuple(chosen), unproven=selection.unproven)

    def select(self, mutant: Mutant, unproven: set[str]) -> Selection | None:
        """The judges for a mutant, or None when no test executes its line.

        Unproven tests run even after another test has caught the mutant, unless they are slow and
        nobody asked to wait for them.
        """
        direct = self.tests_on(mutant)
        reaching, loading = direct, self._by_file.get(mutant.path, set())
        if not self.known:  # no coverage data at all
            reaching = set(self.order)
        elif not direct:
            measured = not self.lines_of(mutant).isdisjoint(self.known.get(mutant.path, ()))
            loaded = mutant.path in self.imported and self.runs_while_loading(mutant)
            if measured and not loaded:
                return None
            # Whoever uses the module may depend on it, and importing a name leaves no trace.
            reaching, loading = loading, self._loading(mutant.path)
        if self.together:
            whole = {self.files[name] for name in reaching} & self.together
            reaching = reaching | {n for n, file in self.files.items() if file in whole}
        budget, confirming = _CONFIRMING_SECONDS, []
        for name in sorted(loading - reaching, key=lambda n: self.duration[n]):
            budget -= self.duration[name]
            if budget < 0:
                break
            if self.files[name] not in self.together:
                confirming.append(name)
        return Selection(
            tuple(sorted(reaching, key=self.order.__getitem__)),
            tuple(sorted(confirming, key=self.order.__getitem__)),
            frozenset(
                name
                for name in self.chances(mutant) & unproven
                if self.patient or self.duration[name] <= _SLOW_TEST
            ),
        )

    def _loading(self, path: str) -> set[str]:
        """Tests in files that load a module, or all tests when nobody knows."""
        if path not in self.loaded_by:
            return set(self.order)
        return {name for name, file in self.files.items() if file in self.loaded_by[path]}

    def coverage(self, path: str, lines: set[int] | None) -> tuple[int, int]:
        """(executed, all) lines of code of a file, limited to the given lines."""
        code = self.code.get(path, {})
        spots = [spot for line, spot in code.items() if lines is None or line in lines]
        loaded = self.imported.get(path, set())
        executed = sum(1 for spot in spots if spot in loaded or self._by_line.get((path, spot)))
        return executed, len(spots)


def judge_tests(
    names: Iterable[str], mutants: Iterable[Mutant], results: Iterable[Result], reach: Reach
) -> list[Teeth]:
    """What every test achieved. Silence only counts when the test had all of its chances."""
    chances: dict[str, set[str]] = defaultdict(set)
    ran: dict[str, set[str]] = defaultdict(set)
    caught: dict[str, set[str]] = defaultdict(set)
    for mutant in mutants:
        for name in reach.chances(mutant):
            chances[name].add(mutant.id)
    for result in results:
        if result.status is Status.INVALID:
            for name in chances:
                chances[name].discard(result.mutant.id)
            continue
        for name in result.ran:
            ran[name].add(result.mutant.id)
        for name in result.failed:
            caught[name].add(result.mutant.id)
    return [
        Teeth(
            test=name,
            # Whoever notices a change depends on it, also when no executed line says so.
            reached=len((ran[name] & chances[name]) | caught[name]),
            caught=len(caught[name]),
            judged=bool(caught[name])
            or chances[name] <= ran[name]
            or len(ran[name]) >= ENOUGH_CHANCES,
        )
        for name in names
    ]
