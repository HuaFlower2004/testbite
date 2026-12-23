"""The emptiest value of a declared type, for languages where a wrong type does not compile.

An empty string means "not known": skipping a mutant is cheaper than a build that is bound to fail.
"""

from __future__ import annotations

import re

from testbite.syntax import Place

_GO_NUMBER = re.compile(r"u?int(?:8|16|32|64|ptr)?|byte|rune|float(?:32|64)|complex\d+")
_GO_NILABLE = ("*", "[]", "map[", "chan ", "func(", "interface")
_RUST_INTEGER = re.compile(r"[iu](?:8|16|32|64|128|size)")
_RUST = {
    "String": "String::new()",
    "&str": '""',
    "&'static str": '""',
    "bool": "false",
    "f32": "0.0",
    "f64": "0.0",
}
_JAVA = {"boolean": "false", "char": "'\\0'", "String": '""'}
_JAVA |= dict.fromkeys(("byte", "short", "int", "long", "float", "double"), "0")


def go(kind: str) -> str:
    if _GO_NUMBER.fullmatch(kind):
        return "0"
    if kind == "string":
        return '""'
    if kind == "bool":
        return "false"
    if kind in ("error", "any") or kind.startswith(_GO_NILABLE):
        return "nil"
    return f"*new({kind})"


def go_result_types(result: Place) -> list[str]:
    """`(n, m int, err error)` as ["int", "int", "error"]."""
    if result.type != "parameter_list":
        return [result.text]
    types: list[str] = []
    for parameter in result.named():
        kind = parameter.get("type")
        names = [p for p in parameter.named() if p.field == "name"]
        types.extend([kind.text if kind else ""] * max(1, len(names)))
    return types


def rust(kind: str) -> str:
    if _RUST_INTEGER.fullmatch(kind):
        return "0"
    if kind in _RUST:
        return _RUST[kind]
    if kind.startswith("Vec<"):
        return "Vec::new()"
    if kind.startswith("Option<"):
        return "None"
    if match := re.fullmatch(r"(?:\w+::)*Result<(.*)>", kind):
        inner = _first_type_argument(match.group(1))
        zero = "()" if inner == "()" else rust(inner)
        return f"Ok({zero})" if zero else ""
    return ""


def _first_type_argument(arguments: str) -> str:
    depth = 0
    for i, char in enumerate(arguments):
        depth += (char in "<([") - (char in ">)]")
        if char == "," and depth == 0:
            return arguments[:i]
    return arguments


def java(kind: str) -> str:
    if kind in _JAVA:
        return _JAVA[kind]
    if kind.startswith("Optional<"):
        return "java.util.Optional.empty()"
    if kind.startswith(("List<", "Collection<", "Iterable<")):
        return "java.util.List.of()"
    if kind.startswith("Map<"):
        return "java.util.Map.of()"
    return "" if kind == "void" else "null"
