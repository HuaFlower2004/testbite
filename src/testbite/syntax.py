"""Reading a tree-sitter tree: a node with its way back up, and helpers that need no dialect."""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tree_sitter import Node

BLOCKS = {
    "module",
    "program",
    "source_file",
    "block",
    "statement_block",
    "statement_list",
    "class_body",
    "declaration_list",
    "switch_body",
    "switch_case",
    "switch_default",
    "switch_block",
    "switch_block_statement_group",
    "expression_case",
    "default_case",
    "case_clause",
    "constructor_body",
}
"""Nodes whose named children are statements."""


class Place:
    """A node plus the path that led to it: `node.parent` in tree-sitter restarts from the root."""

    __slots__ = ("field", "node", "up")

    def __init__(self, node: Node, field: str | None = None, up: Place | None = None) -> None:
        self.node = node
        self.field = field
        self.up = up

    @property
    def type(self) -> str:
        return self.node.type

    @property
    def text(self) -> str:
        return (self.node.text or b"").decode("utf-8", "replace")

    @property
    def start(self) -> int:
        return self.node.start_byte

    @property
    def end(self) -> int:
        return self.node.end_byte

    def get(self, *fields: str) -> Place | None:
        """The child in the first of these fields that is filled."""
        for name in fields:
            node = self.node.child_by_field_name(name)
            if node is not None:
                return Place(node, name, self)
        return None

    def children(self) -> list[Place]:
        return [
            Place(child, self.node.field_name_for_child(i), self)
            for i, child in enumerate(self.node.children)
        ]

    def named(self) -> list[Place]:
        """Children that carry meaning: no punctuation, no keywords, no comments."""
        return [p for p in self.children() if p.node.is_named and "comment" not in p.type]

    def first(self) -> Place | None:
        return next(iter(self.named()), None)

    def ancestors(self) -> Iterator[Place]:
        place = self.up
        while place is not None:
            yield place
            place = place.up

    def symbols(self) -> list[Place]:
        """The operator tokens between the operands of an expression."""
        return [
            p
            for p in self.children()
            if p.field in ("operator", "operators") or p.type in ("++", "--")
        ]


def node_at(root: Node, source: bytes, line: int) -> Node | None:
    """The innermost node at the first character of a line."""
    rows = source.split(b"\n")
    if not 0 < line <= len(rows):
        return None
    place = line - 1, len(rows[line - 1]) - len(rows[line - 1].lstrip())
    return root.descendant_for_point_range(place, place)


def flat(text: str) -> str:
    return " ".join(text.split())


def brief(text: str, limit: int = 50) -> str:
    """One line of code that fits into a sentence."""
    line = flat(text)
    return line if len(line) <= limit else line[: limit - 3].rstrip() + "..."


def bare(place: Place | None) -> Place | None:
    """The expression inside any number of parentheses."""
    while place is not None and place.type == "parenthesized_expression":
        inner = place.named()
        if len(inner) != 1:
            return place
        place = inner[0]
    return place


def statements(block: Place) -> list[Place]:
    """The statements of a block. A single statement without braces counts as a block of one."""
    named = block.named()
    if len(named) == 1 and named[0].type in ("statement_list", "block", "statement_block"):
        return named[0].named()
    return named if block.type in BLOCKS or block.type == "else_clause" else [block]


def node_types(place: Place) -> set[str]:
    """Every node type below this place, itself included."""
    found, stack = set(), [place.node]
    while stack:
        node = stack.pop()
        found.add(node.type)
        stack.extend(node.named_children)
    return found


def callee(call: Place) -> str:
    """The called function as written: `self.repo.save`, `Math.max`, `Error` for `new Error()`."""
    function = call.get("function", "constructor")
    if function is None and call.type in ("method_invocation", "object_creation_expression"):
        owner, name = call.get("object"), call.get("name", "type")
        text = name.text if name else ""
        return f"{owner.text}.{text}" if owner else text
    return flat(function.text) if function else ""


def callee_name(call: Place) -> Place | None:
    """The last part of the callee, which names the function: `max` in `Math.max(a, b)`."""
    function = call.get("function", "name")
    if function is None or not function.named():
        return function
    return function.named()[-1]


def definition_name(place: Place) -> str:
    """The name a function or class goes by, also when it is anonymous but assigned to one."""
    own = place.get("type") if place.type == "impl_item" else place.get("name")
    if own is not None:
        name = re.sub(r"[<\[].*", "", own.text, flags=re.DOTALL)
        receiver = place.get("receiver")
        if receiver is not None:  # Go: func (s *Service) Save()
            owner = re.search(r"(\w+)\s*(?:\[[^\]]*\])?\s*\)$", receiver.text)
            return f"{owner.group(1)}.{name}" if owner else name
        return name
    up = place.up
    named_by = {
        "variable_declarator",
        "pair",
        "public_field_definition",
        "field_definition",
        "assignment_expression",
    }
    if up is not None and up.type in named_by and up.named():
        name = up.named()[0].text
        return name if re.fullmatch(r"[\w$.#]+", name) else ""
    return ""


def enclosed(value: Place, slot: Place) -> str:
    """The text of `value`, in parentheses when it lands next to an operator that would split it."""
    atomic = r"[\w.$]+|\(.*\)|\[[^\]]*\]|\"[^\"]*\"|'[^']*'"
    if re.fullmatch(atomic, value.text, re.DOTALL) or slot.up is None:
        return value.text
    tight = {"binary_operator", "binary_expression", "attribute", "member_expression"}
    return f"({value.text})" if slot.up.type in tight else value.text
