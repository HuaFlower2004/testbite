"""What the pytest plugin and the unittest runner have in common.

Events go to a file, one JSON object per line and unbuffered, because a mutant can end the process at
any moment. Whatever was running when the file stops is the test that hung or crashed.
"""

from __future__ import annotations

import faulthandler
import json
import os
import sys
import threading
import time


class Session:
    def __init__(self, spec):
        self.spec = spec
        self.selected = None if spec["tests"] is None else set(spec["tests"])
        self.reaching = set(spec["reaching"])
        self.unproven = set(spec["unproven"])
        self.failed = False
        self.recorder = None
        self._file = os.open(spec["events"], os.O_WRONLY | os.O_CREAT | os.O_APPEND)
        self._hang = open(spec["events"] + ".hang", "w")  # noqa: SIM115  # open until exit
        self.allow(spec["startup_limit"])
        self._follow_parent()

    def emit(self, event, **fields):
        fields["e"] = event
        os.write(self._file, (json.dumps(fields) + "\n").encode("utf-8"))

    # Time limits. The watchdog is a C thread, so it also stops loops that never release the GIL.

    def allow(self, seconds):
        faulthandler.dump_traceback_later(seconds, exit=True, file=self._hang)

    def _follow_parent(self):
        """End the process when testbite was killed. Windows does this with a job object."""
        if sys.platform == "win32":
            return
        parent = os.getppid()

        def watch():
            while os.getppid() == parent:
                time.sleep(1)
            os._exit(1)

        threading.Thread(target=watch, daemon=True).start()

    # Tests

    def wants(self, test):
        """Whether to run a selected test now.

        Once a test has failed the verdict on the mutant is known. Tests that have not caught
        anything yet run regardless: this is their chance to show that they can.
        """
        if self.selected is None:
            return True
        if self.failed:
            return test in self.unproven and test in self.reaching
        return True

    def begin(self, test):
        self.emit("start", t=test)
        os.environ["TESTBITE_TEST"] = test
        self.allow(self.spec["limits"].get(test, self.spec["default_limit"]))
        if self.recorder is not None:
            self.recorder.enter(test)

    def end(self, test, outcome, seconds, message=""):
        if self.recorder is not None:
            self.recorder.enter("")
        self.allow(self.spec["startup_limit"])
        os.environ.pop("TESTBITE_TEST", None)
        self.failed = self.failed or outcome == "failed"
        self.emit("end", t=test, o=outcome, d=round(seconds, 4), m=message[-2000:])

    # Coverage

    def trace(self):
        from testbite_trace import Recorder

        if self.spec["trace"]:
            self.recorder = Recorder(self.spec["trace"])
            self.recorder.start()

    def report_lines(self, shared):
        """`shared` maps each test to the contexts of the fixtures that it uses together with others."""
        from testbite_remap import strays
        from testbite_trace import executable_lines

        if self.recorder is not None:
            self.recorder.stop()
            for context, files in self.recorder.lines.items():
                self.emit("lines", c=context, f={k: sorted(v) for k, v in files.items()})
            for test, contexts in shared.items():
                self.emit("shares", t=test, c=contexts)
            for filename, key in self.spec["trace"].items():
                try:
                    reported, statements = executable_lines(filename)
                except (OSError, SyntaxError, ValueError):
                    continue
                self.emit("known", f=key, r=reported, s=statements)
        found = strays(self.spec["original"], self.spec["box"])
        if found:
            self.emit("strays", m=found)

    def close(self):
        faulthandler.cancel_dump_traceback_later()
        self.emit("done")


def load():
    with open(os.environ["TESTBITE_SPEC"], encoding="utf-8") as file:
        return Session(json.load(file))
