import pytest

import inflection


@pytest.mark.parametrize(
    "singular, plural",
    [
        ("post", "posts"),
        ("quiz", "quizzes"),
        ("ox", "oxen"),
        ("mouse", "mice"),
        ("louse", "lice"),
        ("passerby", "passersby"),
        ("matrix", "matrices"),
        ("vertex", "vertices"),
        ("index", "indices"),
        ("box", "boxes"),
        ("church", "churches"),
        ("class", "classes"),
        ("dish", "dishes"),
        ("query", "queries"),
        ("soliloquy", "soliloquies"),
        ("day", "days"),
        ("hive", "hives"),
        ("half", "halves"),
        ("wolf", "wolves"),
        ("knife", "knives"),
        ("wife", "wives"),
        ("basis", "bases"),
        ("thesis", "theses"),
        ("synopsis", "synopses"),
        ("prognosis", "prognoses"),
        ("parenthesis", "parentheses"),
        ("diagnosis", "diagnoses"),
        ("analysis", "analyses"),
        ("crisis", "crises"),
        ("axis", "axes"),
        ("testis", "testes"),
        ("datum", "data"),
        ("buffalo", "buffaloes"),
        ("potato", "potatoes"),
        ("tomato", "tomatoes"),
        ("bus", "buses"),
        ("alias", "aliases"),
        ("status", "statuses"),
        ("bias", "biases"),
        ("atlas", "atlases"),
        ("gas", "gases"),
        ("natural_gas", "natural_gases"),
        ("octopus", "octopi"),
        ("virus", "viri"),
        ("database", "databases"),
        ("shoe", "shoes"),
        ("movie", "movies"),
        ("reserve", "reserves"),
        ("native", "natives"),
        ("person", "people"),
        ("man", "men"),
        ("human", "humans"),
        ("child", "children"),
        ("sex", "sexes"),
        ("move", "moves"),
        ("cow", "kine"),
        ("zombie", "zombies"),
        ("goose", "geese"),
        ("mongoose", "mongooses"),
        ("foot", "feet"),
    ],
)
def test_pluralize_and_singularize(singular, plural):
    assert inflection.pluralize(singular) == plural
    assert inflection.singularize(plural) == singular


@pytest.mark.parametrize(
    "word",
    ["posts", "oxen", "mice", "lice", "data", "octopi", "viri", "people",
     "men", "humans", "children", "sexes", "moves", "kine", "geese",
     "mongooses", "feet"],
)
def test_pluralize_keeps_plural(word):
    assert inflection.pluralize(word) == word


@pytest.mark.parametrize(
    "word",
    ["word", "alias", "status", "gas", "bus", "octopus", "crisis", "class",
     "news"],
)
def test_singularize_keeps_singular(word):
    assert inflection.singularize(word) == word


@pytest.mark.parametrize("word", sorted(inflection.UNCOUNTABLES))
def test_uncountables(word):
    for variant in (word, word.capitalize(), word.upper()):
        assert inflection.pluralize(variant) == variant
        assert inflection.singularize(variant) == variant


@pytest.mark.parametrize(
    "singular, plural",
    [
        ("Person", "People"),
        ("Man", "Men"),
        ("Cow", "Kine"),
        ("CamelOctopus", "CamelOctopi"),
    ],
)
def test_inflection_preserves_case(singular, plural):
    assert inflection.pluralize(singular) == plural
    assert inflection.singularize(plural) == singular


def test_empty_string_inflection():
    assert inflection.pluralize("") == ""
    assert inflection.singularize("") == ""


def test_uncountable_matching_respects_word_boundaries():
    assert inflection.singularize("sea fish") == "sea fish"
    assert inflection.singularize("prices") == "price"
    assert inflection.pluralize("price") == "prices"


@pytest.mark.parametrize(
    "string, upper, lower",
    [
        ("device_type", "DeviceType", "deviceType"),
        ("area51_controller", "Area51Controller", "area51Controller"),
        ("product", "Product", "product"),
        ("", "", ""),
    ],
)
def test_camelize(string, upper, lower):
    assert inflection.camelize(string) == upper
    assert inflection.camelize(string, False) == lower


@pytest.mark.parametrize(
    "word, expected",
    [
        ("DeviceType", "device_type"),
        ("deviceType", "device_type"),
        ("IOError", "io_error"),
        ("HTMLTidy", "html_tidy"),
        ("Area51Controller", "area51_controller"),
        ("dash-case", "dash_case"),
        ("already_underscored", "already_underscored"),
        ("", ""),
    ],
)
def test_underscore(word, expected):
    assert inflection.underscore(word) == expected


def test_camelize_is_not_always_inverse_of_underscore():
    assert inflection.camelize(inflection.underscore("IOError")) == "IoError"


@pytest.mark.parametrize(
    "word, expected",
    [("puni_puni", "puni-puni"), ("a_b_c", "a-b-c"), ("plain", "plain")],
)
def test_dasherize(word, expected):
    assert inflection.dasherize(word) == expected


@pytest.mark.parametrize(
    "word, expected",
    [
        ("employee_salary", "Employee salary"),
        ("author_id", "Author"),
        ("TheMan", "Theman"),
        ("id", "Id"),
        ("", ""),
    ],
)
def test_humanize(word, expected):
    assert inflection.humanize(word) == expected


@pytest.mark.parametrize(
    "number, suffix",
    [
        (0, "th"), (1, "st"), (2, "nd"), (3, "rd"), (4, "th"),
        (10, "th"), (11, "th"), (12, "th"), (13, "th"), (14, "th"),
        (21, "st"), (22, "nd"), (23, "rd"), (101, "st"), (111, "th"),
        (112, "th"), (113, "th"), (1002, "nd"), (1003, "rd"),
        (-1, "st"), (-11, "th"), (-1021, "st"),
    ],
)
def test_ordinal_and_ordinalize(number, suffix):
    assert inflection.ordinal(number) == suffix
    assert inflection.ordinalize(number) == "{}{}".format(number, suffix)


@pytest.mark.parametrize(
    "string, expected",
    [
        ("Donald E. Knuth", "donald-e-knuth"),
        ("Random text with *(bad)* characters",
         "random-text-with-bad-characters"),
        ("Allow_Under_Scores", "allow_under_scores"),
        ("!@#Leading and trailing!@#", "leading-and-trailing"),
        ("Squeeze   --- separators", "squeeze-separators"),
        ("Jürgen", "jurgen"),
        ("", ""),
    ],
)
def test_parameterize(string, expected):
    assert inflection.parameterize(string) == expected


@pytest.mark.parametrize(
    "separator, expected",
    [
        ("_", "donald_e_knuth"),
        ("+", "donald+e+knuth"),
        ("", "donaldeknuth"),
    ],
)
def test_parameterize_custom_separator(separator, expected):
    assert inflection.parameterize("Donald E. Knuth", separator) == expected


@pytest.mark.parametrize(
    "word, expected",
    [
        ("RawScaledScorer", "raw_scaled_scorers"),
        ("egg_and_ham", "egg_and_hams"),
        ("fancyCategory", "fancy_categories"),
    ],
)
def test_tableize(word, expected):
    assert inflection.tableize(word) == expected


@pytest.mark.parametrize(
    "word, expected",
    [
        ("man from the boondocks", "Man From The Boondocks"),
        ("x-men: the last stand", "X Men: The Last Stand"),
        ("TheManWithoutAPast", "The Man Without A Past"),
        ("raiders_of_the_lost_ark", "Raiders Of The Lost Ark"),
        ("2ND PART", "2nd Part"),
        ("the 1ST of may", "The 1st Of May"),
        ("david's code", "David's Code"),
    ],
)
def test_titleize(word, expected):
    assert inflection.titleize(word) == expected


@pytest.mark.parametrize(
    "string, expected",
    [
        ("älämölö", "alamolo"),
        ("Ærøskøbing", "rskbing"),
        ("ﬁle ①", "file 1"),
        ("plain ASCII", "plain ASCII"),
        ("", ""),
    ],
)
def test_transliterate(string, expected):
    assert inflection.transliterate(string) == expected
