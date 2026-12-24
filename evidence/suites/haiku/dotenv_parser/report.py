import io
import re

import pytest

from dotenv_parser import (
    Binding,
    Error,
    Original,
    Position,
    Reader,
    _double_quote_escapes,
    _single_quote_escapes,
    decode_escapes,
    make_regex,
    parse_binding,
    parse_key,
    parse_stream,
    parse_unquoted_value,
    parse_value,
)


def reader_for(text):
    return Reader(io.StringIO(text))


def parse(text):
    return list(parse_stream(io.StringIO(text)))


def pairs(text):
    return [(b.key, b.value) for b in parse(text) if b.key is not None]


# ---------------------------------------------------------------------------
# make_regex
# ---------------------------------------------------------------------------

def test_make_regex_applies_unicode_flag():
    assert make_regex(r"\w+").flags & re.UNICODE


def test_make_regex_applies_extra_flags():
    assert make_regex("abc", extra_flags=re.IGNORECASE).match("ABC")


# ---------------------------------------------------------------------------
# Position
# ---------------------------------------------------------------------------

def test_position_start_is_zero_chars_line_one():
    p = Position.start()
    assert p.chars == 0
    assert p.line == 1


def test_position_advance_counts_chars_and_all_newline_styles():
    p = Position.start()
    p.advance("a\nb\r\nc\rd")
    assert p.chars == 8
    assert p.line == 4


def test_position_advance_empty_string_is_noop():
    p = Position(chars=3, line=2)
    p.advance("")
    assert p.chars == 3
    assert p.line == 2


def test_position_set_copies_values():
    src = Position(chars=5, line=3)
    dst = Position.start()
    dst.set(src)
    assert dst.chars == 5
    assert dst.line == 3


# ---------------------------------------------------------------------------
# Reader
# ---------------------------------------------------------------------------

def test_reader_strips_single_leading_bom():
    assert reader_for("\ufeffKEY=1").string == "KEY=1"


def test_reader_strips_only_one_bom():
    assert reader_for("\ufeff\ufeffKEY=1").string == "\ufeffKEY=1"


def test_reader_has_next_and_peek():
    r = reader_for("ab")
    assert r.has_next()
    assert r.peek(1) == "a"
    assert r.peek(5) == "ab"
    r.read(2)
    assert not r.has_next()
    assert r.peek(1) == ""


def test_reader_read_returns_and_advances():
    r = reader_for("abcd")
    assert r.read(2) == "ab"
    assert r.peek(2) == "cd"


def test_reader_read_past_end_raises():
    with pytest.raises(Error):
        reader_for("ab").read(3)


def test_reader_read_regex_returns_groups_and_advances():
    r = reader_for("key=value")
    groups = r.read_regex(make_regex(r"(\w+)=(\w+)"))
    assert tuple(groups) == ("key", "value")
    assert not r.has_next()


def test_reader_read_regex_no_match_raises_without_advancing():
    r = reader_for("123")
    with pytest.raises(Error):
        r.read_regex(make_regex(r"[a-z]+"))
    assert r.peek(3) == "123"


def test_reader_get_marked_returns_text_since_mark():
    r = reader_for("hello world")
    r.read(2)
    r.set_mark()
    r.read(3)
    assert r.get_marked() == Original(string="llo", line=1)


def test_reader_get_marked_records_line_of_mark():
    r = reader_for("a\nb\nc")
    r.read(4)  # "a\nb\n"
    r.set_mark()
    r.read(1)
    assert r.get_marked() == Original(string="c", line=3)


# ---------------------------------------------------------------------------
# decode_escapes
# ---------------------------------------------------------------------------

def test_decode_double_quote_escapes():
    assert decode_escapes(_double_quote_escapes, r"\n\t\"\\") == '\n\t"\\'


def test_decode_single_quote_escapes_handles_quote():
    assert decode_escapes(_single_quote_escapes, r"it\'s") == "it's"


def test_decode_single_quote_escapes_leaves_newline_escape_alone():
    assert decode_escapes(_single_quote_escapes, r"a\nb") == r"a\nb"


def test_decode_escapes_leaves_unknown_escapes_alone():
    assert decode_escapes(_double_quote_escapes, r"\$x") == r"\$x"


# ---------------------------------------------------------------------------
# Low-level parse helpers
# ---------------------------------------------------------------------------

def test_parse_key_returns_none_for_comment_without_consuming():
    r = reader_for("#x")
    assert parse_key(r) is None
    assert r.peek(2) == "#x"


def test_parse_key_unquoted_stops_at_equals():
    r = reader_for("KEY=1")
    assert parse_key(r) == "KEY"
    assert r.peek(1) == "="


def test_parse_key_single_quoted_allows_spaces():
    r = reader_for("'a b'=1")
    assert parse_key(r) == "a b"
    assert r.peek(1) == "="


def test_parse_unquoted_value_strips_inline_comment_and_trailing_space():
    r = reader_for("v   # c\nnext")
    assert parse_unquoted_value(r) == "v"
    assert r.peek(1) == "\n"


def test_parse_unquoted_value_keeps_hash_without_preceding_space():
    assert parse_unquoted_value(reader_for("a#b\n")) == "a#b"


# The empty-value branch of parse_value (char in "", "\n", "\r") returns ""
# directly. Its observable behaviour is identical to falling through to
# parse_unquoted_value, which also matches "" at these positions and returns
# "" without consuming input. So a mutant that removes this branch is
# behaviourally equivalent and cannot be killed by any input-output test.
# The tests below pin down the contract of the branch itself for all three
# terminators, so any change that alters it is caught.

def test_parse_value_empty_before_newline_does_not_consume():
    r = reader_for("\nZ")
    assert parse_value(r) == ""
    assert r.peek(1) == "\n"


def test_parse_value_empty_before_carriage_return_does_not_consume():
    r = reader_for("\rZ")
    assert parse_value(r) == ""
    assert r.peek(1) == "\r"


def test_parse_value_empty_at_end_of_input():
    r = reader_for("")
    assert parse_value(r) == ""
    assert not r.has_next()


def test_parse_value_single_quoted():
    assert parse_value(reader_for("'x'")) == "x"


def test_parse_value_unterminated_quote_raises():
    with pytest.raises(Error):
        parse_value(reader_for('"abc'))


def test_parse_binding_key_value():
    b = parse_binding(reader_for("K=v\n"))
    assert b == Binding(
        key="K",
        value="v",
        original=Original(string="K=v\n", line=1),
        error=False,
    )


def test_parse_binding_empty_input_returns_empty_binding():
    b = parse_binding(reader_for(""))
    assert b == Binding(
        key=None,
        value=None,
        original=Original(string="", line=1),
        error=False,
    )


def test_parse_binding_error_consumes_rest_of_line():
    r = reader_for('K="x\nL=1\n')
    b = parse_binding(r)
    assert b.error is True
    assert b.key is None
    assert b.value is None
    assert b.original == Original(string='K="x\n', line=1)
    assert r.peek(1) == "L"


def test_error_is_exception_subclass():
    assert issubclass(Error, Exception)


# ---------------------------------------------------------------------------
# parse_stream: basic structure
# ---------------------------------------------------------------------------

def test_empty_input_yields_nothing():
    assert parse("") == []


def test_whitespace_only_input_has_no_keys_and_no_errors():
    bindings = parse("  \n\t\n")
    assert all(b.key is None and b.error is False for b in bindings)


def test_simple_pair():
    assert pairs("KEY=value\n") == [("KEY", "value")]


def test_multiple_pairs_keep_order():
    assert pairs("A=1\nB=2\nC=3\n") == [("A", "1"), ("B", "2"), ("C", "3")]


def test_comment_line_yields_binding_without_key():
    assert parse("# note\n") == [
        Binding(
            key=None,
            value=None,
            original=Original(string="# note\n", line=1),
            error=False,
        )
    ]


def test_comment_between_bindings_is_ignored_for_pairs():
    assert pairs("A=1\n# skip\nB=2\n") == [("A", "1"), ("B", "2")]


def test_indented_comment_is_ignored_for_pairs():
    assert pairs("  # indented\nA=1") == [("A", "1")]


def test_blank_lines_between_bindings_are_skipped():
    assert pairs("A=1\n\n\nB=2\n") == [("A", "1"), ("B", "2")]


def test_leading_whitespace_is_ignored():
    assert pairs("   KEY=1\n") == [("KEY", "1")]


def test_trailing_whitespace_after_unquoted_value_is_removed():
    assert pairs("KEY=1   \n") == [("KEY", "1")]


def test_whitespace_around_equals_is_allowed():
    assert pairs("KEY = value\n") == [("KEY", "value")]


def test_value_may_contain_equals_sign():
    assert pairs("KEY=a=b\n") == [("KEY", "a=b")]


def test_key_without_equals_has_none_value():
    assert parse("KEY\n") == [
        Binding(
            key="KEY",
            value=None,
            original=Original(string="KEY\n", line=1),
            error=False,
        )
    ]


def test_key_without_equals_at_end_of_input():
    assert pairs("KEY") == [("KEY", None)]


def test_bom_is_stripped_from_first_key():
    assert pairs("\ufeffKEY=1\n") == [("KEY", "1")]


# ---------------------------------------------------------------------------
# parse_stream: keys
# ---------------------------------------------------------------------------

KEY_CASES = [
    ("KEY=1\n", "KEY"),
    ("export KEY=1\n", "KEY"),
    ("export\tKEY=1\n", "KEY"),
    ("exportKEY=1\n", "exportKEY"),
    ("  KEY=1\n", "KEY"),
    ("'my key'=1\n", "my key"),
    ("KEY.name-1=1\n", "KEY.name-1"),
]


@pytest.mark.parametrize("text,expected_key", KEY_CASES)
def test_key_parsing(text, expected_key):
    assert pairs(text)[0][0] == expected_key


def test_export_key_without_value():
    assert pairs("export KEY\n") == [("KEY", None)]


# ---------------------------------------------------------------------------
# parse_stream: values
# ---------------------------------------------------------------------------

UNQUOTED_CASES = [
    ("KEY=value\n", "value"),
    ("KEY=value", "value"),
    ("KEY=value # comment\n", "value"),
    ("KEY=value#not a comment\n", "value#not a comment"),
    ("KEY=  padded  \n", "padded"),
    ("KEY=a=b\n", "a=b"),
    ("KEY=#novalue\n", "#novalue"),
    ("KEY= # comment\n", ""),
    ("KEY=\n", ""),
    ("KEY=", ""),
    ("KEY=\r\n", ""),
    ("KEY=\r", ""),
]

QUOTED_CASES = [
    ('KEY=""\n', ""),
    ("KEY=''\n", ""),
    ("KEY='hello world'\n", "hello world"),
    ("KEY='a # b'\n", "a # b"),
    ("KEY='it\\'s'\n", "it's"),
    ("KEY='a\\\\b'\n", "a\\b"),
    ("KEY='a\\nb'\n", "a\\nb"),
    ('KEY="hello world"\n', "hello world"),
    ('KEY="a\\nb"\n', "a\nb"),
    ('KEY="tab\\there"\n', "tab\there"),
    ('KEY="say \\"hi\\""\n', 'say "hi"'),
    ('KEY="back\\\\slash"\n', "back\\slash"),
    ('KEY="trailing\\\\"\n', "trailing\\"),
    ('KEY="\\$HOME"\n', "\\$HOME"),
    ('KEY="a # b"\n', "a # b"),
    ('KEY="x" # comment\n', "x"),
]


@pytest.mark.parametrize("text,expected", UNQUOTED_CASES + QUOTED_CASES)
def test_value_parsing(text, expected):
    assert pairs(text) == [("KEY", expected)]


def test_single_quoted_value_may_span_lines():
    assert pairs("KEY='line1\nline2'\n") == [("KEY", "line1\nline2")]


def test_double_quoted_value_may_span_lines():
    assert pairs('KEY="one\ntwo"\n') == [("KEY", "one\ntwo")]


# ---------------------------------------------------------------------------
# parse_stream: errors
# ---------------------------------------------------------------------------

ERROR_CASES = [
    "=value\n",
    'KEY="unterminated\n',
    "KEY='unterminated\n",
    "KEY NAME=value\n",
    'KEY="a" junk\n',
    "KEY='a'b\n",
]


@pytest.mark.parametrize("text", ERROR_CASES)
def test_malformed_line_yields_error_binding(text):
    bindings = parse(text)
    assert len(bindings) == 1
    assert bindings[0].error is True
    assert bindings[0].key is None
    assert bindings[0].value is None
    assert bindings[0].original.line == 1


def test_error_does_not_stop_following_bindings():
    assert [b.error for b in parse('BAD="x\nGOOD=2\n')] == [True, False]
    assert pairs('BAD="x\nGOOD=2\n') == [("GOOD", "2")]


def test_error_line_is_recovered_and_line_numbers_stay_correct():
    bindings = parse("A=1\n=oops\nC=3\n")
    assert [b.error for b in bindings] == [False, True, False]
    assert bindings[2].key == "C"
    assert bindings[2].original.line == 3


# ---------------------------------------------------------------------------
# parse_stream: line tracking and original text
# ---------------------------------------------------------------------------

def test_original_line_numbers_increase():
    lines = [b.original.line for b in parse("A=1\nB=2\nC=3\n")]
    assert lines == [1, 2, 3]


def test_original_string_includes_line_terminator():
    assert parse("A=1\nB=2\n")[1].original.string == "B=2\n"


def test_crlf_line_endings():
    text = "A=1\r\nB=2\r\n"
    assert pairs(text) == [("A", "1"), ("B", "2")]
    bindings = parse(text)
    assert [b.original.line for b in bindings] == [1, 2]
    assert bindings[1].original.string == "B=2\r\n"


def test_cr_only_line_endings():
    text = "A=1\rB=2\r"
    assert pairs(text) == [("A", "1"), ("B", "2")]
    assert [b.original.line for b in parse(text)] == [1, 2]


def test_multiline_quoted_value_advances_line_count():
    text = 'A="one\ntwo"\nB=3\n'
    assert pairs(text) == [("A", "one\ntwo"), ("B", "3")]
    assert parse(text)[1].original.line == 3
