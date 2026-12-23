"""Which lines count as changed, for every state that a repository can be in."""

from __future__ import annotations

from pathlib import Path

import pytest
from helpers import commit_all, git, write

from testbite.model import UserError
from testbite.scope import everything, find_root, from_git, from_paths

CODE = "a = 1\nb = 2\nc = 3\nd = 4\n"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    write(tmp_path, {"app.py": CODE, "tests/test_app.py": "def test_a():\n    pass\n"})
    commit_all(tmp_path)
    return tmp_path


def test_staged_and_unstaged_changes_count_alike(repo: Path) -> None:
    write(repo, {"app.py": "a = 1\nb = 20\nc = 3\nd = 4\n"})
    git(repo, "add", "app.py")
    write(repo, {"app.py": "a = 1\nb = 20\nc = 3\nd = 40\n"})
    scope = from_git(repo, None)
    assert scope.files == {"app.py": {2, 4}}
    assert scope.title == "2 changed lines in 1 file, compared with the last commit"


def test_a_new_file_counts_as_a_whole(repo: Path) -> None:
    write(repo, {"new.py": "x = 1\ny = 2\n", "notes.txt": "nothing to break"})
    assert from_git(repo, None).files == {"new.py": {1, 2, 3}}


def test_a_branch_is_compared_with_the_place_where_it_started(repo: Path) -> None:
    git(repo, "checkout", "-b", "feature")
    write(repo, {"app.py": CODE + "e = 5\n"})
    commit_all(repo)
    git(repo, "checkout", "main")
    write(repo, {"other.py": "z = 1\n"})
    commit_all(repo)
    git(repo, "checkout", "feature")
    scope = from_git(repo, None)
    assert scope.files == {"app.py": {5}}
    assert scope.title.endswith("compared with main")


def test_an_older_commit_can_be_named(repo: Path) -> None:
    write(repo, {"app.py": CODE + "e = 5\n"})
    commit_all(repo)
    assert from_git(repo, "HEAD~1").files == {"app.py": {5}}
    with pytest.raises(UserError, match="git does not know nowhere"):
        from_git(repo, "nowhere")


def test_a_clean_tree_says_what_to_do(repo: Path) -> None:
    with pytest.raises(UserError, match=r"No source lines changed .* use --all"):
        from_git(repo, None)


def test_only_removed_lines_leave_nothing_to_break(repo: Path) -> None:
    write(repo, {"app.py": "a = 1\nd = 4\n"})
    with pytest.raises(UserError, match="No source lines changed"):
        from_git(repo, None)


def test_when_only_tests_changed_the_code_they_call_is_in_scope(repo: Path) -> None:
    write(repo, {"tests/test_app.py": "def test_b():\n    pass\n"})
    scope = from_git(repo, None)
    assert scope.follow_tests
    assert (scope.files, scope.tests) == ({}, {"tests/test_app.py": {1}})
    assert scope.title == "the code that 1 changed test file calls"


def test_a_test_that_lost_a_line_has_changed(repo: Path) -> None:
    write(repo, {"tests/test_app.py": "def test_a():\n    x = 1\n    assert x\n"})
    commit_all(repo)
    write(repo, {"tests/test_app.py": "def test_a():\n    x = 1\n", "tests/test_new.py": "\n"})
    assert from_git(repo, None).tests == {"tests/test_app.py": {2}, "tests/test_new.py": None}


def test_a_renamed_file_counts_only_where_it_changed(repo: Path) -> None:
    git(repo, "mv", "app.py", "core.py")
    write(repo, {"core.py": CODE.replace("c = 3", "c = 30")})
    assert from_git(repo, None).files == {"core.py": {3}}


def test_names_that_git_would_quote(repo: Path) -> None:
    write(repo, {"价格 表.py": "a = 1\n"})
    commit_all(repo)
    write(repo, {"价格 表.py": "a = 2\n"})
    assert from_git(repo, None).files == {"价格 表.py": {1}}


def test_code_that_looks_like_a_diff_header(repo: Path) -> None:
    write(repo, {"web.js": "let i = 0;\n"})
    commit_all(repo)
    write(repo, {"web.js": "let i = 0;\n++ i;\nconst last = 1;\n", "app.py": "a = 5\n" + CODE[6:]})
    assert from_git(repo, None).files == {"app.py": {1}, "web.js": {2, 3}}


def test_the_users_diff_settings_do_not_matter(repo: Path) -> None:
    for setting in ("diff.noprefix", "diff.mnemonicPrefix"):
        git(repo, "config", setting, "true")
    git(repo, "config", "color.diff", "always")
    write(repo, {"app.py": "a = 5\n" + CODE[6:]})
    assert from_git(repo, None).files == {"app.py": {1}}


def test_before_the_first_commit_everything_is_new(tmp_path: Path) -> None:
    write(tmp_path, {"app.py": "a = 1\n"})
    git(tmp_path, "init")
    scope = from_git(tmp_path, None)
    assert scope.files == {"app.py": {1, 2}}


def test_outside_of_a_repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    with pytest.raises(UserError, match="not a git repository"):
        from_git(tmp_path, None)
    assert find_root(tmp_path, None) == tmp_path.resolve()


def test_named_paths(repo: Path) -> None:
    write(repo, {"lib/one.py": "a = 1\n", "lib/test_one.py": "def test(): pass\n", "a.txt": ""})
    scope = from_paths(repo, repo, ["lib"])
    assert (scope.files, scope.tests) == ({"lib/one.py": None}, {"lib/test_one.py": None})
    assert not scope.judges_only  # the tests in there were not named

    scope = from_paths(repo, repo / "lib", ["one.py", "../tests"])
    assert (scope.files, scope.tests) == ({"lib/one.py": None}, {"tests/test_app.py": None})
    assert scope.judges_only

    scope = from_paths(repo, repo, ["tests/test_app.py"])
    assert scope.follow_tests
    assert scope.title == "the code that tests/test_app.py calls"


@pytest.mark.parametrize(
    ("path", "message"),
    [
        ("missing.py", "missing.py does not exist"),
        ("a.txt", "a.txt is not in a language that testbite can change"),
        ("..", "is outside of"),
        ("empty", "There is no source code in empty"),
    ],
)
def test_paths_that_cannot_be_used(repo: Path, path: str, message: str) -> None:
    write(repo, {"a.txt": "", "empty/keep": ""})
    with pytest.raises(UserError, match=message):
        from_paths(repo, repo, [path])


def test_everything_leaves_out_tests_configuration_and_ignored_files(repo: Path) -> None:
    files = {"conftest.py": "", "setup.py": "", "build/out.py": "", ".gitignore": "build/\n"}
    write(repo, {**files, "lib/x.ts": "", "lib/x.test.ts": ""})
    scope = everything(repo, ".")
    assert set(scope.files) == {"app.py", "lib/x.ts"}
    assert scope.title == "all source code, 2 files"
    assert set(everything(repo, "lib").files) == {"lib/x.ts"}
