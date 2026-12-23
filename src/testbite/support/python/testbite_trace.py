"""Records which test executes which line. Runs inside the project's own interpreter, 3.8 or newer.

Coverage tools are not used because they may be missing there, and because they need one run per
question while this answers "which tests reach line 42" in a single pass.
"""

from __future__ import annotations

import os
import sys
import threading

HAS_MONITORING = sys.version_info >= (3, 12)
_TOOL = 4  # 0, 1, 2 and 5 are reserved for debuggers, coverage, profilers and optimizers


class Recorder:
    """Collects executed lines per context: a test, a shared fixture, or "" for imports."""

    def __init__(self, targets, box, test_files=()):
        self.targets = targets
        """Maps the normalized names of source files to their keys in the report."""
        self.box = normalize(box) + os.sep
        self.test_files = {normalize(os.path.join(box, name)) for name in test_files}
        self.on_call = None
        self.context = ""
        self.lines = {}
        self.calls = {}
        """Per context, the functions that test code called itself, as (key, first line)."""
        self.stream = None
        """When set, each new line is written at once: a forked child never runs exit hooks."""
        self._keys = {}
        self._kinds = {}

    def key_for(self, filename):
        """The report key of a code object's file, or None when it is not traced."""
        try:
            return self._keys[filename]
        except KeyError:
            key = self._keys[filename] = self.targets.get(normalize(filename))
            return key

    def enter(self, context):
        """Start a context and return the one it interrupts."""
        previous, self.context = self.context, context
        if HAS_MONITORING:
            sys.monitoring.restart_events()
        return previous

    def record(self, key, line):
        seen = self.lines.setdefault(self.context, {}).setdefault(key, set())
        if line not in seen:
            seen.add(line)
            if self.stream is not None:
                os.write(self.stream, f"{key}\t{line}\t{self.context}\n".encode())

    def record_call(self, key, frame):
        """Note a call that comes straight from a test. True when there is no more to learn."""
        known = self.calls.setdefault(self.context, set())
        function = key, frame.f_code.co_firstlineno
        if function in known or frame.f_code.co_name == "<module>":
            return True
        caller = frame.f_back
        while caller is not None:
            kind = self._kind_of(caller.f_code.co_filename)
            if kind == "source":
                return False  # but the next call may be direct
            if kind == "test":
                known.add(function)
                return True
            caller = caller.f_back  # a library in between, such as an event loop or a test client
        return False

    def _kind_of(self, filename):
        if filename not in self._kinds:
            path = normalize(filename)
            inside = "source" if path.startswith(self.box) else "library"
            self._kinds[filename] = "test" if path in self.test_files else inside
        return self._kinds[filename]

    def start(self):
        if HAS_MONITORING:
            self._start_monitoring()
        else:
            threading.settrace(self._trace)
            sys.settrace(self._trace)

    def stop(self):
        if HAS_MONITORING:
            sys.monitoring.set_events(_TOOL, 0)
            sys.monitoring.free_tool_id(_TOOL)
        else:
            sys.settrace(None)
            threading.settrace(None)

    # Python 3.12 and newer: each line reports once per context, then costs nothing.

    def _start_monitoring(self):
        monitoring = sys.monitoring
        events = monitoring.events
        monitoring.use_tool_id(_TOOL, "testbite")
        monitoring.register_callback(_TOOL, events.PY_START, self._on_start)
        monitoring.register_callback(_TOOL, events.LINE, self._on_line)
        monitoring.set_events(_TOOL, events.PY_START)

    def _on_start(self, code, _offset):
        key = self.key_for(code.co_filename)
        if key is None:
            return sys.monitoring.DISABLE
        sys.monitoring.set_local_events(_TOOL, code, sys.monitoring.events.LINE)
        frame = sys._getframe(1)
        done = self.record_call(key, frame)
        if self.on_call is not None and not self.on_call(code, frame):
            done = False
        return sys.monitoring.DISABLE if done else None

    def _on_line(self, code, line):
        self.record(self.key_for(code.co_filename), line)
        return sys.monitoring.DISABLE

    # Older versions: a trace function that ignores everything outside the traced files.

    def _trace(self, frame, _event, _argument):
        key = self.key_for(frame.f_code.co_filename)
        if key is None:
            return None
        self.record_call(key, frame)
        if self.on_call is not None:
            self.on_call(frame.f_code, frame)

        def local(frame, event, _argument):
            if event == "line":
                self.record(key, frame.f_lineno)
            return local

        return local


def normalize(filename):
    return os.path.normcase(os.path.realpath(filename))


def executable_lines(filename):
    """(lines the interpreter can report, first lines of statements) of one source file."""
    import ast

    with open(filename, "rb") as file:
        source = file.read()
    reported, pending = set(), [compile(source, filename, "exec", dont_inherit=True)]
    while pending:
        code = pending.pop()
        pending.extend(c for c in code.co_consts if hasattr(c, "co_code"))
        if hasattr(code, "co_lines"):
            reported.update(line for _, _, line in code.co_lines() if line)
        else:
            import dis

            reported.update(line for _, line in dis.findlinestarts(code) if line)
    statements = set()
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.stmt) or isinstance(node, (ast.Global, ast.Nonlocal)):
            continue
        if not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)):
            statements.add(node.lineno)
    return sorted(reported), sorted(statements & reported)
