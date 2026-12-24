"""The ways to start a run and the kinds of Python projects it has to cope with."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from helpers import bite, commit_all, find, outcomes, silent, verdicts, write

from testbite.engine import Engine, Observer, Options
from testbite.model import Status, UserError
from testbite.workspace import link_directory

TWO_MODULES = {
    "app/__init__.py": "",
    "app/prices.py": """
        def net(price):
            return price * 2

        def unused(price):
            return price * 3
    """,
    "app/names.py": """
        def short(name):
            return name[:3]
    """,
    "tests/test_prices.py": """
        from app.prices import net

        def test_net():
            assert net(5) == 10
    """,
    "tests/test_names.py": """
        from app.names import short

        def test_short():
            assert short("ab")

        def test_nothing():
            assert True
    """,
}


@pytest.fixture
def project(tmp_path: Path) -> Path:
    return write(tmp_path, TWO_MODULES)


def test_only_changed_lines_are_broken(project: Path) -> None:
    commit_all(project)
    path = project / "app/prices.py"
    path.write_text(path.read_text().replace("price * 3", "price * 4"))
    report = bite(project)
    assert report.scope == "1 changed line in 1 file, compared with the last commit"
    assert outcomes(report, Status.UNREACHED) == {"5 arithmetic"}
    assert len(report.results) == 1


def test_changed_tests_are_asked_what_they_notice(project: Path) -> None:
    commit_all(project)
    path = project / "tests/test_names.py"
    path.write_text(path.read_text().replace('short("ab")', 'short("abc")').replace("True", "1"))
    report = bite(project)
    assert report.scope == "the code that 1 changed test file calls"
    assert {r.mutant.path for r in report.results} == {"app/names.py"}
    assert outcomes(report, Status.SURVIVED) == {"2 constant"}
    assert report.suites[0].idle_tests == ["tests/test_names.py::test_nothing"]


def test_a_new_test_in_an_old_file_is_asked_alone(project: Path) -> None:
    commit_all(project)
    path = project / "tests/test_prices.py"
    path.write_text(
        path.read_text() + "\n\ndef test_new():\n    from app.names import short\n    short('ab')\n"
    )
    report = bite(project)
    assert {r.mutant.path for r in report.results} == {"app/names.py"}
    assert [t.test for t in report.teeth] == ["tests/test_prices.py::test_new"]
    assert silent(report) == {"test_new"}


def test_named_tests_are_the_only_judges(project: Path) -> None:
    everyone = bite(project, "app/prices.py")
    assert outcomes(everyone, Status.CAUGHT) == {"2 arithmetic"}
    others = bite(project, "app/prices.py", "tests/test_names.py")
    assert others.having(Status.CAUGHT) == []
    assert outcomes(others, Status.UNREACHED) == {"2 arithmetic", "5 arithmetic"}


def test_naming_a_test_breaks_only_the_functions_it_calls(project: Path) -> None:
    report = bite(project, "tests/test_prices.py")
    assert report.scope == "the code that tests/test_prices.py calls"
    assert outcomes(report, Status.CAUGHT) == {"2 arithmetic"}
    assert len(report.results) == 1  # nothing in unused()


def test_single_mutants_can_be_repeated(project: Path) -> None:
    first = bite(project, "app")
    chosen = find(first, 2, "constant").mutant.id
    again = bite(project, "app", only=frozenset({chosen}))
    assert verdicts(again) == {chosen: verdicts(first)[chosen]}


def test_an_unknown_mutant_is_an_error(project: Path) -> None:
    with pytest.raises(UserError, match="no mutant 123456 in app any more"):
        bite(project, "app", only=frozenset({"123456"}))


def test_a_file_with_syntax_errors_is_mentioned(project: Path) -> None:
    write(project, {"app/broken.py": "def f(a:\n    return a + 1\n"})
    report = bite(project, "app")
    assert report.notices == [
        "testbite cannot read all of app/broken.py, so parts of it were left alone."
    ]


def test_a_line_can_be_left_out(project: Path) -> None:
    path = project / "app/names.py"
    path.write_text(path.read_text().replace("[:3]", "[:3]  # testbite: ignore"))
    assert {r.mutant.path for r in bite(project, "app").results} == {"app/prices.py"}


def test_the_budget_ends_the_run_and_says_what_is_missing(project: Path) -> None:
    class Late(Observer):
        def judging(self, mutants: int, workers: int) -> None:
            engine._deadline = 0.0

    options = Options(start=project, paths=("app",), python=sys.executable, budget=600)
    engine = Engine(options, Late())
    report = engine.run()
    assert report.stopped == "budget"
    assert outcomes(report, Status.SKIPPED) == {"2 arithmetic", "2 constant", "2 return"}
    assert outcomes(report, Status.UNREACHED) == {"5 arithmetic"}  # known without running anything


def test_a_budget_that_is_too_small_for_the_tests_alone(project: Path) -> None:
    with pytest.raises(UserError, match="budget was over before the tests had passed twice"):
        bite(project, "app", budget=0.1)


def test_unittest_suites(tmp_path: Path) -> None:
    root = write(
        tmp_path,
        {
            "app.py": TWO_MODULES["app/prices.py"],
            "test_app.py": """
                import unittest
                import app

                class Prices(unittest.TestCase):
                    def test_net(self):
                        self.assertEqual(app.net(5), 10)

                    def test_many(self):
                        for price in (1, 2):
                            with self.subTest(price=price):
                                self.assertEqual(app.net(price), 2 * price)

                    def test_blind(self):
                        app.net(3)
            """,
        },
    )
    report = bite(root, "app.py", python=str(_without_pytest(tmp_path / "bare")))
    assert report.suites[0].runner.startswith("unittest, Python 3.")
    (result,) = report.having(Status.CAUGHT)
    assert set(result.failed) == {"test_app.Prices.test_net", "test_app.Prices.test_many"}
    assert silent(report) == {"test_app.Prices.test_blind"}


def test_a_unittest_may_print_anything(tmp_path: Path, monkeypatch) -> None:
    # The encoding that files get on a Windows for Western Europe. It has no check mark.
    monkeypatch.setenv("PYTHONIOENCODING", "cp1252")
    tests = """
        import unittest
        import app

        class Prices(unittest.TestCase):
            def test_net(self):
                print("\N{CHECK MARK} 价格")
                self.assertEqual(app.net(5), 10)
    """
    files = {"app.py": TWO_MODULES["app/prices.py"], "test_app.py": tests}
    root = write(tmp_path, files)
    report = bite(root, "app.py", python=str(_without_pytest(tmp_path / "bare")))
    assert report.having(Status.CAUGHT)


def _without_pytest(folder: Path) -> Path:
    import venv

    venv.create(folder, with_pip=False, symlinks=sys.platform != "win32")
    inside = "Scripts/python.exe" if sys.platform == "win32" else "bin/python"
    return folder / inside


def test_src_layout_without_installation(tmp_path: Path) -> None:
    files = {
        f"src/{name}" if name.startswith("app") else name: t for name, t in TWO_MODULES.items()
    }
    report = bite(write(tmp_path, files), "src/app/prices.py")
    assert outcomes(report, Status.CAUGHT) == {"2 arithmetic"}


@pytest.mark.parametrize("through_a_link", [False, True])
def test_an_editable_installation_leads_to_the_copy(tmp_path: Path, through_a_link: bool) -> None:
    root = write(
        tmp_path / "project", {"lib/" + n: t for n, t in TWO_MODULES.items() if n[0] == "a"}
    )
    write(root, {n: t for n, t in TWO_MODULES.items() if n[0] == "t"})
    python = _without_pytest(tmp_path / "env")
    site = next((tmp_path / "env").rglob("site-packages"))
    pytest_home = Path(pytest.__file__).parent.parent
    # What `pip install -e` leaves behind: a .pth file with the path of the working tree. It is not
    # resolved, so it differs from what git says when the project is reached through a link.
    known_as = tmp_path / "link" if through_a_link else root
    if through_a_link:
        link_directory(root, known_as)
    (site / "editable.pth").write_text(f"{known_as / 'lib'}\n{pytest_home}\n")
    report = bite(root, "lib/app/prices.py", python=str(python))
    assert outcomes(report, Status.CAUGHT) == {"2 arithmetic"}


def test_code_that_runs_in_another_process(tmp_path: Path) -> None:
    root = write(
        tmp_path,
        {
            "tool.py": """
                import sys

                def main(argument):
                    result = int(argument) + 7
                    print(result)

                if __name__ == "__main__":
                    main(sys.argv[1])
            """,
            "test_tool.py": """
                import subprocess, sys

                def test_output():
                    done = subprocess.run([sys.executable, "tool.py", "1"], capture_output=True)
                    assert done.stdout.split() == [b"8"]

                def test_blind():
                    subprocess.run([sys.executable, "tool.py", "1"], check=True)
            """,
        },
    )
    report = bite(root, "tool.py", every_test=True)
    assert outcomes(report, Status.CAUGHT) == {"4 arithmetic"}
    assert silent(report) == {"test_blind"}


def test_paths_with_spaces_and_other_alphabets(tmp_path: Path) -> None:
    root = write(
        tmp_path / "Mein Projekt 项目",
        {
            "über preise.py": TWO_MODULES["app/prices.py"],
            "test_预算.py": """
                import importlib

                def test_价格():
                    assert importlib.import_module("über preise").net(5) == 10
            """,
        },
    )
    report = bite(root, "über preise.py")
    (result,) = report.having(Status.CAUGHT)
    assert result.failed == ("test_预算.py::test_价格",)


def test_a_test_about_the_other_side_of_a_guard_has_teeth(tmp_path: Path) -> None:
    root = write(
        tmp_path,
        {
            "app.py": """
                def pick(ready, name):
                    if ready:
                        return name
                    return None
            """,
            "test_app.py": """
                from app import pick

                def test_ready():
                    assert pick(True, "a") == "a"

                def test_not_ready():
                    assert pick(False, "a") is None

                def test_nothing():
                    pick(False, "a")
            """,
        },
    )
    report = bite(root, "app.py")
    # The only scored mutant cannot fail test_not_ready, so it is asked about `if True:` as well.
    assert {r.mutant.operator for r in report.results} == {"branch-off"}
    assert silent(report) == {"test_nothing"}


def test_a_changed_test_may_be_about_unchanged_lines(tmp_path: Path) -> None:
    source = """
        def shipping(weight, express):
            cost = 5 + weight
            if express:
                cost = cost * 2
            return cost
    """
    tests = """
        from app import shipping

        def test_normal():
            assert shipping(3, False) == 8

        def test_express():
            shipping(3, True)
    """
    root = write(tmp_path, {"app.py": source, "test_app.py": ""})
    commit_all(root)
    write(root, {"app.py": source.replace("cost * 2", "cost * 3"), "test_app.py": tests})
    report = bite(root)
    assert outcomes(report, Status.SURVIVED) == {"4 arithmetic"}
    # test_normal never runs the changed line, but it has teeth for the rest of the function.
    assert silent(report) == {"test_express"}


def test_a_mutant_that_does_not_compile_is_reported_as_such(project: Path) -> None:
    class Clumsy(Engine):
        def _mutants(self, sources, files):
            from dataclasses import replace

            chosen, _ = super()._mutants(sources, files)
            return [replace(chosen[0], replacement="*/ (")], []

    options = Options(start=project, paths=("app/prices.py",), python=sys.executable, probe=False)
    report = Clumsy(options).run()
    assert [r.status for r in report.results] == [Status.INVALID]
    assert report.score is None
