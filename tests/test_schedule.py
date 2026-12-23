"""The order of the mutants, and which tests get to judge them."""

from __future__ import annotations

import pytest

from testbite.model import Mutant, Result, Status, TestInfo
from testbite.reach import Reach, judge_tests
from testbite.runners.base import Baseline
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
        "direct": TestInfo("direct", "test_a.py", 0.1, {"app.py": {1, 2}}),
        "loads": TestInfo("loads", "test_a.py", 0.1, {"app.py": {2}}),
        "slow": TestInfo("slow", "test_b.py", 60.0, {"app.py": {2}}),
        "elsewhere": TestInfo("elsewhere", "test_c.py", 0.1, {"other.py": {1}}),
    }
    return Reach(
        Baseline(
            tests=tests,
            known={"app.py": {1, 2, 5, 9}},
            statements={"app.py": {1, 2, 5, 9}},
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
    assert direct.toothless
    assert (direct.reached, direct.caught) == (2, 0)


def test_a_mutant_that_does_not_compile_gives_nobody_a_chance(reach: Reach) -> None:
    broken = Result(mutant("a", line=1), Status.INVALID, ran=("direct",))
    (direct,) = judge_tests(["direct"], [broken.mutant], [broken], reach)
    assert direct.reached == 0
