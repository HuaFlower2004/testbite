"""What gets mutated, what is left alone, and what the hint says, for every language."""

from __future__ import annotations

import ast
import textwrap
from pathlib import Path

import pytest

from testbite.dialects import dialect_for, parse
from testbite.model import OPERATORS, Mutant
from testbite.mutate import mutate

SAMPLES = Path(__file__).parent / "samples"


def mutants(code: str, name: str = "m.py", scored: bool = True) -> list[Mutant]:
    dialect = dialect_for(name)
    assert dialect is not None
    found = mutate(name, textwrap.dedent(code).strip("\n").encode(), dialect)
    return [m for m in found if m.scored is scored]


def described(code: str, name: str = "m.py") -> list[str]:
    source = textwrap.dedent(code).strip("\n").encode()
    lines = []
    for m in mutants(code, name):
        before = " ".join(source[m.start : m.end].decode().split())
        after = " ".join((m.replacement if m.shown is None else m.shown).split())
        lines.append(f"{m.operator}: {before} -> {after}")
    return lines


def in_function(body: str) -> str:
    return "def f(a, b, xs):\n" + textwrap.indent(textwrap.dedent(body).strip("\n"), "    ")


# Python, one operator at a time

_B_AND_C = ["logic: b and -> ", "logic: and c -> "]


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("x = a < b", ["boundary: < -> <="]),
        ("x = a <= b", ["boundary: <= -> <"]),
        ("x = 0 < a <= 9", ["boundary: < -> <=", "boundary: <= -> <"]),
        ("x = a == b", ["equality: == -> !="]),
        ("x = a is not None", ["equality: is not -> is"]),
        ("x = a not in xs", ["equality: not in -> in"]),
        ("x = a and b", ["logic: a and -> ", "logic: and b -> "]),
        ("x = a or (b and c)", ["logic: a or -> ", "logic: or (b and c) -> ", *_B_AND_C]),
        ("x = not a", ["equality: not a -> a"]),
        ("x = a + b", ["arithmetic: + -> -"]),
        ("x = a // b", ["arithmetic: // -> /"]),
        ("x = a ** b", ["arithmetic: ** -> *"]),
        ("x = -a", ["arithmetic: -a -> a"]),
        ("a += b", ["arithmetic: += -> -="]),
        ("x = 3", ["constant: 3 -> 4"]),
        ("x = 1.5", ["constant: 1.5 -> 2.5"]),
        ("x = 1_000", ["constant: 1_000 -> 1001"]),
        ("x = xs[0]", ["constant: 0 -> 1"]),
        ("x = True", ["boolean: True -> False"]),
        ("x = 'abc'", ["string: 'abc' -> ''"]),
        ("x = 'n = ' + a", ["string: 'n = ' -> ''"]),
        ("x = [a, b]", ["collection: [a, b] -> []"]),
        ("x = {'k': a}", ["collection: {'k': a} -> {}"]),
        ("return a.b", ["return: a.b -> None"]),
        ("return a, b", ["return: a, b -> None"]),
        ("xs.append(a)", ["remove: xs.append(a) -> "]),
        ("await a.save()", ["remove: await a.save() -> "]),
        ("a.total = b", ["remove: a.total = b -> "]),
        ("xs[a] = b", ["remove: xs[a] = b -> "]),
        ("del xs[a]", ["remove: del xs[a] -> "]),
        ("x = min(a, b)", ["function: min -> max"]),
        ("x = a.startswith(b)", ["function: startswith -> endswith"]),
        ("x = abs(a - b)", ["unwrap: abs(a - b) -> a - b", "arithmetic: - -> +"]),
        ("x = list(xs)", ["alias: list(xs) -> xs"]),
        ("x = xs[:]", ["alias: xs[:] -> xs"]),
        ("x = a.rows.copy()", ["alias: a.rows.copy() -> a.rows"]),
        ("x = copy.deepcopy(xs[a])", ["alias: copy.deepcopy(xs[a]) -> xs[a]"]),
        ("x = [*xs]", ["alias: [*xs] -> xs", "collection: [*xs] -> []"]),
        (
            "x = {**a, 'k': b}",
            [
                "alias: {**a, 'k': b} -> (a.update({'k': b}) or a)",
                "collection: {**a, 'k': b} -> {}",
            ],
        ),
        (
            "x = 2 * abs(a - b)",
            ["arithmetic: * -> /", "unwrap: abs(a - b) -> (a - b)", "arithmetic: - -> +"],
        ),
        ("x = a.strip()", ["unwrap: a.strip() -> a"]),
        ("x = sorted(xs, key=a)", ["unwrap: sorted(xs, key=a) -> list(xs)"]),
        ("x = move(a, b)", ["arguments: a, b -> b, a"]),
        ("x = [v for v in xs if v.ok]", ["branch-on: v.ok -> True"]),
    ],
)
def test_python_operator(body: str, expected: list[str]) -> None:
    assert sorted(described(in_function(body))) == sorted(expected)


def test_a_branch_is_forced_to_each_side_instead_of_negated() -> None:
    code = in_function("""
        if a == 1:
            b.low()
        else:
            b.high()
    """)
    assert described(code) == [
        "branch-off: a == 1 -> False",
        "branch-on: a == 1 -> True",
        "remove: b.high() -> ",
    ]


def test_a_guard_is_only_switched_off() -> None:
    # Always taking it would be caught by any normal call, so that mutant tells nothing.
    code = in_function("""
        if a is None:
            raise ValueError("a is needed")
        return b.c
    """)
    assert described(code) == ["branch-off: a is None -> False", "return: b.c -> None"]


def test_the_other_side_of_a_guard_only_serves_to_question_tests() -> None:
    code = """
        def f(a):
            if a:
                return 1
            return g(a)
    """
    (other,) = mutants(code, scored=False)
    assert (other.operator, other.replacement) == ("branch-on", "True")
    # Even a test without any assertion fails when the function always raises.
    assert mutants(code.replace("return 1", "raise ValueError"), scored=False) == []


def test_only_the_last_condition_of_a_chain_is_forced_on() -> None:
    code = in_function("""
        if a:
            xs.one()
        elif b:
            xs.two()
    """)
    assert described(code) == [
        "branch-off: a -> False",
        "branch-off: b -> False",
        "branch-on: b -> True",
    ]


def test_flips_that_forcing_the_branch_already_covers_are_dropped() -> None:
    code = in_function("""
        if a == 1 and not b:
            xs.clear()
            xs.append(a)
    """)
    assert not [line for line in described(code) if line.startswith("equality")]


@pytest.mark.parametrize(
    "body",
    [
        "if a > b:\n    return b\nreturn a",
        "if a < b:\n    a = b",
        "x = a if a < b else b",
        "if a < 0:\n    a = -a",
        "if a < b:\n    return b\nif a > xs:\n    return xs\nreturn a",
    ],
)
def test_a_boundary_that_makes_no_difference_is_not_reported(body: str) -> None:
    moved = [m for m in mutants(in_function(body)) if m.operator == "boundary"]
    assert not [m for m in moved if m.line == 2]


def test_a_boundary_that_does_make_a_difference_is_kept() -> None:
    code = in_function("if a > b:\n    return b\nreturn a + 1")
    assert "boundary: > -> >=" in described(code)


@pytest.mark.parametrize(
    "body",
    [
        "log.info('total %s', a + 1)",
        "self.logger.warning('x' if a else 'y')",
        "print(a + 1)",
        "raise ValueError('bad ' + a)",
        "assert a > 0",
        "a.close()",
        "x = open(a, 'rb')",
        "x = connect(a, timeout=30)",
        "delay = 5",
        "x: Literal['a', 'b']",
        "return",
        "return None",
        "'''Docstring.'''",
        "x = 0x1F",
        "x = 'a: %s' % b",
        "x = a['key']",
        "x = a + b + str(c)",
        "x = a + tuple(b)",
        "x = map(a, b)",
        "x = list(c)",  # nobody else knows this local
        "x = set(c for c in xs)",
    ],
)
def test_python_noise_is_left_alone(body: str) -> None:
    assert described(in_function(body)) == []


def test_the_values_of_a_plain_enum_are_arbitrary() -> None:
    assert described("class Color(Enum):\n    RED = 1\n") == []
    assert described("class Code(IntEnum):\n    GONE = 410\n") == ["constant: 410 -> 411"]


def test_logarithms_are_not_mistaken_for_logging() -> None:
    assert described(in_function("x = math.log(a + b)")) == ["arithmetic: + -> -"]


@pytest.mark.parametrize(
    "code",
    [
        "if __name__ == '__main__':\n    main(1 + 1)",
        "if TYPE_CHECKING:\n    x = 1",
        "from typing import Final\nimport os",
        "@app.route('/x')\ndef f(a: int = ...) -> dict[str, 1]: ...",
        "class A:\n    def __repr__(self):\n        return 'A' + str(self.x + 1)",
        "try:\n    import ujson as json\nexcept ImportError:\n    json = other",
        "# Generated by the protocol compiler\nx = 1",
        "def f(a):\n    raise NotImplementedError",
    ],
)
def test_module_level_noise_is_left_alone(code: str) -> None:
    assert described(code) == []


def test_split_already_ignores_surrounding_whitespace() -> None:
    assert not [d for d in described(in_function("x = a.strip().split()")) if "unwrap" in d]
    assert [d for d in described(in_function("x = a.strip().split(b)")) if "unwrap" in d]


def test_an_empty_handler_is_not_emptied_again() -> None:
    quiet = "try:\n    a()\nexcept KeyError:\n    log.debug('x')\n    pass"
    assert not [d for d in described(in_function(quiet)) if d.startswith("handler")]
    busy = "try:\n    a()\nexcept KeyError:\n    b.fail()"
    assert "handler: b.fail() -> pass" in described(in_function(busy))


# Hints


@pytest.mark.parametrize(
    ("body", "operator", "hint"),
    [
        ("x = a.qty >= 10", "boundary", "A test where `a.qty == 10` would catch it."),
        (
            "if a >= 10 and b:\n    xs.add(1)",
            "boundary",
            "A test where `a == 10` and `b` is true would catch it.",
        ),
        (
            "if a > 1 or b:\n    xs.add(1)",
            "boundary",
            "A test where `a == 1` and `b` is false would catch it.",
        ),
        (
            "if a < 0:\n    raise ValueError('no')",
            "branch-off",
            "Add a case where `a < 0` is true and expect ValueError.",
        ),
        (
            "if a == 0:\n    return b.x\nreturn a",
            "branch-off",
            "Add a case where `a == 0` is true and check that it returns `b.x`.",
        ),
        ("x = a * b", "arithmetic", "Check the value for a case where `b` is not 1."),
        ("x = a * 100", "arithmetic", "Check the exact value that is computed here."),
        ("return -1", "constant", "Check that this returns exactly -1."),
        ("x = a.strip()", "unwrap", "Use an input with surrounding whitespace."),
        ("return a.b", "return", "Assert on what `f()` returns."),
        ("x = a.copy()", "alias", "Check that `a` is unchanged afterwards."),
        ("return a.copy()", "alias", "Change the result and check that `a` stays the same."),
    ],
)
def test_hint_names_the_missing_case(body: str, operator: str, hint: str) -> None:
    found = [m.catch for m in mutants(in_function(body)) if m.operator == operator]
    assert found == [hint]


@pytest.mark.parametrize(
    ("expression", "first", "second"),
    [
        (
            "a > 1 and b",
            "A test where `a > 1` is false and `b` is true would catch it.",
            "A test where `a > 1` is true and `b` is false would catch it.",
        ),
        (
            "a or not b",
            "A test where `a` is true and `b` is true would catch it.",
            "A test where `a` is false and `b` is false would catch it.",
        ),
        (
            "a is not None and a.b",  # without the first part the second one fails
            "A test where `a is not None` is false would catch it.",
            "A test where `a is not None` is true and `a.b` is false would catch it.",
        ),
        (
            "a == 1 or a == 2",
            "A test where `a == 1` is true would catch it.",
            "A test where `a == 1` is false and `a == 2` is true would catch it.",
        ),
        (
            "a or 'nobody'",
            "A test where `a` is neither empty nor missing would catch it.",
            "A test where `a` is empty or missing would catch it.",
        ),
    ],
)
def test_hint_for_a_condition_that_is_ignored(expression: str, first: str, second: str) -> None:
    code = in_function(f"x = {expression}")
    assert [m.catch for m in mutants(code) if m.operator == "logic"] == [first, second]


def test_every_part_of_a_long_condition_is_left_out_once() -> None:
    source = in_function("""
        if (
            a
            and not b  # because
            and (xs or a)
        ):
            xs.clear()
    """)
    found = [m for m in mutants(source) if m.operator == "logic"]
    assert [(m.line, m.catch) for m in found[:2]] == [
        (3, "A test where only `a` is false would catch it."),
        (4, "A test where only `not b` is false would catch it."),
    ]
    kept = [" ".join(m.apply(source.encode()).decode().split("(", 2)[2].split()) for m in found]
    assert kept[:3] == [
        "not b # because and (xs or a) ): xs.clear()",
        "a # because and (xs or a) ): xs.clear()",
        "a and not b # because ): xs.clear()",
    ]
    assert len(found) == 5  # and both parts of `xs or a`


def test_a_condition_is_not_ignored_as_a_whole_when_its_parts_are() -> None:
    both = described(in_function("if a and b:\n    xs.clear()"))
    assert [d.partition(":")[0] for d in both] == ["logic", "branch-off", "logic"]
    either = described(in_function("if a or b:\n    xs.clear()"))
    assert [d.partition(":")[0] for d in either] == ["logic", "branch-on", "logic"]


# Where a mutant is


def test_mutants_know_their_function_and_when_they_run() -> None:
    code = """
        LIMIT = 5

        class Cart:
            size = 3

            def add(self, name, qty=1):
                def inner():
                    return self.x
                self.items[name] = qty
    """
    placed = {(m.function, m.line, m.import_time) for m in mutants(code)}
    assert placed == {
        ("", 1, True),
        ("Cart", 4, True),
        ("Cart.add", 6, True),
        ("Cart.add.inner", 8, False),
        ("Cart.add", 9, False),
    }


def test_the_statement_covers_every_line_of_a_long_expression() -> None:
    code = in_function("x = move(\n    a.x,\n    b.y +\n    1,\n)")
    (plus,) = [m for m in mutants(code) if m.operator == "arithmetic"]
    assert plus.line == 4
    assert plus.statement == (2, 6)


def test_ids_survive_edits_elsewhere_and_tell_twins_apart() -> None:
    code = in_function("x = a + b\ny = a + b")
    first = [m.id for m in mutants(code)]
    assert len(set(first)) == 2
    assert [m.id for m in mutants("import os\n\n" + code)] == first


def test_edits_use_byte_offsets() -> None:
    source = 'def f(a):\n    x = "价格"; return a + 1\n'.encode()
    dialect = dialect_for("m.py")
    assert dialect is not None
    (plus,) = [m for m in mutate("m.py", source, dialect) if m.operator == "arithmetic"]
    assert plus.apply(source).decode() == 'def f(a):\n    x = "价格"; return a - 1\n'


def test_very_long_chains_do_not_hit_the_recursion_limit() -> None:
    chain = " + ".join(["a"] * 3000)
    assert len(mutants(f"def f(a):\n    return {chain}")) == 2999


# JavaScript and TypeScript


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("const x = a === b;", ["equality: === -> !=="]),
        ("const x = a ?? b;", ["nullish: ?? b -> ", "nullish: ?? -> ||"]),
        ("const x = a && b;", ["logic: a && -> ", "logic: && b -> "]),
        ("const x = a?.b;", ["nullish: ?. -> ."]),
        ("const x = a?.[b];", ["nullish: ?. -> "]),
        ("const x = !a;", ["equality: !a -> a"]),
        ("if (a) b.run();", ["branch-off: a -> false", "branch-on: a -> true"]),
        ("return a.b;", ["return: a.b -> undefined"]),
        ("return -1;", ["constant: 1 -> 2"]),
        ("module.exports = { a };", []),
        ("await a.save();", ["await: await a.save() -> a.save()", "remove: await a.save(); -> "]),
        ("const x = a.trim();", ["unwrap: a.trim() -> a"]),
        ("const x = xs.slice();", ["alias: xs.slice() -> xs"]),
        ("const x = xs.slice(a);", []),
        ("const x = structuredClone(a.b);", ["alias: structuredClone(a.b) -> a.b"]),
        ("const x = Array.from(xs);", ["alias: Array.from(xs) -> xs"]),
        ("const x = [...new Set(xs)];", ["collection: [...new Set(xs)] -> []"]),
        ("const x = [...xs];", ["alias: [...xs] -> xs", "collection: [...xs] -> []"]),
        (
            "const x = { ...a, b };",
            [
                "alias: { ...a, b } -> Object.assign(a, { b })",
                "collection: { ...a, b } -> {}",
            ],
        ),
        ("const x = Math.max(a, b);", ["function: max -> min"]),
        ("const x = xs.some(a);", ["function: some -> every"]),
        (
            "for (let i = 0; i < a; i++) b.push(i);",
            ["boundary: < -> <=", "constant: 0 -> 1", "remove: b.push(i); -> "],
        ),
        (
            "try { a(); } catch (e) { b.fail(); }",
            ["handler: { b.fail(); } -> {}", "remove: a(); -> "],
        ),
        ("console.log(a + 1);", []),
        ("throw new Error('no ' + a);", []),
        ("switch (a) { case 1: break; }", []),
        ("const x = `a ${b}`;", ["string: `a ${b}` -> ``"]),
    ],
)
def test_script_operator(body: str, expected: list[str]) -> None:
    code = f"async function f(a, b, xs) {{ {body} }}"
    assert sorted(described(code, "m.js")) == sorted(expected)
    assert sorted(described(code, "m.ts")) == sorted(expected)


def test_types_are_not_mutated() -> None:
    code = """
        interface A { size: 1 | 2; name: "x" }
        type B = A extends { a: 1 } ? true : false;
        enum C { One = 1 }
        declare const d: 5;
        export function f(a: Map<string, 3>, b?: "x"): 4 { return a as unknown as 4; }
    """
    assert described(code, "m.ts") == ["return: a as unknown as 4 -> undefined"]


def test_arrow_functions_return_without_a_return_statement() -> None:
    assert described("const f = (a) => a.b;", "m.js") == ["return: a.b -> undefined"]
    (m,) = mutants("export const pick = (a) => a.b;", "m.ts")
    assert m.function == "pick"
    assert m.catch == "Assert on what `pick()` returns."


def test_tsx_attributes_are_noise_and_elements_become_null() -> None:
    code = 'const A = (p) => <b className="x">{p.n > 1 ? p.a : p.b}</b>;'
    assert described(code, "m.tsx") == [
        'return: <b className="x">{p.n > 1 ? p.a : p.b}</b> -> null',
        "branch-on: p.n > 1 ? p.a : p.b -> p.a",
        "branch-off: p.n > 1 ? p.a : p.b -> p.b",
        "boundary: > -> >=",
    ]


# Go, Rust and Java: a mutant that does not compile is a wasted build


def test_go_error_checks_are_mutated_where_the_error_is_returned() -> None:
    code = """
        package p
        func Load(p string) (int, error) {
            n, err := read(p)
            if err != nil {
                return 0, err
            }
            return n, nil
        }
    """
    assert described(code, "m.go") == [
        "error: return 0, err -> return 0, nil",
        "return: return n, nil -> return 0, nil",
    ]
    dropped, _ = mutants(code, "m.go")
    # The original return stays, otherwise `err` would be declared and not used.
    assert dropped.replacement == "if true { return 0, nil }; return 0, err"
    assert dropped.catch == "Make this fail and check that `Load` returns the error."


def test_go_conversions_keep_their_package_in_use() -> None:
    code = 'package p\nfunc f(a string) string { return strings.TrimSpace(a) + "!" }'
    (m,) = [m for m in mutants(code, "m.go") if m.operator == "unwrap"]
    assert (m.replacement, m.shown) == ('(a + strings.TrimSpace(""))', "a")


@pytest.mark.parametrize(
    ("copied", "applied"),
    [
        ("append([]int(nil), a...)", "a"),
        ("append([]*T{}, l.items...)", "l.items"),
        ("slices.Clone(a)", "slices.Clip(a)"),
        ("append(a, b...)", ""),
        ("strings.Clone(s)", ""),
    ],
)
def test_go_copies(copied: str, applied: str) -> None:
    code = f"package p\nfunc f(a, b []int) []int {{ c := {copied}; return c }}"
    found = [m.replacement for m in mutants(code, "m.go") if m.operator == "alias"]
    assert found == ([applied] if applied else [])


def test_go_conditions_keep_their_variables_in_use() -> None:
    code = """
        package p
        func f(a int, ok bool) int {
            if a > 3 && ok { a++ }
            return a
        }
    """
    assert "branch-off: a > 3 && ok -> false && (a > 3 && ok)" in described(code, "m.go")
    ignored = [(m.replacement, m.shown) for m in mutants(code, "m.go") if m.operator == "logic"]
    assert ignored == [("(true || (a > 3))", "true"), ("(true || (ok))", "true")]
    assert "arithmetic: ++ -> --" in described(code, "m.go")


@pytest.mark.parametrize(
    ("result", "zero"),
    [
        ("int", "0"),
        ("string", '""'),
        ("*T", "nil"),
        ("[]int", "nil"),
        ("map[string]int", "nil"),
        ("T", "*new(T)"),
        ("float64", "0"),
    ],
)
def test_go_zero_values(result: str, zero: str) -> None:
    code = f"package p\nfunc f(a A) {result} {{ return a.b }}"
    assert described(code, "m.go") == [f"return: return a.b -> return {zero}"]


@pytest.mark.parametrize(
    ("result", "value", "zero"),
    [
        ("i32", "a.b", "0"),
        ("String", "a.b()", "String::new()"),
        ("Option<u8>", "a.b", "None"),
        ("Result<(), E>", "a.b()", "Ok(())"),
        ("Result<u64, E>", "a.b()", "Ok(0)"),
        ("Vec<u8>", "a.b", "Vec::new()"),
    ],
)
def test_rust_tail_expressions_are_results(result: str, value: str, zero: str) -> None:
    code = f"fn f(a: A) -> {result} {{ {value} }}"
    assert described(code, "m.rs") == [f"return: {value} -> {zero}"]


def test_rust_question_mark_statements_lose_their_check() -> None:
    (m,) = mutants("fn f(a: A) { validate(a)?; }", "m.rs")
    assert (m.operator, m.replacement) == ("remove", "if false { validate(a)?; }")
    assert m.catch == "Use an input that `validate(...)` rejects and expect the error."


def test_rust_if_let_and_unit_tests_are_left_alone() -> None:
    code = """
        fn f(a: Option<u8>) { if let Some(x) = a { go(x); } }
        #[cfg(test)]
        mod tests {
            #[test]
            fn t() { let x = 1 + 1; }
        }
    """
    assert described(code, "m.rs") == ["remove: go(x); -> "]


def test_java_results_follow_the_declared_type() -> None:
    code = """
        class A {
          int size(B b) { return b.size(); }
          String name(B b) { return b.name(); }
          B self(B b) { return b.next(); }
          boolean ok(B b) { return b.size() > 0; }
          @Override public String toString() { return "A" + size(b); }
        }
    """
    assert described(code, "A.java") == [
        "return: b.size() -> 0",
        'return: b.name() -> ""',
        "return: b.next() -> null",
        "boundary: > -> >=",
    ]


# Every mutant of every sample still parses


@pytest.mark.parametrize("path", sorted(SAMPLES.glob("*.*")), ids=lambda p: p.name)
def test_mutants_of_real_code_still_parse(path: Path) -> None:
    source = path.read_bytes()
    dialect = dialect_for(path.name)
    assert dialect is not None
    assert not parse(source, dialect).root_node.has_error, "the sample itself must be clean"
    found = mutate(path.name, source, dialect)
    assert len(found) >= 20
    for mutant in found:
        changed = mutant.apply(source)
        assert changed != source
        assert not parse(changed, dialect).root_node.has_error, (mutant, changed.decode())
        if path.suffix == ".py":
            ast.parse(changed)


def test_the_samples_use_every_operator() -> None:
    used = set()
    for path in SAMPLES.glob("*.*"):
        dialect = dialect_for(path.name)
        assert dialect is not None
        used |= {m.operator for m in mutate(path.name, path.read_bytes(), dialect)}
    assert used == set(OPERATORS)
