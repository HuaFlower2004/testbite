"""Turns the results of `study.py` into the tables of `evidence/README.md`.

    uv run python evidence/summarize.py

Reads `evidence/suites` and rewrites what stands between the two `study` marks in the README.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from statistics import mean

HERE = Path(__file__).parent
README = HERE / "README.md"
STAGES = {
    "plain": "Asked for a test suite",
    "careful": "Asked for a suite that fails when somebody introduces a bug",
    "again": "The first suite, improved without a report",
    "report": "The first suite, improved with the report of testbite",
}


def load() -> dict[str, dict[str, dict[str, dict]]]:
    """model -> module -> stage -> what was measured"""
    found: dict[str, dict[str, dict[str, dict]]] = {}
    for model in sorted(p for p in (HERE / "suites").iterdir() if p.is_dir()):
        found[model.name] = {
            module.name: {
                stage: json.loads((module / f"{stage}.json").read_text(encoding="utf-8"))
                for stage in STAGES
                if (module / f"{stage}.json").exists()
            }
            for module in sorted(model.iterdir())
        }
    return found


def totals(results: list[dict]) -> str:
    counts = [result["counts"] for result in results]
    caught = sum(c["caught"] for c in counts)
    missed = sum(c["survived"] + c["unreached"] for c in counts)
    return f"{caught} of {caught + missed}"


def overview(study: dict) -> list[str]:
    """One line per model and stage, over the modules for which all four suites exist."""
    lines = ["| Model | Suite | Tests | Line coverage | Bite score | Mutants caught |"]
    lines += ["| --- | --- | --- | --- | --- | --- |"]
    for model, modules in study.items():
        complete = [stages for stages in modules.values() if len(stages) == len(STAGES)]
        for stage, title in STAGES.items():
            results = [stages[stage] for stages in complete]
            lines.append(
                f"| {model} | {title} | {sum(r['tests'] for r in results)} "
                f"| {mean(r['coverage'] for r in results):.1f}% "
                f"| {mean(r['score'] for r in results):.1%} | {totals(results)} |"
            )
        lines.append(f"| {model} | *modules with all four suites* | | | | {len(complete)} |")
    return lines


def details(study: dict) -> list[str]:
    lines = ["| Module | Model | Tests | Coverage | Bite | careful | again | report |"]
    lines += ["| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for module in sorted({module for modules in study.values() for module in modules}):
        for model, modules in study.items():
            stages = modules.get(module, {})
            first = stages.get("plain")
            cells = [f"{first['tests']}", f"{first['coverage']}%"] if first else ["", ""]
            cells += [
                f"{stages[stage]['score']:.0%}" if stage in stages else "never passed"
                for stage in STAGES
            ]
            lines.append(f"| `{module}.py` | {model} | {' | '.join(cells)} |")
    return lines


def survivors(study: dict) -> list[str]:
    """What the hints at the survivors of the first suites were worth."""
    lines = [
        "| Model | Survivors | With a counterexample | Maybe equivalent | Of these, caught later |"
    ]
    lines += ["| --- | --- | --- | --- | --- |"]
    for model, modules in study.items():
        found, proven, doubtful, wrong = 0, 0, 0, 0
        for stages in modules.values():
            if "plain" not in stages:
                continue
            later = [
                {s["id"] for s in stages[stage]["survivors"]}
                for stage in ("again", "report")
                if stage in stages
            ]
            for survivor in stages["plain"]["survivors"]:
                found += 1
                proven += survivor["counterexample"]
                doubtful += survivor["may_be_equivalent"]
                caught = any(survivor["id"] not in open_ones for open_ones in later)
                wrong += survivor["may_be_equivalent"] and caught
        lines.append(f"| {model} | {found} | {proven} | {doubtful} | {wrong} |")
    return lines


def main() -> None:
    study = load()
    blocks = [overview(study), details(study), survivors(study)]
    text = "\n\n".join("\n".join(block) for block in blocks)
    old = README.read_text(encoding="utf-8")
    new = re.sub(
        r"(<!-- study -->\n).*?(\n<!-- /study -->)",
        lambda match: match[1] + text + match[2],
        old,
        flags=re.DOTALL,
    )
    README.write_text(new, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
