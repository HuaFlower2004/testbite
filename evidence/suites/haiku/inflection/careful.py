"""Pytest regression suite for the ``inflection`` module."""

import pytest

import inflection


# ---------------------------------------------------------------------------
# camelize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("device_type", "DeviceType"),
        ("active_record", "ActiveRecord"),
        ("DeviceType", "DeviceType"),
        ("IoError", "IoError"),
        ("a", "A"),
        ("", ""),
    ],
)
def test_camelize_uppercase_first_letter(value, expected):
    assert inflection.camelize(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("device_type", "deviceType"),
        ("active_record", "activeRecord"),
        ("deviceType", "deviceType"),
        ("", ""),
    ],
)
def test_camelize_lower_first_letter(value, expected):
    assert inflection.camelize(value, False) == expected


def test_camelize_keyword_argument_is_honoured():
    assert inflection.camelize("device_type", uppercase_first_letter=False) == "deviceType"


def test_camelize_of_underscore_io_error_documented_quirk():
    assert inflection.camelize(inflection.underscore("IOError")) == "IoError"


@pytest.mark.parametrize(
    "snake", ["device_type", "active_record_base", "user_account"]
)
def test_camelize_underscore_roundtrip(snake):
    assert inflection.underscore(inflection.camelize(snake)) == snake


# ---------------------------------------------------------------------------
# dasherize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("puni_puni", "puni-puni"),
        ("a_b_c", "a-b-c"),
        ("already-dashed", "already-dashed"),
        ("plain", "plain"),
        ("", ""),
    ],
)
def test_dasherize(value, expected):
    assert inflection.dasherize(value) == expected


# ---------------------------------------------------------------------------
# humanize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("employee_salary", "Employee salary"),
        ("author_id", "Author"),
        ("author_id_name", "Author id name"),
        ("Hello_World", "Hello world"),
        ("hello", "Hello"),
        ("", ""),
    ],
)
def test_humanize(value, expected):
    assert inflection.humanize(value) == expected


# ---------------------------------------------------------------------------
# ordinal / ordinalize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "number, suffix",
    [
        (0, "th"),
        (1, "st"),
        (2, "nd"),
        (3, "rd"),
        (4, "th"),
        (9, "th"),
        (10, "th"),
        (11, "th"),
        (12, "th"),
        (13, "th"),
        (14, "th"),
        (21, "st"),
        (22, "nd"),
        (23, "rd"),
        (101, "st"),
        (111, "th"),
        (112, "th"),
        (113, "th"),
        (1002, "nd"),
        (1003, "rd"),
        (-1, "st"),
        (-11, "th"),
        (-1021, "st"),
    ],
)
def test_ordinal(number, suffix):
    assert inflection.ordinal(number) == suffix


def test_ordinal_matches_english_rule_for_first_thousand_numbers():
    def reference(n):
        n = abs(n)
        if n % 100 in (11, 12, 13):
            return "th"
        return {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")

    for n in range(0, 1000):
        assert inflection.ordinal(n) == reference(n), n


@pytest.mark.parametrize(
    "number, expected",
    [
        (0, "0th"),
        (1, "1st"),
        (2, "2nd"),
        (3, "3rd"),
        (4, "4th"),
        (11, "11th"),
        (12, "12th"),
        (13, "13th"),
        (21, "21st"),
        (1002, "1002nd"),
        (1003, "1003rd"),
        (-11, "-11th"),
        (-1021, "-1021st"),
    ],
)
def test_ordinalize(number, expected):
    assert inflection.ordinalize(number) == expected


# ---------------------------------------------------------------------------
# transliterate
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("\u00e4l\u00e4m\u00f6l\u00f6", "alamolo"),       # älämölö
        ("\u00c6r\u00f8sk\u00f8bing", "rskbing"),         # Ærøskøbing
        ("caf\u00e9", "cafe"),
        ("Cr\u00e8me Br\u00fbl\u00e9e", "Creme Brulee"),
        ("\ufb01", "fi"),                                  # ligature
        ("plain ascii", "plain ascii"),
        ("\u65e5\u672c", ""),                              # no ASCII approximation
        ("", ""),
    ],
)
def test_transliterate(value, expected):
    assert inflection.transliterate(value) == expected


# ---------------------------------------------------------------------------
# parameterize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, separator, expected",
    [
        ("Donald E. Knuth", "-", "donald-e-knuth"),
        ("Hello World!", "-", "hello-world"),
        ("  leading and trailing  ", "-", "leading-and-trailing"),
        ("many   spaces", "-", "many-spaces"),
        ("a - b", "-", "a-b"),
        ("Version 2.0", "-", "version-2-0"),
        ("already-slugged", "-", "already-slugged"),
        ("Cr\u00e8me Br\u00fbl\u00e9e", "-", "creme-brulee"),
        ("Donald E. Knuth", "_", "donald_e_knuth"),
        ("Hello World", "", "helloworld"),
        ("", "-", ""),
    ],
)
def test_parameterize(value, separator, expected):
    assert inflection.parameterize(value, separator) == expected


def test_parameterize_default_separator_is_dash():
    assert inflection.parameterize("Donald E. Knuth") == "donald-e-knuth"


# ---------------------------------------------------------------------------
# underscore
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("DeviceType", "device_type"),
        ("IOError", "io_error"),
        ("RawScaledScorer", "raw_scaled_scorer"),
        ("fancyCategory", "fancy_category"),
        ("HTTPRequest", "http_request"),
        ("x-men", "x_men"),
        ("version2Beta", "version2_beta"),
        ("already_snake", "already_snake"),
        ("", ""),
    ],
)
def test_underscore(value, expected):
    assert inflection.underscore(value) == expected


# ---------------------------------------------------------------------------
# pluralize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "singular, plural",
    [
        ("post", "posts"),
        ("octopus", "octopi"),
        ("CamelOctopus", "CamelOctopi"),
        ("virus", "viri"),
        ("quiz", "quizzes"),
        ("ox", "oxen"),
        ("oxen", "oxen"),
        ("mouse", "mice"),
        ("louse", "lice"),
        ("matrix", "matrices"),
        ("vertex", "vertices"),
        ("index", "indices"),
        ("axis", "axes"),
        ("testis", "testes"),
        ("crisis", "crises"),
        ("analysis", "analyses"),
        ("status", "statuses"),
        ("alias", "aliases"),
        ("bus", "buses"),
        ("box", "boxes"),
        ("church", "churches"),
        ("wish", "wishes"),
        ("class", "classes"),
        ("tomato", "tomatoes"),
        ("potato", "potatoes"),
        ("city", "cities"),
        ("day", "days"),
        ("key", "keys"),
        ("leaf", "leafs"),
        ("wolf", "wolves"),
        ("roof", "roofs"),
        ("wife", "wives"),
        ("knife", "knives"),
        ("hive", "hives"),
        ("shoe", "shoes"),
        ("movie", "movies"),
        ("person", "people"),
        ("Person", "People"),
        ("man", "men"),
        ("woman", "women"),
        ("child", "children"),
        ("human", "humans"),
        ("sex", "sexes"),
        ("move", "moves"),
        ("zombie", "zombies"),
        ("goose", "geese"),
        ("mongoose", "mongooses"),
        ("foot", "feet"),
        ("cow", "kine"),
        ("Cow", "Kine"),
    ],
)
def test_pluralize(singular, plural):
    assert inflection.pluralize(singular) == plural


@pytest.mark.parametrize(
    "word",
    [
        "equipment",
        "fish",
        "information",
        "jeans",
        "money",
        "pasta",
        "rice",
        "series",
        "sheep",
        "species",
        "diabetes",
        "Sheep",
        "SHEEP",
    ],
)
def test_pluralize_leaves_uncountables_unchanged(word):
    assert inflection.pluralize(word) == word


def test_pluralize_empty_string():
    assert inflection.pluralize("") == ""


# ---------------------------------------------------------------------------
# singularize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "plural, singular",
    [
        ("posts", "post"),
        ("octopi", "octopus"),
        ("CamelOctopi", "CamelOctopus"),
        ("viri", "virus"),
        ("quizzes", "quiz"),
        ("oxen", "ox"),
        ("mice", "mouse"),
        ("lice", "louse"),
        ("matrices", "matrix"),
        ("indices", "index"),
        ("vertices", "vertex"),
        ("axes", "axis"),
        ("testes", "testis"),
        ("crises", "crisis"),
        ("analyses", "analysis"),
        ("theses", "thesis"),
        ("diagnoses", "diagnosis"),
        ("bases", "basis"),
        ("statuses", "status"),
        ("aliases", "alias"),
        ("buses", "bus"),
        ("bus", "bus"),
        ("boxes", "box"),
        ("churches", "church"),
        ("wishes", "wish"),
        ("classes", "class"),
        ("tomatoes", "tomato"),
        ("potatoes", "potato"),
        ("shoes", "shoe"),
        ("movies", "movie"),
        ("cities", "city"),
        ("days", "day"),
        ("keys", "key"),
        ("leafs", "leaf"),
        ("wolves", "wolf"),
        ("wives", "wife"),
        ("knives", "knife"),
        ("hives", "hive"),
        ("news", "news"),
        ("class", "class"),
        ("bias", "bias"),
        ("gas", "gas"),
        ("data", "datum"),
        ("word", "word"),
        ("people", "person"),
        ("men", "man"),
        ("Men", "Man"),
        ("women", "woman"),
        ("children", "child"),
        ("humans", "human"),
        ("sexes", "sex"),
        ("moves", "move"),
        ("zombies", "zombie"),
        ("geese", "goose"),
        ("mongooses", "mongoose"),
        ("feet", "foot"),
        ("kine", "cow"),
        ("Kine", "Cow"),
    ],
)
def test_singularize(plural, singular):
    assert inflection.singularize(plural) == singular


@pytest.mark.parametrize(
    "word",
    [
        "equipment",
        "fish",
        "information",
        "jeans",
        "money",
        "pasta",
        "rice",
        "series",
        "sheep",
        "species",
        "diabetes",
        "Sheep",
        "SHEEP",
    ],
)
def test_singularize_leaves_uncountables_unchanged(word):
    assert inflection.singularize(word) == word


def test_singularize_empty_string():
    assert inflection.singularize("") == ""


# ---------------------------------------------------------------------------
# tableize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("RawScaledScorer", "raw_scaled_scorers"),
        ("egg_and_ham", "egg_and_hams"),
        ("fancyCategory", "fancy_categories"),
        ("CamelOctopus", "camel_octopi"),
        ("Person", "people"),
        ("Sheep", "sheep"),
    ],
)
def test_tableize(value, expected):
    assert inflection.tableize(value) == expected


# ---------------------------------------------------------------------------
# titleize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("man from the boondocks", "Man From The Boondocks"),
        ("x-men: the last stand", "X Men: The Last Stand"),
        ("TheManWithoutAPast", "The Man Without A Past"),
        ("raiders_of_the_lost_ark", "Raiders Of The Lost Ark"),
        ("2ND PART", "2nd Part"),
        ("1st place", "1st Place"),
        ("active_record", "Active Record"),
        ("ActiveRecord", "Active Record"),
        ("", ""),
    ],
)
def test_titleize(value, expected):
    assert inflection.titleize(value) == expected


# ---------------------------------------------------------------------------
# _irregular (uses module-level rule lists, so isolate them per test)
# ---------------------------------------------------------------------------

@pytest.fixture
def isolated_rules(monkeypatch):
    monkeypatch.setattr(inflection, "PLURALS", list(inflection.PLURALS))
    monkeypatch.setattr(inflection, "SINGULARS", list(inflection.SINGULARS))
    return monkeypatch


def test_irregular_same_initial_letter(isolated_rules):
    inflection._irregular("tooth", "teeth")

    assert inflection.pluralize("tooth") == "teeth"
    assert inflection.pluralize("Tooth") == "Teeth"
    assert inflection.singularize("teeth") == "tooth"
    assert inflection.singularize("Teeth") == "Tooth"


def test_irregular_different_initial_letter(isolated_rules):
    inflection._irregular("foo", "bar")

    assert inflection.pluralize("foo") == "bar"
    assert inflection.pluralize("Foo") == "Bar"
    assert inflection.singularize("bar") == "foo"
    assert inflection.singularize("Bar") == "Foo"
