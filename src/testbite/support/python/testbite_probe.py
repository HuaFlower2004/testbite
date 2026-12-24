"""Looks for a call that the original and the changed function answer differently.

Runs in a process of its own, inside a copy of the project. The search starts with the calls that
the tests make, prefers those that execute the changed statement, and varies their arguments.
"""

from __future__ import annotations

import copy
import dis
import faulthandler
import functools
import heapq
import importlib
import inspect
import io
import itertools
import json
import math
import os
import re
import sys
import time
import types
from contextlib import contextmanager
from dataclasses import dataclass

from testbite_infection import Follower
from testbite_purity import Guard, Purity, codes_in, function_in
from testbite_values import NotPlain, samples_of, source_of, variants

_SECONDS = 3.0
"""For the whole search. Most functions answer a thousand calls in a fraction of that."""
_CALL_SECONDS = 2.0
"""A call that takes longer than this counts as one that never returns."""
_MOST_INPUTS = 1200
_MOST_ITEMS = 50
_LONGEST_SHOWN = 160
_INFIX = {
    **{"__add__": "+", "__sub__": "-", "__mul__": "*", "__truediv__": "/", "__floordiv__": "//"},
    **{"__mod__": "%", "__eq__": "==", "__ne__": "!=", "__lt__": "<", "__le__": "<="},
    **{"__gt__": ">", "__ge__": ">="},
}
_BY_BUILTIN = ("len", "bool", "str", "repr", "int", "float", "abs", "hash")
_VARIADIC = (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)
_ACCIDENTS = (TypeError, AttributeError, NameError, RecursionError)


class Target:
    """The function under test and the expression that calls it."""

    def __init__(self, module, owner, attribute, raw):
        self.module, self.owner, self.attribute, self.raw = module, owner, attribute, raw
        self.function = function_in(raw)
        self.is_constructor = attribute in ("__init__", "__post_init__")
        parameters = list(inspect.signature(self.function).parameters.values())
        if attribute == "__post_init__":  # the class has an __init__ with all the fields
            parameters = list(inspect.signature(owner).parameters.values())
        elif self.is_constructor:
            parameters = parameters[1:]
        self.parameters = parameters

    def shown(self, arguments):
        """The call as a person would write it."""
        texts = []
        for parameter, value in zip(self.parameters, arguments):
            if parameter.kind is parameter.VAR_POSITIONAL:
                texts.append(", ".join(source_of(item, {}) for item in value))
            elif parameter.kind is parameter.VAR_KEYWORD:
                texts.append(", ".join(f"{k}={source_of(v, {})}" for k, v in value.items()))
            else:
                texts.append(source_of(value, {}))
        return self._expression(arguments, texts)

    def called_with(self, arguments, names):
        """The same call, with a variable for each argument."""
        stars = {inspect.Parameter.VAR_POSITIONAL: "*", inspect.Parameter.VAR_KEYWORD: "**"}
        texts = [stars.get(p.kind, "") + name for p, name in zip(self.parameters, names)]
        return self._expression(arguments, texts)

    def _expression(self, arguments, texts):
        name = self.attribute
        if self.is_constructor:
            return f"{self.owner.__name__}({self._listed(0, arguments, texts)})"
        if self.owner is self.module:
            return f"{name}({self._listed(0, arguments, texts)})"
        if isinstance(self.raw, staticmethod):
            return f"{self.owner.__name__}.{name}({self._listed(0, arguments, texts)})"
        if name in _INFIX and len(texts) == 2:
            return f"{texts[0]} {_INFIX[name]} {texts[1]}"
        if name.strip("_") in _BY_BUILTIN and name.startswith("__"):
            return f"{name.strip('_')}({texts[0]})"
        if isinstance(self.raw, property):
            return f"{texts[0]}.{name}"
        return f"{texts[0]}.{name}({self._listed(1, arguments, texts)})"

    def _listed(self, start, arguments, texts):
        """Everything that differs from its default, and flags by name."""
        parts, by_name = [], False
        given = list(zip(self.parameters, arguments, texts))
        # What stands in front of `*args` can only be given by position.
        in_a_row = any(p.kind is p.VAR_POSITIONAL and value for p, value, _ in given)
        for parameter, value, text in given[start:]:
            if parameter.kind in _VARIADIC:
                parts += [text] if value else []
                continue
            if in_a_row and parameter.kind is not parameter.KEYWORD_ONLY:
                parts.append(text)
                continue
            default = parameter.default
            if type(default) is type(value) and default == value:
                by_name = True
                continue
            by_name = by_name or parameter.kind is parameter.KEYWORD_ONLY
            is_flag = type(value) is bool and parameter.kind is not parameter.POSITIONAL_ONLY
            parts.append(f"{parameter.name}={text}" if by_name or is_flag else text)
        return ", ".join(parts)

    def version(self, module_code):
        """The same function, taken from another compilation of the module."""
        wanted = self.function.__code__
        for code in codes_in(module_code):
            same_place = code.co_firstlineno == wanted.co_firstlineno
            if same_place and code.co_name == wanted.co_name:
                if code.co_freevars != wanted.co_freevars:
                    return None
                old = self.function
                twin = types.FunctionType(
                    code, old.__globals__, old.__name__, old.__defaults__, old.__closure__
                )
                twin.__kwdefaults__ = old.__kwdefaults__
                return twin
        return None

    @contextmanager
    def installed(self, function):
        """Put a version of the function in place, so that recursive calls find it as well."""
        raw = self.raw
        if isinstance(raw, (staticmethod, classmethod)):
            function = type(raw)(function)
        elif isinstance(raw, property):
            function = property(function, raw.fset, raw.fdel)
        elif hasattr(raw, "cache_info"):
            function = functools.lru_cache(maxsize=None)(function)
        setattr(self.owner, self.attribute, function)
        try:
            yield
        finally:
            setattr(self.owner, self.attribute, raw)


def locate(module, line, name):
    """The function or method whose definition starts on this line."""
    classes = [v for v in vars(module).values() if isinstance(v, type)]
    for owner in [module, *(c for c in classes if c.__module__ == module.__name__)]:
        for attribute, raw in list(vars(owner).items()):
            function = function_in(raw)
            if function is None or function.__globals__ is not vars(module):
                continue
            code = function.__code__
            if attribute == name == code.co_name and code.co_firstlineno == line:
                return Target(module, owner, attribute, raw)
    return None


@dataclass
class Outcome:
    verb: str
    value: object
    text: str
    arguments: list
    accident: bool = False
    """An exception that no `raise` statement asked for: the arguments make no sense."""
    trail: int = 0
    """Stands for the values that the changed expression had on the way."""

    def differs_from(self, other):
        if self.verb != other.verb:
            return True
        if self.verb == "raises":
            return self.text != other.text
        return not (_alike(self.value, other.value) and self.arguments == other.arguments)

    def told(self, other=None):
        """What happened, with the arguments that the other version leaves in another state."""
        left = []
        if other is not None and "raises" not in (self.verb, other.verb):
            left = [mine for mine, its in zip(self.arguments, other.arguments) if mine != its]
        if not left:
            return f"{self.verb} {self.text}"
        changed = f"leaves {', '.join(left)}"
        return changed if self.text == "None" else f"{self.verb} {self.text} and {changed}"


def _alike(a, b):
    """Equal the way an assertion would see it, apart from the last digits of a float."""
    if type(a) is float and type(b) is float:
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12) or (a != a and b != b)
    return bool(a == b)


class Experiment:
    """Calls both versions with the same arguments and compares what happens."""

    def __init__(self, target, original, changed, lines, follower):
        self.target = target
        self._original, self._changed = original, changed
        self._codes = set(codes_in(original.__code__))
        self._lines = lines
        self._follower = follower
        self._hit = False

    def original(self, arguments):
        """(outcome, whether the changed statement was executed)"""
        self._hit = False
        previous = sys.gettrace()
        with self.target.installed(self._original):
            sys.settrace(self._trace)
            try:
                outcome = self._observe(arguments)
            finally:
                sys.settrace(previous)
        return outcome, self._hit

    def changed(self, arguments):
        with self.target.installed(self._changed):
            return self._observe(arguments)

    def _trace(self, frame, _event, _argument):
        if frame.f_code not in self._codes:
            return None
        return self._trace_lines

    def _trace_lines(self, frame, event, _argument):
        if event == "line" and frame.f_lineno in self._lines:
            self._hit = True
        return self._trace_lines

    def _observe(self, arguments):
        self._follower.trail = 0
        outcome = self._outcome(arguments)
        outcome.trail = self._follower.trail
        return outcome

    def _outcome(self, arguments):
        given = copy.deepcopy(arguments)
        names = {f"_{i}": value for i, value in enumerate(given)}
        call = self.target.called_with(arguments, names)
        try:
            result = eval(call, vars(self.target.module), names)
            verb = "returns"
            if hasattr(type(result), "__next__"):
                result, verb = list(itertools.islice(result, _MOST_ITEMS)), "yields"
        except (Exception, SystemExit) as error:
            return Outcome("raises", None, _named(error), [], _is_accident(error))
        left = [] if self.target.is_constructor else [source_of(value, {}) for value in given]
        try:
            return Outcome(verb, result, source_of(result, {}), left)
        except NotPlain:
            state = getattr(result, "__dict__", None)
            if not state:
                raise
            text = f"{type(result).__name__} with {source_of(state, {})}"
            return Outcome(verb, state, text, left)


def _named(error):
    message = " ".join(str(error).split())
    name = type(error).__name__
    return f"{name}: {message}" if 0 < len(message) < 80 else name


def _is_accident(error):
    if not isinstance(error, _ACCIDENTS):
        return False
    last = error.__traceback__
    while last.tb_next is not None:
        last = last.tb_next
    return dis.opname[last.tb_frame.f_code.co_code[last.tb_lasti]] != "RAISE_VARARGS"


class Search:
    def __init__(self, experiment, recorded, note):
        self.experiment, self.recorded = experiment, recorded
        self.constants, self.samples = hints_from(experiment.target.function)
        self.note = note
        self.best = None
        self.swallowed = 0
        """Inputs for which the changed expression came out differently, and not the result."""
        self._pools = [_distinct(call[i] for call in recorded) for i in range(len(recorded[0]))]
        self._deadline = time.monotonic() + _SECONDS

    def run(self):
        waiting, seen, order = [], set(), itertools.count()
        for number, arguments in enumerate(self.recorded):
            interest = self._try(arguments, 0, number)
            heapq.heappush(waiting, (0, -interest, next(order), arguments))
            seen.add(repr(arguments))
        if self.best is not None:
            return  # nothing beats a call that a test already makes
        while waiting:
            distance, _, _, base = heapq.heappop(waiting)
            if self.best is not None and self.best[0] < (False, False, 0, distance + 1):
                return  # everything from here on is further away from the calls of the tests
            for arguments in self._neighbours(base):
                key = repr(arguments)
                if key in seen:
                    continue
                if len(seen) > _MOST_INPUTS or time.monotonic() > self._deadline:
                    return
                seen.add(key)
                interest = self._try(arguments, distance + 1, None)
                if interest:
                    heapq.heappush(waiting, (distance + 1, -interest, next(order), arguments))

    def _neighbours(self, base):
        for i, (parameter, value) in enumerate(zip(self.experiment.target.parameters, base)):
            varied = variants(value, self.constants, self.samples)
            if value is None:
                varied = _instead_of_none(parameter)
            for other in itertools.chain(self._pools[i], varied):
                if parameter.kind in _VARIADIC and type(other) is not type(value):
                    continue
                yield [*base[:i], other, *base[i + 1 :]]

    def _try(self, arguments, distance, number):
        """Compare both versions and say how promising it is to vary these arguments further.

        0: the changed statement does not run. 1: it runs. 2: the change has an effect on the spot.
        `distance` is the number of arguments that no test has used in this combination, and
        `number` says which of the recorded calls this is.
        """
        try:
            call = self.experiment.target.shown(arguments)
            self.note(self)
            before, reached = self.experiment.original(arguments)
            if not reached or (before.accident and number is None):
                return 0
            self.note(self, call, before.told(), number)
            after = self.experiment.changed(arguments)
            self.note(self)
            again, _ = self.experiment.original(arguments)
            if before.differs_from(again):
                return 0  # depends on something else, such as the time
            if not before.differs_from(after):
                has_effect = before.trail != after.trail
                self.swallowed += has_effect
                return 2 if has_effect else 1
        except (NotPlain, RecursionError, MemoryError):
            return 0
        found = {
            "call": call,
            "original": before.told(after),
            "changed": after.told(before),
            "number": number,
        }
        # A returned value is easier to assert than an exception, and familiar types come first.
        both_raise = before.verb == after.verb == "raises"
        unusual = sum(
            type(value) not in {type(known) for known in pool}
            for value, pool in zip(arguments, self._pools)
        )
        length = sum(len(found[key]) for key in ("call", "original", "changed"))
        rank = (both_raise, before.verb == "raises", unusual, distance, length)
        if length < 3 * _LONGEST_SHOWN and (self.best is None or rank < self.best[0]):
            self.best = (rank, found)
        return 2


def _distinct(values):
    return list({repr(value): value for value in values}.values())[:8]


def _instead_of_none(parameter):
    """Values for an optional argument that no test passes, guided by its annotation."""
    annotation = str(parameter.annotation)
    for value in (0, 1, 2.5, "", "a", True):
        if re.search(rf"\b{type(value).__name__}\b", annotation):
            yield value


def hints_from(function):
    """Numbers and short strings that the function or its global tables mention, and values of the
    types that it mentions."""
    found, types_named, namespace = [], [], function.__globals__
    for code in codes_in(function.__code__):
        types_named += code.co_names
        for constant in code.co_consts:
            found += constant if isinstance(constant, (tuple, frozenset)) else [constant]
        for name in code.co_names:
            value = namespace.get(name)
            if isinstance(value, (list, tuple, dict, set, frozenset)):
                found += itertools.islice(value, 12)
            else:
                found.append(value)
    plain = [c for c in found if type(c) in (int, float) or (type(c) is str and len(c) < 40)]
    constants = [c for c in _distinct_constants(plain) if c != function.__doc__][:30]
    return constants, samples_of(types_named)


def _distinct_constants(values):
    return {(type(value), value): value for value in values}.values()


def search(spec, guard):
    """{} when this function cannot be examined, else what came of it."""
    sys.path[:] = spec["path"]
    module = importlib.import_module(spec["module"])
    target = locate(module, spec["line"], spec["name"])
    if target is None or inspect.iscoroutinefunction(target.function):
        return {}
    names = {
        short: getattr(importlib.import_module(owner), attribute)
        if attribute
        else importlib.import_module(owner)
        for short, (owner, attribute) in spec["names"].items()
    }
    purity = Purity(spec["box"])
    needed = [target.raw if target.owner is module else target.owner, *names.values()]
    if not all(purity.allows(value) for value in needed if not inspect.ismodule(value)):
        return {}
    filename = target.function.__code__.co_filename
    with open(filename, "rb") as file:
        original = file.read()
    with open(spec["changed"], "rb") as file:
        changed = file.read()
    follower = Follower(original, changed, filename)
    vars(module).update(follower.names)
    versions = target.version(follower.original), target.version(follower.changed)
    if None in versions:
        return {}
    recorded = [[eval(text, dict(names)) for text in call["arguments"]] for call in spec["calls"]]

    lines = range(spec["statement"][0], spec["statement"][1] + 1)
    experiment = Experiment(target, *versions, lines, follower)
    before = purity.fingerprint()
    journal = _Journal(spec["result"] + ".now")
    looking = Search(experiment, recorded, journal)
    with guard:
        looking.run()
    if purity.fingerprint() != before:
        return {}  # the function remembers its calls, so comparing them proves nothing
    return {"swallowed": looking.swallowed, **(looking.best[1] if looking.best else {})}


class _Journal:
    """Tells the parent what is about to run, in case the changed version never comes back."""

    def __init__(self, filename):
        self._file = os.open(filename, os.O_RDWR | os.O_CREAT)

    def __call__(self, search, call=None, original=None, number=None):
        faulthandler.dump_traceback_later(_CALL_SECONDS, exit=True, file=_NOWHERE)
        entry = search.best[1] if search.best else {}
        if call is not None and search.best is None:
            endless = f"does not return within {_CALL_SECONDS:.0f} seconds"
            entry = {"call": call, "original": original, "changed": endless, "number": number}
            entry["unanswered"] = True
        # Only the first line counts. What an older and longer entry leaves behind comes after it.
        os.lseek(self._file, 0, os.SEEK_SET)
        os.write(self._file, json.dumps(entry).encode("utf-8") + b"\n")


_NOWHERE = open(os.devnull, "w")  # noqa: SIM115


def main():
    with open(sys.argv[1], encoding="utf-8") as file:
        spec = json.load(file)
    guard = Guard()
    sys.stdout = sys.stderr = io.StringIO()
    try:
        result = search(spec, guard)
    except BaseException as error:
        result = {"error": f"{type(error).__name__}: {error}"}
    faulthandler.cancel_dump_traceback_later()
    with open(spec["result"], "w", encoding="utf-8") as file:
        json.dump(result, file)
    os._exit(0)  # without waiting for threads that the project may have started


if __name__ == "__main__":
    main()
