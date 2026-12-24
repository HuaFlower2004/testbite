import pytest

import inflection


UNCOUNTABLE_WORDS = [
    "diabetes",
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
]


@pytest.fixture
def isolated_rules(monkeypatch):
    """
    Replace the rule tables with a single catch-all rule, so that newly
    registered irregular words must take precedence over an existing match.
    """
    monkeypatch.setattr(inflection, "PLURALS", [(r"$", "?")])
    monkeypatch.setattr(inflection, "SINGULARS", [(r"$", "?")])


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


def test_uncountable_contents():
    assert inflection.UNCOUNTABLES == set(UNCOUNTABLE_WORDS)


@pytest.mark.parametrize("word", UNCOUNTABLE_WORDS)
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


@pytest.mark.parametrize(
    "word, expected",
    [
        # Irregular words keep the case of the first letter only.
        ("COW", "Kine"),
        ("SEX", "Sexes"),
    ],
)
def test_irregular_matches_upper_case_input(word, expected):
    assert inflection.pluralize(word) == expected


@pytest.mark.parametrize(
    "registered_singular, registered_plural",
    [("cow", "kine"), ("Cow", "Kine")],
)
def test_irregular_with_different_first_letters(
    isolated_rules, registered_singular, registered_plural
):
    inflection._irregular(registered_singular, registered_plural)

    for singular, plural in (("cow", "kine"), ("Cow", "Kine")):
        assert inflection.pluralize(singular) == plural
        assert inflection.pluralize(plural) == plural
        assert inflection.singularize(plural) == singular


def test_irregular_with_same_first_letter_ignores_case(isolated_rules):
    inflection._irregular("octoPod", "octoPodes")

    assert inflection.pluralize("octopod") == "octoPodes"
    assert inflection.pluralize("octopodes") == "octoPodes"
    assert inflection.singularize("octopodes") == "octoPod"


def test_irregular_plural_ending_in_singular_is_kept(isolated_rules):
    inflection._irregular("ab", "abab")

    assert inflection.pluralize("ab") == "abab"
    assert inflection.pluralize("abab") == "abab"


def test_irregular_capitalized_plural_containing_singular(isolated_rules):
    inflection._irregular("ox", "box")

    assert inflection.pluralize("Box") == "Box"


def test_irregular_singular_starting_with_digit(isolated_rules):
    inflection._irregular("1st", "firsts")

    assert inflection.pluralize("1st") == "firsts"


def test_irregular_plural_starting_with_digit(isolated_rules):
    inflection._irregular("first", "1st")

    assert inflection.singularize("1st") == "first"


def test_words_without_matching_rule_are_unchanged(monkeypatch):
    monkeypatch.setattr(inflection, "PLURALS", [])
    monkeypatch.setattr(inflection, "SINGULARS", [])

    assert inflection.pluralize("word") == "word"
    assert inflection.singularize("words") == "words"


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
        ("Device_type", "DeviceType", "deviceType"),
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
        ("a 3d movie", "A 3D Movie"),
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


# Not covered on purpose: moving the insert of the lower-case plural rule in the
# different-first-letter branch of _irregular from index 0 to index 1 only swaps
# it with the upper-case plural rule. The two cannot give different results for
# the same word, so that change does not affect behaviour.
