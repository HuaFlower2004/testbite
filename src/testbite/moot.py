"""Recognises boundary changes that cannot make a difference.

`if x > high: return high`, followed by `return x`, gives the same answer for x == high with `>` and
with `>=`. Clamps, minimums and running maximums are full of these, and no test can catch them.
"""

from __future__ import annotations

import re

from testbite.syntax import Place, flat, statements
from testbite.walker import Walker


def is_moot_boundary(walker: Walker, comparison: Place, left: str, right: str) -> bool:
    """True when both sides of the branch yield the same value where `left == right`."""
    branch = comparison.up
    while branch is not None and branch.type == "parenthesized_expression":
        branch = branch.up
    if branch is None or not re.fullmatch(r"[\w.\[\]]+", left):
        return False

    def same(one: str, other: str) -> bool:
        return _with(one, left, right) == _with(other, left, right)

    if branch.type == "conditional_expression":
        parts = branch.named()
        return len(parts) == 3 and same(parts[0].text, parts[2].text)
    if walker.role(branch) == "ternary":
        taken, other = branch.get("consequence"), branch.get("alternative")
        return taken is not None and other is not None and same(taken.text, other.text)
    if walker.role(branch) != "if":
        return False

    body, alternative = branch.get("consequence"), branch.get("alternative")
    steps = statements(body) if body else []
    if len(steps) != 1 or (alternative is not None and walker.role(alternative) == "if"):
        return False
    target, value = _outcome(walker, steps[0])
    if not value:
        return False
    if alternative is not None:
        rest = statements(alternative)
    elif target:  # `if x > best: best = x` leaves best as it is when the branch is not taken
        return same(value, target)
    else:
        rest = _after_guards(walker, branch)
    if len(rest) != 1:
        return False
    other_target, other_value = _outcome(walker, rest[0])
    return target == other_target and same(value, other_value)


def _with(code: str, name: str, value: str) -> str:
    """The code with one name replaced by the value it has at the boundary."""
    pattern = rf"(?<![\w.]){re.escape(name)}(?![\w.(\[])"
    text = re.sub(pattern, lambda _: value, flat(code))
    return "0" if text in ("-0", "- 0") else text


def _after_guards(walker: Walker, branch: Place) -> list[Place]:
    """The statement that runs when this guard and the guards behind it all let the value pass."""
    following = branch.node.next_named_sibling
    while following is not None and walker.dialect.roles.get(following.type) == "if":
        following = following.next_named_sibling
    return [Place(following, None, branch.up)] if following is not None else []


def _outcome(walker: Walker, step: Place) -> tuple[str, str]:
    """(target, value) of an assignment, ("", value) of a return, ("", "") of anything else."""
    inner = step.first() if walker.role(step) == "statement" else step
    if inner is None:
        return "", ""
    if walker.role(inner) == "return":
        value = inner.first()
        return "", value.text if value else ""
    left, right, operator = inner.get("left"), inner.get("right"), inner.get("operator")
    plain = operator is None or operator.text == "="
    if walker.role(inner) == "assign" and left and right and plain:
        return left.text, right.text
    return "", ""
