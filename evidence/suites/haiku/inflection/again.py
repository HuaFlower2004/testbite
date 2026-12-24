import pytest

import inflection


@pytest.fixture
def isolated_rules():
    """Snapshot and restore the module-level rule tables that _irregular mutates."""
    plurals = list(inflection.PLURALS)
    singulars = list(inflection.SINGULARS)
    uncountables = set(inflection.UNCOUNTABLES)
    yield
    inflection.PLURALS[:] = plurals
    inflection.SINGULARS[:] = singulars
    inflection.UNCOUNTABLES.clear()
    inflection.UNCOUNTABLES.update(uncountables)


# ---------------------------------------------------------------------------
# camelize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("word, expected", [
    ("device_type", "DeviceType"),
    ("active_model_serializer", "ActiveModelSerializer"),
    ("snake_case_example", "SnakeCaseExample"),
    ("single", "Single"),
    ("a_b_c", "ABC"),
    ("_private", "_private"),
    ("version_2_beta", "Version2Beta"),
    ("x", "X"),
    ("", ""),
    ("DeviceType", "DeviceType"),
])
def test_camelize_uppercase_first_letter(word, expected):
    assert inflection.camelize(word) == expected


@pytest.mark.parametrize("word, expected", [
    ("device_type", "deviceType"),
    ("Device_type", "deviceType"),
    ("a_b", "aB"),
    ("DeviceType", "deviceType"),
    ("", ""),
])
def test_camelize_lowercase_first_letter(word, expected):
    assert inflection.camelize(word, False) == expected


def test_camelize_is_inverse_of_underscore_for_simple_names():
    assert inflection.camelize(inflection.underscore("DeviceType")) == "DeviceType"
    assert inflection.camelize(inflection.underscore("ActiveModel")) == "ActiveModel"


def test_camelize_underscore_roundtrip_documented_exception():
    assert inflection.camelize(inflection.underscore("IOError")) == "IoError"


# ---------------------------------------------------------------------------
# dasherize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("word, expected", [
    ("puni_puni", "puni-puni"),
    ("a_b_c", "a-b-c"),
    ("already-dashed", "already-dashed"),
    ("nounderscores", "nounderscores"),
    ("", ""),
])
def test_dasherize(word, expected):
    assert inflection.dasherize(word) == expected


# ---------------------------------------------------------------------------
# humanize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("word, expected", [
    ("employee_salary", "Employee salary"),
    ("author_id", "Author"),
    ("author_identity", "Author identity"),
    ("author_id_list", "Author id list"),
    ("first_name", "First name"),
    ("HTTP_request", "Http request"),
    ("active", "Active"),
    ("", ""),
])
def test_humanize(word, expected):
    assert inflection.humanize(word) == expected


# ---------------------------------------------------------------------------
# ordinal / ordinalize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("number, expected", [
    (0, "th"),
    (1, "st"),
    (2, "nd"),
    (3, "rd"),
    (4, "th"),
    (10, "th"),
    (11, "th"),
    (12, "th"),
    (13, "th"),
    (14, "th"),
    (20, "th"),
    (21, "st"),
    (22, "nd"),
    (23, "rd"),
    (100, "th"),
    (101, "st"),
    (111, "th"),
    (112, "th"),
    (211, "th"),
    (1001, "st"),
    (1002, "nd"),
    (1003, "rd"),
    (1011, "th"),
    (1012, "th"),
    (1013, "th"),
    (-1, "st"),
    (-2, "nd"),
    (-3, "rd"),
    (-11, "th"),
    (-12, "th"),
    (-1021, "st"),
])
def test_ordinal(number, expected):
    assert inflection.ordinal(number) == expected


@pytest.mark.parametrize("number, expected", [
    (0, "0th"),
    (1, "1st"),
    (2, "2nd"),
    (3, "3rd"),
    (4, "4th"),
    (11, "11th"),
    (12, "12th"),
    (13, "13th"),
    (14, "14th"),
    (21, "21st"),
    (100, "100th"),
    (111, "111th"),
    (1002, "1002nd"),
    (1003, "1003rd"),
    (-2, "-2nd"),
    (-11, "-11th"),
    (-1021, "-1021st"),
])
def test_ordinalize(number, expected):
    assert inflection.ordinalize(number) == expected


# ---------------------------------------------------------------------------
# parameterize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("Donald E. Knuth", "donald-e-knuth"),
    ("Hello World!", "hello-world"),
    ("Hello_World", "hello_world"),
    ("  leading and trailing  ", "leading-and-trailing"),
    ("a   b", "a-b"),
    ("a.b", "a-b"),
    ("!!!", ""),
    ("Multiple---dashes", "multiple-dashes"),
    ("a_b", "a_b"),
    ("already-slugged", "already-slugged"),
    ("Café au lait", "cafe-au-lait"),
    ("Ærøskøbing", "rskbing"),
])
def test_parameterize_default_separator(text, expected):
    assert inflection.parameterize(text) == expected


@pytest.mark.parametrize("text, separator, expected", [
    ("Hello World", "_", "hello_world"),
    ("Hello World!", "_", "hello_world"),
    ("a  b", "_", "a_b"),
    ("__x__", "_", "x"),
    ("Hello World", "", "helloworld"),
])
def test_parameterize_custom_separator(text, separator, expected):
    assert inflection.parameterize(text, separator=separator) == expected


# ---------------------------------------------------------------------------
# pluralize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("word, expected", [
    ("post", "posts"),
    ("car", "cars"),
    ("day", "days"),
    ("key", "keys"),
    ("movie", "movies"),
    ("city", "cities"),
    ("party", "parties"),
    ("box", "boxes"),
    ("ax", "axes"),
    ("axis", "axes"),
    ("church", "churches"),
    ("dish", "dishes"),
    ("quiz", "quizzes"),
    ("Quiz", "Quizzes"),
    ("wolf", "wolves"),
    ("half", "halves"),
    ("knife", "knives"),
    ("hive", "hives"),
    ("bus", "buses"),
    ("gas", "gases"),
    ("analysis", "analyses"),
    ("crisis", "crises"),
    ("mouse", "mice"),
    ("louse", "lice"),
    ("ox", "oxen"),
    ("octopus", "octopi"),
    ("Octopus", "Octopi"),
    ("CamelOctopus", "CamelOctopi"),
    ("matrix", "matrices"),
    ("index", "indices"),
    ("vertex", "vertices"),
    ("alias", "aliases"),
    ("status", "statuses"),
    ("tomato", "tomatoes"),
    ("datum", "data"),
    ("person", "people"),
    ("Person", "People"),
    ("child", "children"),
    ("man", "men"),
    ("Man", "Men"),
    ("woman", "women"),
    ("human", "humans"),
    ("foot", "feet"),
    ("goose", "geese"),
    ("mongoose", "mongooses"),
    ("zombie", "zombies"),
    ("move", "moves"),
    ("sex", "sexes"),
    ("cow", "kine"),
    ("", ""),
])
def test_pluralize(word, expected):
    assert inflection.pluralize(word) == expected


@pytest.mark.parametrize("word", [
    "sheep",
    "fish",
    "Fish",
    "equipment",
    "information",
    "jeans",
    "money",
    "pasta",
    "rice",
    "series",
    "species",
    "diabetes",
])
def test_pluralize_uncountables_unchanged(word):
    assert inflection.pluralize(word) == word


# ---------------------------------------------------------------------------
# singularize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("word, expected", [
    ("posts", "post"),
    ("cars", "car"),
    ("days", "day"),
    ("cities", "city"),
    ("parties", "party"),
    ("boxes", "box"),
    ("churches", "church"),
    ("dishes", "dish"),
    ("quizzes", "quiz"),
    ("wolves", "wolf"),
    ("halves", "half"),
    ("knives", "knife"),
    ("hives", "hive"),
    ("buses", "bus"),
    ("bus", "bus"),
    ("boss", "boss"),
    ("axes", "axis"),
    ("analyses", "analysis"),
    ("crises", "crisis"),
    ("theses", "thesis"),
    ("diagnoses", "diagnosis"),
    ("mice", "mouse"),
    ("lice", "louse"),
    ("oxen", "ox"),
    ("octopi", "octopus"),
    ("CamelOctopi", "CamelOctopus"),
    ("matrices", "matrix"),
    ("indices", "index"),
    ("vertices", "vertex"),
    ("aliases", "alias"),
    ("statuses", "status"),
    ("movies", "movie"),
    ("tomatoes", "tomato"),
    ("heroes", "hero"),
    ("shoes", "shoe"),
    ("data", "datum"),
    ("news", "news"),
    ("word", "word"),
    ("people", "person"),
    ("children", "child"),
    ("men", "man"),
    ("women", "woman"),
    ("feet", "foot"),
    ("geese", "goose"),
    ("mongooses", "mongoose"),
    ("zombies", "zombie"),
    ("moves", "move"),
    ("humans", "human"),
    ("sexes", "sex"),
    ("kine", "cow"),
    ("", ""),
])
def test_singularize(word, expected):
    assert inflection.singularize(word) == expected


@pytest.mark.parametrize("word", [
    "sheep",
    "Sheep",
    "fish",
    "equipment",
    "information",
    "jeans",
    "money",
    "pasta",
    "rice",
    "series",
    "Series",
    "species",
    "diabetes",
    "big sheep",
])
def test_singularize_uncountables_unchanged(word):
    assert inflection.singularize(word) == word


def test_pluralize_and_singularize_are_inverse_for_regular_words():
    for word in ["post", "city", "box", "wolf", "knife", "bus", "quiz"]:
        assert inflection.singularize(inflection.pluralize(word)) == word


# ---------------------------------------------------------------------------
# tableize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("word, expected", [
    ("RawScaledScorer", "raw_scaled_scorers"),
    ("egg_and_ham", "egg_and_hams"),
    ("fancyCategory", "fancy_categories"),
    ("Category", "categories"),
    ("Box", "boxes"),
    ("Quiz", "quizzes"),
    ("HTTPRequest", "http_requests"),
    ("Person", "people"),
])
def test_tableize(word, expected):
    assert inflection.tableize(word) == expected


# ---------------------------------------------------------------------------
# titleize
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("man from the boondocks", "Man From The Boondocks"),
    ("x-men: the last stand", "X Men: The Last Stand"),
    ("TheManWithoutAPast", "The Man Without A Past"),
    ("raiders_of_the_lost_ark", "Raiders Of The Lost Ark"),
    ("2ND PART", "2nd Part"),
    ("1st place", "1st Place"),
    ("hello world", "Hello World"),
    ("hello_world", "Hello World"),
])
def test_titleize(text, expected):
    assert inflection.titleize(text) == expected


# ---------------------------------------------------------------------------
# transliterate
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("älämölö", "alamolo"),
    ("Ærøskøbing", "rskbing"),
    ("naïve café", "naive cafe"),
    ("ÉCOLE", "ECOLE"),
    ("straße", "strae"),
    ("plain ascii", "plain ascii"),
    ("", ""),
])
def test_transliterate(text, expected):
    result = inflection.transliterate(text)
    assert result == expected
    assert result.isascii()


# ---------------------------------------------------------------------------
# underscore
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("word, expected", [
    ("DeviceType", "device_type"),
    ("CamelCase", "camel_case"),
    ("IOError", "io_error"),
    ("HTTPRequest", "http_request"),
    ("Version2Beta", "version2_beta"),
    ("fancyCategory", "fancy_category"),
    ("device-type", "device_type"),
    ("Device-Type", "device_type"),
    ("already_snake", "already_snake"),
    ("_private", "_private"),
    ("", ""),
])
def test_underscore(word, expected):
    assert inflection.underscore(word) == expected


# ---------------------------------------------------------------------------
# _irregular (uses isolated_rules to avoid leaking changes between tests)
# ---------------------------------------------------------------------------

def test_irregular_same_first_letter(isolated_rules):
    inflection._irregular("axis", "axes")
    assert inflection.pluralize("axis") == "axes"
    assert inflection.pluralize("Axis") == "Axes"
    assert inflection.singularize("axes") == "axis"
    assert inflection.singularize("Axes") == "Axis"


def test_irregular_same_first_letter_inserts_expected_rules(isolated_rules):
    plurals_before = len(inflection.PLURALS)
    singulars_before = len(inflection.SINGULARS)
    inflection._irregular("axis", "axes")
    assert len(inflection.PLURALS) == plurals_before + 2
    assert len(inflection.SINGULARS) == singulars_before + 1


def test_irregular_different_first_letter(isolated_rules):
    inflection._irregular("ego", "ids")
    assert inflection.pluralize("ego") == "ids"
    assert inflection.pluralize("Ego") == "Ids"
    assert inflection.singularize("ids") == "ego"
    assert inflection.singularize("Ids") == "Ego"


def test_irregular_different_first_letter_inserts_expected_rules(isolated_rules):
    plurals_before = len(inflection.PLURALS)
    singulars_before = len(inflection.SINGULARS)
    inflection._irregular("ego", "ids")
    assert len(inflection.PLURALS) == plurals_before + 4
    assert len(inflection.SINGULARS) == singulars_before + 2


def test_irregular_does_not_change_uncountables(isolated_rules):
    before = set(inflection.UNCOUNTABLES)
    inflection._irregular("ego", "ids")
    assert set(inflection.UNCOUNTABLES) == before


def test_rules_are_pristine_after_irregular_tests():
    # Runs last in this file: verifies that the isolated_rules fixture
    # restored the module tables after the _irregular tests above.
    assert inflection.pluralize("ego") == "egos"
    assert inflection.singularize("ids") == "id"
