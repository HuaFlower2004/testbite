"""What people, agents, programs and pull requests get to see of the same run."""

from __future__ import annotations

import io
import json
import re
from pathlib import Path

import pytest

from testbite.dialects import dialect_for
from testbite.engine import Report, Suite
from testbite.model import Mutant, Result, Status, Teeth, Witness
from testbite.mutate import mutate
from testbite.report import advice, diff_of, percent, unrun
from testbite.report.agent import render as render_agent
from testbite.report.data import as_dict
from testbite.report.markdown import MARKER
from testbite.report.markdown import render as render_markdown
from testbite.report.terminal import Terminal

SOURCE = b"""\
def price(quantity, unit):
    if quantity > 10:
        return quantity * unit * 0.9
    return quantity * unit


def label(name):
    return "item " + name
"""


def the_mutant(line: int, operator: str) -> Mutant:
    dialect = dialect_for("shop.py")
    assert dialect is not None
    return next(
        m for m in mutate("shop.py", SOURCE, dialect) if (m.line, m.operator) == (line, operator)
    )


@pytest.fixture
def report() -> Report:
    tests = ("test_shop.py::test_price", "test_shop.py::test_total")
    results = [
        Result(the_mutant(2, "boundary"), Status.SURVIVED, ran=tests, reaching=tests),
        Result(
            the_mutant(3, "arithmetic"),
            Status.SURVIVED,
            ran=tests,
            reaching=tests[:1],
            witness=Witness("price(20, 2)", "returns 36.0", "returns 9.0", True, tests[0]),
        ),
        Result(the_mutant(4, "arithmetic"), Status.CAUGHT, ran=tests, failed=tests[1:]),
        Result(the_mutant(8, "string"), Status.UNREACHED),
    ]
    suite = Suite("pytest 9.0, Python 3.12", ".", True, tests=2, seconds=0.5)
    suite.executed, suite.lines = 6, 7
    suite.results = results
    suite.teeth = [Teeth(tests[0], 3, 0, True, asserts=False), Teeth(tests[1], 3, 1, True)]
    return Report(
        scope="shop.py",
        root=Path("project"),
        arguments="shop.py",
        suites=[suite],
        sources={"shop.py": SOURCE},
        seconds=12.3,
    )


def terminal_text(report: Report, **options) -> str:
    stream = io.StringIO()
    terminal = Terminal(stream, limit=options.pop("limit", 20), **options)
    terminal.started(report)
    for suite in report.suites:
        terminal.baseline_known(suite)
        for i, result in enumerate(suite.results, 1):
            terminal.result(result, i, len(suite.results), 0)
    terminal.finish(report)
    return stream.getvalue()


def test_terminal(report: Report) -> None:
    assert (
        terminal_text(report)
        == """\
testbite  shop.py
          2 tests pass in 0.5 s, twice. They run 86% of the 7 lines of code.

SURVIVED  shop.py:2  price(): the exact boundary is not tested
          - if quantity > 10:
          + if quantity >= 10:
          2 tests run this and pass: test_price, test_total
          A test where `quantity == 10` would catch it.

SURVIVED  shop.py:3  price(): the computed value is not checked
          - return quantity * unit * 0.9
          + return quantity / unit * 0.9
          1 test runs this and passes: test_price
          test_price already runs this call, but nothing asserts the outcome: price(20, 2) returns
          36.0, with the change it returns 9.0.

NOT RUN   shop.py:8  label(): no test executes this (1 mutant)

bite score 25%  ######..................
1 of 4 mutants caught, 2 survived, 1 on lines no test executes, in 12 s

NO TEETH  1 of 2 tests never failed for any mutant
          test_shop.py::test_price  passed for all 3 mutants it ran, and has no assertion of its own
"""
    )


def test_terminal_shows_only_as_much_as_asked(report: Report) -> None:
    text = terminal_text(report, limit=1)
    assert text.count("SURVIVED") == 1
    assert "and 1 more survivor: --max 0 shows all of them" in text


def test_terminal_with_the_tests_first(report: Report) -> None:
    text = terminal_text(report, tests_first=True)
    assert "SURVIVED" not in text
    assert text.index("NO TEETH") < text.index("bite score")
    assert "test_shop.py::test_total  caught 1 of the 3 mutants it ran" in text


def test_agent(report: Report) -> None:
    text = render_agent(report)
    ids = [r.mutant.id for r in report.results[:2]]
    assert text.splitlines()[0] == (
        "testbite: bite score 25% (1 caught, 2 survived, 1 not run, 0 did not compile, "
        "0 not tried) for shop.py"
    )
    assert f"S1 shop.py:2 in price: the exact boundary is not tested [{ids[0]}]" in text
    assert "- if quantity > 10:\n+ if quantity >= 10:\n" in text
    assert "N1 shop.py:8 in label (1 mutant)" in text
    assert "T1 test_shop.py::test_price passed for all 3 mutants it ran, and has no" in text
    assert "testbite --agent shop.py`" in text
    assert "\x1b" not in text


def test_agent_repeats_only_the_survivors_when_nothing_else_is_open(report: Report) -> None:
    suite = report.suites[0]
    suite.results = suite.results[:3]
    suite.teeth = []
    ids = ",".join(r.mutant.id for r in suite.results[:2])
    assert f"testbite --agent --only {ids} shop.py`" in render_agent(report)


def test_repeated_mutants_are_no_basis_for_a_score(report: Report) -> None:
    report.repeats = True
    assert "bite score" not in terminal_text(report)
    assert "1 of 4 mutants caught, 2 survived" in terminal_text(report)
    assert render_agent(report).startswith("testbite: repeated mutants (1 caught, 2 survived")


def test_agent_with_nothing_left_to_do(report: Report) -> None:
    suite = report.suites[0]
    suite.results = suite.results[2:3]
    suite.teeth = []
    assert render_agent(report).endswith("next: nothing to do. Every mutant was caught.")


def test_agent_gets_the_worst_first_but_in_source_order(report: Report) -> None:
    text = render_agent(report, limit=1)
    assert "S1 shop.py:2" in text  # both have the same rank, so the first in the file
    assert "1 more survivor" in text


def test_json(report: Report) -> None:
    data = json.loads(json.dumps(as_dict(report)))
    assert data["schema"] == 1
    assert data["score"] == 0.25
    assert data["counts"] == {
        "caught": 1,
        "survived": 2,
        "unreached": 1,
        "invalid": 0,
        "skipped": 0,
    }
    (suite,) = data["suites"]
    first, second, third, fourth = suite["mutants"]
    assert first["removed"] == ["if quantity > 10:"]
    assert second["witness"]["call"] == "price(20, 2)"
    assert third["failed"] == ["test_shop.py::test_total"]
    assert "advice" not in third
    assert fourth["status"] == "unreached"
    assert suite["lines_of_code"] == {"executed": 6, "in_scope": 7}


def test_markdown(report: Report) -> None:
    text = render_markdown(report)
    assert text.startswith(MARKER)
    assert "**Bite score 25%**: the tests noticed 1 of 4 small breaking changes to shop.py." in text
    assert text.count("<details>") == text.count("</details>") == 2
    assert "```diff\n- if quantity > 10:\n+ if quantity >= 10:\n```" in text
    assert "- `shop.py:8` in `label`" in text


def test_markdown_survives_code_with_fences(report: Report) -> None:
    source = b'def help():\n    return "```"\n'
    dialect = dialect_for("shop.py")
    assert dialect is not None
    (mutant,) = [m for m in mutate("shop.py", source, dialect) if m.operator == "string"]
    report.sources = {"shop.py": source}
    report.suites[0].results = [Result(mutant, Status.SURVIVED)]
    assert "`````diff" in render_markdown(report)


def test_an_empty_scope(report: Report) -> None:
    report.suites[0].results = []
    report.suites[0].teeth = []
    assert "There is nothing to break in this scope." in terminal_text(report)
    assert render_agent(report).startswith("testbite: nothing to break in shop.py")
    assert render_markdown(report).endswith("Nothing to break in shop.py.")
    assert as_dict(report)["score"] is None


def test_a_hint_of_equivalence_needs_numbers(report: Report) -> None:
    result = report.results[0]
    assert "equivalent" not in advice(result)
    result.swallowed = 300
    assert advice(result) == (
        "For 300 inputs this part came out differently and the result was still the same, so the "
        "change may be equivalent. If it is not: A test where `quantity == 10` would catch it."
    )
    assert "2 survived (1 may be equivalent)" in terminal_text(report)
    assert "S1 shop.py:3" in render_agent(report, limit=1)  # the other one comes last now


def test_neighbouring_lines_that_never_run_become_one_entry() -> None:
    dialect = dialect_for("shop.py")
    assert dialect is not None
    results = [Result(m, Status.UNREACHED) for m in mutate("shop.py", SOURCE, dialect)]
    report = Report("shop.py", Path(), suites=[Suite("", ".", True, results=results)])
    assert [(g.place, g.function) for g in unrun(report)] == [
        ("shop.py:2-4", "price"),
        ("shop.py:8", "label"),
    ]


def test_a_project_without_tests_does_not_flood_the_report() -> None:
    dialect = dialect_for("a.py")
    assert dialect is not None
    source = "".join(f"def f{i}(a):\n    return a + 1\n\n" for i in range(5000)).encode()
    results = [Result(m, Status.UNREACHED) for m in mutate("a.py", source, dialect)]
    suite = Suite("pytest", ".", True, results=results)
    report = Report("a.py", Path(), suites=[suite], sources={"a.py": source})
    assert terminal_text(report).count("no test executes this") == 20
    assert "and 4980 more places: --max 0 shows all of them" in terminal_text(report)
    assert len(render_markdown(report)) < 2000
    assert "- and 4990 more" in render_markdown(report)


def test_long_changes_are_shortened() -> None:
    source = b"def f():\n    return [\n" + b"        1,\n" * 9 + b"    ]\n"
    dialect = dialect_for("a.py")
    assert dialect is not None
    (mutant,) = [m for m in mutate("a.py", source, dialect) if m.operator == "collection"]
    diff = diff_of(mutant, source)
    assert diff.removed == ("return [", "    1,", "    1,", "... 8 more lines")
    assert diff.added == ("return []",)


@pytest.mark.parametrize(
    ("share", "shown"), [(0, "0%"), (0.001, "1%"), (0.5, "50%"), (0.999, "99%"), (1, "100%")]
)
def test_percentages_are_never_rounded_to_the_ends(share: float, shown: str) -> None:
    assert percent(share) == shown


def test_the_score_bar_is_coloured_only_on_request(
    report: Report, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert "\x1b" not in terminal_text(report)
    monkeypatch.setenv("FORCE_COLOR", "1")
    colored = terminal_text(report)
    assert "\x1b[31mSURVIVED\x1b[0m" in colored
    assert re.sub(r"\x1b\[[0-9;]*m", "", colored).startswith("testbite  shop.py\n")
