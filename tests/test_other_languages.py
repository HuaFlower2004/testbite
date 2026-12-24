"""Whole runs on JavaScript, TypeScript and Go projects whose surviving mutants are known.

Each expected survivor was checked by hand against the tests of the project.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from helpers import bite, commit_all, copy_project, find, outcomes, snapshot, write

from testbite.engine import Report
from testbite.model import Status, UserError
from testbite.runners.command import java


def places(report: Report, status: Status) -> set[str]:
    return {
        f"{Path(r.mutant.path).name}:{r.mutant.line} {r.mutant.operator}"
        for r in report.having(status)
    }


def toothless(report: Report) -> set[str]:
    return {t.test.partition("::")[2] for t in report.teeth if t.toothless}


@pytest.mark.node
def test_node_test_runner(tmp_path: Path) -> None:
    root = copy_project("node-text", tmp_path)
    before = snapshot(root)
    report = bite(root, "text.js", every_test=True)
    assert snapshot(root) == before
    assert outcomes(report, Status.SURVIVED) == {
        "1 constant",
        "2 unwrap",  # equivalent: the filter behind it drops the empty words as well
        "5 branch-off",
        "5 boundary",
        "5 arithmetic",
        "16 branch-on",
        "18 constant",
    }
    assert outcomes(report, Status.UNREACHED) == {"5 loop", "22 return", "22 string"}
    assert len(report.having(Status.CAUGHT)) == 14
    (suite,) = report.suites
    assert suite.tests == 6
    assert (suite.executed, suite.lines) == (12, 12)  # every line, in spite of these survivors
    assert "slug > is a string" not in toothless(report)  # it notices when nothing is returned
    kilobytes = find(report, 16, "branch-off")
    assert set(kilobytes.failed) == {
        "text.test.js::sizes",
        "text.test.js::sizes > kilobytes",
    }


@pytest.mark.node
def test_changed_javascript_tests_are_asked_alone(tmp_path: Path) -> None:
    root = copy_project("node-text", tmp_path)
    commit_all(root)
    path = root / "text.test.js"
    path.write_text(path.read_text().replace('"AL"', '"A" + "L"'))
    report = bite(root)
    assert {r.mutant.line for r in report.results} == {11}  # only what `initials` calls
    assert [t.test for t in report.teeth] == ["text.test.js::initials"]


@pytest.mark.npm
def test_vitest(installed: Callable[[str], Path]) -> None:
    root = installed("vitest-queue")
    report = bite(root, "src", root=str(root), every_test=True)
    assert places(report, Status.SURVIVED) == {
        "backoff.ts:9 branch-off",
        "backoff.ts:9 boundary",
        "backoff.ts:12 branch-off",
        "backoff.ts:13 nullish",
        "queue.ts:8 constant",
        "queue.ts:11 return",
        "queue.ts:16 alias",  # no handler adds a job while the others run
        "queue.ts:17 boundary",
        "queue.ts:17 loop",
        "queue.ts:21 equality",  # removes every other job, and only the number of jobs is checked
        "queue.ts:22 handler",
        "queue.ts:23 arithmetic",
        "queue.ts:24 remove",
        "queue.ts:24 arithmetic",
    }
    assert places(report, Status.UNREACHED) == {
        "backoff.ts:9 constant",
        "backoff.ts:12 string",
        "backoff.ts:16 arithmetic",
    }
    assert toothless(report) == {"Queue survives a failing handler"}
    not_awaited = find(report, 19, "await")
    assert not_awaited.detail == "an error outside of any test"


@pytest.mark.npm
def test_jest(installed: Callable[[str], Path]) -> None:
    root = installed("jest-store")
    report = bite(root, "src", root=str(root), every_test=True)
    assert places(report, Status.SURVIVED) == {
        "store.js:11 return",
        "store.js:14 constant",
        "store.js:17 logic",  # every item has a quantity
        "store.js:19 arithmetic",
        "store.js:23 logic",  # nobody adds nothing at all
        "store.js:26 equality",
        "store.js:27 branch-off",
        "store.js:28 arithmetic",
    }
    assert places(report, Status.UNREACHED) == set()
    assert report.suites[0].runner.startswith("jest ")


@pytest.mark.node
def test_a_script_project_without_a_known_runner(tmp_path: Path) -> None:
    root = write(tmp_path, {"package.json": "{}", "a.js": "export const f = (x) => x + 1;\n"})
    with pytest.raises(UserError, match="--cmd"):
        bite(root, "a.js")


@pytest.mark.go
def test_go(tmp_path: Path) -> None:
    root = copy_project("go-ledger", tmp_path)
    before = snapshot(root)
    report = bite(root, "ledger.go", "money", every_test=True)
    assert snapshot(root) == before
    assert places(report, Status.SURVIVED) == {
        "ledger.go:27 logic",  # nobody posts 0 cents
        "ledger.go:34 branch-off",
        "ledger.go:56 remove",  # the failed transfer keeps its first half
        "ledger.go:57 error",
        "money.go:8 branch-off",
        "money.go:8 boundary",
    }
    assert places(report, Status.UNREACHED) == {
        "ledger.go:35 arithmetic",
        "ledger.go:53 error",
        "ledger.go:67 remove",
        "money.go:9 string",
        "money.go:10 arithmetic",
    }
    assert places(report, Status.INVALID) == set()
    (suite,) = report.suites
    assert (suite.executed, suite.lines) == (23, 28)
    panics = find(report, 42, "boundary")
    assert panics.detail == "crash"
    assert (
        len(panics.failed) == 3
    )  # each test got its turn, although the first one ends the process


@pytest.mark.go
def test_a_go_suite_with_very_long_output(tmp_path: Path) -> None:
    """`go test -json` prints a few lines for every subtest. None of them may get lost."""
    root = write(
        tmp_path,
        {
            "go.mod": "module example.com/x\n\ngo 1.21\n",
            "x.go": "package x\n\nfunc Double(n int) int {\n\treturn n * 2\n}\n",
            "x_test.go": """
                package x

                import (
                \t"fmt"
                \t"testing"
                )

                func TestFirst(t *testing.T) {
                \tif Double(2) != 4 {
                \t\tt.Fail()
                \t}
                }

                func TestLast(t *testing.T) {
                \tfor i := 0; i < 2000; i++ {
                \t\tt.Run(fmt.Sprint(i), func(t *testing.T) {})
                \t}
                }
            """,
        },
    )
    report = bite(root, "x.go")
    assert report.suites[0].tests == 2
    assert outcomes(report, Status.CAUGHT) == {"4 arithmetic"}


@pytest.mark.go
def test_go_tests_that_share_something_can_run_one_at_a_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = write(
        tmp_path / "project",
        {
            "go.mod": "module example.com/x\n\ngo 1.21\n",
            "x.go": "package x\n\nfunc Double(n int) int {\n\treturn n * 2\n}\n",
            "x_test.go": """
                package x

                import (
                \t"os"
                \t"testing"
                \t"time"
                )

                func TestOne(t *testing.T) { check(t, 1) }

                func TestTwo(t *testing.T) { check(t, 2) }

                func check(t *testing.T, n int) {
                \tshared := os.Getenv("SHARED")
                \tif err := os.Mkdir(shared, 0o700); err != nil {
                \t\tt.Fatal(err)
                \t}
                \tdefer os.Remove(shared)
                \ttime.Sleep(time.Second)
                \tif Double(n) != n+n {
                \t\tt.Fail()
                \t}
                }
            """,
        },
    )
    monkeypatch.setenv("SHARED", str(tmp_path / "shared"))
    report = bite(root, "x.go", workers=1)
    assert outcomes(report, Status.CAUGHT) == {"4 arithmetic"}
    assert report.notices == []


@pytest.mark.go
def test_changed_go_tests_are_asked_alone(tmp_path: Path) -> None:
    root = copy_project("go-ledger", tmp_path)
    commit_all(root)
    path = root / "ledger_test.go"
    path.write_text(
        path.read_text().replace('l.Transfer("a", "b", 50)\n}', 'l.Transfer("a", "b", 51)\n}')
    )
    report = bite(root)
    assert [t.test for t in report.teeth] == ["ledger_test.go::TestTransferRuns"]
    functions = {r.mutant.function for r in report.results}
    assert "Ledger.Transfer" in functions and "Ledger.Statement" not in functions


@pytest.mark.go
def test_go_code_that_does_not_compile(tmp_path: Path) -> None:
    root = write(
        tmp_path,
        {
            "go.mod": "module example.com/x\n\ngo 1.21\n",
            "x.go": "package x\n\nfunc F() int { return missing }\n",
            "x_test.go": 'package x\n\nimport "testing"\n\nfunc TestF(t *testing.T) { F() }\n',
        },
    )
    with pytest.raises(UserError, match="undefined: missing"):
        bite(root, "x.go")


@pytest.mark.node
def test_any_command(tmp_path: Path) -> None:
    root = copy_project("node-text", tmp_path)
    report = bite(root, "text.js", command="node --test")
    (suite,) = report.suites
    assert not suite.per_test
    assert suite.teeth == []
    # Without coverage, lines that never run cannot be told from lines that are not checked.
    assert len(report.having(Status.SURVIVED)) == 10
    assert report.having(Status.UNREACHED) == []


def test_a_command_that_fails_from_the_start(tmp_path: Path) -> None:
    root = write(tmp_path, {"app.py": "def f():\n    return 1\n"})
    with pytest.raises(UserError, match="have to pass before the code is changed, but exit 3 fail"):
        bite(root, "app.py", command="exit 3")


# There is no Rust or Java toolchain where this was written. These tests replace it by a script and
# check everything around it: which commands run, where, and what their results mean.

FAKE_TOOL = """
import pathlib, sys
source = "".join(p.read_text() for p in pathlib.Path("src").rglob("*.*"))
if source.count("/"):
    sys.exit("error: this does not compile")
if "test" in sys.argv[1:] and "--no-run" not in sys.argv:
    sys.exit("a + b" not in source)
"""


@pytest.fixture
def fake_tool(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[str], None]:
    def install(name: str) -> None:
        folder = tmp_path / "bin"
        write(folder, {"tool.py": FAKE_TOOL})
        if sys.platform == "win32":
            script = folder / f"{name}.cmd"
            script.write_text(f'@"{sys.executable}" "{folder / "tool.py"}" %*\n')
        else:
            script = folder / name
            script.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{folder / "tool.py"}" "$@"\n')
            script.chmod(0o755)
        monkeypatch.setenv("PATH", str(folder), prepend=os.pathsep)

    return install


RUST = {"Cargo.toml": "", "src/lib.rs": "pub fn f(a: i32, b: i32) -> i32 { a + b * a }\n"}
JAVA = {"src/A.java": "class A { static int f(int a, int b) { return a + b * a; } }\n"}


@pytest.mark.parametrize(
    ("tool", "files", "commands"),
    [
        ("cargo", RUST, "cargo test"),
        ("mvn", {"pom.xml": "", **JAVA}, "mvn -q -B test"),
        ("gradle", {"build.gradle": "", **JAVA}, "gradle -q --no-daemon test"),
    ],
)
def test_compiled_languages_build_first(
    tmp_path: Path,
    fake_tool: Callable[[str], None],
    tool: str,
    files: dict[str, str],
    commands: str,
) -> None:
    fake_tool(tool)
    report = bite(write(tmp_path / "project", files), "src")
    (suite,) = report.suites
    assert suite.runner == f"`{commands}`, judged by its exit status (experimental)"
    assert [r.mutant.replacement for r in report.having(Status.CAUGHT)] == ["-"]
    assert [r.mutant.replacement for r in report.having(Status.INVALID)] == ["/"]


def test_the_wrapper_script_of_a_project_is_preferred(tmp_path: Path) -> None:
    name = "gradlew.bat" if sys.platform == "win32" else "gradlew"
    write(tmp_path, {name: "", "app/build.gradle": "", "app/src/A.java": ""})
    runner = java(tmp_path, "app", ())
    assert runner.command.startswith(str(Path("..") / name))


def test_a_missing_toolchain_is_named(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("shutil.which", lambda name: None)
    with pytest.raises(UserError, match="cargo is not on the PATH"):
        bite(write(tmp_path, RUST), "src", root=str(tmp_path))


def test_a_command_can_judge_a_language_without_a_runner(tmp_path: Path) -> None:
    root = write(tmp_path, {"lib.rs": "pub fn f(a: i32) -> i32 { a + 1 }\n"})
    find_plus = f"""{sys.executable} -c "assert 'a + 1' in open('lib.rs').read()\""""
    report = bite(root, "lib.rs", command=find_plus)
    assert outcomes(report, Status.CAUGHT) == {"1 arithmetic"}
