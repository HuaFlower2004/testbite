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
    """Collects executed lines per context. A context is a test, a shared fixture or "" for imports."""

    def __init__(self, targets, on_call=None):
        self.targets = targets
        """Maps a normalized file name to its key in the report. None traces every file."""
        self.on_call = on_call
        self.context = ""
        self.lines = {}
        self.stream = None
        """When set, every new line is written at once: a forked child never reaches an exit hook."""
        self._keys = {}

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
                os.write(self.stream, f"{key}\t{line}\t{self.context}\n".encode("utf-8"))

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
        if self.key_for(code.co_filename) is None:
            return sys.monitoring.DISABLE
        sys.monitoring.set_local_events(_TOOL, code, sys.monitoring.events.LINE)
        if self.on_call is not None and self.on_call(code, sys._getframe(1)):
            return None  # wants to see more calls of this function
        return sys.monitoring.DISABLE

    def _on_line(self, code, line):
        self.record(self.key_for(code.co_filename), line)
        return sys.monitoring.DISABLE

    # Older versions: a trace function that ignores everything outside the traced files.

    def _trace(self, frame, _event, _argument):
        key = self.key_for(frame.f_code.co_filename)
        if key is None:
            return None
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
        is_text = isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
        if isinstance(node, ast.stmt) and not is_text:
            if not isinstance(node, (ast.Global, ast.Nonlocal)):
                statements.add(node.lineno)
    return sorted(reported), sorted(statements & reported)
