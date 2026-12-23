"""What each language calls the few syntax shapes the operators look for.

The operators in `mutate.py` are written once, against roles such as "if" or "handler". A dialect
maps the node names of one tree-sitter grammar to those roles and says how to spell "this never
happens" there.
"""

from __future__ import annotations

import importlib
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import cache
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from tree_sitter import Tree


Swap = tuple[str, str]

_SHARED_SWAPS: dict[str, Swap] = {
    "<": ("boundary", "<="),
    "<=": ("boundary", "<"),
    ">": ("boundary", ">="),
    ">=": ("boundary", ">"),
    "==": ("equality", "!="),
    "!=": ("equality", "=="),
    "&&": ("logic", "||"),
    "||": ("logic", "&&"),
    "+": ("arithmetic", "-"),
    "-": ("arithmetic", "+"),
    "*": ("arithmetic", "/"),
    "/": ("arithmetic", "*"),
    "%": ("arithmetic", "*"),
    "+=": ("arithmetic", "-="),
    "-=": ("arithmetic", "+="),
    "*=": ("arithmetic", "/="),
    "/=": ("arithmetic", "*="),
    "&": ("arithmetic", "|"),
    "|": ("arithmetic", "&"),
    "<<": ("arithmetic", ">>"),
    ">>": ("arithmetic", "<<"),
}


@dataclass(frozen=True)
class Dialect:
    name: str
    suffixes: tuple[str, ...]
    grammar: tuple[str, str]
    """PyPI module and the function in it that returns the language pointer."""
    roles: Mapping[str, str]
    swaps: Mapping[str, Swap]
    opposites: Mapping[str, str]
    """Functions whose confusion is a classic bug, keyed by the last part of the callee."""
    conversions: Mapping[str, str]
    """Calls that can be dropped, mapped to the kind of input that shows the difference."""
    clones: frozenset[str] = field(default_factory=frozenset)
    """Functions and methods that exist to make a copy."""
    containers: frozenset[str] = field(default_factory=frozenset)
    """Functions that make a copy when they get a container of their own kind."""
    never: str = "false && ({})"
    always: str = "true || ({})"
    """Compiled languages keep the original condition so that its variables still count as used."""
    drop: str = "if false {{ {} }}"
    empty_block: str = "{}"
    null: str = "null"
    typed: bool = True
    """True when a wrong type is a compile error, so changing one would waste a build."""
    separator: str = "."
    noise: str = ""
    """Extra callee pattern, for the logging and printing habits of this language."""
    quiet: frozenset[str] = field(default_factory=frozenset)
    """Functions that exist for debugging output."""


_PYTHON = Dialect(
    name="python",
    suffixes=(".py",),
    grammar=("tree_sitter_python", "language"),
    roles={
        "function_definition": "function",
        "lambda": "lambda",
        "class_definition": "class",
        "if_statement": "if",
        "elif_clause": "if",
        "conditional_expression": "ternary",
        "if_clause": "filter",
        "while_statement": "while",
        "comparison_operator": "operation",
        "boolean_operator": "operation",
        "binary_operator": "operation",
        "augmented_assignment": "operation",
        "not_operator": "not",
        "unary_operator": "minus",
        "return_statement": "return",
        "expression_statement": "statement",
        "delete_statement": "delete",
        "assignment": "assign",
        "call": "call",
        "await": "await",
        "except_clause": "handler",
        "raise_statement": "throw",
        "integer": "number",
        "float": "number",
        "string": "string",
        "concatenated_string": "string",
        "true": "boolean",
        "false": "boolean",
        "list": "collection",
        "set": "collection",
        "dictionary": "collection",
        "subscript": "subscript",
        "break_statement": "break",
        "continue_statement": "continue",
        "import_statement": "skip",
        "import_from_statement": "skip",
        "future_import_statement": "skip",
        "assert_statement": "skip",
        "type_alias_statement": "skip",
        "type": "skip",
        "decorator": "skip",
        "global_statement": "skip",
        "nonlocal_statement": "skip",
    },
    swaps=_SHARED_SWAPS
    | {
        "is": ("equality", "is not"),
        "is not": ("equality", "is"),
        "in": ("equality", "not in"),
        "not in": ("equality", "in"),
        "and": ("logic", "or"),
        "or": ("logic", "and"),
        "//": ("arithmetic", "/"),
        "//=": ("arithmetic", "/="),
        "**": ("arithmetic", "*"),
    },
    opposites={
        "min": "max",
        "max": "min",
        "any": "all",
        "all": "any",
        "floor": "ceil",
        "ceil": "floor",
        "startswith": "endswith",
        "endswith": "startswith",
        "lstrip": "rstrip",
        "rstrip": "lstrip",
    },
    conversions={
        "strip": "surrounding whitespace",
        "lower": "upper case letters",
        "upper": "lower case letters",
        "casefold": "upper case letters",
        "title": "lower case words",
        "capitalize": "a lower case first letter",
        "abs": "a negative number",
        "round": "more decimals than are kept",
        "sorted": "items that are not in order yet",
    },
    clones=frozenset({"copy", "deepcopy"}),
    containers=frozenset({"dict", "list", "set"}),
    never="False",
    always="True",
    drop="pass",
    empty_block="pass",
    null="None",
    typed=False,
    noise=r"print|pprint|warnings\.warn|traceback\.\w+|sys\.std(err|out)\.\w+|gc\.collect",
    quiet=frozenset({"__repr__", "__rich_repr__", "_repr_html_", "__del__"}),
)

_SCRIPT_ROLES = {
    "function_declaration": "function",
    "function_expression": "function",
    "generator_function_declaration": "function",
    "generator_function": "function",
    "method_definition": "function",
    "arrow_function": "function",
    "class_declaration": "class",
    "class": "class",
    "abstract_class_declaration": "class",
    "if_statement": "if",
    "ternary_expression": "ternary",
    "while_statement": "while",
    "do_statement": "while",
    "binary_expression": "operation",
    "augmented_assignment_expression": "operation",
    "update_expression": "update",
    "unary_expression": "not",
    "return_statement": "return",
    "expression_statement": "statement",
    "assignment_expression": "assign",
    "variable_declarator": "assign",
    "call_expression": "call",
    "await_expression": "await",
    "optional_chain": "optional",
    "catch_clause": "handler",
    "throw_statement": "throw",
    "number": "number",
    "string": "string",
    "template_string": "string",
    "true": "boolean",
    "false": "boolean",
    "array": "collection",
    "object": "collection",
    "subscript_expression": "subscript",
    "break_statement": "break",
    "continue_statement": "continue",
    "import_statement": "skip",
    "decorator": "skip",
    "regex": "skip",
    "jsx_attribute": "skip",
    # TypeScript only
    "interface_declaration": "skip",
    "type_alias_declaration": "skip",
    "ambient_declaration": "skip",
    "enum_declaration": "skip",
    "function_signature": "skip",
    "abstract_method_signature": "skip",
    "type_annotation": "skip",
    "type_arguments": "skip",
    "type_parameters": "skip",
    "literal_type": "skip",
    "union_type": "skip",
    "object_type": "skip",
}


def _script(name: str, suffixes: tuple[str, ...], grammar: tuple[str, str]) -> Dialect:
    return Dialect(
        name=name,
        suffixes=suffixes,
        grammar=grammar,
        roles=_SCRIPT_ROLES,
        swaps=_SHARED_SWAPS
        | {
            "===": ("equality", "!=="),
            "!==": ("equality", "==="),
            "??": ("nullish", "||"),
            "**": ("arithmetic", "*"),
            "++": ("arithmetic", "--"),
            "--": ("arithmetic", "++"),
        },
        opposites={
            "min": "max",
            "max": "min",
            "some": "every",
            "every": "some",
            "floor": "ceil",
            "ceil": "floor",
            "startsWith": "endsWith",
            "endsWith": "startsWith",
        },
        conversions={
            "trim": "surrounding whitespace",
            "toLowerCase": "upper case letters",
            "toUpperCase": "lower case letters",
            "abs": "a negative number",
            "round": "a fraction",
            "sort": "items that are not in order yet",
            "reverse": "more than one item",
        },
        clones=frozenset({"structuredClone", "cloneDeep", "clone", "slice"}),
        containers=frozenset({"from"}),
        never="false",
        always="true",
        drop=";",
        null="undefined",
        typed=False,
        noise=r"console\.\w+|debug",
    )


_JAVASCRIPT = _script(
    "javascript", (".js", ".jsx", ".mjs", ".cjs"), ("tree_sitter_javascript", "language")
)
_TYPESCRIPT = _script(
    "typescript", (".ts", ".mts", ".cts"), ("tree_sitter_typescript", "language_typescript")
)
_TSX = _script("typescript", (".tsx",), ("tree_sitter_typescript", "language_tsx"))

_GO = Dialect(
    name="go",
    suffixes=(".go",),
    grammar=("tree_sitter_go", "language"),
    roles={
        "function_declaration": "function",
        "method_declaration": "function",
        "func_literal": "function",
        "if_statement": "if",
        "binary_expression": "operation",
        "assignment_statement": "assign",
        "inc_statement": "update",
        "dec_statement": "update",
        "unary_expression": "not",
        "return_statement": "return",
        "expression_statement": "statement",
        "call_expression": "call",
        "int_literal": "number",
        "float_literal": "number",
        "interpreted_string_literal": "string",
        "raw_string_literal": "string",
        "true": "boolean",
        "false": "boolean",
        "composite_literal": "collection",
        "index_expression": "subscript",
        "break_statement": "break",
        "continue_statement": "continue",
        "import_declaration": "skip",
        "package_clause": "skip",
        "type_declaration": "skip",
        "defer_statement": "skip",
        "go_statement": "skip",
        "parameter_list": "skip",
    },
    swaps=_SHARED_SWAPS | {"++": ("arithmetic", "--"), "--": ("arithmetic", "++")},
    opposites={
        "min": "max",
        "max": "min",
        "Min": "Max",
        "Max": "Min",
        "Floor": "Ceil",
        "Ceil": "Floor",
        "HasPrefix": "HasSuffix",
        "HasSuffix": "HasPrefix",
    },
    conversions={
        "TrimSpace": "surrounding whitespace",
        "ToLower": "upper case letters",
        "ToUpper": "lower case letters",
        "Abs": "a negative number",
        "Round": "a fraction",
    },
    null="nil",
    noise=r"fmt\.(Fp|P)rint\w*|slog\.\w+|print|println",
    quiet=frozenset({"GoString"}),
)

_RUST = Dialect(
    name="rust",
    suffixes=(".rs",),
    grammar=("tree_sitter_rust", "language"),
    roles={
        "function_item": "function",
        "closure_expression": "lambda",
        "impl_item": "class",
        "trait_item": "class",
        "if_expression": "if",
        "while_expression": "while",
        "binary_expression": "operation",
        "compound_assignment_expr": "operation",
        "unary_expression": "not",
        "return_expression": "return",
        "expression_statement": "statement",
        "assignment_expression": "assign",
        "call_expression": "call",
        "await_expression": "await",
        "integer_literal": "number",
        "float_literal": "number",
        "string_literal": "string",
        "raw_string_literal": "string",
        "boolean_literal": "boolean",
        "index_expression": "subscript",
        "break_expression": "break",
        "continue_expression": "continue",
        "use_declaration": "skip",
        "attribute_item": "skip",
        "inner_attribute_item": "skip",
        "macro_definition": "skip",
        "macro_invocation": "skip",
        "type_item": "skip",
        "struct_item": "skip",
        "enum_item": "skip",
        "parameters": "skip",
        "match_pattern": "pattern",
        "generic_type": "skip",
        "array_type": "skip",
    },
    swaps=_SHARED_SWAPS,
    opposites={
        "min": "max",
        "max": "min",
        "any": "all",
        "all": "any",
        "floor": "ceil",
        "ceil": "floor",
        "starts_with": "ends_with",
        "ends_with": "starts_with",
    },
    conversions={"trim": "surrounding whitespace", "abs": "a negative number"},
    null="None",
    quiet=frozenset({"fmt"}),
)

_JAVA = Dialect(
    name="java",
    suffixes=(".java",),
    grammar=("tree_sitter_java", "language"),
    roles={
        "method_declaration": "function",
        "constructor_declaration": "function",
        "lambda_expression": "lambda",
        "class_declaration": "class",
        "record_declaration": "class",
        "enum_declaration": "class",
        "interface_declaration": "class",
        "if_statement": "if",
        "ternary_expression": "ternary",
        "while_statement": "while",
        "do_statement": "while",
        "binary_expression": "operation",
        "assignment_expression": "assign",
        "variable_declarator": "assign",
        "update_expression": "update",
        "unary_expression": "not",
        "return_statement": "return",
        "expression_statement": "statement",
        "method_invocation": "call",
        "object_creation_expression": "new",
        "catch_clause": "handler",
        "throw_statement": "throw",
        "decimal_integer_literal": "number",
        "decimal_floating_point_literal": "number",
        "string_literal": "string",
        "true": "boolean",
        "false": "boolean",
        "array_access": "subscript",
        "break_statement": "break",
        "continue_statement": "continue",
        "import_declaration": "skip",
        "package_declaration": "skip",
        "marker_annotation": "skip",
        "annotation": "skip",
        "assert_statement": "skip",
        "type_arguments": "skip",
        "enum_constant": "skip",
        "switch_label": "skip",
    },
    swaps=_SHARED_SWAPS | {"++": ("arithmetic", "--"), "--": ("arithmetic", "++")},
    opposites={
        "min": "max",
        "max": "min",
        "anyMatch": "allMatch",
        "allMatch": "anyMatch",
        "floor": "ceil",
        "ceil": "floor",
        "startsWith": "endsWith",
        "endsWith": "startsWith",
    },
    conversions={
        "trim": "surrounding whitespace",
        "strip": "surrounding whitespace",
        "toLowerCase": "upper case letters",
        "toUpperCase": "lower case letters",
        "abs": "a negative number",
    },
    drop="if (false) {{ {} }}",
    noise=r"System\.(out|err)\.\w+|\w+\.printStackTrace",
    quiet=frozenset({"toString", "hashCode"}),
)

DIALECTS: tuple[Dialect, ...] = (_PYTHON, _JAVASCRIPT, _TYPESCRIPT, _TSX, _GO, _RUST, _JAVA)

_BY_SUFFIX = {suffix: dialect for dialect in DIALECTS for suffix in dialect.suffixes}


def dialect_for(path: str) -> Dialect | None:
    """The dialect of a source file, or None when testbite cannot mutate this kind of file."""
    if path.endswith(".d.ts"):
        return None
    return _BY_SUFFIX.get(PurePosixPath(path).suffix.lower())


@cache
def _parser(grammar: tuple[str, str]) -> Any:
    from tree_sitter import Language, Parser

    module, function = grammar
    return Parser(Language(getattr(importlib.import_module(module), function)()))


def parse(source: bytes, dialect: Dialect) -> Tree:
    return _parser(dialect.grammar).parse(source)


def has_errors(path: str, source: bytes) -> bool:
    """True for a file with syntax errors, or with syntax that is too new for the grammar."""
    dialect = dialect_for(path)
    return dialect is not None and parse(source, dialect).root_node.has_error
