"""Regression tests for the dotenv_parser module.

Run with:  pytest -q test_dotenv_parser.py
"""

import io
import re
from collections.abc import Iterator

import pytest

import dotenv_parser as dp


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def parse(text):
    """Every binding produced for ``text``, including blank, comment and error ones."""
    return list(dp.parse_stream(io.StringIO(text)))


def assignments(text):
    """(key, value) for every successfully parsed assignment, in order."""
    return [
        (b.key, b.value)
        for b in parse(text)
        if b.key is not None and not b.error
    ]


def reader_for(text):
    return dp.Reader(io.StringIO(text))


# ---------------------------------------------------------------------------
# make_regex
# ---------------------------------------------------------------------------

def test_make_regex_enables_unicode_flag():
    pattern = dp.make_regex(r"\w+")
    assert pattern.flags & re.UNICODE
    assert pattern.match("héllo").group(0) == "héllo"


def test_make_regex_applies_extra_flags():
    pattern = dp.make_regex("abc", extra_flags=re.IGNORECASE)
    assert pattern.match("ABC") is not None


def test_make_regex_is_case_sensitive_by_default():
    assert dp.make_regex("abc").match("ABC") is None


# ---------------------------------------------------------------------------
# Position
# ---------------------------------------------------------------------------

def test_position_start_is_zero_chars_on_line_one():
    pos = dp.Position.start()
    assert (pos.chars, pos.line) == (0, 1)


def test_position_advance_counts_characters():
    pos = dp.Position.start()
    pos.advance("abc")
    assert (pos.chars, pos.line) == (3, 1)


@pytest.mark.parametrize(
    "text, newlines",
    [
        ("a\nb\n", 2),
        ("a\rb\r", 2),
        ("a\r\nb\r\n", 2),
        ("\r\n", 1),
        ("\n\n\n", 3),
        ("no newline", 0),
        ("", 0),
    ],
)
def test_position_advance_counts_each_newline_once(text, newlines):
    pos = dp.Position.start()
    pos.advance(text)
    assert pos.chars == len(text)
    assert pos.line == 1 + newlines


def test_position_set_copies_both_fields():
    src = dp.Position(chars=7, line=3)
    dst = dp.Position.start()
    dst.set(src)
    assert (dst.chars, dst.line) == (7, 3)


# ---------------------------------------------------------------------------
# Reader
# ---------------------------------------------------------------------------

def test_reader_strips_leading_bom():
    assert reader_for("\ufeffKEY=1").string == "KEY=1"


def test_reader_keeps_bom_that_is_not_at_start():
    assert reader_for("A\ufeff=1").string == "A\ufeff=1"


def test_reader_empty_input_has_no_next():
    assert not reader_for("").has_next()


def test_reader_has_next_until_consumed():
    r = reader_for("ab")
    assert r.has_next()
    r.read(2)
    assert not r.has_next()


def test_reader_peek_does_not_advance():
    r = reader_for("abc")
    assert r.peek(2) == "ab"
    assert r.position.chars == 0


def test_reader_peek_past_end_returns_available_text():
    assert reader_for("a").peek(5) == "a"
    assert reader_for("").peek(1) == ""


def test_reader_read_advances_position():
    r = reader_for("abc")
    assert r.read(2) == "ab"
    assert r.position.chars == 2
    assert r.read(1) == "c"


def test_reader_read_past_end_raises_and_keeps_position():
    r = reader_for("ab")
    with pytest.raises(dp.Error):
        r.read(3)
    assert r.position.chars == 0


def test_reader_read_regex_returns_groups_and_advances():
    r = reader_for("key=val")
    assert r.read_regex(dp.make_regex(r"(\w+)=(\w+)")) == ("key", "val")
    assert r.position.chars == 7


def test_reader_read_regex_without_groups_returns_empty_tuple():
    r = reader_for("abc")
    assert r.read_regex(dp.make_regex("ab")) == ()
    assert r.position.chars == 2


def test_reader_read_regex_matches_from_current_position():
    r = reader_for("xab")
    r.read(1)
    r.read_regex(dp.make_regex("ab"))
    assert r.position.chars == 3


def test_reader_read_regex_no_match_raises_and_keeps_position():
    r = reader_for("abc")
    with pytest.raises(dp.Error):
        r.read_regex(dp.make_regex("x"))
    assert r.position.chars == 0


def test_reader_get_marked_returns_text_since_mark():
    r = reader_for("abcdef")
    r.read(2)
    r.set_mark()
    r.read(3)
    assert r.get_marked() == dp.Original(string="cde", line=1)


def test_reader_get_marked_line_follows_marked_position():
    r = reader_for("a\nbc")
    r.read(2)  # consume "a\n"
    r.set_mark()
    r.read(2)
    assert r.get_marked() == dp.Original(string="bc", line=2)


# ---------------------------------------------------------------------------
# decode_escapes
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "escaped, expected",
    [
        (r"\\", "\\"),
        (r"\'", "'"),
        (r'\"', '"'),
        (r"\a", "\a"),
        (r"\b", "\b"),
        (r"\f", "\f"),
        (r"\n", "\n"),
        (r"\r", "\r"),
        (r"\t", "\t"),
        (r"\v", "\v"),
    ],
)
def test_decode_double_quote_escapes(escaped, expected):
    assert dp.decode_escapes(dp._double_quote_escapes, escaped) == expected


@pytest.mark.parametrize(
    "escaped, expected",
    [
        (r"\\", "\\"),
        (r"\'", "'"),
    ],
)
def test_decode_single_quote_escapes(escaped, expected):
    assert dp.decode_escapes(dp._single_quote_escapes, escaped) == expected


@pytest.mark.parametrize("text", [r"\n", r"\t", r'\"', r"\x41", r"\q"])
def test_single_quote_decoder_leaves_other_escapes_alone(text):
    assert dp.decode_escapes(dp._single_quote_escapes, text) == text


@pytest.mark.parametrize("text", [r"\x41", r"\q", r"\u0041", r"\z"])
def test_double_quote_decoder_leaves_unknown_escapes_alone(text):
    assert dp.decode_escapes(dp._double_quote_escapes, text) == text


def test_decode_escapes_is_single_pass_left_to_right():
    # `\\n` is an escaped backslash followed by a literal `n`, not a newline.
    assert dp.decode_escapes(dp._double_quote_escapes, r"\\n") == r"\n"


def test_decode_escapes_leaves_plain_text_unchanged():
    assert dp.decode_escapes(dp._double_quote_escapes, "plain text é") == "plain text é"


# ---------------------------------------------------------------------------
# parse_key
# ---------------------------------------------------------------------------

def test_parse_key_reads_unquoted_key_and_stops_at_equals():
    r = reader_for("KEY=1")
    assert dp.parse_key(r) == "KEY"
    assert r.position.chars == 3


@pytest.mark.parametrize(
    "text, key",
    [
        ("a.b-c_d=1", "a.b-c_d"),
        ("KEY =1", "KEY"),
        ("'my key'=1", "my key"),
        ("'a=b'=1", "a=b"),
    ],
)
def test_parse_key_variants(text, key):
    assert dp.parse_key(reader_for(text)) == key


def test_parse_key_returns_none_for_comment_without_consuming():
    r = reader_for("# note")
    assert dp.parse_key(r) is None
    assert r.position.chars == 0


@pytest.mark.parametrize("text", ["=value", "''=1", "'unterminated=1"])
def test_parse_key_rejects_invalid_keys(text):
    with pytest.raises(dp.Error):
        dp.parse_key(reader_for(text))


# ---------------------------------------------------------------------------
# parse_unquoted_value / parse_value
# ---------------------------------------------------------------------------

def test_parse_unquoted_value_stops_before_newline():
    r = reader_for("value\nnext")
    assert dp.parse_unquoted_value(r) == "value"
    assert r.position.chars == 5


@pytest.mark.parametrize(
    "text, value",
    [
        ("value # comment", "value"),
        ("value\t# comment", "value"),
        ("value#not a comment", "value#not a comment"),
        ("a b c", "a b c"),
        ("value   ", "value"),
        ("#hash", "#hash"),
        ("x=y", "x=y"),
    ],
)
def test_parse_unquoted_value_strips_inline_comment_and_trailing_space(text, value):
    assert dp.parse_unquoted_value(reader_for(text)) == value


def test_parse_value_empty_at_end_of_input():
    assert dp.parse_value(reader_for("")) == ""


@pytest.mark.parametrize("line_break", ["\n", "\r\n", "\r"])
def test_parse_value_empty_before_line_break_without_consuming(line_break):
    r = reader_for(line_break + "X")
    assert dp.parse_value(r) == ""
    assert r.position.chars == 0


def test_parse_value_single_quoted_consumes_quotes():
    r = reader_for("'abc' tail")
    assert dp.parse_value(r) == "abc"
    assert r.position.chars == 5


def test_parse_value_double_quoted_consumes_quotes():
    r = reader_for('"abc" tail')
    assert dp.parse_value(r) == "abc"
    assert r.position.chars == 5


def test_parse_value_unquoted_strips_comment():
    assert dp.parse_value(reader_for("bare # c\n")) == "bare"


# ---------------------------------------------------------------------------
# parse_binding / parse_stream structure
# ---------------------------------------------------------------------------

def test_parse_binding_consumes_exactly_one_assignment():
    r = reader_for("A=1\nB=2\n")
    binding = dp.parse_binding(r)
    assert binding == dp.Binding("A", "1", dp.Original("A=1\n", 1), False)
    assert r.position.chars == 4


def test_parse_stream_returns_iterator():
    it = dp.parse_stream(io.StringIO("A=1"))
    assert isinstance(it, Iterator)
    assert next(it).key == "A"


def test_empty_input_yields_nothing():
    assert parse("") == []


def test_binding_and_original_field_names_are_stable():
    assert dp.Binding._fields == ("key", "value", "original", "error")
    assert dp.Original._fields == ("string", "line")


def test_error_class_is_an_exception():
    assert issubclass(dp.Error, Exception)


def test_binding_for_bom_prefixed_input():
    assert assignments("\ufeffKEY=1\n") == [("KEY", "1")]


# ---------------------------------------------------------------------------
# Unquoted assignments
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "line, expected",
    [
        ("KEY=value", "value"),
        ("KEY=", ""),
        ("KEY", None),
        ("KEY =value", "value"),
        ("KEY = value", "value"),
        ("KEY=  value  ", "value"),
        ("KEY=a=b", "a=b"),
        ("KEY==b", "=b"),
        ("KEY=http://x/?a=b&c=d", "http://x/?a=b&c=d"),
        ("KEY=it's", "it's"),
        ('KEY=say "hi"', 'say "hi"'),
        ("KEY=héllo wörld", "héllo wörld"),
        ("KEY=#novalue", "#novalue"),
        ("KEY= # comment", ""),
        ("KEY=   # comment", ""),
        ("KEY=value # comment", "value"),
        ("KEY=value\t# comment", "value"),
        ("KEY=value#not-a-comment", "value#not-a-comment"),
        ("KEY=value   ", "value"),
    ],
)
def test_unquoted_assignments(line, expected):
    assert assignments(line + "\n") == [("KEY", expected)]
    assert assignments(line) == [("KEY", expected)]


# ---------------------------------------------------------------------------
# Quoted assignments
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "line, expected",
    [
        (r'KEY="value"', "value"),
        (r"KEY='value'", "value"),
        (r'KEY=""', ""),
        (r"KEY=''", ""),
        (r'KEY=" spaced "', " spaced "),
        (r'KEY="a # b"', "a # b"),
        (r"KEY='a # b'", "a # b"),
        (r'KEY="x" # comment', "x"),
        (r'KEY="x"#comment', "x"),
        (r'KEY="x"   ', "x"),
        ("KEY='x'\t# c", "x"),
        (r'KEY="a\nb"', "a\nb"),
        (r"KEY='a\nb'", "a\\nb"),
        (r'KEY="tab\there"', "tab\there"),
        (r'KEY="say \"hi\""', 'say "hi"'),
        (r"KEY='it\'s'", "it's"),
        (r'KEY="it\'s"', "it's"),
        (r'KEY="back\\slash"', "back\\slash"),
        (r"KEY='back\\slash'", "back\\slash"),
        (r'KEY="C:\\"', "C:\\"),
        (r'KEY="\b\a\f\v\r"', "\b\a\f\v\r"),
        (r'KEY="\x41\q"', r"\x41\q"),
        (r"KEY='a\"b'", r'a\"b'),
    ],
)
def test_quoted_assignments(line, expected):
    assert assignments(line + "\n") == [("KEY", expected)]


def test_double_quoted_value_may_span_lines():
    text = 'A="one\ntwo"\nB=3\n'
    bindings = parse(text)
    assert [b.key for b in bindings] == ["A", "B"]
    assert bindings[0].value == "one\ntwo"
    assert bindings[0].original == dp.Original('A="one\ntwo"\n', 1)
    assert bindings[1].original.line == 3


def test_single_quoted_value_may_span_lines():
    text = "A='one\ntwo'\nB=3\n"
    assert assignments(text) == [("A", "one\ntwo"), ("B", "3")]
    assert parse(text)[1].original.line == 3


def test_quoted_value_with_crlf_inside_keeps_line_count():
    text = "A='x\r\ny'\r\nB=1\r\n"
    assert assignments(text) == [("A", "x\r\ny"), ("B", "1")]
    assert parse(text)[1].original.line == 3


# ---------------------------------------------------------------------------
# Keys, export prefix and quoted keys
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "line, key, value",
    [
        ("export KEY=value", "KEY", "value"),
        ("export\tKEY=value", "KEY", "value"),
        ("export   KEY=value", "KEY", "value"),
        ("  export KEY=value", "KEY", "value"),
        ("exportKEY=value", "exportKEY", "value"),
        ("export=value", "export", "value"),
        ("'my key'=value", "my key", "value"),
        ("'KEY'=value", "KEY", "value"),
        ("'KEY' = value", "KEY", "value"),
        ("'a=b'=c", "a=b", "c"),
    ],
)
def test_key_and_export_prefix_handling(line, key, value):
    assert assignments(line + "\n") == [(key, value)]


# ---------------------------------------------------------------------------
# Blank lines, comments and line endings
# ---------------------------------------------------------------------------

def test_empty_and_blank_lines_produce_no_assignments():
    assert assignments("\n\n\n") == []
    assert assignments("  \n\t\n  ") == []


def test_comment_only_lines_produce_no_assignments():
    assert assignments("# just a comment") == []
    assert assignments("   # indented comment\n") == []


def test_comment_line_yields_non_error_binding_without_key():
    (binding,) = parse("# hello\n")
    assert binding == dp.Binding(None, None, dp.Original("# hello\n", 1), False)


def test_comments_and_blank_lines_are_skipped_between_assignments():
    text = "A=1 # c\n# d\n\n\nB=2\n"
    assert assignments(text) == [("A", "1"), ("B", "2")]


def test_leading_blank_lines_are_absorbed_into_next_assignment():
    text = "\n\nA=1\n\n\nB=2\n"
    assert assignments(text) == [("A", "1"), ("B", "2")]


def test_crlf_line_endings():
    text = "A=1\r\nB=2\r\n"
    assert assignments(text) == [("A", "1"), ("B", "2")]
    assert parse(text)[1].original == dp.Original("B=2\r\n", 2)


def test_cr_only_line_endings():
    assert assignments("A=1\rB=2\r") == [("A", "1"), ("B", "2")]


def test_last_line_without_trailing_newline():
    assert assignments("A=1\nB=2") == [("A", "1"), ("B", "2")]


def test_bom_prefixed_stream():
    assert assignments("\ufeffA=1\nB=2\n") == [("A", "1"), ("B", "2")]


# ---------------------------------------------------------------------------
# Original (source text and line numbers)
# ---------------------------------------------------------------------------

def test_original_contains_full_source_text_including_comment_and_newline():
    (binding,) = parse("KEY=value # note\n")
    assert binding.original == dp.Original("KEY=value # note\n", 1)


def test_original_line_numbers_follow_source():
    bindings = parse("A=1\nB=2\nC=3")
    assert [b.original.line for b in bindings] == [1, 2, 3]
    assert bindings[2].original.string == "C=3"


def test_binding_tuple_for_simple_assignment():
    (binding,) = parse("KEY=1\n")
    assert binding == dp.Binding(
        key="KEY",
        value="1",
        original=dp.Original("KEY=1\n", 1),
        error=False,
    )


# ---------------------------------------------------------------------------
# Malformed input and error recovery
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "line",
    [
        "KEY extra",
        "=value",
        "''=1",
        "'unterminated=1",
        'KEY="unterminated',
        "KEY='unterminated",
        'KEY="a"b',
        "KEY='a'b",
        'KEY="a" "b"',
        "KEY value",
    ],
)
def test_malformed_line_is_reported_as_error(line):
    bindings = parse(line + "\n")
    assert len(bindings) == 1
    (binding,) = bindings
    assert binding.error is True
    assert binding.key is None
    assert binding.value is None


def test_error_binding_contains_bad_line_and_its_line_number():
    bindings = parse("A=1\n==bad\nB=2\n")
    assert bindings[1] == dp.Binding(None, None, dp.Original("==bad\n", 2), True)
    assert bindings[2].original.line == 3


def test_error_line_does_not_swallow_following_lines():
    text = "BAD line\nGOOD=1\n"
    assert [b.error for b in parse(text)] == [True, False]
    assert assignments(text) == [("GOOD", "1")]


def test_unterminated_double_quote_does_not_swallow_following_lines():
    text = 'A="oops\nB=2\n'
    assert [b.error for b in parse(text)] == [True, False]
    assert assignments(text) == [("B", "2")]


def test_unterminated_single_quote_does_not_swallow_following_lines():
    text = "A='oops\nB=2\n"
    assert [b.error for b in parse(text)] == [True, False]
    assert assignments(text) == [("B", "2")]


def test_escaped_backslash_before_closing_quote_is_not_an_escape():
    text = r'A="C:\\"' + "\nB=2\n"
    bindings = parse(text)
    assert [b.error for b in bindings] == [False, False]
    assert assignments(text) == [("A", "C:\\"), ("B", "2")]


# ---------------------------------------------------------------------------
# Whole-document behaviour
# ---------------------------------------------------------------------------

def test_mixed_document():
    text = (
        "# header\n"
        "\n"
        "export APP_NAME='my app'\n"
        "DEBUG=true # inline\n"
        'GREETING="hi\\tthere"\n'
        "  PATH_LIKE = /usr/bin  \n"
        "BROKEN line\n"
        "EMPTY=\n"
    )
    assert assignments(text) == [
        ("APP_NAME", "my app"),
        ("DEBUG", "true"),
        ("GREETING", "hi\tthere"),
        ("PATH_LIKE", "/usr/bin"),
        ("EMPTY", ""),
    ]
    assert sum(1 for b in parse(text) if b.error) == 1
