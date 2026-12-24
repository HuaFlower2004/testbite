"""Pytest suite for the shortuuid module."""

import uuid as stdlib_uuid

import pytest

import shortuuid
from shortuuid import ShortUUID

DEFAULT_ALPHABET = (
    "23456789ABCDEFGHJKLMNPQRSTUVWXYZ" "abcdefghijkmnopqrstuvwxyz"
)

BINARY = ["0", "1"]
DECIMAL = list("0123456789")
HEX_ALPHABET = "0123456789abcdef"
BYTE_ALPHABET = "".join(chr(i) for i in range(256))


def _min_digits(base: int, bits: int = 128) -> int:
    """Smallest L such that base**L >= 2**bits, computed with integers only."""
    value = 1
    digits = 0
    while value < 2**bits:
        value *= base
        digits += 1
    return digits


@pytest.fixture
def restore_global_alphabet():
    """Reset the module-level (global) instance to the default alphabet after a test."""
    yield
    shortuuid.set_alphabet(DEFAULT_ALPHABET)


# ---------------------------------------------------------------------------
# int_to_string / string_to_int
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "number, alphabet, expected",
    [
        (0, BINARY, ""),
        (1, BINARY, "1"),
        (5, BINARY, "101"),
        (6, BINARY, "110"),
        (255, BINARY, "11111111"),
        (1234, DECIMAL, "1234"),
        (10, DECIMAL, "10"),
        (12, DECIMAL, "12"),
        (21, DECIMAL, "21"),
        (120, DECIMAL, "120"),
        (1023, BINARY, "1111111111"),
    ],
)
def test_int_to_string_known_values(number, alphabet, expected):
    assert shortuuid.int_to_string(number, alphabet) == expected


def test_int_to_string_most_significant_digit_first():
    assert shortuuid.int_to_string(6, BINARY) == "110"
    assert shortuuid.int_to_string(12, DECIMAL) == "12"


def test_int_to_string_zero_without_padding_is_empty():
    assert shortuuid.int_to_string(0, BINARY) == ""


def test_int_to_string_padding_pads_on_left():
    assert shortuuid.int_to_string(1, BINARY, padding=4) == "0001"


def test_int_to_string_padding_exact_value():
    assert shortuuid.int_to_string(255, BINARY, padding=10) == "0011111111"


def test_int_to_string_zero_with_padding():
    assert shortuuid.int_to_string(0, BINARY, padding=3) == "000"


def test_int_to_string_padding_smaller_than_output_does_not_truncate():
    assert shortuuid.int_to_string(6, BINARY, padding=2) == "110"


def test_int_to_string_padding_equal_to_output_length_is_unchanged():
    assert shortuuid.int_to_string(6, BINARY, padding=3) == "110"


def test_int_to_string_padding_zero_means_no_padding():
    assert shortuuid.int_to_string(1, BINARY, padding=0) == "1"


def test_int_to_string_padding_none_means_no_padding():
    assert shortuuid.int_to_string(1, BINARY, padding=None) == "1"


@pytest.mark.parametrize(
    "string, alphabet, expected",
    [
        ("", BINARY, 0),
        ("1", BINARY, 1),
        ("101", BINARY, 5),
        ("110", BINARY, 6),
        ("011", BINARY, 3),
        ("00101", BINARY, 5),
        ("1234", DECIMAL, 1234),
        ("12", DECIMAL, 12),
        ("21", DECIMAL, 21),
    ],
)
def test_string_to_int_known_values(string, alphabet, expected):
    assert shortuuid.string_to_int(string, alphabet) == expected


def test_string_to_int_unknown_character_raises():
    with pytest.raises(ValueError):
        shortuuid.string_to_int("12x", DECIMAL)


@pytest.mark.parametrize("number", [0, 1, 2, 7, 57, 58, 3600, 10**18, 2**128 - 1])
def test_int_string_round_trip_default_alphabet(number):
    alphabet = list(DEFAULT_ALPHABET)
    text = shortuuid.int_to_string(number, alphabet)
    assert shortuuid.string_to_int(text, alphabet) == number


@pytest.mark.parametrize("number", [0, 1, 9, 10, 99, 12345])
def test_int_string_round_trip_decimal(number):
    text = shortuuid.int_to_string(number, DECIMAL, padding=6)
    assert shortuuid.string_to_int(text, DECIMAL) == number


# ---------------------------------------------------------------------------
# ShortUUID construction and alphabet handling
# ---------------------------------------------------------------------------


def test_default_alphabet_is_expected_set():
    assert ShortUUID().get_alphabet() == "".join(sorted(set(DEFAULT_ALPHABET)))


def test_default_alphabet_has_57_symbols():
    assert len(ShortUUID().get_alphabet()) == 57


def test_default_alphabet_excludes_ambiguous_characters():
    alphabet = ShortUUID().get_alphabet()
    for char in "01IOl":
        assert char not in alphabet


def test_alphabet_is_sorted_and_deduplicated():
    assert ShortUUID("cbaabc").get_alphabet() == "abc"


def test_alphabet_order_of_input_does_not_matter():
    a = ShortUUID("xyzab")
    b = ShortUUID("bazyx")
    assert a.get_alphabet() == b.get_alphabet() == "abxyz"
    u = stdlib_uuid.UUID(int=12345678901234567890)
    assert a.encode(u) == b.encode(u)


def test_alphabet_is_sorted_for_longer_input():
    alphabet = "mqzabcdxyrstWVU0123"
    assert ShortUUID(alphabet).get_alphabet() == "".join(sorted(set(alphabet)))


def test_set_alphabet_replaces_alphabet():
    s = ShortUUID()
    s.set_alphabet("xyzxyz")
    assert s.get_alphabet() == "xyz"


@pytest.mark.parametrize("bad", ["", "a", "aaaa", "zzz"])
def test_alphabet_with_fewer_than_two_unique_symbols_raises(bad):
    with pytest.raises(ValueError):
        ShortUUID(bad)


@pytest.mark.parametrize("bad", ["", "a", "zzz"])
def test_set_alphabet_with_fewer_than_two_unique_symbols_raises(bad):
    s = ShortUUID()
    with pytest.raises(ValueError):
        s.set_alphabet(bad)


def test_failed_set_alphabet_keeps_previous_alphabet():
    s = ShortUUID("abc")
    with pytest.raises(ValueError):
        s.set_alphabet("z")
    assert s.get_alphabet() == "abc"


def test_two_symbol_alphabet_is_accepted():
    assert ShortUUID("ab").get_alphabet() == "ab"


def test_instances_do_not_share_alphabet_state():
    a = ShortUUID("ab")
    b = ShortUUID("xyz")
    assert a.get_alphabet() == "ab"
    assert b.get_alphabet() == "xyz"


# ---------------------------------------------------------------------------
# encode
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("bad", ["not-a-uuid", 12345, b"bytes", None, "0" * 32])
def test_encode_rejects_non_uuid(bad):
    with pytest.raises(ValueError):
        ShortUUID().encode(bad)


def test_encode_zero_uuid_is_all_first_symbol():
    s = ShortUUID()
    first = s.get_alphabet()[0]
    length = _min_digits(len(s.get_alphabet()))
    assert s.encode(stdlib_uuid.UUID(int=0)) == first * length


def test_encode_zero_uuid_unpadded_is_empty():
    assert ShortUUID().encode(stdlib_uuid.UUID(int=0), pad_length=0) == ""


def test_encode_max_uuid_has_exact_default_length():
    s = ShortUUID()
    n = len(s.get_alphabet())
    encoded = s.encode(stdlib_uuid.UUID(int=2**128 - 1))
    assert len(encoded) == _min_digits(n)


def test_encode_known_vector_default_alphabet():
    # Default alphabet sorted: index 0 is "2", index 1 is "3".
    # 57 == 1 * 57 + 0, so the digits are [1, 0] -> "32".
    assert ShortUUID().encode(stdlib_uuid.UUID(int=57), pad_length=0) == "32"


def test_encode_uses_only_alphabet_characters():
    s = ShortUUID()
    encoded = s.encode(stdlib_uuid.uuid4())
    assert set(encoded) <= set(s.get_alphabet())


def test_encode_with_explicit_pad_length():
    s = ShortUUID()
    first = s.get_alphabet()[0]
    encoded = s.encode(stdlib_uuid.UUID(int=0), pad_length=30)
    assert encoded == first * 30


def test_encode_pad_length_zero_gives_unpadded_value():
    s = ShortUUID()
    alphabet = s.get_alphabet()
    assert s.encode(stdlib_uuid.UUID(int=1), pad_length=0) == alphabet[1]


def test_encode_pad_length_smaller_than_needed_does_not_truncate():
    s = ShortUUID()
    encoded = s.encode(stdlib_uuid.UUID(int=2**128 - 1), pad_length=5)
    assert len(encoded) == _min_digits(len(s.get_alphabet()))


def test_encode_pad_length_none_uses_default_length():
    s = ShortUUID()
    u = stdlib_uuid.UUID(int=1)
    assert len(s.encode(u)) == _min_digits(len(s.get_alphabet()))


# ---------------------------------------------------------------------------
# decode
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("bad", [None, 123, b"abc", ["a"]])
def test_decode_rejects_non_string(bad):
    with pytest.raises(ValueError):
        ShortUUID().decode(bad)


@pytest.mark.parametrize("bad", ["0", "1", "I", "O", "l"])
def test_decode_rejects_characters_outside_alphabet(bad):
    with pytest.raises(ValueError):
        ShortUUID().decode(bad)


def test_decode_too_long_string_raises():
    with pytest.raises(ValueError):
        ShortUUID().decode(ShortUUID().get_alphabet()[-1] * 40)


def test_decode_value_just_above_128_bits_raises():
    s = ShortUUID()
    too_big = shortuuid.int_to_string(2**128, list(s.get_alphabet()))
    with pytest.raises(ValueError):
        s.decode(too_big)


def test_decode_max_128_bit_value_succeeds():
    s = ShortUUID()
    text = shortuuid.int_to_string(2**128 - 1, list(s.get_alphabet()))
    assert s.decode(text) == stdlib_uuid.UUID(int=2**128 - 1)


def test_decode_short_string_fills_leading_zeros():
    s = ShortUUID()
    assert s.decode(s.get_alphabet()[0]) == stdlib_uuid.UUID(int=0)


def test_decode_empty_string_is_zero_uuid():
    assert ShortUUID().decode("") == stdlib_uuid.UUID(int=0)


def test_decode_known_vector_default_alphabet():
    assert ShortUUID().decode("32") == stdlib_uuid.UUID(int=57)


def test_decode_is_most_significant_first():
    # "23" == 0 * 57 + 1 == 1, while "32" == 1 * 57 + 0 == 57.
    s = ShortUUID()
    assert s.decode("23") == stdlib_uuid.UUID(int=1)
    assert s.decode("32") == stdlib_uuid.UUID(int=57)


def test_decode_leading_padding_does_not_change_result():
    s = ShortUUID()
    u = stdlib_uuid.uuid4()
    encoded = s.encode(u, pad_length=22)
    stripped = encoded.lstrip(s.get_alphabet()[0])
    assert s.decode(stripped) == u


def test_legacy_decode_reverses_input():
    # Legacy "23" reversed is "32" == 57.
    assert ShortUUID().decode("23", legacy=True) == stdlib_uuid.UUID(int=57)


def test_legacy_decode_round_trip_of_reversed_encoding():
    s = ShortUUID()
    u = stdlib_uuid.uuid4()
    encoded = s.encode(u)
    assert s.decode(encoded[::-1], legacy=True) == u


def test_non_legacy_decode_does_not_reverse():
    s = ShortUUID()
    u = stdlib_uuid.uuid4()
    encoded = s.encode(u)
    assert s.decode(encoded) == u


@pytest.mark.parametrize("seed_int", [0, 1, 2, 2**64, 2**127, 2**128 - 1])
def test_encode_decode_round_trip(seed_int):
    s = ShortUUID()
    u = stdlib_uuid.UUID(int=seed_int)
    assert s.decode(s.encode(u)) == u


def test_round_trip_random_uuids():
    s = ShortUUID()
    for _ in range(200):
        u = stdlib_uuid.uuid4()
        assert s.decode(s.encode(u)) == u


@pytest.mark.parametrize(
    "alphabet", ["01", "abc", HEX_ALPHABET, DEFAULT_ALPHABET, BYTE_ALPHABET]
)
def test_round_trip_custom_alphabets(alphabet):
    s = ShortUUID(alphabet)
    for u in [
        stdlib_uuid.UUID(int=0),
        stdlib_uuid.UUID(int=1),
        stdlib_uuid.UUID(int=2**128 - 1),
        stdlib_uuid.uuid4(),
    ]:
        assert s.decode(s.encode(u)) == u


# ---------------------------------------------------------------------------
# uuid()
# ---------------------------------------------------------------------------


def test_uuid_default_length_is_minimum_digits():
    s = ShortUUID()
    assert len(s.uuid()) == _min_digits(len(s.get_alphabet()))


@pytest.mark.parametrize(
    "alphabet", ["01", "abc", HEX_ALPHABET, DEFAULT_ALPHABET, BYTE_ALPHABET]
)
def test_uuid_length_matches_exact_digit_count(alphabet):
    s = ShortUUID(alphabet)
    assert len(s.uuid()) == _min_digits(len(s.get_alphabet()))


def test_uuid_random_values_differ():
    s = ShortUUID()
    values = {s.uuid() for _ in range(1000)}
    assert len(values) == 1000


def test_uuid_random_is_version_4():
    s = ShortUUID()
    assert s.decode(s.uuid()).version == 4


def test_uuid_random_uses_only_instance_alphabet():
    s = ShortUUID("ab")
    assert set(s.uuid()) <= {"a", "b"}


def test_uuid_random_uses_default_instance_alphabet():
    s = ShortUUID()
    assert set(s.uuid()) <= set(s.get_alphabet())


def test_uuid_with_dns_name_is_deterministic():
    s = ShortUUID()
    first = s.uuid(name="example.com")
    second = s.uuid(name="example.com")
    assert first == second
    assert s.decode(first) == stdlib_uuid.uuid5(stdlib_uuid.NAMESPACE_DNS, "example.com")


def test_uuid_with_dns_name_is_version_5():
    s = ShortUUID()
    assert s.decode(s.uuid(name="example.com")).version == 5


def test_uuid_named_is_same_across_instances_with_different_alphabets():
    a = ShortUUID()
    b = ShortUUID("0123456789abcdef")
    assert a.decode(a.uuid(name="example.com")) == b.decode(b.uuid(name="example.com"))


def test_uuid_with_http_name_uses_url_namespace():
    s = ShortUUID()
    name = "https://example.com/path"
    result = s.uuid(name=name)
    assert s.decode(result) == stdlib_uuid.uuid5(stdlib_uuid.NAMESPACE_URL, name)


def test_uuid_with_plain_http_name_uses_url_namespace():
    s = ShortUUID()
    name = "http://example.com"
    result = s.uuid(name=name)
    assert s.decode(result) == stdlib_uuid.uuid5(stdlib_uuid.NAMESPACE_URL, name)


def test_uuid_with_http_prefix_is_case_insensitive():
    s = ShortUUID()
    name = "HTTP://EXAMPLE.COM"
    result = s.uuid(name=name)
    assert s.decode(result) == stdlib_uuid.uuid5(stdlib_uuid.NAMESPACE_URL, name)


def test_uuid_name_starting_with_http_but_no_scheme_uses_dns_namespace():
    s = ShortUUID()
    name = "httpbin.org"
    result = s.uuid(name=name)
    assert s.decode(result) == stdlib_uuid.uuid5(stdlib_uuid.NAMESPACE_DNS, name)


def test_uuid_name_containing_scheme_mid_string_uses_dns_namespace():
    s = ShortUUID()
    name = "example.com/http://x"
    result = s.uuid(name=name)
    assert s.decode(result) == stdlib_uuid.uuid5(stdlib_uuid.NAMESPACE_DNS, name)


def test_uuid_empty_name_is_deterministic_dns_name():
    s = ShortUUID()
    result = s.uuid(name="")
    assert s.decode(result) == stdlib_uuid.uuid5(stdlib_uuid.NAMESPACE_DNS, "")


def test_uuid_dns_and_url_namespaces_differ_for_same_text():
    s = ShortUUID()
    dns_result = s.decode(s.uuid(name="example.com"))
    url_result = s.decode(s.uuid(name="http://example.com"))
    assert dns_result != url_result


def test_uuid_with_pad_length_pads_output():
    s = ShortUUID()
    result = s.uuid(name="example.com", pad_length=30)
    assert len(result) == 30
    assert s.decode(result) == stdlib_uuid.uuid5(stdlib_uuid.NAMESPACE_DNS, "example.com")


def test_uuid_random_with_pad_length_pads_output():
    s = ShortUUID()
    assert len(s.uuid(pad_length=40)) == 40


def test_uuid_random_with_pad_length_zero_is_unpadded():
    s = ShortUUID()
    result = s.uuid(pad_length=0)
    assert len(result) <= _min_digits(len(s.get_alphabet()))


# ---------------------------------------------------------------------------
# random()
# ---------------------------------------------------------------------------


def test_random_default_length():
    s = ShortUUID()
    assert len(s.random()) == _min_digits(len(s.get_alphabet()))


def test_random_default_length_uses_instance_alphabet():
    assert len(ShortUUID("ab").random()) == _min_digits(2)


@pytest.mark.parametrize("length", [0, 1, 5, 64])
def test_random_explicit_length(length):
    s = ShortUUID()
    assert len(s.random(length)) == length


def test_random_values_differ():
    s = ShortUUID()
    values = {s.random(16) for _ in range(500)}
    assert len(values) == 500


def test_random_uses_only_alphabet():
    s = ShortUUID()
    assert set(s.random(200)) <= set(s.get_alphabet())


def test_random_uses_only_instance_alphabet():
    s = ShortUUID("ab")
    assert set(s.random(200)) <= {"a", "b"}


def test_random_uses_secrets_choice(monkeypatch):
    s = ShortUUID()
    monkeypatch.setattr(shortuuid.secrets, "choice", lambda seq: seq[-1])
    assert s.random(4) == s.get_alphabet()[-1] * 4


# ---------------------------------------------------------------------------
# encoded_length and length consistency
# ---------------------------------------------------------------------------


def test_encoded_length_default_matches_uuid_length():
    s = ShortUUID()
    assert s.encoded_length(16) == _min_digits(len(s.get_alphabet()))


@pytest.mark.parametrize("alphabet", ["01", "abc", HEX_ALPHABET, DEFAULT_ALPHABET, BYTE_ALPHABET])
def test_encoded_length_matches_uuid_length(alphabet):
    s = ShortUUID(alphabet)
    assert s.encoded_length(16) == len(s.uuid())


def test_encoded_length_zero_bytes():
    assert ShortUUID().encoded_length(0) == 0


def test_encoded_length_base_256_is_identity_on_bytes():
    s = ShortUUID(BYTE_ALPHABET)
    assert s.encoded_length(16) == 16


def test_encoded_length_grows_with_bytes():
    s = ShortUUID()
    assert s.encoded_length(32) > s.encoded_length(16)


def test_length_changes_with_alphabet():
    assert len(ShortUUID("ab").uuid()) == _min_digits(2)
    assert len(ShortUUID().uuid()) == _min_digits(57)


def test_binary_alphabet_encodes_full_128_bits():
    s = ShortUUID("01")
    encoded = s.encode(stdlib_uuid.UUID(int=2**128 - 1))
    assert len(encoded) == 128
    assert set(encoded) == {"1"}


# ---------------------------------------------------------------------------
# Module-level backwards-compatible helpers
# ---------------------------------------------------------------------------


def test_module_uuid_length():
    assert len(shortuuid.uuid()) == _min_digits(len(DEFAULT_ALPHABET))


def test_module_encode_decode_round_trip():
    u = stdlib_uuid.uuid4()
    assert shortuuid.decode(shortuuid.encode(u)) == u


def test_module_encode_known_vector():
    assert shortuuid.encode(stdlib_uuid.UUID(int=57), pad_length=0) == "32"


def test_module_decode_legacy():
    assert shortuuid.decode("23", legacy=True) == stdlib_uuid.UUID(int=57)


def test_module_random_length():
    assert len(shortuuid.random(10)) == 10


def test_module_get_alphabet_matches_default_instance():
    assert shortuuid.get_alphabet() == ShortUUID().get_alphabet()


def test_module_uuid_with_name_matches_stdlib():
    result = shortuuid.uuid(name="example.com")
    assert shortuuid.decode(result) == stdlib_uuid.uuid5(
        stdlib_uuid.NAMESPACE_DNS, "example.com"
    )


def test_module_set_alphabet_changes_output(restore_global_alphabet):
    shortuuid.set_alphabet("ab")
    assert shortuuid.get_alphabet() == "ab"
    assert set(shortuuid.uuid()) <= {"a", "b"}
    assert len(shortuuid.uuid()) == _min_digits(2)
    assert shortuuid.encode(stdlib_uuid.UUID(int=1), pad_length=0) == "b"


def test_module_set_alphabet_rejects_single_symbol(restore_global_alphabet):
    with pytest.raises(ValueError):
        shortuuid.set_alphabet("a")
    assert shortuuid.get_alphabet() == "".join(sorted(set(DEFAULT_ALPHABET)))
