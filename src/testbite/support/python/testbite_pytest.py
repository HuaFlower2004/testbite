"""pytest plugin: runs a chosen set of tests, reports each result, and records who runs what."""

from __future__ import annotations

import pytest
from testbite_events import load

session_log = load()


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config):
    session_log.trace()


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config, items):
    selected = session_log.selected
    if selected is not None:
        config.hook.pytest_deselected(items=[i for i in items if i.nodeid not in selected])
        items[:] = [i for i in items if i.nodeid in selected]
        # Tests that execute the changed line go first. The rest only confirm that it survives.
        items.sort(key=lambda item: item.nodeid not in session_log.reaching)
    if session_log.spec["reverse"]:
        items.reverse()
    session_log.emit("collected", n=len(items))


def pytest_collectreport(report):
    if report.failed:
        text = str(report.longrepr or "")
        session_log.emit("broken", t=report.nodeid, m=text[-2000:])
        session_log.failed = True


_reports = {}
_shared = {}


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_protocol(item, nextitem):
    if not session_log.wants(item.nodeid):
        return True
    _reports[item.nodeid] = []
    session_log.begin(item.nodeid, str(getattr(item, "path", None) or item.fspath))
    return None


def pytest_runtest_logreport(report):
    _reports.setdefault(report.nodeid, []).append(report)


@pytest.hookimpl(trylast=True)
def pytest_runtest_logfinish(nodeid, location):
    reports = _reports.pop(nodeid, [])
    failure = next((r for r in reports if r.failed), None)
    # An expected failure says nothing about the code, whichever way it turns out.
    neutral = any(r.skipped or hasattr(r, "wasxfail") for r in reports)
    outcome = "failed" if failure else "skipped" if neutral else "passed"
    message = str(failure.longrepr or "") if failure else ""
    session_log.end(nodeid, outcome, sum(r.duration for r in reports), message)


def _shared_key(definition):
    return "fixture " + str(definition.baseid) + "::" + str(definition.argname)


@pytest.hookimpl(hookwrapper=True)
def pytest_fixture_setup(fixturedef, request):
    """Lines of a module or session fixture count for every test that uses it."""
    recorder = session_log.recorder
    if recorder is None or fixturedef.scope == "function":
        yield
        return
    previous = recorder.enter(_shared_key(fixturedef))
    yield
    recorder.enter(previous)


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    if session_log.recorder is None:
        return
    information = getattr(item, "_fixtureinfo", None)
    used = []
    for definitions in getattr(information, "name2fixturedefs", {}).values():
        used += [_shared_key(d) for d in definitions if d.scope != "function"]
    if used:
        _shared[item.nodeid] = used


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session, exitstatus):
    session_log.report_lines(_shared)


def pytest_unconfigure(config):
    session_log.close()
