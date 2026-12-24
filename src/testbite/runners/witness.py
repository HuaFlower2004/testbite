"""Counterexamples for surviving mutants of Python functions.

"No test notices this" is easy to shrug off. "price(20, 10) returns 180.0, with the change 200.0" is
an assertion that only has to be written down, and it proves that the mutant is not equivalent.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path

from testbite.model import Mutant, Result, Witness
from testbite.process import Cancelled, run
from testbite.workspace import Box

_TIME_LIMIT = 30.0
"""For the process as a whole. It limits the search and every single call by itself."""
_ENOUGH = 2
"""So many times a change has to come to nothing before it is reported as maybe equivalent."""


class WitnessSearch:
    def __init__(self, interpreter: Path, script: Path) -> None:
        self.interpreter = interpreter
        self.script = script
        self._functions: dict[str, list[dict]] = {}
        """Per file, the functions that were called with plain arguments, and those calls."""
        self._path: list[str] = []

    def learn(self, events: Sequence[Mapping]) -> None:
        for event in events:
            if event["e"] == "examples":
                self._functions.setdefault(event["f"], []).append(dict(event))
            elif event["e"] == "path":
                self._path = event["p"]

    def look(
        self,
        result: Result,
        box: Box,
        spec: dict,
        spec_file: Path,
        folder: Path,
        environment: Mapping[str, str],
        memory: int,
        cancelled: Callable[[], bool],
    ) -> Result:
        """The result, with a counterexample if there is one. The box holds the original code."""
        mutant = result.mutant
        function = self._function_of(mutant)
        if function is None:
            return result
        calls, names = _with_consistent_names(function["x"])
        changed, answer = spec_file.with_suffix(".changed"), spec_file.with_suffix(".answer")
        changed.write_bytes(mutant.apply(box.read(mutant.path)))
        spec |= {
            "path": [str(box.root / entry) for entry in self._path],
            "module": calls[0]["module"],
            "line": function["l"],
            "name": function["n"],
            "calls": calls,
            "names": names,
            "changed": str(changed),
            "statement": mutant.statement,
            "result": str(answer),
        }
        spec_file.write_text(json.dumps(spec), encoding="utf-8")
        try:
            done = run(
                [self.interpreter, self.script, spec_file],
                cwd=folder,
                env=environment,
                timeout=_TIME_LIMIT,
                memory=memory,
                scratch=spec_file.parent,
                cancelled=cancelled,
            )
            found = _read(answer)
        except Cancelled:
            return result
        finally:
            for leftover in spec_file.parent.glob(f"{spec_file.stem}*"):
                leftover.unlink(missing_ok=True)
        if found.get("unanswered") and done.stopped == "memory":
            found["changed"] = "needs more and more memory"
        if "call" in found:
            number = found.get("number")
            test = "" if number is None else calls[number]["test"]
            witness = Witness(
                found["call"],
                found["original"],
                found["changed"],
                from_tests=number is not None,
                test="" if test.startswith("fixture ") else test,
            )
            return replace(result, witness=witness)
        swallowed = found.get("swallowed", 0)
        return replace(result, swallowed=swallowed) if swallowed >= _ENOUGH else result

    def _function_of(self, mutant: Mutant) -> dict | None:
        """The outermost function around the mutant that the tests called with plain arguments."""
        around = mutant.function.split(".")
        candidates = [
            f
            for f in self._functions.get(mutant.path, ())
            if f["n"] in around and f["l"] <= mutant.line
        ]
        if mutant.import_time or not candidates:
            return None
        return min(candidates, key=lambda f: (around.index(f["n"]), -f["l"]))


def _with_consistent_names(calls: list[dict]) -> tuple[list[dict], dict[str, list]]:
    """The calls that agree on what each class name means, and those names."""
    names: dict[str, list] = {}
    kept = []
    for call in calls:
        if all(names.get(name, origin) == origin for name, origin in call["names"].items()):
            names |= call["names"]
            kept.append(call)
    return kept, names


def _read(answer: Path) -> dict:
    """The answer, or the last note of a search that ended in the middle of a call."""
    for file in (answer, Path(f"{answer}.now")):
        try:
            return json.loads(file.read_bytes().partition(b"\n")[0])
        except (OSError, ValueError):
            continue
    return {}
