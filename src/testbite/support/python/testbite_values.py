"""Plain values as source code, and variations of them.

Only values that can be written down are used to look for counterexamples. That keeps the search
free of side effects, and the result is a call that can be pasted into a test.

Values are examined through their type. Even `isinstance` can run code of a lazy proxy, and looking
at the arguments of a test must not change what the test does.
"""

from __future__ import annotations

import collections
import dataclasses
import datetime
import decimal
import enum
import fractions
import itertools
import re
import sys
import types

_NAMED = (type, types.FunctionType, types.BuiltinFunctionType)
_LONGEST_TEXT = 300
_MOST_ITEMS = 40
_DEEPEST = 4


class NotPlain(Exception):
    """The value cannot be rebuilt from a short piece of source code."""


def source_of(value, names):
    """An expression that evaluates to the value. The names it needs are added to `names`."""
    text = _source(value, names, 0)
    if len(text) > _LONGEST_TEXT:
        raise NotPlain
    return text


def _source(value, names, depth):
    kind = type(value)
    if value is None or kind in (bool, int):
        return repr(value)
    if kind is float:
        text = repr(value)
        return f"float('{text}')" if text in ("inf", "-inf", "nan") else text
    if kind in (str, bytes):
        if len(value) > _LONGEST_TEXT:
            raise NotPlain
        return repr(value)
    if depth > _DEEPEST:
        raise NotPlain

    def inner(item):
        return _source(item, names, depth + 1)

    if kind in (collections.Counter, collections.OrderedDict):
        names[kind.__name__] = ("collections", kind.__name__)
        return f"{kind.__name__}({_source(dict(value), names, depth)})"
    if kind in (list, tuple, dict, set, frozenset, collections.deque):
        if len(value) > _MOST_ITEMS:
            raise NotPlain
        return _container(kind, value, names, inner)
    if kind in (datetime.date, datetime.datetime, datetime.time, datetime.timedelta):
        if getattr(value, "tzinfo", None) not in (None, datetime.timezone.utc):
            raise NotPlain
        names["datetime"] = ("datetime", None)
        return repr(value)
    if kind in (decimal.Decimal, fractions.Fraction):
        names[kind.__name__] = (kind.__module__, kind.__name__)
        return repr(value)
    if issubclass(kind, _NAMED):
        return _global_name(value, names)
    if issubclass(kind, enum.Enum):
        if value.name not in kind.__members__:
            raise NotPlain
        return f"{_global_name(kind, names)}.{value.name}"
    if dataclasses.is_dataclass(kind):
        given = []
        for field in dataclasses.fields(kind):
            current = getattr(value, field.name)
            if not field.init:
                raise NotPlain
            if not _is_default(field, current):
                given.append(f"{field.name}={inner(current)}")
        return f"{_global_name(kind, names)}({', '.join(given)})"
    if issubclass(kind, tuple) and hasattr(kind, "_fields"):
        given = [f"{name}={inner(item)}" for name, item in zip(kind._fields, value)]
        return f"{_global_name(kind, names)}({', '.join(given)})"
    raise NotPlain


def _container(kind, value, names, inner):
    if kind is dict:
        return "{" + ", ".join(f"{inner(k)}: {inner(v)}" for k, v in value.items()) + "}"
    items = [inner(item) for item in value]
    if kind is list:
        return "[" + ", ".join(items) + "]"
    if kind is tuple:
        return "(" + ", ".join(items) + ("," if len(items) == 1 else "") + ")"
    if kind is collections.deque:
        if value.maxlen is not None:
            raise NotPlain
        names["deque"] = ("collections", "deque")
        return f"deque([{', '.join(items)}])"
    text = "{" + ", ".join(sorted(items)) + "}" if items else ""
    return f"frozenset({text})" if kind is frozenset else text or "set()"


def _is_default(field, value):
    if field.default_factory in (list, dict, set):
        return type(value) is field.default_factory and not value
    return type(value) is type(field.default) and value == field.default


def _global_name(value, names):
    """The short name of a class or function that another process can import."""
    module, name = value.__module__, value.__qualname__
    if "." in name or getattr(sys.modules.get(module), name, None) is not value:
        raise NotPlain
    if module == "builtins":
        return name
    if module == "__main__" or names.get(name, (module, name)) != (module, name):
        raise NotPlain
    names[name] = (module, name)
    return name


_SAMPLES = {
    **{"int": 3, "float": 2.5, "str": "ab", "bytes": b"ab", "bool": True, "list": [1, 2]},
    **{"tuple": (1, 2), "set": {1, 2}, "frozenset": frozenset({1}), "dict": {"a": 1}},
    **{"Mapping": {"a": 1}, "Sequence": [1, 2], "Counter": collections.Counter("a")},
    **{"Decimal": decimal.Decimal("1.5"), "Fraction": fractions.Fraction(1, 2)},
    **{"OrderedDict": collections.OrderedDict(a=1), "deque": collections.deque([1, 2])},
}


def samples_of(names):
    """A value for every type that the code under test mentions, since it may ask for it."""
    return [_SAMPLES[name] for name in dict.fromkeys(names) if name in _SAMPLES]


def variants(value, constants, samples=()):
    """Values that are likely to take another path. The nearest come first.

    `constants` are the numbers and strings that the code under test compares with, and `samples`
    are values of the types that it asks for.
    """
    if issubclass(type(value), _NAMED):
        return  # what could take the place of a function?
    yield from _same_kind(value, constants)
    yield from (sample for sample in samples if type(sample) is not type(value))
    if type(value) in (list, tuple):
        for i in range(min(3, len(value))):
            for sample in samples:
                yield type(value)([*value[:i], sample, *value[i + 1 :]])
    elif type(value) is dict:
        for key in list(value)[:4]:
            for sample in samples:
                yield {**value, key: sample}


def _same_kind(value, constants):
    kind = type(value)
    numbers = [c for c in constants if type(c) in (int, float)]
    texts = [c for c in constants if type(c) is str]
    if kind is bool:
        yield not value
    elif kind is int:
        yield from (n + d for n in numbers if type(n) is int for d in (0, -1, 1))
        yield from (0, 1, -1, 2, value + 1, value - 1, -value, value * 2, 10 * value + 3)
        yield from (value + 0.125, value + 1 / 3)
    elif kind is float:
        yield from (float(n) for n in numbers)
        yield from (n + d for n in numbers for d in (-0.01, 0.01))
        yield from (0.0, 1.0, -value, value + 0.005, value / 3, value + 1, value * 100, 0.125)
    elif kind is str:
        yield from _texts(value, texts)
    elif kind is decimal.Decimal:
        yield from (kind(n) for n in numbers if type(n) is int)
        yield from (kind(0), -value, value + 1, value + kind("0.005"), value * 2)
    elif kind in (datetime.date, datetime.datetime):
        yield from (value + datetime.timedelta(days=d) for d in (1, -1, 31, 366))
    elif kind is datetime.timedelta:
        yield from (kind(0), -value, value * 2, value + kind(seconds=1))
    elif kind in (list, tuple):
        yield from (kind(), value[:1], value[1:], value + value, value[::-1])
        for i, item in enumerate(value[:3]):
            for other in _some(_same_kind(item, constants)):
                yield kind([*value[:i], other, *value[i + 1 :]])
    elif kind is dict:
        yield {}
        for key, item in list(value.items())[:4]:
            yield {k: v for k, v in value.items() if k != key}
            for other in _some(_same_kind(item, constants)):
                yield {**value, key: other}
    elif kind in (set, frozenset):
        yield kind()
        yield from (value - {item} for item in sorted(value, key=repr)[:3])
    elif issubclass(kind, enum.Enum):
        yield from kind
    elif dataclasses.is_dataclass(kind):
        for field in dataclasses.fields(kind):
            for other in _some(_same_kind(getattr(value, field.name), constants)):
                try:
                    yield dataclasses.replace(value, **{field.name: other})
                except Exception:  # the class rejects it
                    continue


def _texts(value, constants):
    yield from constants
    yield from ("", f" {value} ", value.upper(), value.lower(), value[1:], value[:-1], value * 2)
    for found in itertools.islice(re.finditer(r"\d+", value), 3):
        number = int(found.group())
        for other in ("0", number + 1, number * 10, f"{number}.5", f"-{number}"):
            yield f"{value[: found.start()]}{other}{value[found.end() :]}"
    yield from (value + text for text in constants)
    yield from (text + value for text in constants)
    yield from (value + "a", value + " b", "Ab c", "1", "a", "\n")


def _some(values):
    return itertools.islice(values, 8)
