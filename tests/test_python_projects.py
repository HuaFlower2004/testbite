"""Whole runs on Python projects where the right answer is known in advance."""

from __future__ import annotations

from pathlib import Path

import pytest
from helpers import bite, copy_project, find, outcomes, snapshot

from testbite.engine import Report
from testbite.model import Status


@pytest.fixture(scope="module")
def shop(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return copy_project("python-shop", tmp_path_factory.mktemp("shop"))


@pytest.fixture(scope="module")
def shop_report(shop: Path) -> Report:
    before = snapshot(shop)
    report = bite(shop, "shop.py", every_test=True)
    assert snapshot(shop) == before
    return report


def test_exactly_the_known_mutants_survive(shop_report: Report) -> None:
    assert outcomes(shop_report, Status.SURVIVED) == {
        "5 constant",  # no test with 10 items
        "14 boundary",  # no test with 0 items
        "17 boundary",
        "19 branch-off",  # test_member_runs does not look at the result
        "20 arithmetic",
        "21 unwrap",  # no price with more than two decimals
        "21 constant",
    }
    assert outcomes(shop_report, Status.UNREACHED) == {"29 arithmetic"}
    assert outcomes(shop_report, Status.INVALID) == set()
    assert len(shop_report.having(Status.CAUGHT)) == 15


def test_an_endless_loop_is_caught_and_blamed_on_the_right_test(shop_report: Report) -> None:
    result = find(shop_report, 35, "arithmetic")  # n += 1 in `while n > 0`
    assert result.detail == "timeout"
    assert result.failed == ("tests/test_shop.py::test_countdown",)


def test_a_shared_fixture_counts_for_every_test_that_uses_it(shop_report: Report) -> None:
    # Only the first of the two makes the fixture call line_total(12, 2.0).
    result = find(shop_report, 18, "arithmetic")
    assert set(result.reaching) == {
        "tests/test_shop.py::test_bulk",
        "tests/test_shop.py::test_bulk_runs",
    }


def test_a_cached_function_counts_for_every_test_that_needs_it(shop_report: Report) -> None:
    result = find(shop_report, 10, "collection")  # the body of rates() runs once per process
    assert len(result.reaching) == 2


def test_tests_without_teeth_are_named(shop_report: Report) -> None:
    toothless = {t.test: t.reached for t in shop_report.teeth if t.toothless}
    assert toothless == {
        "tests/test_shop.py::test_bulk_runs": 12,
        "tests/test_shop.py::test_member_runs": 12,
    }
    assert all(t.caught <= t.reached for t in shop_report.teeth)


def test_the_score_counts_lines_that_never_run(shop_report: Report) -> None:
    assert shop_report.score == pytest.approx(15 / 23)
    (suite,) = shop_report.suites
    assert (suite.covered, suite.statements) == (22, 23)
