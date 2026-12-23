"""Turns a source file into a short list of small, wrong versions of it.

Two rules decide what is worth emitting:

* A change has to be hard to notice. A negated `if` is caught by a test of either side, so a
  condition is forced to one side instead: "never" and "always" each need a test of their own.
* One gap, one mutant. When two changes would be caught by the same assertion only the subtler one
  is kept, which is why literals next to an operator are left to that operator.
"""

from __future__ import annotations

import hashlib
import re

from testbite import noise, zeros
from testbite.dialects import Dialect, parse
from testbite.model import Mutant
from testbite.moot import is_moot_boundary
from testbite.syntax import (
    Place,
    bare,
    brief,
    callee,
    callee_name,
    enclosed,
    flat,
    node_types,
    statements,
)
from testbite.walker import Change, Walker

_CONSTRUCTORS = {"__init__", "__post_init__", "__new__", "constructor", "setUp"}
_COMMUTATIVE = re.compile(
    r"(?:^|\.)(?:min|max|gcd|lcm|hypot|add|union|intersection|isclose|equals?|is_?equal\w*|Min|Max|"
    r"isinstance|issubclass|hasattr|getattr|setattr|delattr|open|cast|zip|merge|zip_longest|dot|"
    r"map|filter|reduce|partial)$"
)
_GO_NOTHING = re.compile(r"\[\][\w.*\[\]]+(?:\(nil\)|\{\})")
_SPREADS = {"list_splat", "dictionary_splat", "spread_element"}
_NAME_OR_FIELD = re.compile(r"[A-Za-z_$][\w$]*(?:\.[\w$]+)*")
_NUMBER_SUFFIX = r"(?:[iu](?:8|16|32|64|128|size)|f32|f64|[nlLfFdD])?"
_INTEGER = re.compile(rf"^(\d[\d_]*)({_NUMBER_SUFFIX})$")
_FLOAT = re.compile(rf"^(\d[\d_]*)(\.[\d_]*{_NUMBER_SUFFIX})$")
_AND, _OR = ("and", "&&"), ("or", "||")
_FLIPPED = {"True": "False", "False": "True", "true": "false", "false": "true"}


def mutate(path: str, source: bytes, dialect: Dialect) -> list[Mutant]:
    """All mutants of one file, in source order."""
    if noise.is_generated(path, source):
        return []
    seen: set[tuple[int, int, str]] = set()
    twins: dict[str, int] = {}
    mutants: list[Mutant] = []
    root = Place(parse(source, dialect).root_node)
    for change, scope, statement in Mutator(dialect).walk(root):
        key = (change.start, change.end, change.text)
        original = source[change.start : change.end].decode("utf-8", "replace")
        if key in seen or original == change.text:
            continue
        seen.add(key)
        # The id leaves out the line, so that it survives edits elsewhere in the file.
        identity = "\0".join((path, scope.name, change.operator, original, change.text))
        twins[identity] = twin = twins.get(identity, 0) + 1
        mutants.append(
            Mutant(
                id=hashlib.sha256(f"{identity}\0{twin}".encode()).hexdigest()[:6],
                path=path,
                language=dialect.name,
                operator=change.operator,
                start=change.start,
                end=change.end,
                replacement=change.text,
                line=source.count(b"\n", 0, change.start) + 1,
                end_line=source.count(b"\n", 0, max(change.start, change.end - 1)) + 1,
                function=scope.name,
                import_time=scope.import_time,
                catch=change.catch,
                statement=statement,
                definition=_definition(scope.function, dialect),
                shown=change.shown,
                scored=change.scored,
            )
        )
    return sorted(mutants, key=lambda m: (m.start, m.end, m.replacement))


def _when(condition: str, holds: bool) -> str:
    """`x` is true. The opposite of a negation is easier to read without the negation."""
    negated = re.fullmatch(r"(?:not |!)\s*([\w.$]+)", condition)
    text, holds = (negated.group(1), not holds) if negated else (condition, holds)
    return f"`{brief(text)}` is {'true' if holds else 'false'}"


def _definition(function: Place | None, dialect: Dialect) -> tuple[int, int]:
    if function is None:
        return 0, 0
    outer = [up for up in function.ancestors() if dialect.roles.get(up.type) == "function"]
    whole = outer[-1] if outer else function
    if whole.up is not None and whole.up.type == "decorated_definition":
        whole = whole.up
    return whole.node.start_point[0] + 1, whole.node.end_point[0] + 1


class Mutator(Walker):
    """One method per syntax role, each adding the changes worth making there."""

    def visit(self, place: Place, role: str | None) -> None:
        match role:
            case "if":
                self.on_if(place)
            case "ternary":
                self.on_ternary(place)
            case "filter":
                self.on_filter(place)
            case "operation" | "update":
                self.on_operation(place)
            case "assign":
                self.on_operation(place)
                if place.type == "assignment_statement":  # Go: the assignment is the statement
                    self.on_statement(place)
            case "not" | "minus":
                self.on_unary(place)
            case "return":
                self.on_return(place)
            case "statement" | "delete":
                self.on_statement(place)
            case "handler":
                self.on_handler(place)
            case "call":
                self.on_call(place)
            case "optional":
                self.on_optional_chain(place)
            case "number":
                self.on_number(place)
            case "boolean":
                self.on_boolean(place)
            case "string":
                self.on_string(place)
            case "collection":
                self.on_spread(place)
                self.on_collection(place)
            case "subscript":
                self.on_slice(place)
            case "break" | "continue":
                self.on_loop_exit(place, role)

    # Branches

    def on_if(self, place: Place) -> None:
        condition, body = bare(place.get("condition")), place.get("consequence")
        if condition is None or body is None or self.role(condition) == "boolean":
            return
        text, parts = condition.text, self.logic_of(condition)
        if self.can_force(place) and parts not in _OR:
            self.add(
                "branch-off",
                condition,
                self.dialect.never.format(text),
                f"Add a case where `{brief(text)}` is true and {self.effect(body)}.",
            )
        alternative = place.get("alternative")
        chained = alternative is not None and (
            self.role(alternative) == "if" or any(self.role(p) == "if" for p in alternative.named())
        )
        # Only the last condition of a chain has a side of its own when it is false.
        binds = re.search(r":=|[^=!<>]=[^=>]", text) or "let_condition" in node_types(condition)
        guards = "" if alternative else self.exit_of(body)
        if not chained and not binds and guards != "throw" and parts not in _AND:
            self.add(
                "branch-on",
                condition,
                self.dialect.always.format(text),
                f"Add a case where `{brief(text)}` is false and check the result.",
                scored=not guards,  # any normal call notices when it does not get past a guard
            )

    def on_ternary(self, place: Place) -> None:
        if place.type == "conditional_expression":  # Python: value if condition else other
            parts = place.named()
            if len(parts) != 3:
                return
            taken, condition, other = parts
        else:
            fields = [place.get(name) for name in ("consequence", "condition", "alternative")]
            if None in fields:
                return
            taken, condition, other = fields  # type: ignore[assignment]
        inner = bare(condition)
        if inner is None or self.role(inner) == "boolean":
            return
        text, parts = brief(inner.text), self.logic_of(inner)
        if parts not in _OR:
            hint = f"Add a case where `{text}` is true and check the result."
            self.add("branch-off", place, enclosed(other, place), hint)
        if parts not in _AND:
            hint = f"Add a case where `{text}` is false and check the result."
            self.add("branch-on", place, enclosed(taken, place), hint)

    def on_filter(self, place: Place) -> None:
        condition = place.first()
        if condition is not None and self.logic_of(condition) not in _AND:
            hint = f"Include an item for which `{brief(condition.text)}` is false."
            self.add("branch-on", condition, self.dialect.always, hint)

    def effect(self, body: Place) -> str:
        """What a test can look at to see that the branch ran."""
        last = (statements(body) or [body])[-1]
        inner = last.first()
        if self.role(last) == "statement" and inner and self.role(inner) == "return":
            last, inner = inner, inner.first()  # Rust: `return x;`
        code = brief(last.text, 40)
        if self.role(last) == "throw":
            error = callee(inner) if inner and self.role(inner) in ("call", "new") else ""
            return f"expect {error}" if error else "expect the error"
        if self.role(last) == "return" and inner is not None:
            return f"check that it returns `{brief(inner.text, 40)}`"
        if self.role(last) in ("return", "break", "continue"):
            return "check that the rest is skipped"
        if self.is_idle(last):
            return "check the result"
        if self.dialect.name == "rust" and not self.is_rust_statement(last):
            return f"check that the result is `{code}`"
        return f"check the effect of `{code}`"

    @staticmethod
    def is_rust_statement(place: Place) -> bool:
        return place.type in ("expression_statement", "let_declaration", "empty_statement")

    # Operators

    def logic_of(self, condition: Place | None) -> str:
        """The operator that joins the parts of a condition. Leaving out one part at a time says
        more than ignoring all of them, so the caller does not have to do that as well."""
        inner = bare(condition)
        if inner is None or "let_condition" in node_types(inner):
            return ""
        symbols = inner.symbols() if self.role(inner) == "operation" else []
        return symbols[0].text if symbols and symbols[0].text in (*_AND, *_OR) else ""

    def on_logic(self, place: Place, symbol: str) -> None:
        """a and b and c: each part is left out once."""
        up = place.up
        if up is not None and up.start == place.start and self.logic_of(up) == symbol:
            return  # this is the left end of a longer chain
        parts, operators, left = [], [], place
        while self.role(left) == "operation" and self.logic_of(left) == symbol:
            left_part, right = left.named()
            parts.append(right)
            operators.append(left.symbols()[0])
            left = left_part
        parts, operators = [left, *reversed(parts)], operators[::-1]
        for i, part in enumerate(parts):
            if ":=" in part.text or "let_condition" in node_types(part):
                continue
            hint = self.explain_drop(symbol, parts, i)
            if self.dialect.typed:  # the part stays in the code so that its variables are used
                neutral = self.dialect.always if symbol in _AND else self.dialect.never
                shown = "true" if symbol in _AND else "false"
                self.add("logic", part, f"({neutral.format(part.text)})", hint, shown)
                continue
            start, end = part.start, part.end
            if i == 0:
                end = parts[1].start
            else:
                before = parts[i - 1]
                same_line = before.node.end_point[0] == operators[i - 1].node.start_point[0]
                start = before.end if same_line else operators[i - 1].start
            self.found.append(Change("logic", part, start, end, "", hint))

    def explain_drop(self, symbol: str, parts: list[Place], i: int) -> str:
        """Which input tells whether one part of `a and b` is there."""
        is_or, texts = symbol in _OR, [(bare(part) or part).text for part in parts]
        if len(parts) > 2:
            state = "true" if is_or else "false"
            return f"A test where only `{brief(texts[i])}` is {state} would catch it."
        if is_or and not self.is_yes_or_no(parts[1]):  # name or "nobody"
            state = "is empty or missing" if i else "is neither empty nor missing"
            return f"A test where `{brief(texts[0])}` {state} would catch it."
        # The part that is left out has to decide: false for `and`, true for `or`.
        first, second = (is_or, not is_or) if i == 0 else (not is_or, is_or)
        names = [set(re.findall(r"[^\W\d]\w*", text)) for text in texts]
        if i == 0 and names[0] & names[1]:  # x is not None and x > 3
            return f"A test where {_when(texts[0], first)} would catch it."
        return (
            f"A test where {_when(texts[0], first)} and {_when(texts[1], second)} would catch it."
        )

    def is_yes_or_no(self, value: Place) -> bool:
        """False for something that is used for its value, such as a default."""
        inner = bare(value) or value
        role = self.role(inner)
        if role == "operation":
            return self.is_truth_value(inner)
        return role in ("not", "boolean", "call") or self.steers_branch(value)

    def on_operation(self, place: Place) -> None:
        children = place.children()
        for i, token in enumerate(children):
            symbol = flat(token.text)
            is_operator = token.field in ("operator", "operators") or symbol in ("++", "--")
            if not is_operator or symbol not in self.dialect.swaps:
                continue
            operator, swapped = self.dialect.swaps[symbol]
            if operator == "logic":
                self.on_logic(place, symbol)
                return
            left = next((p for p in reversed(children[:i]) if p.node.is_named), None)
            right = next((p for p in children[i + 1 :] if p.node.is_named), None)
            hint = self.explain_swap(place, operator, symbol, left, right)
            if hint:
                self.add(operator, token, swapped, hint)
            if symbol == "??" and left is not None and right is not None:
                hint = f"A test where `{brief(left.text)}` is null or undefined would catch it."
                self.found.append(Change("nullish", right, left.end, right.end, "", hint))

    def explain_swap(
        self, place: Place, operator: str, symbol: str, left: Place | None, right: Place | None
    ) -> str:
        """How to catch a swapped operator, or "" when the swap is not worth making."""
        a, b = left.text if left else "", right.text if right else ""
        one, other = brief(a), brief(b)
        if operator == "boundary":
            if is_moot_boundary(self, place, a, b):
                return ""
            if len(a) + len(b) > 70:
                return "A test exactly on this boundary would catch it."
            meet = f"{flat(a)} == {flat(b)}"
            return f"A test where `{meet}`{self.companion(place)} would catch it."
        if operator == "equality":
            if self.steers_branch(place) or self.is_error_check(place):
                return ""
            if symbol in ("in", "not in"):
                return f"Test one value that is in `{other}` and one that is not."
            return f"Test one case where `{one}` equals `{other}` and one where it does not."
        if operator == "nullish":
            return f"A test where `{one}` is 0, '' or false would catch it."
        if any(self.is_text(side) for side in (left, right) if side is not None):
            return ""
        up = place.up
        for _ in range(20):  # (a + b) + "text", but not all the way up a chain of thousands
            if symbol != "+" or up is None or self.role(up) != "operation":
                break
            if self.is_text(up.named()[-1]):
                return ""
            up = up.up
        return self.explain_arithmetic(symbol, right)

    def companion(self, comparison: Place) -> str:
        """What the other half of the condition has to be for the boundary to matter."""
        child, up = comparison, comparison.up
        while up is not None and up.type == "parenthesized_expression":
            child, up = up, up.up
        if up is None or self.role(up) != "operation":
            return ""
        symbols = [s.text for s in up.symbols()]
        others = [p.text for p in up.named() if p.start != child.start]
        if len(symbols) != 1 or len(others) != 1 or len(others[0]) > 40:
            return ""
        needed = {"and": "true", "&&": "true", "or": "false", "||": "false"}.get(symbols[0])
        return f" and `{flat(others[0])}` is {needed}" if needed else ""

    def explain_arithmetic(self, symbol: str, right: Place | None) -> str:
        if symbol in ("++", "--"):
            return "Check the counter after this line has run."
        if symbol in ("//", "//=") and right is not None:
            return f"Check the value for a case that `{brief(right.text)}` does not divide evenly."
        neutral = {"+": 0, "-": 0, "+=": 0, "-=": 0, "*": 1, "/": 1, "*=": 1, "/=": 1}.get(symbol)
        if neutral is None or right is None or self.role(right) == "number":
            return "Check the exact value that is computed here."
        return f"Check the value for a case where `{brief(right.text)}` is not {neutral}."

    def on_unary(self, place: Place) -> None:
        operand = place.get("argument", "operand") or (place.named() or [None])[-1]
        if operand is None:
            return
        symbol, code = place.children()[0].text, brief(operand.text)
        if symbol in ("not", "!"):
            outer = place.up
            is_inner_of_two = outer is not None and re.match(r"!\s*!", outer.text)
            if not is_inner_of_two and not self.steers_branch(place):
                hint = f"Check the result with `{code}` true and with it false."
                self.add("equality", place, operand.text, hint)
        elif symbol == "-" and self.role(operand) != "number":
            hint = f"Check the value and its sign for a case where `{code}` is not 0."
            self.add("arithmetic", place, operand.text, hint)

    # Results

    def on_return(self, place: Place) -> None:
        value = place.first()
        if value is None:
            return
        if self.dialect.name == "go":
            self.replace_go_results(place, value.named())
        elif not self.is_only_step(place):  # never taking the branch already covers that
            self.replace_result(value)

    def visit_result(self, function: Place) -> None:
        body = function.get("body")
        if body is None:
            return
        if function.type == "arrow_function" and body.type != "statement_block":
            self.replace_result(body)
        elif self.dialect.name == "rust" and body.named():
            tail = body.named()[-1]
            if not self.is_rust_statement(tail):
                self.replace_result(tail)

    def replace_result(self, value: Place) -> None:
        inner = bare(value) or value
        if self.has_finer_changes(inner):
            return
        if inner.text in ("None", "null", "undefined", "()", "self", "this"):
            return
        name = self.scope.short_name
        hint = (
            f"Assert on what `{name}()` returns." if name else "Assert on the value this returns."
        )
        if not self.dialect.typed:
            nothing = "null" if inner.type.startswith("jsx_") else self.dialect.null
            self.add("return", value, nothing, hint)
            return
        zero = self.zero_result()
        if zero and zero != flat(inner.text):
            self.add("error" if inner.text.startswith("Err(") else "return", value, zero, hint)

    def has_finer_changes(self, value: Place) -> bool:
        """Literals, operators and branches have changes of their own that are harder to catch."""
        role = self.role(value)
        if role in ("number", "string", "boolean", "collection", "not", "minus", "ternary", "if"):
            return True
        return role == "operation" and (self.is_truth_value(value) or not self.is_text(value))

    def zero_result(self) -> str:
        function = self.scope.function
        kind = function.get("return_type", "type") if function else None
        if kind is None:
            return ""
        return (zeros.rust if self.dialect.name == "rust" else zeros.java)(flat(kind.text))

    def replace_go_results(self, place: Place, values: list[Place]) -> None:
        function = self.scope.function
        result = function.get("result") if function else None
        if result is None:
            return
        types = zeros.go_result_types(result)
        given = [value.text for value in values]
        returns_error = types[-1] == "error" and given[-1] != "nil"
        if len(given) == 1 and len(types) > 1:  # return f(x), where f has several results
            changed = [zeros.go(kind) for kind in types]
        elif len(given) != len(types):
            return
        elif returns_error:
            changed = [*given[:-1], "nil"]
        else:
            changed = [
                text if text == "nil" or self.has_finer_changes(value) else zeros.go(kind)
                for text, value, kind in zip(given, values, types, strict=True)
            ]
        if changed == given:
            return
        name, shown = self.scope.short_name, "return " + ", ".join(changed)
        self.add(
            "error" if returns_error else "return",
            place,
            # The original stays behind the new return, or Go complains about unused variables.
            f"if true {{ {shown} }}; {place.text}",
            f"Make this fail and check that `{name}` returns the error."
            if returns_error
            else f"Assert on what `{name}` returns.",
            shown,
        )

    # Statements

    def on_statement(self, place: Place) -> None:
        inner = place if place.type == "assignment_statement" else place.first()
        if inner is None or self.is_only_step(place):
            return
        outer = inner
        while self.role(inner) == "await" or inner.type == "try_expression":
            inner = inner.named()[0]
        role = self.role(inner)
        if role == "call":
            name = callee(inner)
            if self.is_noise_call(name) or noise.is_clean_up(name):
                return
            call = f"{brief(name)}(...)"
            hint = f"Check something that `{call}` changes."
            if outer.type == "try_expression":  # Rust: validate(x)?;
                hint = f"Use an input that `{call}` rejects and expect the error."
            elif outer.type == "await_expression" and not self.dialect.typed:
                late = f"Check something that is only true once `{call}` has finished."
                self.add("await", outer, outer.named()[0].text, late)
        elif role == "assign":
            target = self.stored_in(inner)
            if not target or noise.is_export(target):
                return
            hint = f"Check `{brief(target)}` afterwards."
        elif self.role(place) == "delete":
            hint = f"Check that `{brief(inner.text)}` is gone afterwards."
        else:
            return
        self.add("remove", place, self.dialect.drop.format(place.text), hint, shown="")

    def stored_in(self, assignment: Place) -> str:
        """The field or entry a plain assignment writes to, or "" for locals and constructors."""
        target, operator = assignment.get("left"), assignment.get("operator")
        if target is not None and target.type == "expression_list":
            target = target.first()
        if target is None or (operator is not None and operator.text != "="):
            return ""
        if not target.named() or target.type in ("pattern_list", "tuple_pattern"):
            return ""  # a local without its value would only crash
        function = self.scope.function
        if function is not None and function.type == "constructor_declaration":
            return ""
        return "" if self.scope.short_name in _CONSTRUCTORS else target.text

    def on_handler(self, place: Place) -> None:
        blocks = [p for p in place.named() if p.type == "block"]
        body = place.get("body") or (blocks[-1] if blocks else None)
        if body is None or all(self.is_idle(step) for step in statements(body)):
            return
        caught = place.get("value")  # Python: except (A, B) as e
        error = brief(caught.text.split(" as ")[0]) if caught else "an error"
        if "ImportError" in error or "ModuleNotFoundError" in error:
            return
        hint = f"Make the `try` block raise {error} and check what the handler does."
        self.add("handler", body, self.dialect.empty_block, hint)

    def on_loop_exit(self, place: Place, role: str) -> None:
        if place.named():  # a labelled exit, or `break value` in Rust
            return
        for up in place.ancestors():
            is_loop = self.role(up) == "while" or up.type == "loop_expression"
            if is_loop and role == "break":
                return  # without it the loop would usually never stop
            if is_loop or up.type.startswith("for") or up.type == "enhanced_for_statement":
                break
            is_switch = "switch" in up.type or "select" in up.type
            if self.role(up) == "function" or (is_switch and role == "break"):
                return
        else:
            return
        other = "continue" if role == "break" else "break"
        end = ";" if place.text.endswith(";") else ""
        hint = "Use an input with more items after the one that reaches this line."
        self.add("loop", place, other + end, hint)

    # Calls

    def on_call(self, place: Place) -> None:
        arguments = place.get("arguments")
        given = arguments.named() if arguments else []
        name = callee(place).rpartition(self.dialect.separator)[2]
        opposite = self.dialect.opposites.get(name)
        if opposite and self.makes_choice(place, name, given):
            target = callee_name(place)
            if target is not None:
                hint = f"Check the result for an input where `{name}` and `{opposite}` differ."
                self.add("function", target, opposite, hint)
        elif name in self.dialect.conversions:
            kept = self.unconverted(place, name, given)
            if kept:
                hint = f"Use an input with {self.dialect.conversions[name]}."
                text, shown = kept, None
                if self.dialect.name == "go":  # or the package may no longer be used
                    neutral = "0" if callee(place).startswith("math.") else '""'
                    text, shown = f"({kept} + {callee(place)}({neutral}))", kept
                self.add("unwrap", place, text, hint, shown)
        elif name in self.dialect.clones or name in self.dialect.containers:
            self.on_copy(place, name, given)
        elif self.dialect.name == "go" and name in ("append", "Clone"):
            self.on_go_copy(place, given)
        self.swap_arguments(callee(place), given)

    def makes_choice(self, call: Place, name: str, given: list[Place]) -> bool:
        plain = [p for p in given if p.type not in ("keyword_argument", "spread_element")]
        if name.lower() in ("min", "max"):  # but not `column.max()` in a query builder
            return bool(plain) or callee(call) == name
        return bool(plain) or name in ("lstrip", "rstrip")

    def unconverted(self, call: Place, name: str, given: list[Place]) -> str:
        """The value a conversion is applied to, or "" when the call has to stay."""
        if call.up is not None and self.role(call.up) == "statement":
            return ""  # `items.sort()` is removed as a statement
        function = call.get("function")
        owner = call.get("object") or (
            function.get("object", "operand", "value") if function else None
        )
        if owner is None or owner.text in ("Math", "math", "strings"):
            if not given:
                return ""
            return f"list({given[0].text})" if name == "sorted" else enclosed(given[0], call)
        outer = call.up.up if call.up is not None else None
        if name in ("strip", "trim") and outer is not None and outer.text.endswith(".split()"):
            return ""  # split() without arguments ignores surrounding whitespace anyway
        chained = function is not None and function.get("optional_chain") is not None
        return "" if chained or (given and name != "sort") else owner.text

    # Copies

    def on_copy(self, call: Place, name: str, given: list[Place]) -> None:
        """copy.deepcopy(x), x.copy(), list(x)"""
        function, makes_copies = call.get("function"), name in self.dialect.clones
        owner = function.get("object") if function else None
        if makes_copies and owner is not None and not given:
            self.drop_copy(call, owner)
        elif len(given) == 1 and name != "slice" and (makes_copies or self.is_shared(given[0])):
            self.drop_copy(call, given[0])

    def on_go_copy(self, call: Place, given: list[Place]) -> None:
        """append([]T(nil), x...) and slices.Clone(x)"""
        texts = [argument.text for argument in given]
        if len(texts) == 2 and _GO_NOTHING.fullmatch(texts[0]) and texts[1].endswith("..."):
            self.drop_copy(call, given[1].first() or given[1])
        elif callee(call) == "slices.Clone" and len(texts) == 1:
            self.drop_copy(call, given[0], f"slices.Clip({texts[0]})")  # keeps the package in use

    def on_slice(self, place: Place) -> None:
        """Python: x[:]"""
        original = place.get("value")
        if original is not None and place.field != "left" and place.text.endswith("[:]"):
            self.drop_copy(place, original)

    def on_spread(self, place: Place) -> None:
        """[...x], {...x, key: 1} and the same in Python: {**x, "key": 1}"""
        entries = place.named()
        if not entries or entries[0].type not in _SPREADS:
            return
        original = entries[0].first()
        if original is None or not self.is_shared(original):
            return
        if len(entries) == 1:
            self.drop_copy(place, original)
        elif place.type in ("object", "dictionary"):
            rest = "{ " + place.text[entries[1].start - place.start :].lstrip()
            merged = f"Object.assign({original.text}, {rest})"
            if self.dialect.name == "python":
                rest = "{" + rest[2:]
                merged = f"({original.text}.update({rest}) or {original.text})"
            self.drop_copy(place, original, merged)

    def drop_copy(self, place: Place, original: Place, text: str = "") -> None:
        name = brief(original.text)
        hint = f"Check that `{name}` is unchanged afterwards."
        if place.up is not None and self.role(place.up) == "return":
            hint = f"Change the result and check that `{name}` stays the same."
        self.add("alias", place, text or enclosed(original, place), hint)

    def is_shared(self, value: Place) -> bool:
        """True for what somebody else holds as well: parameters, fields and entries."""
        if value.type in ("attribute", "member_expression") or self.role(value) == "subscript":
            return True
        function = self.scope.function
        parameters = function.get("parameters", "parameter") if function else None
        names = [p.first() or p for p in parameters.named()] if parameters else []
        return value.text in [name.text for name in names]

    def swap_arguments(self, name: str, given: list[Place]) -> None:
        if len(given) < 2 or _COMMUTATIVE.search(name):
            return
        first, second = given[:2]
        a, b = first.text, second.text
        if a == b or not (_NAME_OR_FIELD.fullmatch(a) and _NAME_OR_FIELD.fullmatch(b)):
            return
        types = self.declared_type(first), self.declared_type(second)
        if types[0] != types[1] or (self.dialect.typed and not types[0]):
            return
        assert first.up is not None
        between = first.up.text[first.end - first.up.start : second.start - first.up.start]
        hint = f"Use different values for `{a}` and `{b}` and check the result."
        swapped = f"{b}{between}{a}"
        self.found.append(Change("arguments", first, first.start, second.end, swapped, hint))

    def on_optional_chain(self, place: Place) -> None:
        up = place.up
        target = up.get("object", "function") if up else None
        if up is None or target is None:
            return
        plain = "." if up.get("property") else ""
        hint = f"A test where `{brief(target.text)}` is null or undefined would catch it."
        self.add("nullish", place, plain, hint)

    # Literals

    def on_number(self, place: Place) -> None:
        use, name = self.use(place)
        if use in ("", "operand", "joined") or noise.is_tuning_name(name):
            return
        if use == "assign" and self.is_enum_member(place):
            return
        if noise.is_tuning_call(name) or self.is_ignored_result(place):
            return
        text = place.text
        match = _INTEGER.match(text) or _FLOAT.match(text)
        if match is None or re.match(r"0\d", text):
            return  # hex, octal and scientific notation are masks, modes and tolerances
        number = int(match.group(1).replace("_", "")) + 1
        signed = f"-{text}" if place.up is not None and place.up.text == f"-{text}" else text
        hint = (
            f"Check that this returns exactly {signed}."
            if use == "return"
            else f"Check a result that depends on this {signed}."
        )
        self.add("constant", place, f"{number}{match.group(2)}", hint)

    @staticmethod
    def is_enum_member(value: Place) -> bool:
        """Python: the values of a plain Enum are arbitrary, unlike those of an IntEnum."""
        for up in value.ancestors():
            if up.type == "class_definition":
                bases = up.get("superclasses")
                return bases is not None and bool(re.search(r"\bEnum\b", bases.text))
        return False

    def is_ignored_result(self, literal: Place) -> bool:
        """Go: `return 0, err`. Callers do not look at the 0 when there is an error."""
        values = literal.up
        if self.dialect.name != "go" or values is None or values.type != "expression_list":
            return False
        returned = values.named()
        return len(returned) > 1 and returned[-1].text not in ("nil", "true", "false", literal.text)

    def on_boolean(self, place: Place) -> None:
        use, name = self.use(place)
        if use not in ("return", "assign", "default", "keyword", "argument", "branch"):
            return
        if noise.is_tuning_name(name) or self.is_ignored_result(place):
            return
        flipped = _FLIPPED[place.text]
        if use in ("return", "branch"):
            self.add("return", place, flipped, f"Check that this returns {place.text}.")
            return
        flag = f"`{brief(name)}`" if name and use != "argument" else "this flag"
        self.add("boolean", place, flipped, f"Check something that {flag} changes.")

    def on_string(self, place: Place) -> None:
        if place.up is not None and place.up.type == "concatenated_string":
            return
        use, name = self.use(place)
        if use not in ("return", "assign", "default", "branch", "joined", "receiver"):
            return
        if use == "assign" and (self.scope.import_time or noise.is_tuning_name(name)):
            return
        opening = re.match(r"([a-zA-Z]*)(\"\"\"|'''|#+\"|\"|'|`)", place.text)
        if opening is None:
            return
        prefix, quote = opening.groups()
        empty = '""' if quote.startswith("#") else f"{quote}{quote}"
        if place.text[len(prefix) :] != empty:
            keep = "b" if "b" in prefix.lower() else ""
            self.add("string", place, keep + empty, "Compare the exact text.")

    def on_collection(self, place: Place) -> None:
        use, name = self.use(place)
        if use not in ("return", "assign", "default", "branch") or noise.is_export(name):
            return
        contents = place.get("body") if place.type == "composite_literal" else place  # Go: T{...}
        if contents is None or not contents.named():
            return
        empty = {"list": "[]", "array": "[]", "set": "set()"}.get(place.type, "{}")
        hint = "Check what is inside, beyond its type or length."
        self.add("collection", contents, empty, hint)
