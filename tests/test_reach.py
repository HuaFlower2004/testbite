"""Which tests get to judge a mutant, and what can be said about a test afterwards."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

import pytest
from helpers import mutant

from testbite.model import Result, Status, Teeth, TestInfo
from testbite.reach import Reach, judge_tests
from testbite.runners.base import Baseline, Selection

CALLS = {"app.py": None}
"""What `TestInfo.calls` says when a runner only knows the file."""


def run_of(calls: Mapping[str, set[int] | None], **lines: set[int]) -> Baseline:
    """A baseline run in which each of these tests executes these lines of app.py."""
    tests = {
        name: TestInfo(name, "test_a.py", 0.1, 1, {"app.py": own}, {"app.py": calls[name]})
        for name, own in lines.items()
    }
    return Baseline(tests=tests, known={"app.py": {1, 2, 3, 4}})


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


def many(count: int, seconds: float) -> Reach:
    """Tests that all run line 1. The higher their number, the more other lines they run."""
    tests = {
        f"t{i}": TestInfo(f"t{i}", "test_a.py", seconds, 1, {"app.py": set(range(1, i + 2))}, CALLS)
        for i in range(count)
    }
    return Reach(Baseline(tests=tests, known={"app.py": set(range(1, count + 2))}))


# From lines to tests


def test_both_runs_of_the_tests_count() -> None:
    """The body of a cached function only runs for the first test, which is another one later."""
    first = run_of({"a": {1}, "b": {1}, "c": None}, a={1}, b=set(), c=set())
    second = run_of({"new": {1}, "c": {1}, "b": {3}, "a": {1}}, new={1}, c=set(), b={1}, a=set())
    reach = Reach(first, second)
    assert reach.tests_on(mutant("m", line=1)) == {"a", "b"}  # nobody knows how long `new` takes
    assert reach.calls == {"a": {"app.py": {1}}, "b": {"app.py": {1, 3}}, "c": {"app.py": None}}


def test_the_lines_that_stand_for_a_change() -> None:
    reach = Reach(run_of({"t": None}, t={3}))
    spread = replace(mutant("m", line=2), end_line=3, statement=(1, 5))
    reach.known = {"app.py": {1, 3, 5, 8}}
    assert reach.lines_of(spread) == {3}
    # Python only reports the first line of some expressions. Then the whole statement counts.
    assert reach.lines_of(replace(spread, end_line=2)) == {1, 3, 5}
    reach.spots = {"app.py": lambda _: {99}}  # JavaScript has numbered probes instead of lines
    assert reach.lines_of(spread) == {99}


def test_coverage_counts_what_ran_in_tests_or_while_loading(reach: Reach) -> None:
    assert reach.coverage("app.py", None) == (3, 4)
    assert reach.coverage("app.py", {1, 9}) == (1, 2)


# Who judges


def test_tests_on_the_line_judge_and_quick_neighbours_confirm(reach: Reach) -> None:
    selection = reach.select(mutant("m", line=1), {"direct"})
    assert selection.reaching == ("direct",)
    assert selection.confirming == ("loads",)  # `slow` would take longer than it is worth
    assert selection.unproven == {"direct"}


@pytest.mark.parametrize(("seconds", "confirming"), [(5.0, ("loads",)), (5.01, ())])
def test_confirming_a_survivor_may_take_five_seconds(
    reach: Reach, seconds: float, confirming: tuple[str, ...]
) -> None:
    reach.duration["loads"] = seconds
    assert reach.select(mutant("m", line=1), set()).confirming == confirming


def test_tests_run_in_the_order_of_the_suite() -> None:
    reach = many(40, 0.01)
    selection = reach.select(mutant("m", line=21), set())
    assert selection.reaching == tuple(f"t{i}" for i in range(20, 40))
    assert selection.confirming == tuple(f"t{i}" for i in range(20))


def test_a_line_that_never_runs_has_no_judges(reach: Reach) -> None:
    assert reach.select(mutant("m", line=9), set()) is None


def test_code_that_runs_while_loading_is_judged_by_everyone_who_loads_it(reach: Reach) -> None:
    changed = mutant("m", line=5)
    assert reach.select(changed, set()).reaching == ("direct", "loads", "slow")
    # Whoever imports the file without running a line of it may still depend on a constant.
    assert reach.select(changed, set()).confirming == ("elsewhere",)
    reach.loaded_by = {"app.py": {"test_a.py", "test_b.py"}}
    assert reach.select(changed, set()).confirming == ()


def test_without_coverage_data_everyone_judges() -> None:
    reach = Reach(Baseline(tests={"all": TestInfo("all", "", 1.0)}))
    assert reach.select(mutant("m"), set()).reaching == ("all",)


def test_tests_that_depend_on_each_other_stay_together(reach: Reach) -> None:
    changed = mutant("m", line=1)
    reach.together = {"test_a.py"}
    assert reach.select(changed, set()).reaching == ("direct", "loads")
    reach.together = {"test_b.py"}
    assert reach.select(changed, set()).reaching == ("direct",)
    # Half of a group proves nothing, so none of them is asked for a second opinion.
    reach.files["loads"] = "test_b.py"
    assert reach.select(changed, set()).confirming == ()


def test_unfit_tests_do_not_judge(reach: Reach) -> None:
    reach.forget(["loads", "slow"])
    selection = reach.select(mutant("m", line=2), {"direct", "loads"})
    assert selection == Selection(("direct",), (), frozenset({"direct"}))
    assert (list(reach.order), list(reach.files)) == (["direct", "elsewhere"],) * 2


@pytest.mark.parametrize(
    ("seconds", "patient", "unproven"),
    [(1.0, False, {"slow"}), (1.1, False, set()), (1.1, True, {"slow"})],
)
def test_a_slow_test_only_goes_on_when_somebody_asked_for_it(
    reach: Reach, seconds: float, patient: bool, unproven: set[str]
) -> None:
    reach.duration["slow"], reach.patient = seconds, patient
    assert reach.select(mutant("m", line=2), {"slow", "elsewhere"}).unproven == unproven


# A few promising tests first


def test_a_long_run_starts_with_the_most_promising_tests() -> None:
    reach, everyone = many(100, 0.1), set()
    changed = mutant("m")
    first = reach.shortcut(changed, reach.select(changed, everyone))
    assert first.reaching == tuple(f"t{i}" for i in range(8))  # those that run the least else

    reach.learn(Result(mutant("other"), Status.CAUGHT, failed=("t70",)))
    first = reach.shortcut(changed, reach.select(changed, everyone))
    assert first.reaching[:2] == ("t70", "t0")  # it has already caught something in there


@pytest.mark.parametrize(
    ("count", "seconds", "is_worth_it"),
    [(96, 1 / 64, True), (95, 1 / 64, False), (16, 1.0, True), (15, 1.0, False)],
)
def test_a_first_try_has_to_save_time(count: int, seconds: float, is_worth_it: bool) -> None:
    reach, changed = many(count, seconds), mutant("m")
    first = reach.shortcut(changed, reach.select(changed, set()))
    assert (first is not None) == is_worth_it


def test_what_is_left_after_a_first_try() -> None:
    selection = Selection(("a", "b"), ("c",), frozenset({"a", "b"}))
    assert selection.without(("a",)) == Selection(("b",), ("c",), frozenset({"b"}))


# What silence means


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
        "direct": {"app.py": {1, 20}},  # calls the function that starts in line 1, and another one
        "loads": {"app.py": {7}},  # calls another one, which calls the first
        "slow": {},
    }
    assert reach.chances(changed) == {"direct"}
    assert reach.chances(replace(changed, definition=(0, 0))) == {"direct", "loads"}
    reach.calls["slow"] = {"app.py": {4}}  # a function inside of the first
    assert reach.chances(changed) == {"direct", "slow"}
    reach.patient = True
    assert reach.chances(changed) == {"direct", "loads", "slow"}


def test_silence_only_counts_when_a_test_had_all_of_its_chances(reach: Reach) -> None:
    first, second = mutant("a", line=1), mutant("b", line=2)
    names = ["direct", "loads", "elsewhere"]
    caught = Result(second, Status.CAUGHT, ran=("direct", "loads"), failed=("loads",))
    (direct, loads, elsewhere) = judge_tests(names, [first, second], [caught], reach)
    assert (direct.judged, direct.reached) == (False, 1)  # nobody has tried the first mutant yet
    assert loads.judged and loads.caught == 1
    assert elsewhere.reached == 0 and not elsewhere.toothless

    survived = Result(first, Status.SURVIVED, ran=("direct",))
    (direct, *_) = judge_tests(names, [first, second], [caught, survived], reach)
    assert direct.judged
    assert (direct.reached, direct.caught) == (2, 0)
    assert not direct.toothless  # two chances are too few to say so in a report


@pytest.mark.parametrize(("tried", "judged"), [(39, False), (40, True)])
def test_forty_chances_are_enough_in_any_case(reach: Reach, tried: int, judged: bool) -> None:
    changes = [mutant(str(i), line=1) for i in range(50)]
    results = [Result(m, Status.SURVIVED, ran=("direct",)) for m in changes[:tried]]
    (direct,) = judge_tests(["direct"], changes, results, reach)
    assert direct.judged == judged


def test_what_does_not_compile_gives_nobody_a_chance(reach: Reach) -> None:
    changes = [mutant(name, line=1) for name in "abc"]
    results = [Result(m, Status.SURVIVED, ran=("direct",)) for m in changes]
    broken = Result(mutant("x", line=1), Status.INVALID)
    (direct,) = judge_tests(["direct"], [broken.mutant, *changes], [broken, *results], reach)
    assert (direct.judged, direct.reached, direct.caught) == (True, 3, 0)


def test_a_test_that_asserts_something_gets_more_chances() -> None:
    def verdicts(**known: bool) -> list[bool]:
        return [Teeth("t", reached, 0, **known).toothless for reached in (2, 3, 5, 6)]

    assert verdicts(judged=True, asserts=False) == [False, True, True, True]
    assert verdicts(judged=True, asserts=True) == [False, False, False, True]
    assert verdicts(judged=False, asserts=False) == [False] * 4
    assert not Teeth("t", 6, 1, judged=True).toothless
