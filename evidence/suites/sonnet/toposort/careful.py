import itertools
import random
from types import GenericAlias

import pytest

import toposort
from toposort import CycleError, TopologicalSorter


def drain(sorter):
    """Process a prepared sorter to completion and return the batches."""
    batches = []
    while sorter.is_active():
        batch = sorter.get_ready()
        assert batch, "sorter is active but hands out no nodes"
        flat = [n for b in batches for n in b]
        assert not set(batch) & set(flat), "node handed out twice"
        assert len(set(batch)) == len(batch), "duplicate node in batch"
        batches.append(batch)
        sorter.done(*batch)
    assert sorter.get_ready() == ()
    return batches


def batches_of(graph):
    sorter = TopologicalSorter(graph)
    sorter.prepare()
    return [set(batch) for batch in drain(sorter)]


def all_nodes(graph):
    nodes = set(graph)
    for preds in graph.values():
        nodes.update(preds)
    return nodes


def reference_layers(graph):
    """Independent layering; nodes blocked by cycles are never included."""
    remaining = all_nodes(graph)
    finished = set()
    layers = []
    while True:
        layer = {n for n in remaining if set(graph.get(n, ())) <= finished}
        if not layer:
            return layers
        layers.append(layer)
        finished |= layer
        remaining -= layer


def assert_valid_cycle(graph, cycle):
    assert isinstance(cycle, list)
    assert len(cycle) >= 2
    assert cycle[0] == cycle[-1]
    assert len(set(cycle[:-1])) == len(cycle) - 1
    for pred, succ in zip(cycle, cycle[1:]):
        assert pred in graph.get(succ, ()), f"{pred!r} is not before {succ!r}"


def test_public_names():
    assert set(toposort.__all__) == {"TopologicalSorter", "CycleError"}


def test_cycle_error_is_value_error():
    assert issubclass(CycleError, ValueError)


def test_class_is_subscriptable():
    alias = TopologicalSorter[int]
    assert isinstance(alias, GenericAlias)
    assert alias.__origin__ is TopologicalSorter
    assert alias.__args__ == (int,)


@pytest.mark.parametrize("graph", [None, {}])
def test_empty_graph(graph):
    sorter = TopologicalSorter(graph)
    sorter.prepare()
    assert sorter.is_active() is False
    assert bool(sorter) is False
    assert sorter.get_ready() == ()
    assert list(TopologicalSorter(graph).static_order()) == []


@pytest.mark.parametrize(
    "graph, expected",
    [
        ({"a": []}, [{"a"}]),
        ({"b": ["a"]}, [{"a"}, {"b"}]),
        ({"c": ["b"], "b": ["a"]}, [{"a"}, {"b"}, {"c"}]),
        ({"d": ["b", "c"], "b": ["a"], "c": ["a"]}, [{"a"}, {"b", "c"}, {"d"}]),
        ({"c": ["a", "b"]}, [{"a", "b"}, {"c"}]),
        ({"b": ["a"], "c": ["a"]}, [{"a"}, {"b", "c"}]),
        ({"b": ["a"], "d": ["c"]}, [{"a", "c"}, {"b", "d"}]),
        ({"b": ["a", "a"], "c": ["b"]}, [{"a"}, {"b"}, {"c"}]),
        ({"c": ["a", "b"], "b": ["a"]}, [{"a"}, {"b"}, {"c"}]),
    ],
)
def test_batches(graph, expected):
    assert batches_of(graph) == expected


def test_constructor_accepts_one_shot_iterables_and_does_not_mutate():
    preds = ["a", "b"]
    graph = {"c": preds, "d": (x for x in ["c"])}
    assert batches_of(graph) == [{"a", "b"}, {"c"}, {"d"}]
    assert preds == ["a", "b"]
    assert list(graph) == ["c", "d"]


def test_add_accumulates_predecessors_across_calls():
    sorter = TopologicalSorter()
    sorter.add("c", "a")
    sorter.add("c", "b")
    sorter.add("c", "a")
    sorter.add("c")
    sorter.add("a")
    sorter.prepare()
    assert [set(b) for b in drain(sorter)] == [{"a", "b"}, {"c"}]


def test_add_extends_graph_given_to_constructor():
    sorter = TopologicalSorter({"b": ["a"]})
    sorter.add("a", "z")
    assert list(sorter.static_order()) == ["z", "a", "b"]


def test_arbitrary_hashable_nodes():
    marker = object()
    graph = {None: [0], (1, 2): [None], marker: [(1, 2)], "x": [marker]}
    assert list(TopologicalSorter(graph).static_order()) == [
        0, None, (1, 2), marker, "x"
    ]


def test_equal_nodes_are_one_node():
    sorter = TopologicalSorter()
    sorter.add(1)
    sorter.add("b", 1.0)
    order = list(sorter.static_order())
    assert order == [1, "b"]
    assert type(order[0]) is int


@pytest.mark.parametrize("method", ["get_ready", "is_active", "done", "__bool__"])
def test_methods_require_prepare(method):
    sorter = TopologicalSorter({"a": []})
    with pytest.raises(ValueError, match=r"prepare\(\) must be called first"):
        getattr(sorter, method)()


@pytest.mark.parametrize("graph", [{}, {"a": []}, {"a": ["a"]}])
def test_no_add_or_second_prepare_after_prepare(graph):
    sorter = TopologicalSorter(graph)
    try:
        sorter.prepare()
    except CycleError:
        pass
    with pytest.raises(ValueError, match="cannot be added"):
        sorter.add("new")
    with pytest.raises(ValueError, match="more than once"):
        sorter.prepare()


def test_no_add_after_everything_was_handed_out():
    sorter = TopologicalSorter({"a": []})
    sorter.prepare()
    drain(sorter)
    with pytest.raises(ValueError, match="cannot be added"):
        sorter.add("b")
    with pytest.raises(ValueError, match="more than once"):
        sorter.prepare()


def test_get_ready_returns_tuple_and_each_node_once():
    sorter = TopologicalSorter({"b": ["a"]})
    sorter.prepare()
    first = sorter.get_ready()
    assert isinstance(first, tuple)
    assert first == ("a",)
    assert sorter.get_ready() == ()
    sorter.done("a")
    assert sorter.get_ready() == ("b",)
    assert sorter.get_ready() == ()


def test_is_active_through_lifecycle():
    sorter = TopologicalSorter({"b": ["a"]})
    sorter.prepare()
    assert sorter.is_active() is True  # ready, not yet handed out
    assert bool(sorter) is True
    sorter.get_ready()
    assert sorter.is_active() is True  # handed out, not done
    sorter.done("a")
    assert sorter.is_active() is True  # successor ready
    sorter.get_ready()
    assert sorter.is_active() is True
    sorter.done("b")
    assert sorter.is_active() is False
    assert bool(sorter) is False


def test_successor_waits_for_every_predecessor():
    sorter = TopologicalSorter({"d": ["a", "b", "c"]})
    sorter.prepare()
    assert set(sorter.get_ready()) == {"a", "b", "c"}
    for node in ["b", "a"]:
        sorter.done(node)
        assert sorter.get_ready() == ()
        assert sorter.is_active()
    sorter.done("c")
    assert sorter.get_ready() == ("d",)


def test_ready_nodes_accumulate_across_done_calls():
    sorter = TopologicalSorter({"c": ["a"], "d": ["b"]})
    sorter.prepare()
    sorter.get_ready()
    sorter.done("a")
    sorter.done("b")
    assert set(sorter.get_ready()) == {"c", "d"}


def test_done_without_arguments_is_noop():
    sorter = TopologicalSorter({"a": []})
    sorter.prepare()
    sorter.done()
    assert sorter.get_ready() == ("a",)
    sorter.done()
    assert sorter.is_active()


def test_done_unknown_node():
    sorter = TopologicalSorter({"a": []})
    sorter.prepare()
    for _ in range(2):  # the failed call must not register the node
        with pytest.raises(ValueError, match=r"'zzz' was not added using add\(\)"):
            sorter.done("zzz")


@pytest.mark.parametrize("node", ["a", "b"])
def test_done_before_node_was_handed_out(node):
    sorter = TopologicalSorter({"b": ["a"]})
    sorter.prepare()
    with pytest.raises(ValueError, match=f"'{node}' was not passed out"):
        sorter.done(node)
    assert sorter.get_ready() == ("a",)


def test_done_on_newly_ready_but_not_handed_out_node():
    sorter = TopologicalSorter({"b": ["a"]})
    sorter.prepare()
    sorter.get_ready()
    sorter.done("a")
    with pytest.raises(ValueError, match="'b' was not passed out"):
        sorter.done("b")


def test_done_twice():
    sorter = TopologicalSorter({"c": ["a", "b"]})
    sorter.prepare()
    sorter.get_ready()
    sorter.done("a")
    with pytest.raises(ValueError, match="'a' was already marked done"):
        sorter.done("a")
    assert sorter.get_ready() == ()  # the repeat must not unblock "c"
    sorter.done("b")
    assert sorter.get_ready() == ("c",)


def test_done_processes_nodes_preceding_an_invalid_one():
    sorter = TopologicalSorter({"b": ["a"]})
    sorter.prepare()
    sorter.get_ready()
    with pytest.raises(ValueError, match="already marked done"):
        sorter.done("a", "a")
    assert sorter.get_ready() == ("b",)
    sorter.done("b")
    assert not sorter.is_active()


CYCLIC_GRAPHS = [
    {"a": ["a"]},
    {"a": ["b"], "b": ["a"]},
    {"a": ["c"], "b": ["a"], "c": ["b"]},
    # tail leading into a cycle
    {"b": ["a", "d"], "c": ["b"], "d": ["c"]},
    # dead-end branches next to the cycle
    {"b": ["a", "d"], "x": ["a"], "c": ["b"], "y": ["b"], "d": ["c"]},
    # cycle in a separate component
    {"b": ["a"], "d": ["c"], "c": ["d"]},
    # self-loop behind a chain
    {"b": ["a"], "c": ["b", "c"]},
    # two cycles
    {"a": ["b"], "b": ["a"], "c": ["d"], "d": ["c"]},
]


@pytest.mark.parametrize("graph", CYCLIC_GRAPHS)
def test_cycle_detected_in_any_insertion_order(graph):
    for items in itertools.permutations(graph.items()):
        sorter = TopologicalSorter(dict(items))
        with pytest.raises(CycleError, match="nodes are in a cycle") as info:
            sorter.prepare()
        assert_valid_cycle(graph, info.value.args[1])


@pytest.mark.parametrize(
    "graph",
    [
        {"b": ["a"], "c": ["a", "b"]},
        {"c": ["a", "b"], "b": ["a"]},
        {"d": ["b", "c"], "b": ["a"], "c": ["a"], "e": ["d", "a"]},
        {"b": ["a", "a"]},
    ],
)
def test_shared_descendants_are_not_cycles(graph):
    for items in itertools.permutations(graph.items()):
        TopologicalSorter(dict(items)).prepare()


def test_progress_after_cycle_error():
    graph = {"b": ["a"], "c": ["b", "d"], "d": ["c"], "e": ["d"], "f": ["a"]}
    sorter = TopologicalSorter(graph)
    with pytest.raises(CycleError):
        sorter.prepare()
    assert [set(b) for b in drain(sorter)] == [{"a"}, {"b", "f"}]
    assert not sorter.is_active()


def test_fully_cyclic_graph_is_inactive_after_error():
    sorter = TopologicalSorter({"a": ["b"], "b": ["a"]})
    with pytest.raises(CycleError):
        sorter.prepare()
    assert not sorter.is_active()
    assert sorter.get_ready() == ()


def test_static_order_is_lazy():
    sorter = TopologicalSorter({"a": []})
    order = sorter.static_order()
    sorter.add("b", "a")
    assert list(order) == ["a", "b"]


def test_static_order_raises_on_cycle_before_yielding():
    graph = {"b": ["a"], "c": ["d"], "d": ["c"]}
    order = TopologicalSorter(graph).static_order()
    with pytest.raises(CycleError) as info:
        next(order)
    assert_valid_cycle(graph, info.value.args[1])


def test_static_order_after_prepare_raises():
    sorter = TopologicalSorter({"a": []})
    sorter.prepare()
    with pytest.raises(ValueError, match="more than once"):
        list(sorter.static_order())


def test_long_chain_does_not_recurse():
    size = 20_000
    graph = {i: [i - 1] for i in range(1, size)}
    assert list(TopologicalSorter(graph).static_order()) == list(range(size))


def test_long_cycle_does_not_recurse():
    size = 20_000
    graph = {i: [(i - 1) % size] for i in range(size)}
    with pytest.raises(CycleError) as info:
        TopologicalSorter(graph).prepare()
    cycle = info.value.args[1]
    assert len(cycle) == size + 1
    assert_valid_cycle(graph, cycle)


@pytest.mark.parametrize("seed", range(300))
def test_random_graphs_against_reference(seed):
    rng = random.Random(seed)
    size = rng.randint(1, 9)
    nodes = list(range(size))
    rng.shuffle(nodes)
    acyclic = seed % 2 == 0
    graph = {}
    for index, node in enumerate(nodes):
        pool = nodes[:index] if acyclic else nodes
        count = rng.randint(0, 3) if pool else 0
        graph[node] = [rng.choice(pool) for _ in range(count)]
    items = list(graph.items())
    rng.shuffle(items)

    expected = reference_layers(graph)
    has_cycle = set().union(*expected) != all_nodes(graph)
    sorter = TopologicalSorter(dict(items))
    if has_cycle:
        with pytest.raises(CycleError) as info:
            sorter.prepare()
        assert_valid_cycle(graph, info.value.args[1])
    else:
        sorter.prepare()
    assert [set(batch) for batch in drain(sorter)] == expected
