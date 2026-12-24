import pytest

import inflection


PAIRS = [
    ("post", "posts"),
    ("quiz", "quizzes"),
    ("ox", "oxen"),
    ("fox", "foxes"),
    ("mouse", "mice"),
    ("louse", "lice"),
    ("passerby", "passersby"),
    ("matrix", "matrices"),
    ("vertex", "vertices"),
    ("index", "indices"),
    ("box", "boxes"),
    ("tax", "taxes"),
    ("church", "churches"),
    ("class", "classes"),
    ("dish", "dishes"),
    ("query", "queries"),
    ("soliloquy", "soliloquies"),
    ("category", "categories"),
    ("day", "days"),
    ("key", "keys"),
    ("boy", "boys"),
    ("guy", "guys"),
    ("hive", "hives"),
    ("archive", "archives"),
    ("half", "halves"),
    ("wolf", "wolves"),
    ("scarf", "scarves"),
    ("knife", "knives"),
    ("wife", "wives"),
    ("giraffe", "giraffes"),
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
    ("medium", "media"),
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
]


@pytest.mark.parametrize("singular, plural", PAIRS)
def test_pluralize_and_singularize(singular, plural):
    assert inflection.pluralize(singular) == plural
    assert inflection.singularize(plural) == singular


@pytest.mark.parametrize("singular, plural", PAIRS)
def test_inflection_of_capitalized_words(singular, plural):
    assert inflection.pluralize(singular.capitalize()) == plural.capitalize()
    assert inflection.singularize(plural.capitalize()) == singular.capitalize()


@pytest.mark.parametrize("singular, plural", PAIRS)
def test_inflection_ignores_case(singular, plural):
    assert inflection.pluralize(singular.upper()).lower() == plural
    assert inflection.singularize(plural.upper()).lower() == singular


@pytest.mark.parametrize(
    "word",
    ["posts", "oxen", "mice", "lice", "passersby", "data", "media", "octopi",
     "viri", "people", "men", "humans", "children", "sexes", "moves", "kine",
     "geese", "mongooses", "feet"],
)
def test_pluralize_keeps_plural(word):
    for variant in (word, word.capitalize()):
        assert inflection.pluralize(variant) == variant
    assert inflection.pluralize(word.upper()).lower() == word


@pytest.mark.parametrize(
    "word",
    ["word", "alias", "status", "bias", "atlas", "gas", "natural_gas", "bus",
     "octopus", "virus", "crisis", "testis", "axis", "basis", "thesis",
     "synopsis", "prognosis", "parenthesis", "diagnosis", "analysis", "class",
     "glass", "news", "boxen"],
)
def test_singularize_keeps_singular(word):
    assert inflection.singularize(word) == word
    assert inflection.singularize(word.upper()).lower() == word


@pytest.mark.parametrize(
    "word, expected",
    [
        ("vegas", "vega"),
        ("miniseries", "miniseries"),
        ("rice bowls", "rice bowl"),
    ],
)
def test_singularize_edge_cases(word, expected):
    assert inflection.singularize(word) == expected


@pytest.mark.parametrize(
    "word, expected",
    [("vegas", "vegas"), ("taxis", "taxis"), ("passerbys", "passerbys")],
)
def test_pluralize_edge_cases(word, expected):
    if word == "passerbys":
        expected = "passerbys"
    assert inflection.pluralize(word) == expected


@pytest.mark.parametrize(
    "word",
    ["equipment", "fish", "information", "jeans", "money", "pasta", "rice",
     "series", "sheep", "species", "diabetes"],
)
def test_uncountables(word):
    for variant in (word, word.capitalize(), word.upper()):
        assert inflection.pluralize(variant) == variant
        assert inflection.singularize(variant) == variant


@pytest.mark.parametrize(
    "singular, plural",
    [("CamelOctopus", "CamelOctopi")],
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
        ("DeviceType", "DeviceType", "deviceType"),
        ("_device", "_device", "_device"),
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
        ("ABC", "abc"),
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
        ("my_id_card", "My id card"),
        ("paid", "Paid"),
        ("TheMan", "Theman"),
        ("ABC_DEF", "Abc def"),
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
        (-1, "st"), (-11, "th"), (-1021, "st"), ("2", "nd"), ("-13", "th"),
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
        ("Area 51", "area-51"),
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
        (".", "donald.e.knuth"),
        ("\\", "donald\\e\\knuth"),
        ("", "donaldeknuth"),
    ],
)
def test_parameterize_custom_separator(separator, expected):
    assert inflection.parameterize("Donald E. Knuth", separator) == expected


@pytest.mark.parametrize(
    "string, separator, expected",
    [
        ("!a ++ b!", "+", "a+b"),
        ("!a .. b!", ".", "a.b"),
        ("a - b", "", "a-b"),
    ],
)
def test_parameterize_separator_cleanup(string, separator, expected):
    assert inflection.parameterize(string, separator) == expected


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
        ("the 22ND", "The 22nd"),
        ("the 3RD: act", "The 3rd: Act"),
        ("11TH hour", "11th Hour"),
        ("1stPlace", "1st Place"),
        ("21stamps", "21Stamps"),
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
