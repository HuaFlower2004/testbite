"""The order of the mutants, and which tests get to judge them."""

from __future__ import annotations

from dataclasses import replace

import pytest

from testbite.model import Mutant, Result, Status, TestInfo
from testbite.reach import Reach, judge_tests
from testbite.runners.base import Baseline, Selection
from testbite.schedule import Schedule


def mutant(name: str, operator: str = "constant", function: str = "f", line: int = 1) -> Mutant:
    return Mutant(
        id=name,
        path="app.py",
        language="python",
        operator=operator,
        start=line,
        end=line + 1,
        replacement="x",
        line=line,
        end_line=line,
        function=function,
        import_time=False,
        catch="",
        statement=(line, line),
    )


CALLS = {"app.py": None}
"""What `TestInfo.calls` says when a runner only knows the file."""


def order(schedule: Schedule, survivors: str = "") -> str:
    names = ""
    while (found := schedule.next()) is not None:
        names += found.id
        status = Status.SURVIVED if found.id in survivors else Status.CAUGHT
        schedule.learn(Result(found, status))
    return names


def test_coarse_changes_come_first_and_functions_take_turns() -> None:
    mutants = [
        mutant("a", "string", "f"),
        mutant("b", "branch-off", "f"),
        mutant("c", "boundary", "f"),
        mutant("d", "boundary", "g"),
        mutant("e", "constant", "g"),
    ]
    assert order(Schedule(mutants)) == "bdcea"


def test_a_function_with_a_survivor_waits_for_the_others() -> None:
    mutants = [mutant(name, function="f") for name in "abc"]
    mutants += [mutant(name, function="g") for name in "xyz"]
    assert order(Schedule(mutants)) == "axbycz"
    assert order(Schedule(mutants), survivors="a") == "axyzbc"


@pytest.fixture
def reach() -> Reach:
    """Line 1 runs in `direct` only. Line 9 is measured but never runs. `loads` imports the file."""
    tests = {
        "direct": TestInfo("direct", "test_a.py", 0.1, 1, {"app.py": {1, 2}}, CALLS),
        "loads": TestInfo("loads", "test_a.py", 0.1, 5, {"app.py": {2}}, CALLS),
        "slow": TestInfo("slow", "test_b.py", 60.0, 1, {"app.py": {2}}, CALLS),
        "elsewhere": TestInfo("elsewhere", "test_c.py", 0.1, 1, {"other.py": {1}}),
    }
    return Reach(
        Baseline(
            tests=tests,
            known={"app.py": {1, 2, 5, 9}},
            code={"app.py": {1: 1, 2: 2, 5: 5, 9: 9}},
            imported={"app.py": {5}},
        )
    )


def test_tests_on_the_line_judge_and_quick_neighbours_confirm(reach: Reach) -> None:
    selection = reach.select(mutant("m", line=1), {"direct"})
    assert selection.reaching == ("direct",)
    assert selection.confirming == ("loads",)  # `slow` would take longer than it is worth
    assert selection.unproven == {"direct"}


def test_a_line_that_never_runs_has_no_judges(reach: Reach) -> None:
    assert reach.select(mutant("m", line=9), set()) is None


def test_code_that_runs_while_loading_is_judged_by_everyone_who_loads_it(reach: Reach) -> None:
    selection = reach.select(mutant("m", line=5), set())
    assert set(selection.reaching) == {"direct", "loads", "slow"}


def test_without_coverage_data_everyone_judges() -> None:
    reach = Reach(Baseline(tests={"all": TestInfo("all", "", 1.0)}))
    assert reach.select(mutant("m"), set()).reaching == ("all",)


def many(count: int, seconds: float) -> Reach:
    """Tests that all run line 1. The higher their number, the more other lines they run."""
    tests = {
        f"t{i}": TestInfo(f"t{i}", "test_a.py", seconds, 1, {"app.py": set(range(1, i + 2))}, CALLS)
        for i in range(count)
    }
    return Reach(Baseline(tests=tests, known={"app.py": set(range(1, count + 2))}))


def test_a_line_that_a_crowd_runs_says_nothing_about_single_tests() -> None:
    assert len(many(30, 0.01).chances(mutant("m"))) == 30
    crowded = many(31, 0.01)
    assert crowded.chances(mutant("m")) == set()
    crowded.patient = True
    assert len(crowded.chances(mutant("m"))) == 31
    crowded.asked = {"t3"}
    assert crowded.chances(mutant("m")) == {"t3"}


def test_a_test_that_only_passes_by_is_not_blamed(reach: Reach) -> None:
    changed = replace(mutant("m", line=2), definition=(1, 4))
    reach.calls = {
        "direct": {"app.py": {1}},  # calls the function that starts in line 1
        "loads": {"app.py": {7}},  # calls another one, which calls the first
        "slow": {},
    }
    assert reach.chances(changed) == {"direct"}
    assert reach.chances(replace(changed, definition=(0, 0))) == {"direct", "loads"}
    reach.patient = True
    assert reach.chances(changed) == {"direct", "loads", "slow"}


def test_a_long_run_starts_with_the_most_promising_tests() -> None:
    reach, everyone = many(100, 0.1), set()
    changed = mutant("m")
    first = reach.shortcut(changed, reach.select(changed, everyone))
    assert first.reaching == tuple(f"t{i}" for i in range(8))  # those that run the least else

    reach.learn(Result(mutant("other"), Status.CAUGHT, failed=("t70",)))
    first = reach.shortcut(changed, reach.select(changed, everyone))
    assert first.reaching[:2] == ("t70", "t0")  # it has already caught something in there

    quick = many(100, 0.001)
    assert quick.shortcut(changed, quick.select(changed, everyone)) is None


def test_what_is_left_after_a_first_try() -> None:
    selection = Selection(("a", "b"), ("c",), frozenset({"a", "b"}))
    assert selection.without(("a",)) == Selection(("b",), ("c",), frozenset({"b"}))


def test_tests_that_depend_on_each_other_stay_together(reach: Reach) -> None:
    reach.together = {"test_a.py"}
    selection = reach.select(mutant("m", line=1), set())
    assert selection.reaching == ("direct", "loads")


def test_coverage_counts_what_ran_in_tests_or_while_loading(reach: Reach) -> None:
    assert reach.coverage("app.py", None) == (3, 4)
    assert reach.coverage("app.py", {1, 9}) == (1, 2)


def test_silence_only_counts_when_a_test_had_all_of_its_chances(reach: Reach) -> None:
    first, second = mutant("a", line=1), mutant("b", line=2)
    names = ["direct", "loads", "elsewhere"]
    caught = Result(second, Status.CAUGHT, ran=("direct", "loads"), failed=("loads",))
    (direct, loads, elsewhere) = judge_tests(names, [first, second], [caught], reach)
    assert not direct.judged  # nobody has tried the first mutant yet
    assert loads.judged and loads.caught == 1
    assert elsewhere.reached == 0 and not elsewhere.toothless

    survived = Result(first, Status.SURVIVED, ran=("direct",))
    (direct, *_) = judge_tests(names, [first, second], [caught, survived], reach)
    assert direct.judged
    assert (direct.reached, direct.caught) == (2, 0)
    assert not direct.toothless  # two chances are too few to say so in a report


def test_a_test_without_teeth_has_let_several_changes_pass(reach: Reach) -> None:
    changes = [mutant(name, line=1) for name in "abc"]
    results = [Result(m, Status.SURVIVED, ran=("direct",)) for m in changes]
    (direct,) = judge_tests(["direct"], changes, results, reach)
    assert direct.toothless


def test_a_mutant_that_does_not_compile_gives_nobody_a_chance(reach: Reach) -> None:
    broken = Result(mutant("a", line=1), Status.INVALID, ran=("direct",))
    (direct,) = judge_tests(["direct"], [broken.mutant], [broken], reach)
    assert direct.reached == 0
