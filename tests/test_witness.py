"""Counterexamples: the call that is printed has to be true, and nothing harmful may be tried."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from testbite.model import Mutant, Result, Status, Witness
from testbite.runners.python import SUPPORT
from testbite.runners.witness import WitnessSearch
from testbite.workspace import Box

SOURCE = (Path(__file__).parent / "samples" / "witness.py").read_text(encoding="utf-8")

# What the tests of this module are supposed to have called.
CALLS = """
import witness as w
w.price(2, 3), w.price(20, 10, member=True)
w.minutes("1h30m"), w.minutes("2h")
w.convert(5), w.convert(5, "EUR")
cart = w.Cart(); cart.add(w.Line("pen", 2.0)); cart.add(w.Line("cup", 5.0, 3))
w.Line("pen", 2.0, 3).total, w.Line("a", 1.0) + w.Line("a", 1.0, 2)
w.Line.parse("pen=2"), w.Line.label("pencil", 3)
w.Stock(3), w.fib(5), w.halvings(9), w.filled(2)
w.discount(w.Tier.BASIC, 10)
w.drop_empty([1, 0, 2]), list(w.pairs([1, 2, 3])), w.defaults()
w.largest([3, 1, 2]), w.shuffled([1, 2, 3])
w.remember("a"), w.save(MARKER, ""), w.run_command("x"), w.through_a_helper("x")
w.tail("abc"), w.excerpt("abc"), w.later(1, 2)
w.merged({"a": 1}, {"a": 2}), w.merged([1], [2])
w.longest("a"), w.longest("a", "bcd", "ef"), w.longest("a", a="A")
"""

RECORD = """
import json, sys
sys.path[:0] = [sys.argv[2], sys.argv[3]]
from testbite_calls import CallLog
from testbite_trace import Recorder, normalize
recorder = Recorder({normalize(sys.argv[3] + "/witness.py"): "witness.py"}, sys.argv[3])
recorder.on_call = CallLog(recorder)
recorder.start()
recorder.enter("test_it")
exec(sys.argv[1], {"MARKER": sys.argv[3] + "/marker"})
recorder.stop()
events = [{"e": "examples", **f} for f in recorder.on_call.report()]
events.append({"e": "path", "p": sys.path})
print(json.dumps(events))
"""


@pytest.fixture(scope="module")
def box(tmp_path_factory: pytest.TempPathFactory) -> Box:
    root = tmp_path_factory.mktemp("box")
    (root / "witness.py").write_text(SOURCE, encoding="utf-8", newline="\n")
    return Box(root, root)


@pytest.fixture(scope="module")
def search(box: Box) -> WitnessSearch:
    command = [sys.executable, "-c", RECORD, CALLS, str(SUPPORT), str(box.root)]
    done = subprocess.run(command, capture_output=True, text=True, check=True)
    found = WitnessSearch(Path(sys.executable), SUPPORT / "testbite_probe.py")
    found.learn(json.loads(done.stdout))
    return found


def probe(
    search: WitnessSearch,
    box: Box,
    tmp_path: Path,
    function: str,
    old: str,
    new: str,
    memory: int = 1_000_000_000,
) -> Result:
    """The result for a mutant that replaces `old` by `new` inside of the given function."""
    start = SOURCE.index(old, SOURCE.index(f"def {function.rpartition('.')[2]}("))
    line = SOURCE.count("\n", 0, start) + 1
    mutant = Mutant(
        id="x",
        path="witness.py",
        language="python",
        operator="constant",
        start=len(SOURCE[:start].encode()),
        end=len(SOURCE[: start + len(old)].encode()),
        replacement=new,
        line=line,
        end_line=line,
        function=function,
        import_time=False,
        catch="Look closer.",
        statement=(line, line),
    )
    root = str(box.root)
    spec = {"original": root, "box": root, "trace": {}}
    environment = {**os.environ, "PYTHONPATH": str(SUPPORT)}
    return search.look(
        Result(mutant, Status.SURVIVED),
        box,
        spec,
        tmp_path / "spec.json",
        box.root,
        environment,
        memory,
        lambda: False,
    )


@pytest.mark.parametrize(
    ("function", "old", "new", "call", "original", "changed"),
    [
        ("price", ">= 10", "> 10", "price(10, 10, member=True)", "returns 90.0", "returns 100"),
        ("price", "and", "or", "price(20, 3)", "returns 60", "returns 54.0"),
        ("price", "round(total, 2)", "total", "price(2.125, 3)", "returns 6.38", "returns 6.375"),
        (
            "minutes",
            "text.strip()",
            "text",
            "minutes(' 2h ')",
            "returns 120",
            "raises ValueError: not a duration",
        ),
        ("convert", "* RATES", "/ RATES", "convert(5, 'USD')", "returns 6.25", "returns 4.0"),
        (
            "Line.__post_init__",
            "self.count < 1",
            "False",
            "Line('a', 1.0, 0)",
            "raises ValueError: count has to be positive",
            "returns Line(name='a', amount=1.0, count=0)",
        ),
        (
            "Stock.__init__",
            "limit < 1",
            "limit <= 1",
            "Stock(1)",
            "returns Stock with {'limit': 1}",
            "raises ValueError: limit",
        ),
        ("discount", "* 0.8", "* 1.8", "discount(Tier.GOLD, 10)", "returns 8.0", "returns 18.0"),
        ("largest", "best = item\n", "best = 0\n", "largest([1, 2])", "returns 2", "returns 0"),
        ("longest", " > ", " >= ", "longest('a', 'cd', 'ef')", "returns 'cd'", "returns 'ef'"),
        (
            "merged",
            "and",
            "or",
            "merged(Counter({'a': 1}), [2])",
            "returns [2]",
            "raises TypeError: unsupported operand type(s) for +: 'Counter' and 'list'",
        ),
    ],
)
def test_finds_an_input_that_no_test_uses(
    search, box, tmp_path, function, old, new, call, original, changed
):
    result = probe(search, box, tmp_path, function, old, new)
    assert result.witness == Witness(call, original, changed)


@pytest.mark.parametrize(
    ("function", "old", "new", "call", "original", "changed"),
    [
        (
            "price",
            "* 0.9",
            "/ 0.9",
            "price(20, 10, member=True)",
            "returns 180.0",
            "returns 222.22",
        ),
        ("fib", "+ fib", "- fib", "fib(3)", "returns 2", "returns 0"),
        (
            "Line.total",
            "*",
            "/",
            "Line(name='pen', amount=2.0, count=3).total",
            "returns 6.0",
            "returns 0.6666666666666666",
        ),
        (
            "Line.__add__",
            "self.count + ",
            "self.count - ",
            "Line(name='a', amount=1.0) + Line(name='a', amount=1.0, count=2)",
            "returns Line(name='a', amount=1.0, count=3)",
            "raises ValueError: count has to be positive",
        ),
        (
            "Line.parse",
            "float(amount)",
            "0.0",
            "Line.parse('pen=2')",
            "returns Line(name='pen', amount=2.0)",
            "returns Line(name='pen', amount=0.0)",
        ),
        (
            "Line.label",
            "[:width]",
            "",
            "Line.label('pencil', 3)",
            "returns 'pen'",
            "returns 'pencil'",
        ),
        (
            "Cart.add",
            "self.lines.append(line)",
            "pass",
            "Cart().add(Line(name='pen', amount=2.0))",
            "leaves Cart(lines=[Line(name='pen', amount=2.0)])",
            "leaves Cart()",
        ),
        (
            "drop_empty",
            "if item",
            "if True",
            "drop_empty([1, 0, 2])",
            "leaves [1, 2]",
            "leaves [1, 0, 2]",
        ),
        ("pairs", "[1:]", "[2:]", "pairs([1, 2, 3])", "yields [(1, 2), (2, 3)]", "yields [(1, 3)]"),
        ("defaults", "3", "4", "defaults()", "returns {'retries': 3}", "returns {'retries': 4}"),
        ("longest", " > ", " < ", "longest('a', 'bcd', 'ef')", "returns 'bcd'", "returns 'a'"),
        (
            "longest",
            "names.get(best, best)",
            "best",
            "longest('a', a='A')",
            "returns 'A'",
            "returns 'a'",
        ),
        (
            "halvings",
            "n = n // 2",
            "pass",
            "halvings(9)",
            "returns 3",
            "does not return within 2 seconds",
        ),
    ],
)
def test_prefers_a_call_that_a_test_already_makes(
    search, box, tmp_path, function, old, new, call, original, changed
):
    result = probe(search, box, tmp_path, function, old, new)
    assert result.witness == Witness(call, original, changed, from_tests=True, test="test_it")


def test_a_call_that_takes_more_and_more_memory(search, box, tmp_path):
    result = probe(search, box, tmp_path, "filled", "blocks -= 1", "blocks += 1", 300_000_000)
    assert (result.witness.call, result.witness.original) == ("filled(2)", "returns 2")
    # On Windows the kernel may refuse to give more before testbite takes the next look.
    assert result.witness.changed in ("needs more and more memory", "raises MemoryError")


@pytest.mark.parametrize(
    ("function", "old", "new"),
    [("largest", "item > best", "item >= best"), ("later", "a > b", "a >= b")],
)
def test_notes_when_a_difference_never_gets_out(search, box, tmp_path, function, old, new):
    result = probe(search, box, tmp_path, function, old, new)
    assert result.witness is None
    assert result.swallowed >= 2


@pytest.mark.parametrize(
    ("function", "old", "new"),
    [
        ("tail", "[-100:]", "[-101:]"),  # never runs, since no argument of the search is that long
        ("excerpt", "[:500]", "[:501]"),  # always runs, but the text is the same every time
        ("excerpt", "* 2 > 900", "* 3 > 900"),  # another number, but the same decision
    ],
)
def test_draws_no_conclusion_from_inputs_that_say_nothing(
    search, box, tmp_path, function, old, new
):
    result = probe(search, box, tmp_path, function, old, new)
    assert (result.witness, result.swallowed) == (None, 0)


@pytest.mark.parametrize(
    ("function", "old", "new"),
    [
        ("save", "not text", "False"),
        ("run_command", "if dry", "if True"),
        ("through_a_helper", "(name, dry)", "(name, True)"),
        ("remember", "key in _MEMO", "False"),
        ("shuffled", "len(items)", "len(items) - 1"),
    ],
)
def test_leaves_functions_with_side_effects_alone(search, box, tmp_path, function, old, new):
    result = probe(search, box, tmp_path, function, old, new)
    assert (result.witness, result.swallowed) == (None, 0)
    assert not (box.root / "marker").exists()
    assert list(tmp_path.iterdir()) == []  # nothing of the search itself stays behind either
