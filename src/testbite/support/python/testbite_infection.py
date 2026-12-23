"""Tells whether a change has any effect on the spot, before asking what becomes of it.

An input for which `a > b` and `a >= b` are both true says nothing about the difference between
them. Only when the condition comes out differently, and the function returns the same result
nevertheless, is that a sign that nobody can ever notice.
"""

from __future__ import annotations

import ast

from testbite_values import source_of

_NAME = "__testbite_follow__"
_CONDITIONS = ("test", "ifs", "guard")
_NO_VALUES = (ast.Slice, ast.Starred)
"""Expressions for the parser that cannot stand on their own."""


class Follower:
    """Both versions of a module, compiled so that the changed expression reports its values."""

    def __init__(self, original, changed, filename):
        self.trail = 0
        """Stands for all values so far. Another value at any point leads to another trail."""
        trees = [ast.parse(source, filename) for source in (original, changed)]
        *expressions, self._is_condition = _difference(*trees)
        self.original, self.changed = (
            compile(_Reporting(expression).visit(tree), filename, "exec", dont_inherit=True)
            for expression, tree in zip(expressions, trees)
        )

    @property
    def names(self):
        """What the compiled code expects to find among the globals."""
        return {_NAME: self._follow}

    def _follow(self, value):
        try:
            mark = bool(value) if self._is_condition else source_of(value, {})
        except Exception:
            mark = type(value).__name__
        self.trail = hash((self.trail, mark))
        return value


class _Reporting(ast.NodeTransformer):
    def __init__(self, expression):
        self._expression = expression

    def visit(self, node):
        if node is not self._expression:
            return self.generic_visit(node)
        call = ast.Call(func=ast.Name(id=_NAME, ctx=ast.Load()), args=[node], keywords=[])
        return ast.fix_missing_locations(ast.copy_location(call, node))


def _difference(one, other):
    """The innermost condition that differs, or else the whole expression of the statement.

    Returns both versions of it and whether only their truth matters.
    """
    found = None, None, False
    while type(one) is type(other):
        differing = [
            (field, a, b)
            for field in one._fields
            for a, b in _pairs(getattr(one, field, None), getattr(other, field, None))
            if _dump(a) != _dump(b)
        ]
        if len(differing) != 1 or differing[0][0] == "pattern":
            break
        field, one, other = differing[0]
        if isinstance(one, ast.stmt):
            found = None, None, False
        elif _has_value(one) and _has_value(other) and (not found[0] or field in _CONDITIONS):
            found = one, other, field in _CONDITIONS
        if not isinstance(one, ast.AST):
            break
    return found


def _has_value(node):
    is_target = isinstance(getattr(node, "ctx", None), (ast.Store, ast.Del))
    return isinstance(node, ast.expr) and not isinstance(node, _NO_VALUES) and not is_target


def _pairs(a, b):
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return zip(a, b)
    return [(a, b)]


def _dump(node):
    if isinstance(node, list):
        return [_dump(item) for item in node]
    return ast.dump(node) if isinstance(node, ast.AST) else repr(node)
