"""A loop that never ends may allocate without end as well. The machine has to survive that."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from helpers import bite, find, write

from testbite.model import Status, UserError
from testbite.runners.base import Allowance

# Turned into `count += 1`, the loops below take a few hundred megabytes a second. They keep only
# the last blocks, so that without a limit nothing worse happens than a timeout and a failing test.

PYTHON = {
    "app.py": """
        import time

        kept = [None] * 200

        def fill(count):
            done = 0
            while count > 0:
                kept[done % 200] = b"x" * 5_000_000
                time.sleep(0.01)
                done += 1
                count -= 1
            return done
    """,
    "test_app.py": """
        from app import fill

        def test_nothing():
            assert fill(0) == 0

        def test_two():
            assert fill(2) == 2

        def test_one():
            assert fill(1) == 1
    """,
}
NODE = {
    "package.json": '{"type": "module", "scripts": {"test": "node --test"}}',
    "app.js": """
        const pause = new Int32Array(new SharedArrayBuffer(4));
        const kept = [];

        export function fill(count) {
          let done = 0;
          while (count > 0) {
            kept[done % 200] = Buffer.alloc(5_000_000, 1);
            Atomics.wait(pause, 0, 0, 10);
            done += 1;
            count -= 1;
          }
          return done;
        }
    """,
    "app.test.js": """
        import assert from "node:assert";
        import { test } from "node:test";
        import { fill } from "./app.js";

        test("two", () => {
          assert.equal(fill(2), 2);
        });
    """,
}
GO = {
    "go.mod": "module example.com/x\n\ngo 1.21\n",
    "app.go": """
        package x

        import (
        \t"bytes"
        \t"time"
        )

        var kept [100][]byte

        func Fill(count int) int {
        \tdone := 0
        \tfor count > 0 {
        \t\tkept[done%100] = bytes.Repeat([]byte("x"), 20_000_000)
        \t\ttime.Sleep(10 * time.Millisecond)
        \t\tdone += 1
        \t\tcount -= 1
        \t}
        \treturn done
        }
    """,
    "app_test.go": """
        package x

        import "testing"

        func TestTwo(t *testing.T) {
        \tif Fill(2) != 2 {
        \t\tt.Fail()
        \t}
        }
    """,
}


def test_a_changed_loop_that_eats_memory_is_stopped(tmp_path: Path) -> None:
    report = bite(write(tmp_path, PYTHON), "app.py", memory=400_000_000, every_test=True)
    result = find(report, 11, "arithmetic")
    assert (result.status, result.detail) == (Status.CAUGHT, "memory")
    # Both got their turn, although the first one ended the run.
    assert set(result.failed) == {"test_app.py::test_two", "test_app.py::test_one"}


def test_the_same_with_a_command(tmp_path: Path) -> None:
    root, command = write(tmp_path, PYTHON), f'"{sys.executable}" -m pytest -q'
    report = bite(root, "app.py", memory=400_000_000, command=command)
    assert find(report, 11, "arithmetic").detail == "memory"


@pytest.mark.node
def test_the_same_with_node(tmp_path: Path) -> None:
    report = bite(write(tmp_path, NODE), "app.js", memory=600_000_000)
    result = find(report, 10, "arithmetic")
    assert (result.detail, result.failed) == ("memory", ("app.test.js::two",))


@pytest.mark.go
def test_the_same_with_go(tmp_path: Path) -> None:
    # The compiler needs some of it as well.
    report = bite(write(tmp_path, GO), "app.go", memory=1_500_000_000)
    assert find(report, 16, "arithmetic").detail == "memory"


def test_a_suite_that_eats_memory_by_itself_is_refused(tmp_path: Path) -> None:
    greedy = """
        import time

        def test_greedy():
            data = []
            for _ in range(200):
                data.append(b"x" * 5_000_000)
                time.sleep(0.01)
    """
    root = write(tmp_path, {**PYTHON, "test_app.py": greedy})
    with pytest.raises(UserError) as refusal:
        bite(root, "app.py", memory=400_000_000)
    assert "GB of memory and were stopped in test_app.py::test_greedy." in str(refusal.value)
    assert "allow more with --memory" in str(refusal.value)


def test_the_limit_follows_what_the_tests_need(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("testbite.runners.base.free_memory", lambda: 12_000_000_000)
    allowance = Allowance()
    assert allowance.limit == 6_000_000_000  # half of what is free, while nothing is known
    allowance.learn(100_000_000)
    assert allowance.limit == 2_000_000_000
    allowance.learn(1_500_000_000)
    assert allowance.limit == 3_000_000_000
    allowance.learn(200_000_000)  # a second command that needs less
    assert allowance.limit == 3_000_000_000


def test_a_busy_machine_still_allows_a_normal_suite(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("testbite.runners.base.free_memory", lambda: 0)
    assert Allowance().limit == 2_000_000_000


def test_the_limit_of_the_user_is_the_limit() -> None:
    allowance = Allowance(500_000_000)
    allowance.learn(1_000_000_000)
    assert allowance.limit == 500_000_000
