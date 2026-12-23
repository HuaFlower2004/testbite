"""Runs unittest suites with the same protocol as the pytest plugin, for projects without pytest."""

from __future__ import annotations

import inspect
import sys
import time
import traceback
import unittest

from testbite_events import load

session_log = load()


def flatten(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from flatten(test)
        elif test is not None:
            yield test


class Result(unittest.TestResult):
    def startTest(self, test):
        super().startTest(test)
        self._outcome, self._message, self._started = "passed", "", time.perf_counter()
        session_log.begin(test.id(), source_file(test), first_line(test))

    def stopTest(self, test):
        super().stopTest(test)
        seconds = time.perf_counter() - self._started
        session_log.end(test.id(), self._outcome, seconds, self._message)

    def _fail(self, test, error):
        self._outcome = "failed"
        self._message = "".join(traceback.format_exception(*error))
        if not isinstance(test, unittest.TestCase):  # setUpClass or setUpModule failed
            session_log.emit("broken", t=str(test), m=self._message[-2000:])
            session_log.failed = True

    def addError(self, test, err):
        super().addError(test, err)
        self._fail(test, err)

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._fail(test, err)

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self._fail(test, err)

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self._outcome = "skipped"

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self._outcome = "skipped"

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self._outcome = "skipped"


class Suite(unittest.TestSuite):
    """A flat suite. The class and module fixtures of `TestSuite` do the rest."""

    def run(self, result, debug=False):
        for test in self:
            if not session_log.wants(test.id()):
                continue
            self._tearDownPreviousClass(test, result)
            self._handleModuleFixture(test, result)
            self._handleClassSetUp(test, result)
            result._previousTestClass = test.__class__
            failed = getattr(test.__class__, "_classSetupFailed", False)
            if not failed and not getattr(result, "_moduleSetUpFailed", False):
                test(result)
        self._tearDownPreviousClass(None, result)
        self._handleModuleTearDown(result)
        return result

    def _handleClassSetUp(self, test, result):
        recorder = session_log.recorder
        if recorder is None:
            super()._handleClassSetUp(test, result)
            return
        previous = recorder.enter(shared_key(test))
        super()._handleClassSetUp(test, result)
        recorder.enter(previous)


def shared_key(test):
    return "class " + unittest.util.strclass(test.__class__)


def first_line(test):
    method = inspect.unwrap(getattr(type(test), test._testMethodName, None))
    return getattr(getattr(method, "__code__", None), "co_firstlineno", 0)


def source_file(test):
    return getattr(sys.modules.get(type(test).__module__), "__file__", None) or ""


def main():
    session_log.trace()
    tests = list(flatten(unittest.TestLoader().discover(sys.argv[1], pattern="test*.py")))
    for test in tests:
        if type(test).__name__ == "_FailedTest":
            try:
                getattr(test, test._testMethodName)()
            except Exception:
                session_log.emit("broken", t=test.id(), m=traceback.format_exc()[-2000:])
                session_log.failed = True
    tests = [t for t in tests if type(t).__name__ != "_FailedTest"]
    if session_log.spec["only"]:
        only = set(session_log.spec["only"])
        tests = [t for t in tests if session_log.relative(source_file(t)) in only]
    if session_log.selected is not None:
        tests = [t for t in tests if t.id() in session_log.selected]
        position = {test: i for i, test in enumerate(session_log.spec["tests"])}
        tests.sort(key=lambda t: position[t.id()])
    if session_log.spec["reverse"]:
        tests.reverse()
    session_log.emit("collected", n=len(tests))
    Suite(tests).run(Result())
    session_log.report_lines({t.id(): [shared_key(t)] for t in tests})
    session_log.close()


if __name__ == "__main__":
    main()
