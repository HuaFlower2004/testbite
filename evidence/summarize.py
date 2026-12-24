"""Turns the raw results in this folder into the tables of the READMEs.

    uv run python evidence/summarize.py

Rewrites what stands between marks such as `<!-- study -->` and `<!-- /study -->`. A test compares
the tables with the results, so nobody has to remember to run this.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Sequence
from pathlib import Path
from statistics import mean

HERE = Path(__file__).parent
ROOT = HERE.parent
STAGES = ("plain", "careful", "again", "report")
ENGLISH = {
    "plain": "asked for a test suite",
    "careful": "asked for a suite that fails when somebody introduces a bug",
    "again": "the first suite, improved without a report",
    "report": "the first suite, improved with the report of testbite",
    "study": ("Written by", "Suite", "Tests", "Line coverage", "Bite score", "Changes caught"),
    "caught": "{} of {}",
    "speed": ("Project", "Commit", "Tests", "Own test run", "Changes", "Not noticed", "testbite"),
    "compare": ("Tool", "Changes", "Survivors", "Visible to a caller", "Time"),
    "seconds": "{} s",
    "minutes": "{} min {} s",
}
CHINESE = {
    "plain": "只说“写一套测试”",
    "careful": "还说明“以后有人改出 bug，测试要能失败”",
    "again": "把第一套测试改进一遍，不给报告",
    "report": "把第一套测试改进一遍，附上 testbite 的报告",
    "study": ("谁写的", "怎么要求的", "测试数", "行覆盖率", "咬合分", "发现的改动"),
    "caught": "{} / {}",
    "speed": ("项目", "提交", "测试数", "项目自己跑一遍", "改动数", "没被发现", "testbite 用时"),
    "compare": ("工具", "改动数", "没被发现", "其中调用者看得出来的", "用时"),
    "seconds": "{} 秒",
    "minutes": "{} 分 {} 秒",
}


def table(head: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    lines = [head, ["---"] * len(head), *rows]
    return "\n".join("| " + " | ".join(str(cell) for cell in line) + " |" for line in lines)


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# Tests written by models


def load_study() -> dict[str, dict[str, dict[str, dict]]]:
    """model -> module -> stage -> what was measured"""
    return {
        model.name: {
            module.name: {
                stage: read(module / f"{stage}.json")
                for stage in STAGES
                if (module / f"{stage}.json").exists()
            }
            for module in sorted(model.iterdir())
        }
        for model in sorted(p for p in (HERE / "suites").iterdir() if p.is_dir())
    }


def overview(study: dict, text: dict) -> str:
    """One line per model and stage, over the modules for which all four suites exist."""
    rows = []
    for model, modules in study.items():
        complete = [stages for stages in modules.values() if len(stages) == len(STAGES)]
        for stage in STAGES:
            results = [stages[stage] for stages in complete]
            caught = sum(r["counts"]["caught"] for r in results)
            missed = sum(r["counts"]["survived"] + r["counts"]["unreached"] for r in results)
            rows.append(
                (
                    model.capitalize(),
                    text[stage],
                    sum(r["tests"] for r in results),
                    f"{mean(r['coverage'] for r in results):.1f}%",
                    f"{mean(r['score'] for r in results):.1%}",
                    text["caught"].format(caught, caught + missed),
                )
            )
    return table(text["study"], rows)


def details(study: dict) -> str:
    rows = []
    for module in sorted({module for modules in study.values() for module in modules}):
        for model, modules in study.items():
            stages = modules[module]
            first = stages["plain"]
            scores = [
                f"{stages[stage]['score']:.0%}" if stage in stages else "never passed"
                for stage in STAGES
            ]
            rows.append((f"`{module}.py`", model, first["tests"], f"{first['coverage']}%", *scores))
    return table(("Module", "Model", "Tests", "Coverage", *STAGES), rows)


def survivors(study: dict) -> str:
    """What the hints at the survivors of the first suites were worth."""
    rows = []
    for model, modules in study.items():
        found = [
            (survivor, stages)
            for stages in modules.values()
            for survivor in stages["plain"]["survivors"]
        ]
        doubtful = [(s, stages) for s, stages in found if s["may_be_equivalent"]]
        later = [
            survivor
            for survivor, stages in doubtful
            if any(
                survivor["id"] not in {s["id"] for s in stages[stage]["survivors"]}
                for stage in ("again", "report")
                if stage in stages
            )
        ]
        proven = sum(survivor["counterexample"] for survivor, _ in found)
        rows.append((model, len(found), proven, len(doubtful), len(later)))
    head = (
        "Model",
        "Survivors",
        "With a counterexample",
        "Maybe equivalent",
        "Of these, caught later",
    )
    return table(head, rows)


# The same file with four tools


def comparison(results: dict, text: dict) -> str:
    rows = []
    for tool, result in results.items():
        survived = [m for m in result["mutants"] if m["status"] == "survived"]
        visible = sum(bool(m["example"]) for m in survived)
        minutes, seconds = divmod(result["seconds"], 60)
        time = (
            text["minutes"].format(minutes, seconds) if minutes else text["seconds"].format(seconds)
        )
        name = f"{tool} {result['version']}"
        rows.append((name, len(result["mutants"]), len(survived), visible, time))
    return table(text["compare"], rows)


def gaps(results: dict) -> str:
    places: dict[int, dict[str, str]] = {}
    for tool, result in results.items():
        for mutant in result["mutants"]:
            if mutant.get("example"):
                places.setdefault(mutant["line"], {}).setdefault(tool, mutant["example"])
    rows = [
        (line, ", ".join(tools), next(iter(tools.values())))
        for line, tools in sorted(places.items())
    ]
    return table(("Line", "Found by", "For example"), rows)


# Time for a commit of a real project


def speed(rows: list[dict], text: dict) -> str:
    return table(
        text["speed"],
        [
            (
                f"{row['project']} ({row['language']})",
                f"[{row['commit']}]({row['url']}/commit/{row['commit']})",
                row["tests"],
                text["seconds"].format(row["plain_seconds"]),
                row["changes"],
                row["survived"] + row["unreached"],
                text["seconds"].format(row["seconds"]),
            )
            for row in rows
        ],
    )


def render() -> dict[Path, str]:
    """The files with tables, as they should be."""
    study = load_study()
    compared = read(HERE / "compare" / "results.json")
    measured = read(HERE / "speed.json")["rows"]
    found = {}
    for path, text in (
        (ROOT / "README.md", ENGLISH),
        (ROOT / "README.zh-CN.md", CHINESE),
        (HERE / "README.md", ENGLISH),
    ):
        tables = {
            "study": overview(study, text),
            "details": details(study),
            "survivors": survivors(study),
            "comparison": comparison(compared, text),
            "gaps": gaps(compared),
            "speed": speed(measured, text),
        }
        found[path] = path.read_text(encoding="utf-8")
        for name, rows in tables.items():
            marks = rf"(<!-- {name} -->\n).*?(\n<!-- /{name} -->)"
            found[path] = re.sub(
                marks, lambda m, rows=rows: f"{m[1]}\n{rows}\n{m[2]}", found[path], flags=re.DOTALL
            )
    return found


if __name__ == "__main__":
    for path, text in render().items():
        path.write_text(text, encoding="utf-8", newline="\n")
