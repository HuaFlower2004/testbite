"""Tests for the shortuuid module."""

import random
import uuid

import pytest

import shortuuid
from shortuuid import ShortUUID

DEFAULT_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ" "abcdefghijkmnopqrstuvwxyz"
MAX_UUID_INT = 2**128 - 1
BINARY = ["0", "1"]
DECIMAL = list("0123456789")


@pytest.fixture
def restore_global_alphabet():
    """Restore the module-level (global instance) alphabet after a test."""
    original = shortuuid._global_instance.get_alphabet()
    yield
    shortuuid._global_instance.set_alphabet(original)


# ---------------------------------------------------------------------------
# int_to_string / string_to_int
# ---------------------------------------------------------------------------


def test_int_to_string_known_binary_value():
    assert shortuuid.int_to_string(5, BINARY) == "101"


def test_int_to_string_most_significant_digit_first():
    assert shortuuid.int_to_string(6, DECIMAL) == "6"
    assert shortuuid.int_to_string(120, DECIMAL) == "120"


def test_int_to_string_pads_with_leading_alphabet_zero():
    assert shortuuid.int_to_string(5, BINARY, padding=8) == "00000101"


def test_int_to_string_padding_uses_first_alphabet_symbol():
    assert shortuuid.int_to_string(0, ["x", "y", "z"], padding=2) == "xx"


def test_int_to_string_padding_never_truncates():
    assert shortuuid.int_to_string(255, BINARY, padding=3) == "11111111"


def test_int_to_string_zero_without_padding_is_empty():
    assert shortuuid.int_to_string(0, DECIMAL) == ""


def test_int_to_string_zero_with_padding():
    assert shortuuid.int_to_string(0, DECIMAL, padding=4) == "0000"


def test_string_to_int_known_values():
    assert shortuuid.string_to_int("101", BINARY) == 5
    assert shortuuid.string_to_int("120", DECIMAL) == 120


def test_string_to_int_empty_string_is_zero():
    assert shortuuid.string_to_int("", DECIMAL) == 0


def test_string_to_int_ignores_leading_zeros():
    assert shortuuid.string_to_int("000101", BINARY) == 5


def test_string_to_int_rejects_symbol_outside_alphabet():
    with pytest.raises(ValueError):
        shortuuid.string_to_int("12", BINARY)


@pytest.mark.parametrize(
    "alphabet", [BINARY, DECIMAL, list(DEFAULT_ALPHABET)], ids=["binary", "decimal", "default"]
)
def test_int_string_round_trip(alphabet):
    rng = random.Random(1234)
    for _ in range(200):
        n = rng.getrandbits(rng.randint(0, 130))
        s = shortuuid.int_to_string(n, alphabet)
        assert shortuuid.string_to_int(s, alphabet) == n


@pytest.mark.parametrize("padding", [1, 10, 22, 40])
def test_padded_int_string_round_trip(padding):
    rng = random.Random(4321)
    alphabet = list(DEFAULT_ALPHABET)
    for _ in range(100):
        n = rng.getrandbits(128)
        s = shortuuid.int_to_string(n, alphabet, padding=padding)
        assert len(s) >= padding
        assert shortuuid.string_to_int(s, alphabet) == n


def test_padded_encoding_preserves_numeric_order():
    rng = random.Random(99)
    values = sorted(rng.getrandbits(128) for _ in range(300))
    alphabet = list(DEFAULT_ALPHABET)  # already in ascending ASCII order
    encoded = [shortuuid.int_to_string(v, alphabet, padding=22) for v in values]
    assert encoded == sorted(encoded)


# ---------------------------------------------------------------------------
# Alphabet handling
# ---------------------------------------------------------------------------


def test_default_alphabet_contents():
    si = ShortUUID()
    assert si.get_alphabet() == "".join(sorted(DEFAULT_ALPHABET))
    assert len(si.get_alphabet()) == 57


@pytest.mark.parametrize("char", ["0", "1", "I", "O", "l"])
def test_default_alphabet_excludes_ambiguous_characters(char):
    assert char not in ShortUUID().get_alphabet()


def test_alphabet_is_sorted_and_deduplicated():
    assert ShortUUID("cbaabc").get_alphabet() == "abc"


@pytest.mark.parametrize("alphabet", ["", "a", "aaaa"])
def test_alphabet_needs_more_than_one_unique_symbol(alphabet):
    with pytest.raises(ValueError):
        ShortUUID(alphabet)


def test_failed_set_alphabet_keeps_previous_alphabet():
    si = ShortUUID("0123")
    with pytest.raises(ValueError):
        si.set_alphabet("z")
    assert si.get_alphabet() == "0123"


def test_instances_do_not_share_alphabet_state():
    a = ShortUUID("abc")
    b = ShortUUID("xyz")
    a.set_alphabet("pqr")
    assert b.get_alphabet() == "xyz"
    assert a.get_alphabet() == "pqr"


def test_decode_rejects_symbols_from_other_alphabet():
    with pytest.raises(ValueError):
        ShortUUID("0123456789abcdef").decode("Z")


# ---------------------------------------------------------------------------
# encode
# ---------------------------------------------------------------------------


def test_encode_returns_str_of_default_length():
    si = ShortUUID()
    result = si.encode(uuid.uuid4())
    assert isinstance(result, str)
    assert len(result) == 22


def test_encode_zero_uuid_is_all_first_symbols():
    assert ShortUUID().encode(uuid.UUID(int=0)) == "2" * 22


def test_encode_known_small_values_most_significant_first():
    si = ShortUUID()
    assert si.encode(uuid.UUID(int=1)) == "2" * 21 + "3"
    # 57 == 1 * 57 + 0 -> digits "10" -> symbols "32"
    assert si.encode(uuid.UUID(int=57)) == "2" * 20 + "32"


def test_encode_max_uuid_fits_in_default_length():
    si = ShortUUID()
    encoded = si.encode(uuid.UUID(int=MAX_UUID_INT))
    assert len(encoded) == 22
    assert si.decode(encoded) == uuid.UUID(int=MAX_UUID_INT)


def test_encode_custom_pad_length():
    assert ShortUUID().encode(uuid.UUID(int=0), pad_length=5) == "22222"


def test_encode_pad_length_smaller_than_value_does_not_truncate():
    assert ShortUUID().encode(uuid.UUID(int=57), pad_length=1) == "32"


def test_encode_uses_instance_alphabet():
    si = ShortUUID("0123456789")
    assert si.encode(uuid.UUID(int=0)) == "0" * 39
    assert set(si.encode(uuid.UUID(int=MAX_UUID_INT))) <= set("0123456789")


@pytest.mark.parametrize(
    "bad",
    [
        "12345678-1234-5678-1234-567812345678",
        12345,
        None,
        b"0" * 16,
        uuid.uuid4().bytes,
    ],
)
def test_encode_rejects_non_uuid_input(bad):
    with pytest.raises(ValueError):
        ShortUUID().encode(bad)


# ---------------------------------------------------------------------------
# decode
# ---------------------------------------------------------------------------


def test_decode_zero_string():
    assert ShortUUID().decode("2" * 22) == uuid.UUID(int=0)


def test_decode_known_values():
    si = ShortUUID()
    assert si.decode("2" * 21 + "3") == uuid.UUID(int=1)
    assert si.decode("32") == uuid.UUID(int=57)


def test_decode_short_string_fills_leading_bits_with_zero():
    assert ShortUUID().decode("3") == uuid.UUID(int=1)


def test_decode_empty_string_is_zero_uuid():
    assert ShortUUID().decode("") == uuid.UUID(int=0)


@pytest.mark.parametrize("bad", [None, b"22", 123, uuid.uuid4()])
def test_decode_rejects_non_str_input(bad):
    with pytest.raises(ValueError):
        ShortUUID().decode(bad)


def test_decode_rejects_illegal_character():
    # "0" is not in the default alphabet.
    with pytest.raises(ValueError):
        ShortUUID().decode("2" * 21 + "0")


def test_decode_rejects_value_too_large_for_uuid():
    # "z" is the last symbol; 23 of them exceed 2**128 - 1.
    with pytest.raises(ValueError):
        ShortUUID().decode("z" * 23)


def test_decode_round_trip_random_uuids():
    si = ShortUUID()
    rng = random.Random(2024)
    for _ in range(300):
        u = uuid.UUID(int=rng.getrandbits(128))
        assert si.decode(si.encode(u)) == u


def test_decode_legacy_reverses_string_before_decoding():
    si = ShortUUID()
    s = si.encode(uuid.UUID(int=123456789))
    assert si.decode(s[::-1], legacy=True) == si.decode(s)


def test_legacy_encoding_round_trip():
    si = ShortUUID()
    u = uuid.UUID(int=0xDEADBEEF_CAFEBABE_12345678_9ABCDEF0)
    legacy_string = si.encode(u)[::-1]
    assert si.decode(legacy_string, legacy=True) == u


def test_non_legacy_decode_differs_from_legacy_for_asymmetric_string():
    si = ShortUUID()
    s = "2" * 21 + "3"
    assert si.decode(s) != si.decode(s, legacy=True)


# ---------------------------------------------------------------------------
# uuid
# ---------------------------------------------------------------------------


def test_uuid_default_length_and_alphabet():
    si = ShortUUID()
    value = si.uuid()
    assert len(value) == 22
    assert set(value) <= set(DEFAULT_ALPHABET)


def test_uuid_random_calls_differ():
    si = ShortUUID()
    assert si.uuid() != si.uuid()


def test_uuid_pad_length_is_respected():
    si = ShortUUID()
    assert len(si.uuid(pad_length=30)) == 30
    assert len(si.uuid("example.com", pad_length=30)) == 30


def test_named_uuid_is_deterministic():
    si = ShortUUID()
    assert si.uuid("example") == si.uuid("example")
    assert si.uuid("example") != si.uuid("other")


def test_named_uuid_uses_dns_namespace_for_plain_names():
    si = ShortUUID()
    expected = si.encode(uuid.uuid5(uuid.NAMESPACE_DNS, "example.com"))
    assert si.uuid("example.com") == expected


@pytest.mark.parametrize(
    "name",
    [
        "http://example.com",
        "https://example.com/path?q=1",
        "HTTPS://EXAMPLE.COM",
        "Http://example.org",
    ],
)
def test_named_uuid_uses_url_namespace_for_http_names(name):
    si = ShortUUID()
    expected = si.encode(uuid.uuid5(uuid.NAMESPACE_URL, name))
    assert si.uuid(name) == expected


def test_named_uuid_uses_dns_namespace_for_other_schemes():
    si = ShortUUID()
    expected = si.encode(uuid.uuid5(uuid.NAMESPACE_DNS, "ftp://example.com"))
    assert si.uuid("ftp://example.com") == expected


# ---------------------------------------------------------------------------
# random
# ---------------------------------------------------------------------------


def test_random_default_length_and_alphabet():
    value = ShortUUID().random()
    assert len(value) == 22
    assert set(value) <= set(DEFAULT_ALPHABET)


@pytest.mark.parametrize("length", [0, 1, 5, 50])
def test_random_respects_length(length):
    assert len(ShortUUID().random(length)) == length


def test_random_uses_instance_alphabet():
    si = ShortUUID("ab")
    assert set(si.random(200)) <= {"a", "b"}


def test_random_values_are_not_repeated_in_small_sample():
    si = ShortUUID()
    values = {si.random() for _ in range(200)}
    assert len(values) == 200


# ---------------------------------------------------------------------------
# encoded_length
# ---------------------------------------------------------------------------


def test_encoded_length_default_matches_uuid_output():
    si = ShortUUID()
    assert si.encoded_length() == 22
    assert si.encoded_length() == len(si.uuid())


def test_encoded_length_zero_bytes():
    assert ShortUUID().encoded_length(0) == 0


def test_encoded_length_one_byte_uses_ceiling():
    # log(256) / log(57) * 1 ~= 1.37 -> 2
    assert ShortUUID().encoded_length(1) == 2


def test_encoded_length_for_ten_symbol_alphabet():
    # 10**39 > 2**128 > 10**38, so 39 symbols are needed.
    si = ShortUUID("0123456789")
    assert si.encoded_length(16) == 39
    assert len(si.encode(uuid.UUID(int=MAX_UUID_INT))) == 39


def test_encoded_length_is_non_decreasing_in_byte_count():
    si = ShortUUID()
    lengths = [si.encoded_length(n) for n in range(0, 40)]
    assert lengths == sorted(lengths)


# ---------------------------------------------------------------------------
# Module-level (backwards-compatible) API
# ---------------------------------------------------------------------------


def test_module_functions_are_bound_to_global_instance():
    g = shortuuid._global_instance
    assert shortuuid.encode == g.encode
    assert shortuuid.decode == g.decode
    assert shortuuid.uuid == g.uuid
    assert shortuuid.random == g.random
    assert shortuuid.get_alphabet == g.get_alphabet
    assert shortuuid.set_alphabet == g.set_alphabet


def test_module_level_default_alphabet():
    assert shortuuid.get_alphabet() == "".join(sorted(DEFAULT_ALPHABET))


def test_module_level_encode_decode_round_trip():
    u = uuid.uuid4()
    assert shortuuid.decode(shortuuid.encode(u)) == u


def test_module_level_uuid_and_random_lengths():
    assert len(shortuuid.uuid()) == 22
    assert len(shortuuid.random(7)) == 7


def test_module_set_alphabet_affects_module_encode(restore_global_alphabet):
    shortuuid.set_alphabet("0123456789")
    assert shortuuid.get_alphabet() == "0123456789"
    assert shortuuid.encode(uuid.UUID(int=0)) == "0" * 39


def test_module_set_alphabet_rejects_single_symbol(restore_global_alphabet):
    with pytest.raises(ValueError):
        shortuuid.set_alphabet("q")
    assert shortuuid.get_alphabet() == "".join(sorted(DEFAULT_ALPHABET))
