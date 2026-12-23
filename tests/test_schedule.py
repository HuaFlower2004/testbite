"""The order in which mutants get their turn."""

from __future__ import annotations

from helpers import mutant

from testbite.model import Result, Status
from testbite.schedule import Schedule


def order(schedule: Schedule, survivors: str = "") -> str:
    names = ""
    while (found := schedule.next()) is not None:
        names += found.id
        status = Status.SURVIVED if found.id in survivors else Status.CAUGHT
        schedule.learn(Result(found, status))
    return names


def test_coarse_changes_come_first_and_functions_take_turns() -> None:
    mutants = [
        mutant("a", operator="string", function="f"),
        mutant("b", operator="branch-off", function="f"),
        mutant("c", operator="boundary", function="f"),
        mutant("d", operator="boundary", function="g"),
        mutant("e", operator="constant", function="g"),
    ]
    assert order(Schedule(mutants)) == "bdcea"


def test_a_function_with_a_survivor_waits_for_the_others() -> None:
    mutants = [mutant(name, function="f") for name in "abc"]
    mutants += [mutant(name, function="g") for name in "xyz"]
    assert order(Schedule(mutants)) == "axbycz"
    assert order(Schedule(mutants), survivors="a") == "axyzbc"


def test_the_order_does_not_depend_on_the_order_of_the_files() -> None:
    mutants = [mutant(name, function=name) for name in "cabd"]
    assert order(Schedule(mutants)) == "abcd"
