"""Tests that cannot be trusted must not judge anything, and the refusal has to say why."""

from __future__ import annotations

from pathlib import Path

import pytest
from helpers import bite, outcomes, write

from testbite.model import Status, UserError

SOURCE = {"app.py": "def double(n):\n    return n * 2\n"}


def project(root: Path, tests: str, **files: str) -> Path:
    return write(root, {**SOURCE, "test_app.py": tests, **files})


def test_a_red_suite_is_refused(tmp_path: Path) -> None:
    root = project(
        tmp_path,
        """
        from app import double

        def test_right():
            assert double(2) == 4

        def test_wrong():
            assert double(2) == 5
        """,
    )
    with pytest.raises(UserError) as refusal:
        bite(root, "app.py")
    first_line, *details = str(refusal.value).splitlines()
    assert first_line == (
        "The tests have to pass before the code is changed, but test_app.py::test_wrong fails "
        "in a clean copy of the project."
    )
    assert any("assert 4 == 5" in line for line in details)


def test_a_suite_that_cannot_be_loaded_is_refused(tmp_path: Path) -> None:
    root = project(tmp_path, "import does_not_exist\n")
    with pytest.raises(UserError, match="No module named 'does_not_exist'"):
        bite(root, "app.py")


def test_a_project_without_tests_is_refused(tmp_path: Path) -> None:
    root = project(tmp_path, "")
    with pytest.raises(UserError, match="No tests were found"):
        bite(root, "app.py")


def test_a_flaky_test_is_refused(tmp_path: Path) -> None:
    root = project(
        tmp_path,
        """
        from pathlib import Path
        from app import double

        def test_every_other_time():
            seen = Path(__file__).with_name("seen")
            if seen.exists():
                seen.unlink()
                raise AssertionError("second run")
            seen.touch()
            assert double(2) == 4
        """,
    )
    with pytest.raises(UserError, match=r"flaky: test_app.py::test_every_other_time passed and"):
        bite(root, "app.py")


ORDERED = """
    from app import double
    seen = []

    def test_first():
        seen.append(double(2))

    def test_second():
        assert seen == [4]
"""


def test_tests_that_need_their_order_keep_it(tmp_path: Path) -> None:
    report = bite(project(tmp_path, ORDERED), "app.py")
    assert report.notices == [
        "test_app.py::test_second only passes in the original order, so its file runs whole."
    ]
    (result,) = report.results
    assert result.status is Status.CAUGHT
    assert result.failed == ("test_app.py::test_second",)


def test_skipped_tests_and_expected_failures_do_not_judge(tmp_path: Path) -> None:
    root = project(
        tmp_path,
        """
        import pytest
        from app import double

        def test_runs():
            double(2)

        @pytest.mark.skip
        def test_skipped():
            assert double(2) == 4

        @pytest.mark.xfail
        def test_expected_to_fail():
            assert double(2) == 5
        """,
    )
    report = bite(root, "app.py")
    assert report.suites[0].tests == 1
    assert outcomes(report, Status.SURVIVED) == {"2 arithmetic"}


def test_the_projects_own_pytest_options_do_not_get_in_the_way(tmp_path: Path) -> None:
    root = project(
        tmp_path,
        """
        from app import double

        def test_a():
            assert double(2) == 4

        def test_b():
            assert double(3) == 6
        """,
        **{"pytest.ini": "[pytest]\naddopts = -x --exitfirst -q --strict-markers\n"},
    )
    report = bite(root, "app.py")
    (result,) = report.results
    assert set(result.failed) == {"test_app.py::test_a", "test_app.py::test_b"}
    assert not any(t.toothless for t in report.teeth)
