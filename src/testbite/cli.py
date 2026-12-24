"""The command line. Heavy modules are imported once it is clear that there is something to run."""

from __future__ import annotations

import argparse
import re
import signal
import sys
from pathlib import Path
from typing import TextIO

from testbite import __version__

_DESCRIPTION = """\
Breaks your code on purpose, one small change at a time, and shows which changes no test notices.

Without a path it looks at the lines that differ from the main branch, committed or not. When only
tests changed, it breaks the code that those tests call."""

_EPILOG = """\
examples:
  testbite                                  the lines you changed
  testbite src/pricing.py                   one file, judged by the whole suite
  testbite tests/test_pricing.py            what these tests notice of the code they call
  testbite --all --budget 5m                everything, most informative mutants first
  testbite --agent                          compact output for a coding agent
  testbite -- -k "not slow"                 extra arguments for the test runner
  testbite init --claude                    teach Claude Code to check its own tests

exit status: 0 finished, 1 score below --fail-under, 2 could not run, 130 interrupted

Tests run in temporary copies. The working tree is never written to."""


def main(arguments: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if arguments is None else arguments
    _use_utf8(sys.stdout)
    _use_utf8(sys.stderr)
    if arguments[:1] == ["init"]:
        from testbite.install import main as install

        return install(arguments[1:])
    if arguments[:1] == ["hook"]:
        from testbite.hook import main as hook

        return hook(arguments[1:])
    options = _parser().parse_args(_before_separator(arguments))
    options.extra = _after_separator(arguments)
    # `kill` should clean up like Ctrl-C does.
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
    try:
        return _run(options)
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130


def _run(options: argparse.Namespace) -> int:
    from testbite.engine import Engine, Observer, Options
    from testbite.model import UserError
    from testbite.report.terminal import Terminal

    only = frozenset(filter(None, (options.only or "").split(",")))
    limit = (10 if options.agent else 20) if options.max is None else options.max or sys.maxsize
    terminal = Terminal(sys.stdout, limit=limit, tests_first=options.tests)
    quiet = options.agent or options.json == "-"
    engine = Engine(
        Options(
            start=Path.cwd(),
            paths=tuple(options.paths),
            base=options.base,
            everything=options.all,
            root=options.root,
            command=options.cmd,
            python=options.python,
            budget=options.budget,
            workers=options.workers,
            memory=options.memory,
            only=only,
            every_test=options.tests,
            probe=options.probe,
            keep=options.keep,
            extra=tuple(options.extra),
        ),
        Observer() if quiet else terminal,
    )
    try:
        report = engine.run()
    except UserError as error:
        print(f"testbite: {error}", file=sys.stderr)
        return 2
    if not quiet:
        terminal.finish(report)
    _write_reports(options, report, limit)
    if report.stopped == "interrupted":
        return 130
    if options.fail_under is None or report.score is None:
        return 0
    return 1 if report.score * 100 < options.fail_under else 0


def _write_reports(options: argparse.Namespace, report, limit: int) -> None:
    if options.agent:
        from testbite.report.agent import render as render_agent

        print(render_agent(report, limit=limit))
    if options.json:
        from testbite.report.data import render as render_json

        _write(options.json, render_json(report))
    if options.markdown:
        from testbite.report.markdown import render as render_markdown

        _write(options.markdown, render_markdown(report))


def _write(target: str, text: str) -> None:
    if target == "-":
        print(text)
    else:
        Path(target).write_text(text + "\n", encoding="utf-8", newline="\n")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="testbite",
        usage="testbite [PATH ...] [options] [-- TEST RUNNER ARGUMENTS]",
        description=_DESCRIPTION,
        epilog=_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        add_help=False,
    )
    what = parser.add_argument_group("what to break")
    what.add_argument("paths", nargs="*", metavar="PATH", help="source files, tests or folders")
    what.add_argument("--base", metavar="REF", help="compare with this commit or branch")
    what.add_argument("--all", action="store_true", help="all source files below this folder")
    what.add_argument("--only", metavar="IDS", help="repeat these mutants of an earlier report")

    how = parser.add_argument_group("how to run")
    how.add_argument("--budget", type=_seconds, metavar="TIME", help="stop after e.g. 90s or 5m")
    how.add_argument("--workers", type=_positive, metavar="N", help="tests to run in parallel")
    how.add_argument("--memory", type=_bytes, metavar="SIZE", help="most memory for one test run")
    how.add_argument("--cmd", metavar="COMMAND", help="any test command, judged by its exit status")
    how.add_argument("--python", metavar="PATH", help="interpreter that has the dependencies")
    how.add_argument("--root", metavar="DIR", help="folder to copy, by default the repository")
    how.add_argument(
        "--no-probe",
        dest="probe",
        action="store_false",
        help="do not call functions to find an input that shows the difference (Python)",
    )
    how.add_argument("--keep", action="store_true", help="keep the temporary copies")

    show = parser.add_argument_group("what to show")
    show.add_argument("--tests", action="store_true", help="first the tests that notice nothing")
    show.add_argument("--agent", action="store_true", help="compact, stable output for agents")
    show.add_argument("--json", metavar="FILE", help='write all results as JSON, "-" for stdout')
    show.add_argument("--markdown", metavar="FILE", help="write a summary for a pull request")
    show.add_argument("--max", type=int, metavar="N", help="survivors to show, 0 for all of them")
    show.add_argument(
        "--fail-under", type=float, metavar="SCORE", help="exit with 1 below this score (0 to 100)"
    )
    show.add_argument("--version", action="version", version=f"testbite {__version__}")
    show.add_argument("-h", "--help", action="help", help="show this text")
    return parser


def _before_separator(arguments: list[str]) -> list[str]:
    return arguments[: arguments.index("--")] if "--" in arguments else arguments


def _after_separator(arguments: list[str]) -> list[str]:
    return arguments[arguments.index("--") + 1 :] if "--" in arguments else []


def _seconds(text: str) -> float:
    match = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m(?:in)?)?(?:(\d+)s?)?", text)
    if not match or not text:
        raise argparse.ArgumentTypeError(f"{text!r} is not a duration such as 90s, 5m or 1h30m")
    hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return hours * 3600 + minutes * 60 + seconds


def _bytes(text: str) -> int:
    match = re.fullmatch(r"(\d+(?:\.\d+)?)([MG])B?", text.upper())
    if not match or not float(match.group(1)):
        raise argparse.ArgumentTypeError(f"{text!r} is not an amount of memory such as 500M or 4G")
    return round(float(match.group(1)) * {"M": 10**6, "G": 10**9}[match.group(2)])


def _positive(text: str) -> int:
    if not text.isdigit() or int(text) < 1:
        raise argparse.ArgumentTypeError(f"{text!r} is not a positive number")
    return int(text)


def _use_utf8(stream: TextIO) -> None:
    """On Windows, Python writes to pipes in a legacy code page that agents and CI cannot read."""
    if not stream.isatty() and hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")
