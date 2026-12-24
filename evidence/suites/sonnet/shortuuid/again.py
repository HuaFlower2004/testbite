import uuid

import pytest

import shortuuid
from shortuuid import ShortUUID, int_to_string, string_to_int

DEFAULT_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
DIGITS = list("0123456789")
SAMPLE_UUID = uuid.UUID("3b1f8b40-222c-4a6e-b77e-779d5a94e21c")
MAX_UUID = uuid.UUID(int=2**128 - 1)


@pytest.fixture
def su():
    return ShortUUID()


@pytest.fixture
def restore_global_alphabet():
    original = shortuuid.get_alphabet()
    yield
    shortuuid.set_alphabet(original)


@pytest.mark.parametrize(
    "number, padding, expected",
    [
        (0, None, ""),
        (0, 0, ""),
        (0, 3, "000"),
        (7, None, "7"),
        (1230, None, "1230"),
        (42, 5, "00042"),
        (12345, 2, "12345"),
        (12345, 5, "12345"),
        (12345, 6, "012345"),
        (42, -1, "42"),
    ],
)
def test_int_to_string(number, padding, expected):
    assert int_to_string(number, DIGITS, padding=padding) == expected


@pytest.mark.parametrize(
    "string, expected",
    [("", 0), ("0", 0), ("00042", 42), ("1230", 1230)],
)
def test_string_to_int(string, expected):
    assert string_to_int(string, DIGITS) == expected


def test_conversion_uses_alphabet_order():
    alphabet = ["b", "a"]
    assert int_to_string(5, alphabet) == "aba"
    assert string_to_int("aba", alphabet) == 5


def test_string_to_int_rejects_unknown_character():
    with pytest.raises(ValueError):
        string_to_int("12x", DIGITS)


def test_default_alphabet(su):
    assert su.get_alphabet() == DEFAULT_ALPHABET


def test_alphabet_is_sorted_and_deduplicated():
    coder = ShortUUID("cbacba")
    assert coder.get_alphabet() == "abc"
    assert coder.encoded_length() == 81


@pytest.mark.parametrize("alphabet", ["", "a", "aaaa"])
def test_constructor_rejects_too_small_alphabet(alphabet):
    with pytest.raises(ValueError) as error:
        ShortUUID(alphabet)
    assert str(error.value) == "Alphabet with more than one unique symbols required."


def test_set_alphabet_changes_encoding(su):
    su.set_alphabet("10")
    assert su.get_alphabet() == "01"
    assert su.encode(uuid.UUID(int=5)) == "0" * 125 + "101"


def test_failed_set_alphabet_keeps_previous_alphabet(su):
    with pytest.raises(ValueError):
        su.set_alphabet("zz")
    assert su.get_alphabet() == DEFAULT_ALPHABET
    assert su.encoded_length() == 22


@pytest.mark.parametrize(
    "number, suffix",
    [(0, "2"), (1, "3"), (56, "z"), (57, "32")],
)
def test_encode_known_values(su, number, suffix):
    expected = suffix.rjust(22, "2")
    assert su.encode(uuid.UUID(int=number)) == expected


@pytest.mark.parametrize("alphabet", ["01", "0123456789abcdef", DEFAULT_ALPHABET])
@pytest.mark.parametrize("value", [uuid.UUID(int=0), SAMPLE_UUID, MAX_UUID])
def test_encode_decode_round_trip(alphabet, value):
    coder = ShortUUID(alphabet)
    encoded = coder.encode(value)
    assert len(encoded) == coder.encoded_length()
    assert set(encoded) <= set(alphabet)
    assert coder.decode(encoded) == value


def test_hex_alphabet_matches_uuid_hex():
    coder = ShortUUID("0123456789abcdef")
    assert coder.encode(SAMPLE_UUID) == SAMPLE_UUID.hex


@pytest.mark.parametrize(
    "pad_length, expected",
    [(0, "3"), (1, "3"), (4, "2223"), (30, "2" * 29 + "3")],
)
def test_encode_pad_length(su, pad_length, expected):
    assert su.encode(uuid.UUID(int=1), pad_length=pad_length) == expected


@pytest.mark.parametrize("value", [None, 1, str(SAMPLE_UUID), SAMPLE_UUID.bytes])
def test_encode_rejects_non_uuid(su, value):
    with pytest.raises(ValueError) as error:
        su.encode(value)
    assert str(error.value) == "Input `uuid` must be a UUID object."


def test_encode_accepts_uuid_subclass(su):
    class CustomUUID(uuid.UUID):
        pass

    assert su.encode(CustomUUID(int=1)) == "2" * 21 + "3"


@pytest.mark.parametrize("value", [None, 123, b"abc"])
def test_decode_rejects_non_string(su, value):
    with pytest.raises(ValueError) as error:
        su.decode(value)
    assert str(error.value) == "Input `string` must be a str."


def test_decode_accepts_str_subclass(su):
    class CustomStr(str):
        pass

    assert su.decode(CustomStr("3")) == uuid.UUID(int=1)


@pytest.mark.parametrize(
    "value", ["0", "1", "l", "I", "O", "abc-def", " 3", "3 ", "3\n"]
)
def test_decode_rejects_illegal_characters(su, value):
    with pytest.raises(ValueError):
        su.decode(value)


def test_decode_rejects_overflow(su):
    with pytest.raises(ValueError):
        su.decode("z" * 22)


def test_decode_short_and_empty_strings(su):
    assert su.decode("") == uuid.UUID(int=0)
    assert su.decode("3") == uuid.UUID(int=1)


def test_decode_legacy_reverses_input(su):
    encoded = su.encode(SAMPLE_UUID)
    assert su.decode(encoded[::-1], legacy=True) == SAMPLE_UUID


def test_uuid_without_name_uses_uuid4(su, monkeypatch):
    monkeypatch.setattr(shortuuid._uu, "uuid4", lambda: SAMPLE_UUID)
    assert su.uuid() == su.encode(SAMPLE_UUID)


@pytest.mark.parametrize("pad_length, expected", [(0, "3"), (1, "3"), (4, "2223")])
def test_uuid_respects_small_pad_length(su, monkeypatch, pad_length, expected):
    monkeypatch.setattr(shortuuid._uu, "uuid4", lambda: uuid.UUID(int=1))
    assert su.uuid(pad_length=pad_length) == expected


@pytest.mark.parametrize(
    "name, namespace",
    [
        ("example.com", uuid.NAMESPACE_DNS),
        ("Example.COM", uuid.NAMESPACE_DNS),
        ("", uuid.NAMESPACE_DNS),
        ("ftp://example.com", uuid.NAMESPACE_DNS),
        ("http:example.com", uuid.NAMESPACE_DNS),
        ("https:example.com", uuid.NAMESPACE_DNS),
        ("httpbin.org", uuid.NAMESPACE_DNS),
        (" http://example.com", uuid.NAMESPACE_DNS),
        ("see http://example.com", uuid.NAMESPACE_DNS),
        ("http://example.com", uuid.NAMESPACE_URL),
        ("https://example.com", uuid.NAMESPACE_URL),
        ("HTTP://Example.com", uuid.NAMESPACE_URL),
        ("HTTPS://Example.com", uuid.NAMESPACE_URL),
    ],
)
def test_uuid_with_name(su, name, namespace):
    assert su.decode(su.uuid(name=name)) == uuid.uuid5(namespace, name)


def test_uuid_pad_length(su):
    result = su.uuid(name="example.com", pad_length=40)
    assert len(result) == 40
    assert su.decode(result) == uuid.uuid5(uuid.NAMESPACE_DNS, "example.com")


def test_default_lengths_follow_current_alphabet(su):
    su.set_alphabet("01")
    assert len(su.uuid(name="example.com")) == 128
    assert len(su.uuid()) == 128
    assert len(su.random()) == 128


@pytest.mark.parametrize("length, expected", [(None, 22), (0, 0), (1, 1), (100, 100)])
def test_random_length_and_characters(su, length, expected):
    result = su.random(length)
    assert len(result) == expected
    assert set(result) <= set(DEFAULT_ALPHABET)


def test_random_uses_secrets_choice_on_whole_alphabet(su, monkeypatch):
    seen = []

    def fake_choice(seq):
        seen.append("".join(seq))
        return seq[-1]

    monkeypatch.setattr(shortuuid.secrets, "choice", fake_choice)
    assert su.random(5) == "zzzzz"
    assert seen == [DEFAULT_ALPHABET] * 5


@pytest.mark.parametrize(
    "alphabet, num_bytes, expected",
    [
        (DEFAULT_ALPHABET, 16, 22),
        (DEFAULT_ALPHABET, 0, 0),
        (DEFAULT_ALPHABET, 8, 11),
        ("01", 16, 128),
        ("0123456789abcdef", 16, 32),
        ("0123456789", 1, 3),
    ],
)
def test_encoded_length(alphabet, num_bytes, expected):
    assert ShortUUID(alphabet).encoded_length(num_bytes) == expected


def test_module_level_encode_decode():
    encoded = shortuuid.encode(SAMPLE_UUID)
    assert shortuuid.decode(encoded) == SAMPLE_UUID


def test_module_level_uuid_and_random():
    assert len(shortuuid.uuid()) == 22
    assert len(shortuuid.random(8)) == 8


def test_module_level_set_alphabet(restore_global_alphabet):
    shortuuid.set_alphabet("ba")
    assert shortuuid.get_alphabet() == "ab"
    assert set(shortuuid.random(20)) <= {"a", "b"}
    assert shortuuid.encode(uuid.UUID(int=1)) == "a" * 127 + "b"
    assert shortuuid.decode("b") == uuid.UUID(int=1)
    assert len(shortuuid.uuid()) == 128


def test_module_level_alphabet_does_not_affect_new_instances(restore_global_alphabet):
    shortuuid.set_alphabet("ab")
    assert ShortUUID().get_alphabet() == DEFAULT_ALPHABET
