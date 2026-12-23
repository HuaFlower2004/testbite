"""Decides what to run next, so that a run that is cut short has still said the most."""

from __future__ import annotations

import heapq
from collections import defaultdict, deque
from collections.abc import Iterable

from testbite.model import Mutant, Result, Status


class Schedule:
    """Takes turns between functions, coarse changes first.

    One survivor already says that a function is poorly tested, so its other mutants wait until the
    functions that nothing is known about have had their turn.
    """

    def __init__(self, mutants: Iterable[Mutant]) -> None:
        self._queues: dict[tuple[str, str], deque[Mutant]] = defaultdict(deque)
        for mutant in sorted(mutants, key=lambda m: (m.rank, m.path, m.start)):
            self._queues[mutant.path, mutant.function].append(mutant)
        self._turns: dict[tuple[str, str], int] = defaultdict(int)
        self._ready = [(0, key) for key in sorted(self._queues)]
        heapq.heapify(self._ready)
        self.left = sum(len(queue) for queue in self._queues.values())

    def next(self) -> Mutant | None:
        while self._ready:
            turn, key = heapq.heappop(self._ready)
            if turn != self._turns[key]:  # a survivor has pushed it back in the meantime
                heapq.heappush(self._ready, (self._turns[key], key))
                continue
            queue = self._queues[key]
            mutant = queue.popleft()
            self.left -= 1
            if queue:
                self._turns[key] += 1
                heapq.heappush(self._ready, (self._turns[key], key))
            return mutant
        return None

    def learn(self, result: Result) -> None:
        if result.status is Status.SURVIVED:
            self._turns[result.mutant.path, result.mutant.function] += 2

    def rest(self) -> list[Mutant]:
        """Everything that did not get its turn."""
        return [mutant for queue in self._queues.values() for mutant in queue]
