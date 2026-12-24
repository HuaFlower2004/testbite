import codecs
import io
import re

import pytest

import dotenv_parser as dp
from dotenv_parser import Binding, Error, Original, Position, Reader


def parse(text):
    return list(dp.parse_stream(io.StringIO(text)))


def pairs(text):
    bindings = parse(text)
    assert not any(b.error for b in bindings), bindings
    return [(b.key, b.value) for b in bindings]


def one(text):
    result = pairs(text)
    assert len(result) == 1, result
    return result[0]


def ok(key, value, string, line):
    return Binding(key, value, Original(string, line), False)


def bad(string, line):
    return Binding(None, None, Original(string, line), True)


def reader(text):
    return Reader(io.StringIO(text))


# Keys


@pytest.mark.parametrize(
    "text, expected",
    [
        ("a=b", ("a", "b")),
        ("A_1.b-c=d", ("A_1.b-c", "d")),
        ("clé=café", ("clé", "café")),
        ("  a=b", ("a", "b")),
        ("\ta=b", ("a", "b")),
        ("a =b", ("a", "b")),
        ("a\t= \tb", ("a", "b")),
        ("'a'=b", ("a", "b")),
        ("'my key'=b", ("my key", "b")),
        ("'a=#b'=c", ("a=#b", "c")),
        ("'a' = b", ("a", "b")),
        ("a", ("a", None)),
        ("a   ", ("a", None)),
        ("a # comment", ("a", None)),
        ("a#comment", ("a", None)),
        ("'a b'", ("a b", None)),
    ],
)
def test_keys(text, expected):
    assert one(text) == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        ("export a=b", ("a", "b")),
        ("export\ta=b", ("a", "b")),
        ("export    a=b", ("a", "b")),
        ("  export a=b", ("a", "b")),
        ("export 'a'=b", ("a", "b")),
        ("export a", ("a", None)),
        ("export=b", ("export", "b")),
        ("export", ("export", None)),
        ("exporta=b", ("exporta", "b")),
        ("EXPORT=b", ("EXPORT", "b")),
    ],
)
def test_export(text, expected):
    assert one(text) == expected


def test_export_does_not_span_lines():
    assert pairs("export\na=b") == [("export", None), ("a", "b")]


# Unquoted values


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("", ""),
        ("   ", ""),
        ("b", "b"),
        ("  b  ", "b"),
        ("b c  d", "b c  d"),
        ("=b", "=b"),
        ("b=c", "b=c"),
        ("b#c", "b#c"),
        ("b #c", "b"),
        ("b\t# c", "b"),
        ("b   #", "b"),
        ("b # c # d", "b"),
        ("#novalue", "#novalue"),
        (" # comment", ""),
        ("\t#comment", ""),
        (' # "quoted"', ""),
        ('b"c"', 'b"c"'),
        ("b'c'", "b'c'"),
        (r"x\ny", r"x\ny"),
        (r"x\\y", r"x\\y"),
        ("$HOME/${X}", "$HOME/${X}"),
    ],
)
def test_unquoted_values(raw, expected):
    assert one("a=" + raw) == ("a", expected)


def test_hash_directly_after_equals_with_space_before_equals():
    assert one("a =#b") == ("a", "#b")


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
@pytest.mark.parametrize("prefix", ["a=", "a=   "])
def test_empty_value_does_not_consume_next_line(prefix, newline):
    assert pairs(prefix + newline + "c=d") == [("a", ""), ("c", "d")]


# Quoted values


@pytest.mark.parametrize("quote", ["'", '"'])
@pytest.mark.parametrize(
    "content",
    ["", "b", "  b  ", "b # c", "#b", "a=b", "é ☃", "x\ny", "x\r\ny", "x\ry"],
)
def test_quoted_content_is_preserved(quote, content):
    assert one(f"a={quote}{content}{quote}") == ("a", content)


@pytest.mark.parametrize("quote", ["'", '"'])
@pytest.mark.parametrize("suffix", ["", "   ", " # c", "#c", "\t#'\""])
def test_quoted_value_allows_trailing_comment(quote, suffix):
    assert one(f"a={quote}b{quote}{suffix}") == ("a", "b")


def test_quoted_value_after_space():
    assert one("a= 'b'") == ("a", "b")
    assert one('a= "b"') == ("a", "b")


def test_other_quote_needs_no_escape():
    assert one("""a='say "hi"'""") == ("a", 'say "hi"')
    assert one('''a="it's"''') == ("a", "it's")


@pytest.mark.parametrize(
    "raw, expected",
    [
        (r"\\", "\\"),
        (r"\'", "'"),
        (r"\"", '"'),
        (r"\a", "\a"),
        (r"\b", "\b"),
        (r"\f", "\f"),
        (r"\n", "\n"),
        (r"\r", "\r"),
        (r"\t", "\t"),
        (r"\v", "\v"),
        (r"\\n", "\\n"),
        (r"\\\n", "\\\n"),
        (r"x\\", "x\\"),
        (r"\z", r"\z"),
        (r"\0", r"\0"),
        (r"\x41", r"\x41"),
        (r"\u0041", r"\u0041"),
        (r"é\té", "é\té"),
        ("x\\\ny", "x\\\ny"),
    ],
)
def test_double_quoted_escapes(raw, expected):
    assert one(f'a="{raw}"') == ("a", expected)


@pytest.mark.parametrize(
    "raw, expected",
    [
        (r"\\", "\\"),
        (r"\'", "'"),
        (r"it\'s", "it's"),
        (r"x\\", "x\\"),
        (r"\"", r"\""),
        (r"\n", r"\n"),
        (r"\t", r"\t"),
        (r"\\n", r"\n"),
        ("x\\\ny", "x\\\ny"),
    ],
)
def test_single_quoted_escapes(raw, expected):
    assert one(f"a='{raw}'") == ("a", expected)


# Comments, blank input, BOM


@pytest.mark.parametrize("text", ["", "\ufeff"])
def test_empty_input(text):
    assert parse(text) == []


@pytest.mark.parametrize(
    "text", ["# c", "  # c", "#a=b", "# c\n", "#\r\n", "   ", "\n\n", " \r\n\t\n"]
)
def test_comment_or_blank_only(text):
    assert parse(text) == [ok(None, None, text, 1)]


def test_leading_bom_is_removed():
    assert parse("\ufeffa=b") == [ok("a", "b", "a=b", 1)]


def test_only_one_leading_bom_is_removed():
    assert one("\ufeff\ufeffa=b") == ("\ufeffa", "b")


def test_inner_bom_is_kept():
    assert one("a=\ufeffb") == ("a", "\ufeffb")


# Originals and line numbers


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_originals_and_lines_for_each_newline_style(newline):
    n = newline
    assert parse(f"a=1{n}# c{n}b=2{n}c=3") == [
        ok("a", "1", f"a=1{n}", 1),
        ok(None, None, f"# c{n}", 2),
        ok("b", "2", f"b=2{n}", 3),
        ok("c", "3", "c=3", 4),
    ]


def test_blank_lines_belong_to_following_binding():
    assert parse("a=1\n\n\nb=2\nc=3\n\n") == [
        ok("a", "1", "a=1\n", 1),
        ok("b", "2", "\n\nb=2\n", 2),
        ok("c", "3", "c=3\n", 5),
        ok(None, None, "\n", 6),
    ]


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_multiline_value_advances_line_number(newline):
    first = f'a="x{newline}y{newline}z"{newline}'
    assert parse(first + "b=2") == [
        ok("a", f"x{newline}y{newline}z", first, 1),
        ok("b", "2", "b=2", 4),
    ]


def test_originals_reconstruct_input():
    text = "\n # c\nexport a='1\n2' # x\r\n=bad\n\n'k' = \"v\"\r  d\n \n"
    assert "".join(b.original.string for b in parse(text)) == text


# Errors


@pytest.mark.parametrize(
    "line",
    [
        "=value",
        "a b",
        "a b=c",
        "''=b",
        "'a=b",
        "'a'b=c",
        'a="b',
        "a='b",
        'a="b" c',
        "a='b' c",
        r'a="b\"',
        r"a='b\'",
    ],
)
@pytest.mark.parametrize("newline", ["\n", "\r"])
def test_invalid_line_is_reported_and_parsing_recovers(line, newline):
    assert parse(line + newline + "z=1") == [
        bad(line + newline, 1),
        ok("z", "1", "z=1", 2),
    ]


@pytest.mark.parametrize("text", ["=b", 'a="b', "a b"])
def test_invalid_final_line_without_newline(text):
    assert parse(text) == [bad(text, 1)]


def test_error_includes_leading_blank_lines():
    assert parse("a=1\n\n=x\nb=2") == [
        ok("a", "1", "a=1\n", 1),
        bad("\n=x\n", 2),
        ok("b", "2", "b=2", 4),
    ]


def test_unterminated_quote_only_discards_first_line():
    assert parse('a="x\ny=2\n') == [
        bad('a="x\n', 1),
        ok("y", "2", "y=2\n", 2),
    ]


@pytest.mark.xfail(
    strict=True,
    reason="Bug: _rest_of_line matches \\r before \\r\\n, splitting CRLF",
)
def test_invalid_crlf_line_consumes_whole_newline():
    assert parse("=x\r\nb=1\r\nc=2") == [
        bad("=x\r\n", 1),
        ok("b", "1", "b=1\r\n", 2),
        ok("c", "2", "c=2", 3),
    ]


# Streaming


def test_parse_stream_is_lazy():
    stream = io.StringIO("a=1\nb=2")
    iterator = dp.parse_stream(stream)
    assert stream.tell() == 0
    assert next(iterator).key == "a"
    assert next(iterator).key == "b"
    with pytest.raises(StopIteration):
        next(iterator)


def test_parse_file_object(tmp_path):
    path = tmp_path / ".env"
    path.write_bytes(codecs.BOM_UTF8 + b"a=1\nb=2\n")
    with path.open(encoding="utf-8") as stream:
        assert [(b.key, b.value) for b in dp.parse_stream(stream)] == [
            ("a", "1"),
            ("b", "2"),
        ]


# Helpers


def test_make_regex_flags():
    assert dp.make_regex("a.b").match("a\nb") is None
    assert dp.make_regex("a.b", re.DOTALL).match("a\nb")
    assert dp.make_regex(r"\w").match("é")


def test_position():
    position = Position.start()
    assert (position.chars, position.line) == (0, 1)
    position.advance("a\r\nb\nc\rd")
    assert (position.chars, position.line) == (8, 4)

    copy = Position.start()
    copy.set(position)
    position.advance("\n")
    assert (copy.chars, copy.line) == (8, 4)


def test_reader_peek_read_and_mark():
    r = reader("ab\ncd")
    assert r.has_next()
    assert r.peek(2) == "ab"
    assert r.read(3) == "ab\n"
    r.set_mark()
    assert r.peek(10) == "cd"
    assert r.read(2) == "cd"
    assert r.get_marked() == Original("cd", 2)
    assert not r.has_next()
    assert r.peek(1) == ""


def test_reader_read_past_end():
    r = reader("ab")
    with pytest.raises(Error):
        r.read(3)
    assert r.position.chars == 0


def test_reader_read_regex():
    r = reader("ab12")
    assert r.read_regex(re.compile(r"([a-z])([a-z])")) == ("a", "b")
    assert r.position.chars == 2
    with pytest.raises(Error):
        r.read_regex(re.compile("x"))
    assert r.position.chars == 2


def test_decode_escapes_only_decodes_matches():
    regex = re.compile(r"\\n")
    assert dp.decode_escapes(regex, r"é\n\t") == "é\n\\t"


def test_parse_key_leaves_comment_unread():
    r = reader("# c")
    assert dp.parse_key(r) is None
    assert r.position.chars == 0


@pytest.mark.parametrize("text", ["", "\nx", "\rx"])
def test_parse_value_at_end_of_line(text):
    r = reader(text)
    assert dp.parse_value(r) == ""
    assert r.position.chars == 0
