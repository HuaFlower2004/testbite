"""Imported by every Python process of a test run, including those that the tests start."""

import json
import os
import sys


def _start():
    spec_file = os.environ.get("TESTBITE_SPEC")
    if not spec_file:
        return
    try:
        with open(spec_file, encoding="utf-8") as file:
            spec = json.load(file)
    except (OSError, ValueError):
        return  # a leftover of an earlier run
    from testbite_remap import remap

    remap(spec["original"], spec["box"])
    test = os.environ.get("TESTBITE_TEST")
    if test and spec["trace"]:
        from testbite_trace import Recorder

        recorder = Recorder(spec["trace"], spec["box"])
        recorder.context = test
        name = spec["events"] + "." + str(os.getpid()) + ".lines"
        recorder.stream = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_APPEND)
        recorder.start()


def _run_the_one_we_hide():
    here = os.path.dirname(os.path.abspath(__file__))
    for entry in sys.path:
        candidate = os.path.join(entry, "sitecustomize.py")
        if os.path.abspath(entry or ".") != here and os.path.isfile(candidate):
            with open(candidate, "rb") as file:
                code = compile(file.read(), candidate, "exec")
            exec(code, {"__name__": "sitecustomize", "__file__": candidate})
            return


_start()
_run_the_one_we_hide()
