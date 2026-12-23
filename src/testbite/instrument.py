"""Adds probes to JavaScript and TypeScript, to learn which test reaches which piece of code.

The alternative would be the coverage package of each test runner, which is often not installed, and
source maps back from whatever the bundler made of the code. Probes go through every transpiler.
Only the first copy of the project is ever instrumented, and only for one baseline run.
"""

from __future__ import annotations

from dataclasses import dataclass

from testbite.dialects import Dialect, parse
from testbite.syntax import Place

_STATEMENT_LISTS = {"program", "statement_block", "switch_case", "switch_default"}
_NOT_EXECUTED = {
    "import_statement",
    "function_declaration",
    "generator_function_declaration",
    "function_signature",
    "interface_declaration",
    "type_alias_declaration",
    "ambient_declaration",
    "empty_statement",
    "hash_bang_line",
}
_FUNCTIONS = {
    "function_declaration",
    "function_expression",
    "generator_function_declaration",
    "generator_function",
    "method_definition",
    "arrow_function",
}
_TYPES = {"type_annotation", "type_arguments", "type_parameters", "interface_declaration"}
_MAY_SKIP = {"&&", "||", "??"}


@dataclass(frozen=True)
class Instrumented:
    source: bytes
    regions: tuple[tuple[int, int], ...]
    """Byte range in the original source that each probe speaks for, by probe number."""
    code: dict[int, int]
    """Lines on which a statement starts, with its probe."""

    def spot(self, start: int, end: int) -> int | None:
        """The probe of the smallest region around a piece of code."""
        around = [
            (last - first, number)
            for number, (first, last) in enumerate(self.regions)
            if first <= start and end <= last
        ]
        return min(around)[1] if around else None


class _Instrumenter:
    def __init__(self, source: bytes, number: int) -> None:
        self.source = source
        self.number = number
        self.edits: list[tuple[int, str]] = []
        """Insertions in document order. At the same offset, outer ones come first."""
        self.regions: list[tuple[int, int]] = []
        self.code: dict[int, int] = {}

    def probe(self, start: int, end: int, *, statement: bool = False) -> str:
        """A call that reports the region. Harmless where the test hooks are not loaded."""
        identity = len(self.regions)
        self.regions.append((start, end))
        if statement:
            self.code.setdefault(self.source.count(b"\n", 0, start) + 1, identity)
        name = "globalThis.__testbite"
        return f"{name}&&{name}({self.number},{identity})"

    def run(self, root: Place) -> None:
        # An explicit stack, for the same reason as in walker.py. Strings are closing insertions.
        stack: list[Place | tuple[int, str]] = [root]
        while stack:
            item = stack.pop()
            if isinstance(item, tuple):
                self.edits.append(item)
                continue
            if item.type in _TYPES or item.node.is_error:
                continue
            closing = self.open(item)
            if closing:
                stack.append((item.end, closing))
            self.enter_block(item)
            stack.extend(reversed(item.named()))

    def open(self, place: Place) -> str:
        """Insert what goes in front of a place, and return what has to follow it."""
        up = place.up
        if up is None:
            return ""
        if up.type in _STATEMENT_LISTS and place.field != "value":
            if place.type in _NOT_EXECUTED or _is_directive(place) or _exports_function(place):
                return ""
            self.edits.append(
                (place.start, self.probe(place.start, place.end, statement=True) + ";")
            )
            return ""
        if self.is_bare_body(place, up):
            probe = self.probe(place.start, place.end, statement=True)
            self.edits.append((place.start, "{" + probe + ";"))
            return "}"
        if self.is_optional_value(place, up):
            # The probe of a short arrow function speaks for its default values as well.
            owner = up if up.type == "arrow_function" else place
            self.edits.append((place.start, f"({self.probe(owner.start, owner.end)},"))
            return ")"
        return ""

    @staticmethod
    def is_bare_body(place: Place, up: Place) -> bool:
        """`if (x) return;`, `else if ...` or `for (...) step();`, which have no braces."""
        if place.type in ("statement_block", "empty_statement"):
            return False
        if up.type == "if_statement":
            return place.field == "consequence"
        if up.type == "else_clause":
            return True
        loops = ("for_statement", "for_in_statement", "while_statement", "do_statement")
        return up.type in loops and place.field == "body"

    @staticmethod
    def is_optional_value(place: Place, up: Place) -> bool:
        """An expression that may be left out although the statement around it runs."""
        if up.type == "arrow_function":
            return place.field == "body" and place.type != "statement_block"
        if up.type == "ternary_expression":
            return place.field in ("consequence", "alternative")
        if up.type in ("field_definition", "public_field_definition"):
            return place.field == "value"
        if up.type == "binary_expression" and place.field == "right":
            operator = up.get("operator")
            return operator is not None and operator.text in _MAY_SKIP
        return False

    def enter_block(self, place: Place) -> None:
        """A probe at the start of a block. For a function it speaks for the parameters as well."""
        if place.type != "statement_block" or place.up is None:
            return
        owner = place.up if place.up.type in _FUNCTIONS else place
        offset = place.start + 1
        for step in place.named():
            if not _is_directive(step):
                break
            offset = step.end
        self.edits.append((offset, self.probe(owner.start, owner.end) + ";"))

    def result(self) -> Instrumented:
        parts, position = [], 0
        for offset, text in sorted(self.edits, key=lambda edit: edit[0]):  # stable
            parts += [self.source[position:offset], text.encode()]
            position = offset
        parts.append(self.source[position:])
        return Instrumented(b"".join(parts), tuple(self.regions), self.code)


def instrument(source: bytes, dialect: Dialect, number: int) -> Instrumented:
    """The same program, calling `globalThis.__testbite(number, probe)` wherever it goes."""
    walker = _Instrumenter(source, number)
    walker.run(Place(parse(source, dialect).root_node))
    return walker.result()


def add_import(source: bytes, dialect: Dialect, target: str) -> bytes:
    """A test file that loads the hooks before anything else, without moving any line."""
    root = Place(parse(source, dialect).root_node)
    steps = [p for p in root.named() if p.type != "hash_bang_line" and not _is_directive(p)]
    offset = steps[0].start if steps else len(source)
    is_module = dialect.name == "typescript" or any(
        p.type in ("import_statement", "export_statement") for p in steps
    )
    load = f'import "{target}";' if is_module else f'require("{target}");'
    return source[:offset] + load.encode() + source[offset:]


def _is_directive(place: Place) -> bool:
    inner = place.first() if place.type == "expression_statement" else None
    return inner is not None and inner.type == "string"


def _exports_function(place: Place) -> bool:
    if place.type != "export_statement":
        return False
    declared = place.get("declaration")
    return declared is None or declared.type in _NOT_EXECUTED
