"""Walks a syntax tree and answers the questions the operators ask about a place in it."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

from testbite import noise
from testbite.dialects import Dialect
from testbite.syntax import (
    BLOCKS,
    Place,
    bare,
    callee,
    definition_name,
    flat,
    node_types,
    statements,
)

_COMPOUND_ROLES = {"if", "while", "handler", "function", "class", "lambda"}
_COMPOUND = {
    "for_statement",
    "for_in_statement",
    "enhanced_for_statement",
    "for_expression",
    "with_statement",
    "try_statement",
    "try_with_resources_statement",
    "else_clause",
    "finally_clause",
    "match_statement",
    "match_expression",
    "switch_statement",
    "switch_expression",
    "labeled_statement",
    "export_statement",
    "decorated_definition",
}

# What surrounds a literal, reduced to the distinctions the literal operators need.
_USES = {
    "return_statement": "return",
    "return_expression": "return",
    "arrow_function": "return",
    "lambda": "return",
    "assignment": "assign",
    "variable_declarator": "assign",
    "assignment_expression": "assign",
    "assignment_statement": "assign",
    "short_var_declaration": "assign",
    "var_spec": "assign",
    "const_spec": "assign",
    "let_declaration": "assign",
    "const_item": "assign",
    "static_item": "assign",
    "public_field_definition": "assign",
    "field_definition": "assign",
    "default_parameter": "default",
    "typed_default_parameter": "default",
    "required_parameter": "default",
    "optional_parameter": "default",
    "assignment_pattern": "default",
    "object_assignment_pattern": "default",
    "keyword_argument": "keyword",
    "argument_list": "argument",
    "arguments": "argument",
    "comparison_operator": "operand",
    "boolean_operator": "operand",
    "binary_operator": "operand",
    "augmented_assignment": "operand",
    "binary_expression": "operand",
    "augmented_assignment_expression": "operand",
    "compound_assignment_expr": "operand",
    "subscript": "index",
    "slice": "index",
    "subscript_expression": "index",
    "index_expression": "index",
    "slice_expression": "index",
    "array_access": "index",
    "list": "element",
    "set": "element",
    "tuple": "element",
    "array": "element",
    "conditional_expression": "branch",
    "ternary_expression": "branch",
    "attribute": "receiver",
}
_WRAPPERS = {
    "parenthesized_expression",
    "expression_list",
    "unary_operator",
    "unary_expression",
    "as_expression",
    "satisfies_expression",
    "non_null_expression",
}

_TEXT_FUNCTIONS = {
    *("str", "repr", "join", "format", "String", "toString", "Sprintf", "chr"),
    *("list", "tuple", "sorted", "split"),  # not text, but just as impossible to subtract
}
_TEXT_TYPES = {"string", "String", "str", "&str"}
_ENDS_THE_PROGRAM = re.compile(r"^panic$|(?:^|\.)_?[eE]xit$")
_GO_ERROR_CHECK = re.compile(r"\w*[eE]rr\w*\s*!=\s*nil")


@dataclass(frozen=True)
class Change:
    """A replacement of the text between two byte offsets, before it becomes a mutant."""

    operator: str
    place: Place
    start: int
    end: int
    text: str
    catch: str
    shown: str | None = None
    scored: bool = True


@dataclass(frozen=True)
class Scope:
    name: str = ""
    function: Place | None = None
    import_time: bool = True

    @property
    def short_name(self) -> str:
        return self.name.rpartition(".")[2]


class Walker:
    """Visits every node that is worth changing. Subclasses decide what the change is."""

    def __init__(self, dialect: Dialect) -> None:
        self.dialect = dialect
        self.scope = Scope()
        self.found: list[Change] = []
        self._noise = re.compile(dialect.noise) if dialect.noise else None

    def visit(self, place: Place, role: str | None) -> None:
        raise NotImplementedError

    def visit_result(self, function: Place) -> None:
        """Called inside the scope of each function, for results without a return statement."""

    def walk(self, root: Place) -> Iterator[tuple[Change, Scope, tuple[int, int]]]:
        """Every change with its scope and the lines of the statement it belongs to."""
        # An explicit stack: `a + b + c ...` can nest deeper than Python's recursion limit.
        stack = [(root, Scope(), root)]
        while stack:
            place, scope, statement = stack.pop()
            if place.up is not None and self.holds_statements(place.up):
                statement = place
            self.scope = scope
            role = self.role(place)
            if role == "skip" or place.node.is_error or self.is_noise(place, role):
                continue
            inner = self._inner_scope(place, role)
            self.found = []
            self.visit(place, role)
            for change in self.found:
                yield change, scope, self._lines(change.place, place, statement)
            if role == "function":
                self.scope, self.found = inner, []
                self.visit_result(place)
                for change in self.found:
                    yield change, inner, self._lines(change.place, place, statement)
            head = self._head_scope(inner, scope, role)
            for child in reversed(place.children()):
                # Changing `i++` in a loop header only makes the loop run forever.
                if child.node.is_named and child.field not in ("increment", "update"):
                    stack.append((child, inner if child.field == "body" else head, statement))

    def add(
        self,
        operator: str,
        place: Place,
        text: str,
        catch: str,
        shown: str | None = None,
        scored: bool = True,
    ) -> None:
        change = Change(operator, place, place.start, place.end, text, catch, shown, scored)
        self.found.append(change)

    def role(self, place: Place) -> str | None:
        return self.dialect.roles.get(place.type)

    # Scopes and statements

    def _inner_scope(self, place: Place, role: str | None) -> Scope:
        if role not in ("class", "function", "lambda"):
            return self.scope
        name = ".".join(part for part in (self.scope.name, definition_name(place)) if part)
        if role == "class":
            return Scope(name, self.scope.function, self.scope.import_time)
        if role == "function":
            return Scope(name, place, False)
        return Scope(self.scope.name, self.scope.function, False)

    def _head_scope(self, inner: Scope, outer: Scope, role: str | None) -> Scope:
        """Scope of default values. Python evaluates them once, when the definition runs."""
        if role != "function" or self.dialect.name != "python":
            return inner
        return Scope(inner.name, inner.function, outer.import_time)

    def holds_statements(self, place: Place) -> bool:
        """True when the children of this node run on their own terms, as statements or headers."""
        return (
            place.type in BLOCKS or place.type in _COMPOUND or self.role(place) in _COMPOUND_ROLES
        )

    def _lines(self, place: Place, visited: Place, statement: Place) -> tuple[int, int]:
        """Lines whose execution means the change was reached.

        A tracer reports lines, and a compiler is free to report only some lines of a long
        statement, so the unit is the whole simple statement, or the header when the change sits
        in the condition of a compound one.
        """
        while place is not visited and place.up is not None:
            if self.holds_statements(place.up):
                statement = place
                break
            place = place.up
        return statement.node.start_point[0] + 1, statement.node.end_point[0] + 1

    # Noise

    def is_noise(self, place: Place, role: str | None) -> bool:
        if role == "throw":
            return True
        if role in ("call", "new"):
            name = callee(place)
            return self.is_noise_call(name) or noise.is_error_factory(name)
        if role == "function" and definition_name(place).rpartition(".")[2] in self.dialect.quiet:
            return True
        if role == "if":
            condition = place.get("condition")
            return condition is not None and noise.is_inert_condition(condition.text)
        return place.type in ("mod_item", "function_item") and _is_rust_test(place)

    def is_noise_call(self, name: str) -> bool:
        return noise.is_log_call(name) or bool(self._noise and self._noise.fullmatch(name))

    def is_idle(self, step: Place) -> bool:
        """True for a statement whose removal nobody would notice: `pass`, `...`, logging."""
        if step.type in ("pass_statement", "empty_statement"):
            return True
        inner = step.first()
        if self.role(step) != "statement" or inner is None:
            return False
        return inner.type == "ellipsis" or (
            self.role(inner) == "call" and self.is_noise_call(callee(inner))
        )

    # Branches

    def exit_of(self, body: Place) -> str:
        """How control leaves a block: "return", "throw", ... or "" when it runs to the end."""
        last = (statements(body) or [body])[-1]
        inner = last.first()
        if self.role(last) == "statement" and inner is not None:
            last = inner
        if self.role(last) == "call" and _ENDS_THE_PROGRAM.search(callee(last)):
            return "throw"
        role = self.role(last)
        return role if role in ("return", "throw", "break", "continue") else ""

    def can_force(self, branch: Place) -> bool:
        """False when the body needs names that the condition binds, or for a Go error check.

        `if err != nil { return err }` is mutated at the return: a test that never fails there
        shows up as "no test executes this line", which says more than "survived".
        """
        condition, body = bare(branch.get("condition")), branch.get("consequence")
        if condition is None or body is None or self.role(condition) == "boolean":
            return False
        if "let_condition" in node_types(condition):
            return False
        return not (self.is_error_check(condition) and self.exit_of(body))

    def is_error_check(self, condition: Place) -> bool:
        return self.dialect.name == "go" and bool(_GO_ERROR_CHECK.fullmatch(condition.text))

    def is_only_step(self, step: Place) -> bool:
        """True when switching off the surrounding branch or handler is the same change."""
        block = step.up
        if block is None:
            return False
        if self.role(block) == "if":  # if (x) y();
            return step.field == "consequence" and self.can_force(block)
        if block.type not in ("block", "statement_block", "statement_list"):
            return self.role(block) == "handler"
        if len(statements(block)) != 1 or block.up is None:
            return False
        if block.type == "statement_list":
            block = block.up
        owner = block.up
        if owner is None:
            return False
        if self.role(owner) == "handler":
            return True
        return self.role(owner) == "if" and block.field == "consequence" and self.can_force(owner)

    def steers_branch(self, place: Place) -> bool:
        """True for a condition and for the operands of `and`, `or` and `not` that make it up.

        A test that notices one of them flipped also notices the whole branch forced on or off.
        """
        child, up = place, place.up
        while up is not None and (
            up.type == "parenthesized_expression"
            or self.role(up) == "not"
            or (self.role(up) == "operation" and self.is_truth_value(up))
        ):
            child, up = up, up.up
        if up is None:
            return False
        if up.type == "conditional_expression":
            parts = up.named()
            return len(parts) == 3 and parts[1].start == child.start
        return self.role(up) in ("if", "ternary", "filter") and child.field in ("condition", None)

    def is_truth_value(self, expression: Place) -> bool:
        """True for comparisons and for `and` and `or`, False for arithmetic."""
        for symbol in expression.symbols():
            swap = self.dialect.swaps.get(flat(symbol.text))
            return swap is not None and swap[0] in ("boundary", "equality", "logic", "nullish")
        return False

    # Values

    def is_text(self, place: Place) -> bool:
        """True when `+` on this operand joins text or lists, where `-` would not even run."""
        for _ in range(20):
            if self.role(place) != "operation":
                break
            sides = place.named()
            if len(sides) > 1 and self.is_text(sides[-1]):
                return True
            if not sides:
                return False
            place = sides[0]
        if self.role(place) == "string" or place.type in ("list", "tuple", "list_comprehension"):
            return True
        if self.role(place) == "call":
            return callee(place).rpartition(".")[2] in _TEXT_FUNCTIONS
        return self.declared_type(place) in _TEXT_TYPES

    def declared_type(self, place: Place) -> str:
        """The annotated type of a parameter used here, or "" when it is not known."""
        function = self.scope.function
        parameters = function.get("parameters") if function else None
        if parameters is None or not re.fullmatch(r"\w+", place.text):
            return ""
        for parameter in parameters.named():
            kind = parameter.get("type")
            names = [p.text for p in parameter.named() if p.field != "type"]
            if kind is not None and place.text in names:
                return kind.text.lstrip(": ")
        return ""

    def use(self, literal: Place) -> tuple[str, str]:
        """How a literal is used ("return", "default", ...) and the name that goes with it."""
        child, up = literal, literal.up
        while up is not None and up.type in _WRAPPERS:
            child, up = up, up.up
        if up is None or self.role(up) == "while" or child.field == "condition":
            return "", ""
        kind = _USES.get(up.type, "")
        if kind == "operand":
            joins = [s.text for s in up.symbols()][:1] in (["+"], ["+="])
            return "joined" if joins else "operand", ""
        if kind in ("assign", "default", "keyword"):
            operator = up.get("operator")
            if operator is not None and operator.text not in ("=", ":="):
                return "operand", ""
            name = up.first()
            return kind, name.text if name and name.start != child.start else ""
        if kind == "argument":
            return kind, callee(up.up) if up.up else ""
        if kind == "element":  # one entry of a long table says little
            return kind if len(up.named()) <= 3 else "", ""
        if kind == "receiver":  # ", ".join(names)
            method = up.get("attribute")
            return kind if method and method.text in ("join", "format") else "", ""
        if up.type == "block" and self.dialect.name == "rust":
            return "return" if up.named()[-1].start == child.start else "", ""
        return kind, ""


def _is_rust_test(place: Place) -> bool:
    before = place.node.prev_named_sibling
    while before is not None and before.type == "attribute_item":
        if re.search(rb"\btest\b", before.text or b""):
            return True
        before = before.prev_named_sibling
    return False
