"""A summary for a pull request comment or a CI job page."""

from __future__ import annotations

from testbite import report as shared
from testbite.engine import Report
from testbite.model import Result, Status
from testbite.report import count, percent

MARKER = "<!-- testbite -->"
"""Lets the GitHub Action find and update its own comment."""

_SHOWN = 10


def render(report: Report) -> str:
    parts = [MARKER, "### testbite"]
    if report.score is None:
        return "\n\n".join([*parts, f"Nothing to break in {report.scope}."])
    caught, survived = report.having(Status.CAUGHT), report.having(Status.SURVIVED)
    missed = report.having(Status.UNREACHED)
    total = len(caught) + len(survived) + len(missed)
    parts.append(
        f"**Bite score {percent(report.score)}**: the tests noticed {len(caught)} of "
        f"{count(total, 'small breaking change')} to {report.scope}."
    )
    if report.stopped:
        parts.append(f"The run is incomplete ({report.stopped}).")
    if survived:
        parts.append(f"#### {count(len(survived), 'change')} that no test notices")
        ordered = sorted(survived, key=shared.importance)
        parts += [_survivor(result, report) for result in ordered[:_SHOWN]]
        if len(survived) > _SHOWN:
            parts.append(f"And {len(survived) - _SHOWN} more.")
    groups = shared.unrun(report)
    if groups:
        parts.append("#### Lines that no test executes")
        parts.append(_listed([f"`{g.place}` in `{g.function or 'module'}`" for g in groups]))
    toothless = [t for t in report.teeth if t.toothless]
    if toothless:
        parts.append("#### Tests that never failed for any change")
        parts.append(_listed([f"`{t.test}` {shared.passed_for(t)}" for t in toothless]))
    return "\n\n".join(parts)


def _listed(items: list[str]) -> str:
    """GitHub refuses comments that are too long, so nothing here may grow without end."""
    more = [f"and {len(items) - _SHOWN} more"] if len(items) > _SHOWN else []
    return "\n".join(f"- {item}" for item in [*items[:_SHOWN], *more])


def _survivor(result: Result, report: Report) -> str:
    mutant = result.mutant
    diff = shared.diff_of(mutant, report.sources[mutant.path])
    lines = [f"- {line}" for line in diff.removed] + [f"+ {line}" for line in diff.added]
    # A fence longer than any run of backticks inside, or the code could end the block early.
    fence = "```" if "```" not in "\n".join(lines) else "`````"
    return "\n".join(
        [
            "<details>",
            f"<summary><code>{shared.place(mutant)}</code> {shared.gap(mutant)}</summary>",
            "",
            f"{fence}diff",
            *lines,
            fence,
            "",
            f"{shared.witnesses(result)}  ",
            shared.advice(result),
            "",
            "</details>",
        ]
    )
