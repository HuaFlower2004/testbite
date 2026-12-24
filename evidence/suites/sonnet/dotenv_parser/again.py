import io
import re

import pytest

import dotenv_parser as dp


def parse(text):
    return list(dp.parse_stream(io.StringIO(text)))


def parse_one(text):
    bindings = parse(text)
    assert len(bindings) == 1
    return bindings[0]


def pairs(text):
    return [(b.key, b.value, b.error) for b in parse(text)]


@pytest.mark.parametrize(
    "text, key, value",
    [
        ("a=b", "a", "b"),
        ("a = b", "a", "b"),
        ("a\t=\tb", "a", "b"),
        ("  a=b  ", "a", "b"),
        ("a=b c", "a", "b c"),
        ("a=b=c", "a", "b=c"),
        ("a=", "a", ""),
        ("a=   ", "a", ""),
        ("a", "a", None),
        ("a   ", "a", None),
        ("a.b-c_1=x", "a.b-c_1", "x"),
        ("ключ=значение", "ключ", "значение"),
        ("'a'=b", "a", "b"),
        ("'my key'=b", "my key", "b"),
        ("'a#=b'=c", "a#=b", "c"),
        ('a=x"y"', "a", 'x"y"'),
        ("a=x\\ny", "a", "x\\ny"),
        ("a'b=1", "a'b", "1"),
        ('a"b=1', 'a"b', "1"),
        ("'a\nb'=1", "a\nb", "1"),
        ("a =#x", "a", "#x"),
        ("a=  'x'", "a", "x"),
        ('a=\t"x"', "a", "x"),
        ("\u00a0a\u00a0=\u00a0b\u00a0", "a", "b"),
        ("a=b\u00a0c", "a", "b\u00a0c"),
    ],
)
def test_keys_and_unquoted_values(text, key, value):
    assert parse_one(text) == dp.Binding(key, value, dp.Original(text, 1), False)


@pytest.mark.parametrize(
    "text, key, value",
    [
        ("export a=b", "a", "b"),
        ("export \t a=b", "a", "b"),
        ("  export a=b", "a", "b"),
        ("export 'a'=b", "a", "b"),
        ("export a", "a", None),
        ("export=b", "export", "b"),
        ("exporta=b", "exporta", "b"),
        ("export", "export", None),
        ("export export=b", "export", "b"),
        ("export # comment", None, None),
    ],
)
def test_export_prefix(text, key, value):
    binding = parse_one(text)
    assert (binding.key, binding.value, binding.error) == (key, value, False)


def test_export_prefix_without_key_is_an_error():
    assert pairs("export ") == [(None, None, True)]


def test_export_prefix_does_not_span_lines():
    assert pairs("export\na=1") == [("export", None, False), ("a", "1", False)]


def test_equal_sign_on_next_line_does_not_belong_to_key():
    assert pairs("a\n=1") == [("a", None, False), (None, None, True)]


@pytest.mark.parametrize(
    "text, value",
    [
        ("a=b # comment", "b"),
        ("a=b\t# comment", "b"),
        ("a=b   #c #d", "b"),
        ("a=b#c", "b#c"),
        ("a=#c", "#c"),
        ("a= # comment", ""),
        ("a=\t# comment", ""),
        ("a='b' # comment", "b"),
        ('a="b"# comment', "b"),
        ('a="b # not a comment"', "b # not a comment"),
        ("a='b # not a comment'", "b # not a comment"),
        ("a=b\u00a0# comment", "b"),
        ("a=b\x0c# comment", "b"),
        ("a=\u00a0# comment", ""),
        ("a=b\u00a0", "b"),
    ],
)
def test_inline_comments(text, value):
    binding = parse_one(text)
    assert (binding.key, binding.value, binding.error) == ("a", value, False)


@pytest.mark.parametrize("text", ["a #c", "a#", "'a'#c", "'a' # c"])
def test_comment_after_key_without_value(text):
    assert pairs(text) == [("a", None, False)]


@pytest.mark.parametrize("text", ["#", "# comment", "   # a=b", "#a='unterminated"])
def test_comment_line(text):
    assert parse_one(text) == dp.Binding(None, None, dp.Original(text, 1), False)


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
@pytest.mark.parametrize("line", ["# c", "x=1 # c", "x='1' # c", "x='1'  \t"])
def test_comment_and_trailing_space_stop_at_newline(line, newline):
    bindings = parse(line + newline + "a=2")
    assert len(bindings) == 2
    assert bindings[0].original == dp.Original(line + newline, 1)
    assert not bindings[0].error
    assert bindings[1] == dp.Binding("a", "2", dp.Original("a=2", 2), False)


def test_hash_directly_after_key_starts_comment():
    assert pairs("a#b=1") == [("a", None, False)]


@pytest.mark.parametrize(
    "text, value",
    [
        ("a=''", ""),
        ('a=""', ""),
        ("a='  b  '", "  b  "),
        ('a="  b  "', "  b  "),
        ("""a='say "hi"'""", 'say "hi"'),
        ('''a="it's"''', "it's"),
        (r"a='x\'y'", "x'y"),
        (r"a='x\\y'", "x\\y"),
        (r"a='x\\'", "x\\"),
        (r"a='x\ny'", r"x\ny"),
        (r"a='x\"y'", r"x\"y"),
        (r'a="x\"y"', 'x"y'),
        (r'a="x\'y"', "x'y"),
        (r'a="x\\y"', "x\\y"),
        (r'a="x\\"', "x\\"),
        (r'a="x\\ny"', r"x\ny"),
        (r'a="\a\b\f\n\r\t\v"', "\a\b\f\n\r\t\v"),
        (r'a="\z\x41\u0041\0"', r"\z\x41\u0041\0"),
        (r'a="é\n漢😀"', "é\n漢😀"),
        ("a='x\\\ny'", "x\\\ny"),
        ('a="x\\\ny"', "x\\\ny"),
    ],
)
def test_quoted_values(text, value):
    binding = parse_one(text)
    assert (binding.key, binding.value, binding.error) == ("a", value, False)


@pytest.mark.parametrize("quote", ["'", '"'])
@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_multiline_quoted_value(quote, newline):
    first = f"a={quote}x{newline}y{quote}{newline}"
    assert parse(first + "b=2") == [
        dp.Binding("a", f"x{newline}y", dp.Original(first, 1), False),
        dp.Binding("b", "2", dp.Original("b=2", 3), False),
    ]


def test_junk_after_multiline_value_is_an_error():
    first = 'a="x\ny" z\n'
    assert parse(first + "b=1") == [
        dp.Binding(None, None, dp.Original(first, 1), True),
        dp.Binding("b", "1", dp.Original("b=1", 3), False),
    ]


@pytest.mark.parametrize("separator", ["\x0b", "\x0c", "\x85", "\u2028", "\u2029"])
def test_other_line_separators_do_not_end_a_line(separator):
    first = f"a=x{separator}y\n"
    assert parse(first + "b=1") == [
        dp.Binding("a", f"x{separator}y", dp.Original(first, 1), False),
        dp.Binding("b", "1", dp.Original("b=1", 2), False),
    ]


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_newline_styles(newline):
    lines = [f"a=1{newline}", f"b={newline}", f"c{newline}"]
    assert parse("".join(lines)) == [
        dp.Binding("a", "1", dp.Original(lines[0], 1), False),
        dp.Binding("b", "", dp.Original(lines[1], 2), False),
        dp.Binding("c", None, dp.Original(lines[2], 3), False),
    ]


def test_empty_input():
    assert parse("") == []


@pytest.mark.parametrize("text", [" ", "\n", " \t\r\n\n "])
def test_whitespace_only(text):
    assert parse_one(text) == dp.Binding(None, None, dp.Original(text, 1), False)


def test_leading_blank_lines_belong_to_following_binding():
    assert parse_one("\n\n  a=1") == dp.Binding(
        "a", "1", dp.Original("\n\n  a=1", 1), False
    )


def test_trailing_blank_lines_form_empty_binding():
    assert parse("a=1\n\n\n") == [
        dp.Binding("a", "1", dp.Original("a=1\n", 1), False),
        dp.Binding(None, None, dp.Original("\n\n", 2), False),
    ]


@pytest.mark.parametrize(
    "line",
    [
        "=value",
        "''=value",
        "'a=value",
        "a b",
        "a b=c",
        "'a'b=c",
        'a="unterminated',
        "a='unterminated",
        r'a="escaped end\"',
        r"a='escaped end\'",
        'a="b" c',
        "a='b'c",
    ],
)
@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_invalid_line_is_reported_and_parsing_recovers(line, newline):
    # Error recovery consumes only one newline character, so with CRLF the
    # "\n" is left at the start of the next binding's original string.
    # Line numbers after that binding are then counted one too high.
    first = line + newline[0]
    second = newline[1:] + "z=1"
    assert parse(line + newline + "z=1") == [
        dp.Binding(None, None, dp.Original(first, 1), True),
        dp.Binding("z", "1", dp.Original(second, 2), False),
    ]


def test_leading_bom_is_removed():
    assert parse_one("\ufeffa=1") == dp.Binding(
        "a", "1", dp.Original("a=1", 1), False
    )


def test_only_one_leading_bom_is_removed():
    assert pairs("\ufeff\ufeffa=1") == [("\ufeffa", "1", False)]


def test_non_leading_bom_is_preserved():
    assert pairs("a=\ufeff1") == [("a", "\ufeff1", False)]


def test_originals_reconstruct_input():
    text = "# c\n\nexport a='1\n2'\r\nbad line\rb = 3 # x\n\n"
    assert "".join(b.original.string for b in parse(text)) == text


def test_duplicate_keys_are_all_yielded():
    assert pairs("a=1\na=2") == [("a", "1", False), ("a", "2", False)]


def test_make_regex_applies_flags():
    regex = dp.make_regex("a.b", re.DOTALL)
    assert regex.match("a\nb")
    assert regex.flags & re.UNICODE


def test_position_start_advance_and_set():
    position = dp.Position.start()
    assert (position.chars, position.line) == (0, 1)
    position.advance("a\r\nb\rc\n")
    assert (position.chars, position.line) == (7, 4)
    other = dp.Position.start()
    other.set(position)
    position.advance("x\n")
    assert (other.chars, other.line) == (7, 4)


def test_reader_peek_read_and_mark():
    reader = dp.Reader(io.StringIO("ab\ncd"))
    assert reader.peek(2) == "ab"
    assert reader.position.chars == 0
    reader.set_mark()
    assert reader.read(3) == "ab\n"
    assert reader.get_marked() == dp.Original("ab\n", 1)
    reader.set_mark()
    assert reader.read(2) == "cd"
    assert reader.get_marked() == dp.Original("cd", 2)
    assert not reader.has_next()
    assert reader.peek(1) == ""


def test_reader_read_past_end_raises_without_advancing():
    reader = dp.Reader(io.StringIO("a"))
    with pytest.raises(dp.Error):
        reader.read(2)
    assert reader.position.chars == 0


def test_reader_read_regex():
    reader = dp.Reader(io.StringIO("abc"))
    assert reader.read_regex(re.compile("(a)(b)")) == ("a", "b")
    assert reader.position.chars == 2
    with pytest.raises(dp.Error):
        reader.read_regex(re.compile("z"))
    assert reader.position.chars == 2


def test_reader_read_regex_only_matches_at_current_position():
    reader = dp.Reader(io.StringIO("abc"))
    with pytest.raises(dp.Error):
        reader.read_regex(re.compile("b"))
    assert reader.position.chars == 0


def test_decode_escapes_only_decodes_matches():
    regex = re.compile(r"\\n")
    assert dp.decode_escapes(regex, r"é\n\t") == "é\n\\t"
