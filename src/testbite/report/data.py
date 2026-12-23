"""The complete results as JSON, for programs."""

from __future__ import annotations

import json

from testbite import __version__
from testbite import report as shared
from testbite.engine import Report, Suite
from testbite.model import Result, Status

SCHEMA = 1


def render(report: Report) -> str:
    return json.dumps(as_dict(report), indent=2, ensure_ascii=False)


def as_dict(report: Report) -> dict:
    return {
        "schema": SCHEMA,
        "version": __version__,
        "scope": report.scope,
        "seconds": round(report.seconds, 2),
        "stopped": report.stopped or None,
        "score": None if report.score is None else round(report.score, 4),
        "counts": {status.value: len(report.having(status)) for status in Status},
        "notices": report.notices,
        "suites": [_suite(suite, report) for suite in report.suites],
    }


def _suite(suite: Suite, report: Report) -> dict:
    ordered = sorted(suite.results, key=lambda r: (r.mutant.path, r.mutant.start, r.mutant.id))
    return {
        "runner": suite.runner,
        "folder": suite.workdir,
        "tests": suite.tests,
        "seconds": round(suite.seconds, 2),
        "lines_of_code": {"executed": suite.executed, "in_scope": suite.lines},
        "mutants": [_mutant(result, report) for result in ordered],
        "tests_judged": [
            {
                "test": teeth.test,
                "ran": teeth.reached,
                "caught": teeth.caught,
                "toothless": teeth.toothless,
            }
            for teeth in suite.teeth
            if teeth.judged and teeth.reached
        ],
        "idle_tests": suite.idle_tests,
    }


def _mutant(result: Result, report: Report) -> dict:
    mutant = result.mutant
    diff = shared.diff_of(mutant, report.sources[mutant.path])
    found = {
        "id": mutant.id,
        "status": result.status.value,
        "path": mutant.path,
        "line": mutant.line,
        "function": mutant.function or None,
        "operator": mutant.operator,
        "removed": list(diff.removed),
        "added": list(diff.added),
        "seconds": round(result.seconds, 2),
        "tests": list(result.reaching),
        "failed": list(result.failed),
        "detail": result.detail or None,
    }
    if result.status in (Status.SURVIVED, Status.UNREACHED):
        found["gap"] = shared.gap(mutant)
        found["advice"] = shared.advice(result)
    if result.witness is not None:
        found["witness"] = {
            "call": result.witness.call,
            "original": result.witness.original,
            "changed": result.witness.changed,
            "from_tests": result.witness.from_tests,
        }
    if result.swallowed:
        found["may_be_equivalent"] = True
        found["swallowed_differences"] = result.swallowed
    return found
