"""Remembers with which plain arguments the tests call the functions under test."""

from __future__ import annotations

import dataclasses

from testbite_values import NotPlain, source_of

_PER_FUNCTION = 24
_MOST_ATTEMPTS = 400
_OPTIMIZED, _VARARGS, _VARKEYWORDS = 0x01, 0x04, 0x08  # flags of code objects


class CallLog:
    def __init__(self, recorder):
        self._recorder = recorder
        self._calls = {}
        """Per code object, the distinct calls that can be written down."""
        self._attempts = {}
        self._busy = False

    def __call__(self, code, frame):
        """Look at one call. True when this function needs no more examples."""
        if not code.co_flags & _OPTIMIZED or code.co_name.startswith("<"):
            return True  # the body of a module or class, a lambda or a comprehension
        if self._busy:  # what `source_of` itself calls is not a call of the tests
            return False
        known = self._calls.setdefault(code, {})
        attempts = self._attempts[code] = self._attempts.get(code, 0) + 1
        if len(known) >= _PER_FUNCTION or attempts > _MOST_ATTEMPTS:
            return True
        self._busy = True
        try:
            names = {}
            arguments = [source_of(value, names) for value in _arguments(code, frame.f_locals)]
            known.setdefault(
                tuple(arguments),
                {
                    "module": frame.f_globals["__name__"],
                    "arguments": arguments,
                    "names": names,
                    "test": self._recorder.context,
                },
            )
        except Exception:  # not plain, or an __eq__ of the project that cannot take this
            pass
        finally:
            self._busy = False
        return False

    def report(self):
        """The functions for which there is at least one example."""
        for code, known in self._calls.items():
            if known:
                yield {
                    "f": self._recorder.key_for(code.co_filename),
                    "l": code.co_firstlineno,
                    "n": code.co_name,
                    "x": list(known.values()),
                }


def _arguments(code, local):
    """The values that a person would have to write down to repeat this call.

    They come in the order of the signature: `*args` stands before the parameters that follow it.
    """
    by_position, by_name = code.co_argcount, code.co_kwonlyargcount
    count = by_position + by_name
    takes_more = bool(code.co_flags & _VARARGS)
    more = code.co_varnames[count : count + takes_more]
    rest = code.co_varnames[count + takes_more :][: bool(code.co_flags & _VARKEYWORDS)]
    names = [
        *code.co_varnames[:by_position],
        *more,
        *code.co_varnames[by_position:count],
        *rest,
    ]
    if code.co_name not in ("__init__", "__post_init__"):
        return [local[name] for name in names]
    # The object is still being made, so what counts is the call of its class.
    kind = type(local[names[0]])
    if getattr(vars(kind).get(code.co_name), "__code__", None) is not code:
        raise NotPlain  # called by a subclass that may take other arguments
    if code.co_name == "__init__":
        return [local[name] for name in names[1:]]
    if len(names) > 1:
        raise NotPlain
    return [getattr(local[names[0]], f.name) for f in dataclasses.fields(kind) if f.init]
