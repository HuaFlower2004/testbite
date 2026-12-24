"""The records that move between planning, running and reporting."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class UserError(Exception):
    """A problem the user can act on. Printed as one sentence, never as a traceback."""


class Status(str, Enum):
    CAUGHT = "caught"
    SURVIVED = "survived"
    UNREACHED = "unreached"
    INVALID = "invalid"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class Mutant:
    """One small, wrong version of one file."""

    id: str
    path: str
    """Relative to the project root, with forward slashes."""
    language: str
    operator: str
    start: int
    """Byte offsets of the replaced text in the original file."""
    end: int
    replacement: str
    line: int
    end_line: int
    function: str
    """Dotted name of the enclosing function, or "" for module level code."""
    import_time: bool
    """True for code that runs when the module loads, so no single test can be credited with it."""
    catch: str
    """What a test would have to do to notice the change."""
    statement: tuple[int, int]
    """First and last line of the statement, or of the header part, that holds the change."""
    definition: tuple[int, int] = (0, 0)
    """First and last line of the outermost function around it, with its decorators."""
    shown: str | None = None
    """Text for the report when the applied text has scaffolding that only pleases a compiler."""
    scored: bool = True
    """False for a change that is easy to notice. It only serves to see whether a test has teeth."""

    def apply(self, source: bytes) -> bytes:
        return source[: self.start] + self.replacement.encode() + source[self.end :]

    @property
    def rank(self) -> int:
        return OPERATORS[self.operator].rank


@dataclass(frozen=True)
class Operator:
    rank: int
    """1 runs first. Coarse changes lead: when one of them survives, nothing checks that code."""
    title: str
    gap: str
    """What it says about the tests when a change of this kind survives."""


OPERATORS: dict[str, Operator] = {
    "branch-off": Operator(1, "branch never taken", "nothing checks what this branch does"),
    "return": Operator(1, "return value replaced", "the result is not checked"),
    "remove": Operator(1, "statement removed", "the effect of this statement is not checked"),
    "handler": Operator(1, "handler emptied", "the error handling is not checked"),
    "error": Operator(1, "error dropped", "nothing checks that the error is reported"),
    "boundary": Operator(2, "boundary moved", "the exact boundary is not tested"),
    "equality": Operator(2, "comparison negated", "both outcomes look the same to the tests"),
    "logic": Operator(2, "condition ignored", "no test needs this part of the condition"),
    "branch-on": Operator(2, "branch always taken", "the other side of this branch is not checked"),
    "arithmetic": Operator(2, "arithmetic swapped", "the computed value is not checked"),
    "nullish": Operator(2, "null handling changed", "missing and falsy values are not tested"),
    "function": Operator(2, "opposite function", "the choice of function is not checked"),
    "unwrap": Operator(3, "conversion dropped", "no test input needs this conversion"),
    "alias": Operator(3, "copy dropped", "no test notices that the original changes as well"),
    "arguments": Operator(3, "arguments swapped", "the argument order is not checked"),
    "await": Operator(3, "await dropped", "nothing checks that this has finished"),
    "constant": Operator(3, "constant off by one", "the value of this constant is not checked"),
    "boolean": Operator(3, "boolean flipped", "what this flag controls is not checked"),
    "loop": Operator(3, "loop exit changed", "no test has items after the one that ends the loop"),
    "collection": Operator(4, "collection emptied", "the contents are not checked"),
    "string": Operator(4, "string emptied", "the text is not checked"),
}


@dataclass
class TestInfo:
    """What the baseline learned about one test."""

    __test__ = False

    id: str
    file: str
    duration: float = 0.0
    line: int = 0
    """Where the test starts in its file, or 0 when the runner does not say."""
    lines: dict[str, set[int]] = field(default_factory=dict)
    """Executed lines per source file. Empty when the runner cannot tell."""
    calls: dict[str, set[int] | None] = field(default_factory=dict)
    """Source files with a function that the test calls itself, not through other project code,
    and the lines where those functions start, or None when only the file is known."""


@dataclass
class Witness:
    """A call for which the original and the changed code were seen to behave differently."""

    call: str
    original: str
    """What the call does, as "returns 3" or "raises ValueError: empty"."""
    changed: str
    from_tests: bool = False
    """True when the tests already make exactly this call and nothing asserts the outcome."""
    test: str = ""
    """One of the tests that make it, when that is known."""


@dataclass
class Result:
    mutant: Mutant
    status: Status
    ran: tuple[str, ...] = ()
    """Tests that finished against this mutant."""
    reaching: tuple[str, ...] = ()
    """Those of them that execute the changed line, as opposed to only loading the file."""
    failed: tuple[str, ...] = ()
    seconds: float = 0.0
    detail: str = ""
    """How it was caught ("timeout", "memory", "crash") or why it is invalid."""
    witness: Witness | None = None
    swallowed: int = 0
    """Inputs for which the changed expression came out differently and the result was the same.
    More than one of them, and no witness, is a sign that the mutant is equivalent."""


FEWEST_CHANCES = 3
"""One or two changes may be equivalent, or have nothing to do with what a test is about."""
FEWEST_WITH_ASSERTIONS = 6
"""A test that does assert something may be about a thing that none of a few changes touches."""


@dataclass(frozen=True)
class Teeth:
    """What one test achieved over the whole run."""

    test: str
    reached: int
    """Mutants in code this test executes, counted only when the test really ran against them."""
    caught: int
    judged: bool
    """False when the test has not had all of its chances, so that its silence proves nothing."""
    asserts: bool = True
    """False when nothing in its text looks like an assertion."""

    @property
    def toothless(self) -> bool:
        enough = FEWEST_WITH_ASSERTIONS if self.asserts else FEWEST_CHANCES
        return self.judged and self.reached >= enough and self.caught == 0
