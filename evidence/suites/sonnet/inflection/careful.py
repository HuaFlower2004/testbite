import pytest

import inflection

PAIRS = [
    # default rule
    ("post", "posts"),
    ("case", "cases"),
    ("stack", "stacks"),
    ("boy", "boys"),
    ("day", "days"),
    ("horse", "horses"),
    ("prize", "prizes"),
    ("edge", "edges"),
    ("experience", "experiences"),
    ("giraffe", "giraffes"),
    ("photo", "photos"),
    ("portfolio", "portfolios"),
    ("test", "tests"),
    # -es
    ("fix", "fixes"),
    ("box", "boxes"),
    ("tax", "taxes"),
    ("search", "searches"),
    ("switch", "switches"),
    ("wish", "wishes"),
    ("process", "processes"),
    ("address", "addresses"),
    # -y
    ("category", "categories"),
    ("query", "queries"),
    ("ability", "abilities"),
    ("agency", "agencies"),
    ("comedy", "comedies"),
    ("soliloquy", "soliloquies"),
    # -f and -fe
    ("half", "halves"),
    ("elf", "elves"),
    ("wolf", "wolves"),
    ("dwarf", "dwarves"),
    ("scarf", "scarves"),
    ("wife", "wives"),
    ("life", "lives"),
    ("safe", "saves"),
    # words ending in -ve
    ("archive", "archives"),
    ("hive", "hives"),
    ("native", "natives"),
    ("perspective", "perspectives"),
    ("reserve", "reserves"),
    # latin and greek
    ("index", "indices"),
    ("vertex", "vertices"),
    ("matrix", "matrices"),
    ("datum", "data"),
    ("medium", "media"),
    ("stadium", "stadia"),
    ("analysis", "analyses"),
    ("basis", "bases"),
    ("diagnosis", "diagnoses"),
    ("parenthesis", "parentheses"),
    ("prognosis", "prognoses"),
    ("synopsis", "synopses"),
    ("thesis", "theses"),
    ("crisis", "crises"),
    ("axis", "axes"),
    ("testis", "testes"),
    ("octopus", "octopi"),
    ("virus", "viri"),
    # special endings
    ("quiz", "quizzes"),
    ("ox", "oxen"),
    ("mouse", "mice"),
    ("louse", "lice"),
    ("passerby", "passersby"),
    ("buffalo", "buffaloes"),
    ("tomato", "tomatoes"),
    ("potato", "potatoes"),
    ("bus", "buses"),
    ("alias", "aliases"),
    ("status", "statuses"),
    ("bias", "biases"),
    ("atlas", "atlases"),
    ("gas", "gases"),
    ("natural_gas", "natural_gases"),
    ("shoe", "shoes"),
    ("movie", "movies"),
    ("database", "databases"),
    # irregular
    ("person", "people"),
    ("salesperson", "salespeople"),
    ("man", "men"),
    ("woman", "women"),
    ("spokesman", "spokesmen"),
    ("human", "humans"),
    ("child", "children"),
    ("node_child", "node_children"),
    ("sex", "sexes"),
    ("move", "moves"),
    ("cow", "kine"),
    ("zombie", "zombies"),
    ("goose", "geese"),
    ("mongoose", "mongooses"),
    ("foot", "feet"),
]


@pytest.mark.parametrize("singular, plural", PAIRS)
def test_pluralize(singular, plural):
    assert inflection.pluralize(singular) == plural
    assert inflection.pluralize(plural) == plural


@pytest.mark.parametrize("singular, plural", PAIRS)
def test_singularize(singular, plural):
    assert inflection.singularize(plural) == singular


@pytest.mark.parametrize("singular, plural", PAIRS)
def test_capitalized_words_keep_capital(singular, plural):
    assert inflection.pluralize(singular.capitalize()) == plural.capitalize()
    assert inflection.singularize(plural.capitalize()) == singular.capitalize()


@pytest.mark.parametrize("word", [
    "equipment", "fish", "information", "jeans", "money", "pasta",
    "rice", "series", "sheep", "species", "diabetes",
])
def test_uncountables(word):
    for variant in (word, word.capitalize(), word.upper()):
        assert inflection.pluralize(variant) == variant
        assert inflection.singularize(variant) == variant


@pytest.mark.parametrize("word, expected", [
    ("", ""),
    ("word", "word"),
    ("process", "process"),
    ("address", "address"),
    ("news", "news"),
    ("miniseries", "miniseries"),
    ("alias", "alias"),
    ("status", "status"),
    ("bus", "bus"),
    ("analysis", "analysis"),
    ("basis", "basis"),
    ("thesis", "thesis"),
    ("crisis", "crisis"),
    ("axis", "axis"),
    ("octopus", "octopus"),
    ("virus", "virus"),
    ("human", "human"),
    ("oxen", "ox"),
    ("vegas", "vega"),
    ("bluejeans", "bluejean"),
    ("blue-jeans", "blue-jeans"),
    ("big sheep", "big sheep"),
    ("CamelOctopi", "CamelOctopus"),
])
def test_singularize_edge_cases(word, expected):
    assert inflection.singularize(word) == expected


@pytest.mark.parametrize("word, expected", [
    ("", ""),
    ("news", "news"),
    ("vegas", "vegas"),
    ("miniseries", "miniseries"),
    ("CamelOctopus", "CamelOctopi"),
    ("cOW", "kine"),
    ("COW", "Kine"),
])
def test_pluralize_edge_cases(word, expected):
    assert inflection.pluralize(word) == expected


@pytest.mark.parametrize("string, upper, lower", [
    ("product", "Product", "product"),
    ("device_type", "DeviceType", "deviceType"),
    ("special_guest", "SpecialGuest", "specialGuest"),
    ("area51_controller", "Area51Controller", "area51Controller"),
    ("a_b_c", "ABC", "aBC"),
    ("Device_type", "DeviceType", "deviceType"),
    ("IO_error", "IOError", "iOError"),
    ("", "", ""),
])
def test_camelize(string, upper, lower):
    assert inflection.camelize(string) == upper
    assert inflection.camelize(string, True) == upper
    assert inflection.camelize(string, False) == lower


@pytest.mark.parametrize("word, expected", [
    ("Product", "product"),
    ("DeviceType", "device_type"),
    ("deviceType", "device_type"),
    ("IOError", "io_error"),
    ("HTMLTidy", "html_tidy"),
    ("HTMLTidyGenerator", "html_tidy_generator"),
    ("Area51Controller", "area51_controller"),
    ("A1B", "a1_b"),
    ("fooBAR", "foo_bar"),
    ("SSL", "ssl"),
    ("dash-case", "dash_case"),
    ("already_under", "already_under"),
])
def test_underscore(word, expected):
    assert inflection.underscore(word) == expected


@pytest.mark.parametrize("word, expected", [
    ("street", "street"),
    ("street_address", "street-address"),
    ("person_street_address", "person-street-address"),
])
def test_dasherize(word, expected):
    assert inflection.dasherize(word) == expected


@pytest.mark.parametrize("word, expected", [
    ("", ""),
    ("employee_salary", "Employee salary"),
    ("author_id", "Author"),
    ("underground", "Underground"),
    ("HELLO_WORLD", "Hello world"),
    ("id_card", "Id card"),
    ("user_id_number", "User id number"),
    ("paid", "Paid"),
])
def test_humanize(word, expected):
    assert inflection.humanize(word) == expected


@pytest.mark.parametrize("word, expected", [
    ("active_record", "Active Record"),
    ("ActiveRecord", "Active Record"),
    ("man from the boondocks", "Man From The Boondocks"),
    ("x-men: the last stand", "X Men: The Last Stand"),
    ("TheManWithoutAPast", "The Man Without A Past"),
    ("raiders_of_the_lost_ark", "Raiders Of The Lost Ark"),
    ("david's code", "David's Code"),
    ("'hello' world", "'Hello' World"),
    ("2ND PART", "2nd Part"),
    ("1ST place", "1st Place"),
    ("the 21ST century", "The 21st Century"),
    ("the 3RD_one", "The 3rd One"),
    ("4TH", "4th"),
    ("3rdParty", "3rd Party"),
    ("2NDPart", "2nd Part"),
])
def test_titleize(word, expected):
    assert inflection.titleize(word) == expected


@pytest.mark.parametrize("number, suffix", [
    (0, "th"), (1, "st"), (2, "nd"), (3, "rd"), (4, "th"), (9, "th"),
    (10, "th"), (11, "th"), (12, "th"), (13, "th"), (14, "th"),
    (21, "st"), (22, "nd"), (23, "rd"), (24, "th"),
    (101, "st"), (111, "th"), (112, "th"), (113, "th"),
    (1002, "nd"), (1003, "rd"), (1011, "th"),
])
def test_ordinal_and_ordinalize(number, suffix):
    for value in (number, -number):
        assert inflection.ordinal(value) == suffix
        assert inflection.ordinalize(value) == str(value) + suffix


def test_ordinal_accepts_numeric_string():
    assert inflection.ordinal("2") == "nd"
    assert inflection.ordinalize("11") == "11th"


@pytest.mark.parametrize("string, expected", [
    ("Donald E. Knuth", "donald-e-knuth"),
    ("Random text with *(bad)* characters", "random-text-with-bad-characters"),
    ("Allow_Under_Scores", "allow_under_scores"),
    ("Keep-dashes 123", "keep-dashes-123"),
    ("Trailing bad characters!@#", "trailing-bad-characters"),
    ("!@#Leading bad characters", "leading-bad-characters"),
    ("Squeeze   --  separators", "squeeze-separators"),
    ("Malmö", "malmo"),
    ("!!!", ""),
    ("", ""),
])
def test_parameterize(string, expected):
    assert inflection.parameterize(string) == expected


@pytest.mark.parametrize("separator, expected", [
    ("_", "donald_e_knuth"),
    ("", "donaldeknuth"),
    ("+", "donald+e+knuth"),
    (".", "donald.e.knuth"),
    ("\\", "donald\\e\\knuth"),
    ("__sep__", "donald__sep__e__sep__knuth"),
])
def test_parameterize_custom_separator(separator, expected):
    result = inflection.parameterize("!Donald E.  Knuth!", separator)
    assert result == expected


@pytest.mark.parametrize("string, expected", [
    ("plain ASCII!", "plain ASCII!"),
    ("älämölö", "alamolo"),
    ("Ærøskøbing", "rskbing"),
    ("ﬁ①", "fi1"),
])
def test_transliterate(string, expected):
    assert inflection.transliterate(string) == expected


@pytest.mark.parametrize("word, expected", [
    ("RawScaledScorer", "raw_scaled_scorers"),
    ("egg_and_ham", "egg_and_hams"),
    ("fancyCategory", "fancy_categories"),
    ("SalesPerson", "sales_people"),
    ("Sheep", "sheep"),
])
def test_tableize(word, expected):
    assert inflection.tableize(word) == expected
