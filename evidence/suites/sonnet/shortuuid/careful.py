import math
import uuid as std_uuid

import pytest

import shortuuid
from shortuuid import ShortUUID, int_to_string, string_to_int

DEFAULT_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
HEX = "0123456789abcdef"
MAX_INT = 2**128 - 1
SAMPLE = std_uuid.UUID("3b1f8b40-222c-4a6e-b77e-779d5a94e21c")


@pytest.fixture
def su():
    return ShortUUID()


@pytest.fixture
def restore_global():
    original = shortuuid.get_alphabet()
    yield
    shortuuid.set_alphabet(original)


@pytest.mark.parametrize(
    "number, padding, expected",
    [
        (0, None, ""),
        (0, 0, ""),
        (0, 3, "000"),
        (1, None, "1"),
        (10, None, "10"),
        (1234567890, None, "1234567890"),
        (42, 5, "00042"),
        (42, 2, "42"),
        (12345, 2, "12345"),
        (12345, 0, "12345"),
    ],
)
def test_int_to_string(number, padding, expected):
    assert int_to_string(number, list("0123456789"), padding) == expected


def test_int_to_string_uses_alphabet_order_as_given():
    assert int_to_string(6, list("ba")) == "aab"
    assert int_to_string(1, list("ba"), 4) == "bbba"


@pytest.mark.parametrize(
    "string, expected",
    [("", 0), ("0", 0), ("1", 1), ("10", 10), ("00042", 42), ("9876543210", 9876543210)],
)
def test_string_to_int(string, expected):
    assert string_to_int(string, list("0123456789")) == expected


def test_string_to_int_uses_alphabet_order_as_given():
    assert string_to_int("aab", list("ba")) == 6


def test_string_to_int_rejects_unknown_character():
    with pytest.raises(ValueError):
        string_to_int("12x", list("0123456789"))


def test_default_alphabet(su):
    assert su.get_alphabet() == DEFAULT_ALPHABET
    assert shortuuid.get_alphabet() == DEFAULT_ALPHABET


def test_alphabet_is_sorted_and_deduplicated():
    assert ShortUUID("cbabcca").get_alphabet() == "abc"
    su = ShortUUID()
    su.set_alphabet("zzyx")
    assert su.get_alphabet() == "xyz"


@pytest.mark.parametrize("alphabet", ["", "a", "aaaaaa"])
def test_alphabet_needs_two_unique_symbols(alphabet):
    with pytest.raises(ValueError, match="unique symbols"):
        ShortUUID(alphabet)


def test_failed_set_alphabet_keeps_previous_state():
    su = ShortUUID(HEX)
    with pytest.raises(ValueError):
        su.set_alphabet("aaa")
    assert su.get_alphabet() == HEX
    assert su.encode(SAMPLE) == SAMPLE.hex


def test_two_symbol_alphabet():
    su = ShortUUID("10")
    encoded = su.encode(SAMPLE)
    assert encoded == format(SAMPLE.int, "0128b")
    assert su.decode(encoded) == SAMPLE


@pytest.mark.parametrize("value", [0, 1, 255, SAMPLE.int, MAX_INT])
def test_hex_alphabet_matches_uuid_hex(value):
    su = ShortUUID(HEX)
    u = std_uuid.UUID(int=value)
    assert su.encode(u) == u.hex
    assert su.decode(u.hex) == u


@pytest.mark.parametrize("value", [0, 1, SAMPLE.int, MAX_INT])
def test_decimal_alphabet_matches_decimal_representation(value):
    su = ShortUUID("0123456789")
    u = std_uuid.UUID(int=value)
    assert su.encode(u) == str(value).zfill(39)
    assert su.decode(str(value).zfill(39)) == u


@pytest.mark.parametrize(
    "value, expected",
    [
        (0, "2" * 22),
        (1, "2" * 21 + "3"),
        (56, "2" * 21 + "z"),
        (57, "2" * 20 + "32"),
        (57**2 + 2 * 57 + 3, "2" * 19 + "345"),
    ],
)
def test_default_encoding_known_values(su, value, expected):
    u = std_uuid.UUID(int=value)
    assert su.encode(u) == expected
    assert su.decode(expected) == u


@pytest.mark.parametrize("value", [0, 1, SAMPLE.int, 2**127, MAX_INT])
def test_round_trip(su, value):
    u = std_uuid.UUID(int=value)
    encoded = su.encode(u)
    assert len(encoded) == 22
    assert set(encoded) <= set(DEFAULT_ALPHABET)
    assert su.decode(encoded) == u


@pytest.mark.parametrize("pad_length, expected", [(0, "3"), (1, "3"), (4, "2223"), (30, "2" * 29 + "3")])
def test_encode_pad_length(su, pad_length, expected):
    assert su.encode(std_uuid.UUID(int=1), pad_length=pad_length) == expected


def test_encode_does_not_truncate(su):
    assert su.encode(SAMPLE, pad_length=5) == su.encode(SAMPLE)


@pytest.mark.parametrize("bad", [None, 1, str(SAMPLE), SAMPLE.bytes])
def test_encode_rejects_non_uuid(su, bad):
    with pytest.raises(ValueError, match="must be a UUID"):
        su.encode(bad)


@pytest.mark.parametrize("bad", [None, 1, b"2222", SAMPLE])
def test_decode_rejects_non_string(su, bad):
    with pytest.raises(ValueError, match="must be a str"):
        su.decode(bad)


@pytest.mark.parametrize("bad", ["0", "1", "l", "I", "O", "abc-", " abc"])
def test_decode_rejects_illegal_characters(su, bad):
    with pytest.raises(ValueError):
        su.decode(bad)


def test_decode_rejects_value_over_128_bits():
    su = ShortUUID(HEX)
    with pytest.raises(ValueError):
        su.decode("1" + "0" * 32)


def test_decode_short_string_fills_high_bits_with_zero(su):
    assert su.decode("3") == std_uuid.UUID(int=1)
    assert su.decode("") == std_uuid.UUID(int=0)


def test_decode_legacy_reverses_input(su):
    encoded = su.encode(SAMPLE)
    assert su.decode(encoded[::-1], legacy=True) == SAMPLE
    assert su.decode("32", legacy=True).int == 1
    assert su.decode("32").int == 57
    assert su.decode("23", legacy=True).int == 57
    assert su.decode("23").int == 1


@pytest.mark.parametrize(
    "alphabet, expected",
    [("01", 128), ("0123", 64), ("0123456789", 39), (HEX, 32), (DEFAULT_ALPHABET, 22)],
)
def test_default_length_depends_on_alphabet(alphabet, expected):
    su = ShortUUID(alphabet)
    assert len(su.encode(std_uuid.UUID(int=0))) == expected
    assert len(su.uuid()) == expected
    assert len(su.uuid(name="example.com")) == expected
    assert len(su.random()) == expected


def test_length_updates_after_set_alphabet(su):
    su.set_alphabet(HEX)
    assert len(su.random()) == 32
    assert su.encode(SAMPLE) == SAMPLE.hex
    assert su.encoded_length() == 32


@pytest.mark.parametrize("num_bytes, expected", [(0, 0), (1, 2), (8, 11), (16, 22), (32, 44)])
def test_encoded_length_default_alphabet(su, num_bytes, expected):
    assert su.encoded_length(num_bytes) == expected


def test_encoded_length_default_argument_and_other_alphabets():
    assert ShortUUID().encoded_length() == 22
    assert ShortUUID("01").encoded_length(3) == 24
    assert ShortUUID(HEX).encoded_length(3) == 6
    assert ShortUUID("0123456789").encoded_length() == math.ceil(128 * math.log10(2))


def test_uuid_without_name_uses_uuid4(su, monkeypatch):
    monkeypatch.setattr(shortuuid._uu, "uuid4", lambda: SAMPLE)
    assert su.uuid() == su.encode(SAMPLE)
    assert su.uuid(pad_length=30) == su.encode(SAMPLE, pad_length=30)


def test_uuid_without_name_is_unique(su):
    values = [su.uuid() for _ in range(100)]
    assert len(set(values)) == 100
    assert all(su.decode(v).version == 4 for v in values)


@pytest.mark.parametrize(
    "name, namespace",
    [
        ("http://Example.com/Path", std_uuid.NAMESPACE_URL),
        ("https://Example.com/Path", std_uuid.NAMESPACE_URL),
        ("HTTP://EXAMPLE.COM", std_uuid.NAMESPACE_URL),
        ("HttpS://example.com", std_uuid.NAMESPACE_URL),
        ("Example.com", std_uuid.NAMESPACE_DNS),
        ("ftp://example.com", std_uuid.NAMESPACE_DNS),
        ("httpbin.org", std_uuid.NAMESPACE_DNS),
        ("see http://example.com", std_uuid.NAMESPACE_DNS),
        ("", std_uuid.NAMESPACE_DNS),
    ],
)
def test_uuid_with_name(su, name, namespace):
    expected = std_uuid.uuid5(namespace, name)
    assert su.decode(su.uuid(name=name)) == expected
    assert su.uuid(name) == su.encode(expected)


def test_uuid_with_name_and_pad_length(su):
    expected = std_uuid.uuid5(std_uuid.NAMESPACE_DNS, "example.com")
    assert su.uuid("example.com", pad_length=40) == su.encode(expected, pad_length=40)
    assert len(su.uuid("example.com", pad_length=40)) == 40


@pytest.mark.parametrize("length", [0, 1, 7, 22, 100])
def test_random_length_and_characters(su, length):
    value = su.random(length)
    assert len(value) == length
    assert set(value) <= set(DEFAULT_ALPHABET)


def test_random_default_length_and_uniqueness(su):
    values = [su.random() for _ in range(100)]
    assert all(len(v) == 22 for v in values)
    assert len(set(values)) == 100


def test_random_covers_whole_alphabet(su):
    assert set(su.random(10000)) == set(DEFAULT_ALPHABET)


def test_random_uses_secrets_with_full_alphabet(su, monkeypatch):
    seen = []

    def fake_choice(seq):
        seen.append("".join(seq))
        return seq[-1]

    monkeypatch.setattr(shortuuid.secrets, "choice", fake_choice)
    assert su.random(5) == "zzzzz"
    assert seen == [DEFAULT_ALPHABET] * 5


def test_instances_are_independent():
    first = ShortUUID("ab")
    second = ShortUUID()
    first.set_alphabet("xy")
    assert first.get_alphabet() == "xy"
    assert second.get_alphabet() == DEFAULT_ALPHABET
    assert shortuuid.get_alphabet() == DEFAULT_ALPHABET


def test_module_level_functions(restore_global):
    assert shortuuid.encode(std_uuid.UUID(int=1)) == "2" * 21 + "3"
    assert shortuuid.decode("3").int == 1

    shortuuid.set_alphabet(HEX)

    assert shortuuid.get_alphabet() == HEX
    assert shortuuid.encode(SAMPLE) == SAMPLE.hex
    assert shortuuid.decode(SAMPLE.hex) == SAMPLE
    assert shortuuid.uuid("example.com") == std_uuid.uuid5(std_uuid.NAMESPACE_DNS, "example.com").hex
    value = shortuuid.random()
    assert len(value) == 32
    assert set(value) <= set(HEX)
