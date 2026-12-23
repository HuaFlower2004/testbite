"""The working tree is only read: copies, links and clean-up."""

from __future__ import annotations

import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from testbite import workspace
from testbite.model import UserError
from testbite.workspace import Workspace, link_directory, remove_tree, take_inventory


@pytest.fixture(autouse=True)
def temp(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path_factory.mktemp("system-temp")
    monkeypatch.setattr(tempfile, "tempdir", str(path))
    return path


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "my project 项目"
    root.mkdir()
    return root


def put(root: Path, name: str, text: str = "x") -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def git(root: Path, *arguments: str) -> None:
    identity = ("-c", "user.name=t", "-c", "user.email=t@example.com")
    subprocess.run(["git", *identity, *arguments], cwd=root, check=True, capture_output=True)


def snapshot(root: Path) -> dict[str, tuple[int, bytes | None]]:
    """Every path with its time stamp and content. Links are not followed."""
    seen: dict[str, tuple[int, bytes | None]] = {}
    for folder, folders, files in os.walk(root):
        for name in folders + files:
            path = Path(folder) / name
            content = path.read_bytes() if name in files else None
            seen[str(path.relative_to(root))] = (path.lstat().st_mtime_ns, content)
    return seen


def test_a_box_holds_what_the_tests_need_and_nothing_else(project: Path) -> None:
    git(project, "init")
    put(project, ".gitignore", "*.log\n_version.py\n.venv/\nbuild/\ndata/\n")
    put(project, "src/价格.py", "tracked")
    git(project, "add", ".")
    git(project, "commit", "-m", "start")
    put(project, "src/new file.py", "untracked")
    put(project, "src/_version.py", "ignored but needed")
    put(project, "build/lib/compiled.pyd", "ignored but needed")
    put(project, ".venv/pyvenv.cfg")
    put(project, ".venv/lib/site.py")
    put(project, "src/__pycache__/a.pyc")
    before = snapshot(project)

    space = Workspace(project)
    root = space.box(0).root

    copied = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    copied = {name for name in copied if not name.startswith(".git/")}
    assert copied == {
        ".gitignore",
        "src/价格.py",
        "src/new file.py",
        "src/_version.py",
        "build/lib/compiled.pyd",
    }
    assert root.name == project.name
    assert (root / ".git").is_dir(), "tools that look for the repository root must find one"
    assert "start" not in (root / ".git/HEAD").read_text()
    space.close()
    assert snapshot(project) == before


def test_large_ignored_data_is_left_out_and_named(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(workspace, "_IGNORED_DIRECTORY_LIMIT", 100)
    monkeypatch.setattr(workspace, "_LARGE_FILE", 100)
    git(project, "init")
    put(project, ".gitignore", "data/\n*.bin\n")
    put(project, "data/part/huge.csv", "x" * 101)
    put(project, "model.bin", "x" * 101)
    put(project, "small.bin", "x")
    found = take_inventory(project)
    assert found.left_out == ["data/", "model.bin"] or found.left_out == ["model.bin", "data/"]
    assert sorted(found.files) == [".gitignore", "small.bin"]


def test_dependencies_that_nobody_ignored_are_still_linked(project: Path) -> None:
    git(project, "init")
    put(project, "web/node_modules/left-pad/index.js")
    put(project, "web/index.js")
    found = take_inventory(project)
    assert found.files == ["web/index.js"]
    assert found.packages == ["web/node_modules"]


def test_a_project_without_git_is_walked(project: Path) -> None:
    put(project, "a.py")
    put(project, "pkg/b.py")
    put(project, "env/pyvenv.cfg")
    put(project, "env/lib/c.py")
    put(project, "node_modules/left-pad/index.js")
    found = take_inventory(project)
    assert sorted(found.files) == ["a.py", "pkg/b.py"]
    assert found.packages == ["node_modules"]


def test_a_project_in_an_ignored_folder_is_not_taken_for_empty(project: Path) -> None:
    git(project, "init")
    put(project, ".gitignore", "drafts/\n")
    put(project, "drafts/demo/a.py")
    assert take_inventory(project / "drafts/demo").files == ["a.py"]


def test_the_environment_of_a_git_hook_does_not_leak_into_the_box(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    git(project, "init")
    put(project, "a.py")
    before = snapshot(project)
    monkeypatch.setenv("GIT_DIR", str(project / ".git"))
    space = Workspace(project)
    assert (space.box(0).root / ".git").is_dir()
    space.close()
    assert snapshot(project) == before


def test_every_write_gets_a_new_time_stamp(project: Path) -> None:
    put(project, "a.py", "a < b")
    space = Workspace(project)
    box = space.box(0)
    stamps = set()
    for text in (b"a > b", b"a = b", b"a ! b"):
        box.write("a.py", text)
        stamps.add(int((box.root / "a.py").stat().st_mtime))
    box.restore("a.py")
    stamps.add(int((box.root / "a.py").stat().st_mtime))
    assert len(stamps) == 4, "Python compares whole seconds when it decides to reuse bytecode"
    assert (box.root / "a.py").read_text() == "a < b"
    assert (project / "a.py").read_text() == "a < b"
    space.close()


def test_a_box_that_is_made_later_starts_from_the_original(project: Path) -> None:
    put(project, "a.py", "original")
    space = Workspace(project)
    space.box(0).write("a.py", b"mutant")
    assert (space.box(1).root / "a.py").read_text() == "original"
    space.close()


def test_boxes_do_not_share_files(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(workspace, "_LARGE_FILE", 3)
    put(project, "a.py", "old")
    put(project, "large.bin", "large")
    space = Workspace(project)
    first, second = space.box(0), space.box(1)
    first.write("a.py", b"new")
    assert (second.root / "a.py").read_text() == "old"
    # Large files are shared between the boxes, but never with the project.
    assert (first.root / "large.bin").samefile(second.root / "large.bin")
    assert not (first.root / "large.bin").samefile(project / "large.bin")
    space.close()


# node_modules


@pytest.fixture
def node_project(project: Path) -> Path:
    """An npm workspace: installed packages, a scope, a package cache and a local package."""
    put(project, "node_modules/left-pad/index.js", "module.exports = 1")
    put(project, "node_modules/@vendor/tool/index.js", "module.exports = 2")
    put(project, "node_modules/.package-lock.json", "{}")
    put(project, "node_modules/.vite/results.json", "user cache")
    put(project, "packages/core/index.js", "export const x = 1")
    (project / "node_modules/@acme").mkdir()
    link_directory(project / "packages/core", project / "node_modules/@acme/core")
    return project


def test_dependencies_are_linked_and_caches_stay_in_the_box(node_project: Path) -> None:
    before = snapshot(node_project)
    space = Workspace(node_project)
    modules = space.box(0).root / "node_modules"

    assert (modules / "left-pad/index.js").read_text() == "module.exports = 1"
    assert (modules / "@vendor/tool/index.js").read_text() == "module.exports = 2"
    assert (modules / "left-pad").resolve() == (node_project / "node_modules/left-pad").resolve()
    # Vite writes here while the tests run.
    assert not (modules / ".vite").exists()
    put(modules, ".vite/results.json", "box cache")
    (modules / ".package-lock.json").write_text("changed")

    space.close()
    assert snapshot(node_project) == before


def test_a_workspace_package_leads_to_the_copy(node_project: Path) -> None:
    space = Workspace(node_project)
    box = space.box(0)
    box.write("packages/core/index.js", b"export const x = 2")
    linked = box.root / "node_modules/@acme/core/index.js"
    assert linked.read_text() == "export const x = 2"
    assert (node_project / "packages/core/index.js").read_text() == "export const x = 1"
    space.close()
    assert (node_project / "node_modules/@acme/core/index.js").exists()


# Clean-up


def test_removing_a_tree_never_follows_links(tmp_path: Path) -> None:
    precious = put(tmp_path, "user/node_modules/pkg/index.js", "precious")
    doomed = tmp_path / "doomed"
    put(doomed, "deep/er/file.txt")
    read_only = put(doomed, "read-only.txt")
    read_only.chmod(stat.S_IREAD)
    link_directory(precious.parent, doomed / "deep/link")
    remove_tree(doomed)
    assert not doomed.exists()
    assert precious.read_text() == "precious"


def test_a_run_removes_its_directory_and_what_dead_runs_left(project: Path, temp: Path) -> None:
    put(project, "a.py")
    dead = temp / "testbite-dead"
    put(dead, "owner.lock")
    put(dead, "0/project/a.py")
    os.utime(dead / "owner.lock", (0, 0))
    foreign = put(temp, "testbite-notes/readme.txt")
    alive = Workspace(project)
    os.utime(alive.base / "owner.lock", (0, 0))

    space = Workspace(project)
    space.box(0)
    assert not dead.exists()
    assert foreign.exists(), "same prefix, but not ours"
    assert alive.base.exists(), "its owner still holds the lock"

    space.close()
    alive.close()
    assert [p.name for p in temp.iterdir()] == ["testbite-notes"]


def test_keep_leaves_the_boxes_for_inspection(project: Path) -> None:
    put(project, "a.py")
    space = Workspace(project, keep=True)
    root = space.box(0).root
    space.close()
    assert (root / "a.py").exists()


def test_a_project_that_does_not_fit_is_refused_in_one_sentence(
    project: Path, temp: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    put(project, "a.py", "x" * 1000)
    usage = type("usage", (), {"free": 500})
    monkeypatch.setattr(workspace.shutil, "disk_usage", lambda _: usage)
    with pytest.raises(UserError, match="Point TMPDIR"):
        Workspace(project)
    monkeypatch.setattr(workspace, "_PROJECT_LIMIT", 100)
    with pytest.raises(UserError, match="Use --root"):
        Workspace(project)
    assert list(temp.iterdir()) == []


@pytest.mark.skipif(sys.platform == "win32", reason="needs symbolic links")
def test_symbolic_links_stay_links(project: Path) -> None:
    put(project, "real.txt", "content")
    (project / "relative").symlink_to("real.txt")
    (project / "absolute").symlink_to(project / "real.txt")
    space = Workspace(project)
    root = space.box(0).root
    assert (root / "relative").readlink() == Path("real.txt")
    assert (root / "absolute").readlink() == root / "real.txt"
    space.close()
