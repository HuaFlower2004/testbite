"""Decides whether a function may be called with made-up arguments.

Two safeguards that do not depend on each other. A function qualifies only when everything it refers
to is visibly harmless: plain data, a computing part of the standard library, or project code for
which the same holds. And while it runs, an audit hook refuses to write files, start processes or
open connections.
"""

from __future__ import annotations

import builtins
import dis
import inspect
import logging
import os
import re
import sys
import types

from testbite_values import NotPlain, source_of

_MODULES = frozenset(
    "abc ast base64 binascii bisect calendar cmath collections collections.abc colorsys "
    "contextlib copy csv dataclasses datetime decimal difflib enum fractions functools hashlib "
    "heapq html itertools json keyword logging math ntpath numbers operator posixpath re reprlib "
    "statistics string struct textwrap types typing typing_extensions unicodedata urllib.parse "
    "warnings zlib _bisect _collections _collections_abc _csv _datetime _decimal _functools "
    "_heapq _json _operator _pydatetime _pydecimal _struct builtins".split()
)
_BUILTINS = frozenset(vars(builtins)) - {"open", "input", "exec", "eval", "compile", "__import__"}
_REFUSED = (
    *("os.", "subprocess.", "socket.", "shutil.", "ctypes.", "winreg.", "_winapi.", "urllib."),
    *("http.", "ftplib.", "smtplib.", "imaplib.", "sqlite3.", "mmap.", "signal.", "pty."),
    *("fcntl.", "msvcrt.", "webbrowser.", "tempfile."),
)
_READING = ("os.listdir", "os.scandir", "os.walk", "os.fwalk")


class Refused(BaseException):
    """Not an Exception, so that the code under test cannot swallow it."""


class Guard:
    """Refuses effects outside of the process while it is active. Cannot be removed again."""

    def __init__(self):
        self._active = False
        sys.addaudithook(self._audit)

    def __enter__(self):
        self._active = True

    def __exit__(self, *_):
        self._active = False

    def _audit(self, event, arguments):
        if not self._active:
            return
        if event == "open":
            _, mode, flags = arguments
            writes = os.O_WRONLY | os.O_RDWR | os.O_CREAT
            if (isinstance(mode, str) and set(mode) & set("wax+")) or (flags or 0) & writes:
                raise Refused(event)
        elif event.startswith(_REFUSED) and event not in _READING:
            raise Refused(event)


class Purity:
    def __init__(self, project):
        self._project = os.path.normcase(os.path.realpath(project)) + os.sep
        self._known = {}
        self._containers = {}

    def fingerprint(self):
        """Changes when a call has left something behind in a global container."""
        return [repr(container) for container in self._containers.values()]

    def allows(self, value):
        """Whether a function or a class, with all of its methods, is free of side effects."""
        module = getattr(value, "__module__", None) or ""
        if module in _MODULES:
            return True
        if not self._is_project(getattr(sys.modules.get(module), "__file__", None)):
            return False
        if isinstance(value, type):
            parts = [function_in(part) for base in value.__mro__ for part in vars(base).values()]
            return all(self._is_pure(part) for part in parts if part is not None)
        function = function_in(value)
        return function is not None and self._is_pure(function)

    def _is_project(self, filename):
        return bool(filename) and _normal(filename).startswith(self._project)

    def _is_pure(self, function):
        if function not in self._known:
            self._known[function] = True  # while its callees are examined, because of recursion
            self._known[function] = self._has_harmless_code(function) and all(
                self._is_harmless_value(cell.cell_contents)
                for cell in function.__closure__ or ()
                if callable(cell.cell_contents)  # what a decorator has wrapped
            )
        return self._known[function]

    def _has_harmless_code(self, function):
        code, namespace = function.__code__, function.__globals__
        if not self._is_project(code.co_filename):
            # Generated code, such as the methods of a dataclass, has a name like "<string>".
            return namespace.get("__name__") in _MODULES or code.co_filename.startswith("<")
        return all(
            self._is_harmless(step, namespace)
            for part in codes_in(code)
            for step in dis.get_instructions(part)
        )

    def _is_harmless(self, step, namespace):
        name = step.argval
        if step.opname in ("STORE_GLOBAL", "DELETE_GLOBAL"):
            return False
        if step.opname == "IMPORT_NAME":
            return name in _MODULES
        if step.opname not in ("LOAD_GLOBAL", "LOAD_NAME"):
            return True
        if name not in namespace:
            return name in _BUILTINS
        return self._is_harmless_value(namespace[name])

    def _is_harmless_value(self, value):
        if isinstance(value, types.ModuleType):
            return value.__name__ in _MODULES
        if isinstance(value, (type, types.FunctionType)) or hasattr(value, "cache_info"):
            return self.allows(value)
        if isinstance(value, types.BuiltinFunctionType):
            return (value.__module__ or "builtins") in _MODULES
        if isinstance(value, (list, dict, set, tuple, frozenset)):
            if id(value) not in self._containers:
                self._containers[id(value)] = value
                items = [*value, *(value.values() if isinstance(value, dict) else ())]
                return all(self._is_harmless_value(item) for item in items)
            return True
        if isinstance(value, (re.Pattern, logging.Logger)):
            return True
        if type(value).__module__ in _MODULES - {"builtins"}:
            return True  # a type alias, an operator.itemgetter and the like
        try:
            source_of(value, {})
        except NotPlain:
            return isinstance(value, (str, bytes))
        return True


def function_in(attribute):
    """The function that a module or class attribute stands for, without its known wrappers."""
    if isinstance(attribute, (staticmethod, classmethod)):
        attribute = attribute.__func__
    elif isinstance(attribute, property):
        attribute = attribute.fget
    elif hasattr(attribute, "cache_info"):
        attribute = inspect.unwrap(attribute)
    return attribute if isinstance(attribute, types.FunctionType) else None


def codes_in(code):
    """A code object with all the functions, lambdas and comprehensions inside of it."""
    yield code
    for constant in code.co_consts:
        if isinstance(constant, types.CodeType):
            yield from codes_in(constant)


def _normal(filename):
    return os.path.normcase(os.path.realpath(filename))
