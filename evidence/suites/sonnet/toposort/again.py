import itertools
from types import GenericAlias

import pytest

import toposort
from toposort import CycleError, TopologicalSorter


def drain(ts):
    """Run a prepared sorter to completion and return the batches."""
    batches = []
    while ts.is_active():
        batch = ts.get_ready()
        batches.append(set(batch))
        ts.done(*batch)
    return batches


def assert_topological(order, graph):
    nodes = set(graph)
    for preds in graph.values():
        nodes.update(preds)
    assert len(order) == len(nodes)
    assert set(order) == nodes
    position = {node: i for i, node in enumerate(order)}
    for node, preds in graph.items():
        for pred in preds:
            assert position[pred] < position[node]


def assert_valid_cycle(cycle, edges):
    """edges is a set of (predecessor, successor) pairs."""
    assert len(cycle) >= 2
    assert cycle[0] == cycle[-1]
    assert len(set(cycle[:-1])) == len(cycle) - 1
    for pred, succ in zip(cycle, cycle[1:]):
        assert (pred, succ) in edges


def edges_of(graph):
    return {(pred, node) for node, preds in graph.items() for pred in preds}


def test_public_names():
    assert set(toposort.__all__) == {"TopologicalSorter", "CycleError"}
    assert issubclass(CycleError, ValueError)


def test_class_getitem():
    alias = TopologicalSorter[int]
    assert isinstance(alias, GenericAlias)
    assert alias.__origin__ is TopologicalSorter
    assert alias.__args__ == (int,)


@pytest.mark.parametrize("graph", [None, {}])
def test_empty_graph(graph):
    ts = TopologicalSorter(graph)
    ts.prepare()
    assert not ts.is_active()
    assert not ts
    assert ts.get_ready() == ()


def test_empty_static_order():
    assert list(TopologicalSorter().static_order()) == []


@pytest.mark.parametrize(
    "graph",
    [
        {1: []},
        {2: [1], 3: [2]},
        {"d": ["b", "c"], "b": ["a"], "c": ["a"]},
        {1: [2, 3], 4: [5], 6: []},
        {None: [(1, 2)], frozenset(): [None]},
        {1: {2, 3}, 2: (3,)},
        {1: [2, 2, 2]},
    ],
)
def test_static_order_respects_dependencies(graph):
    order = list(TopologicalSorter(graph).static_order())
    assert_topological(order, graph)


def test_all_small_dags():
    pairs = list(itertools.combinations(range(4), 2))
    for mask in range(1 << len(pairs)):
        graph = {node: [] for node in range(4)}
        for bit, (pred, node) in enumerate(pairs):
            if mask & (1 << bit):
                graph[node].append(pred)
        order = list(TopologicalSorter(graph).static_order())
        assert_topological(order, graph)


def test_batches_of_diamond():
    ts = TopologicalSorter({"d": ["b", "c"], "b": ["a"], "c": ["a"]})
    ts.prepare()
    assert drain(ts) == [{"a"}, {"b", "c"}, {"d"}]


def test_initial_ready_nodes_keep_insertion_order():
    ts = TopologicalSorter()
    for node in ("c", "a", "b"):
        ts.add(node)
    ts.prepare()
    assert ts.get_ready() == ("c", "a", "b")


def test_successors_become_ready_in_insertion_order():
    ts = TopologicalSorter()
    ts.add("y", "a")
    ts.add("x", "a")
    ts.add("z", "a")
    ts.prepare()
    assert ts.get_ready() == ("a",)
    ts.done("a")
    assert ts.get_ready() == ("y", "x", "z")


def test_ready_nodes_follow_done_order():
    ts = TopologicalSorter({"x": ["a"], "y": ["b"]})
    ts.prepare()
    ts.get_ready()
    ts.done("b", "a")
    assert ts.get_ready() == ("y", "x")


def test_equal_nodes_are_one_node_and_first_object_is_kept():
    ts = TopologicalSorter()
    ts.add(1.0)
    ts.add(2, 1)
    ts.prepare()
    ready = ts.get_ready()
    assert ready == (1.0,)
    assert type(ready[0]) is float
    ts.done(1)
    assert ts.get_ready() == (2,)


def test_many_predecessors():
    size = 1000
    graph = {size: list(range(size))}
    assert list(TopologicalSorter(graph).static_order()) == list(range(size + 1))


def test_add_unions_predecessors():
    ts = TopologicalSorter()
    ts.add("c", "a")
    ts.add("c", "b")
    ts.add("c", "a")
    ts.add("c")
    ts.prepare()
    assert drain(ts) == [{"a", "b"}, {"c"}]


def test_add_isolated_node_twice_yields_once():
    ts = TopologicalSorter()
    ts.add(1)
    ts.add(1)
    assert list(ts.static_order()) == [1]


def test_add_unhashable_node():
    with pytest.raises(TypeError):
        TopologicalSorter().add([])


def test_add_unhashable_predecessor():
    with pytest.raises(TypeError):
        TopologicalSorter().add(1, [])


def test_add_after_prepare():
    ts = TopologicalSorter()
    ts.prepare()
    with pytest.raises(ValueError) as excinfo:
        ts.add(1)
    assert str(excinfo.value) == "Nodes cannot be added after a call to prepare()"


def test_prepare_twice():
    ts = TopologicalSorter()
    ts.prepare()
    with pytest.raises(ValueError) as excinfo:
        ts.prepare()
    assert str(excinfo.value) == "cannot prepare() more than once"


@pytest.mark.parametrize(
    "call",
    [
        lambda ts: ts.get_ready(),
        lambda ts: ts.is_active(),
        lambda ts: bool(ts),
        lambda ts: ts.done(1),
        lambda ts: ts.done(),
    ],
)
def test_requires_prepare(call):
    ts = TopologicalSorter({1: []})
    with pytest.raises(ValueError) as excinfo:
        call(ts)
    assert str(excinfo.value) == "prepare() must be called first"


def test_get_ready_returns_each_node_once():
    ts = TopologicalSorter({2: [1]})
    ts.prepare()
    assert ts.get_ready() == (1,)
    assert ts.get_ready() == ()
    assert ts.is_active()
    ts.done(1)
    assert ts.get_ready() == (2,)
    assert ts.is_active()
    ts.done(2)
    assert not ts.is_active()
    assert ts.get_ready() == ()


def test_is_active_before_get_ready():
    ts = TopologicalSorter({1: []})
    ts.prepare()
    assert ts.is_active()
    assert bool(ts) is True


def test_stays_active_while_any_node_is_out():
    ts = TopologicalSorter({2: [1], 3: [1], 4: [1], 0: []})
    ts.prepare()
    assert set(ts.get_ready()) == {0, 1}
    ts.done(1)
    assert set(ts.get_ready()) == {2, 3, 4}
    ts.done(2, 3, 4)
    assert ts.is_active()
    ts.done(0)
    assert not ts.is_active()


def test_partial_done_releases_only_unblocked():
    ts = TopologicalSorter({"x": ["a"], "y": ["a", "b"]})
    ts.prepare()
    assert set(ts.get_ready()) == {"a", "b"}
    ts.done("a")
    assert ts.get_ready() == ("x",)
    ts.done("b")
    assert ts.get_ready() == ("y",)


def test_done_accumulates_ready_nodes():
    ts = TopologicalSorter({"x": ["a"], "y": ["b"]})
    ts.prepare()
    ts.get_ready()
    ts.done("a")
    ts.done("b")
    assert set(ts.get_ready()) == {"x", "y"}


def test_done_without_arguments_changes_nothing():
    ts = TopologicalSorter({2: [1]})
    ts.prepare()
    ts.done()
    assert ts.get_ready() == (1,)


def test_done_unknown_node():
    ts = TopologicalSorter()
    ts.prepare()
    with pytest.raises(ValueError) as excinfo:
        ts.done("missing")
    assert str(excinfo.value) == "node 'missing' was not added using add()"


@pytest.mark.parametrize("node", [1, 2])
def test_done_before_passed_out(node):
    ts = TopologicalSorter({2: [1]})
    ts.prepare()
    with pytest.raises(ValueError, match="still not ready"):
        ts.done(node)


@pytest.mark.parametrize("count", [0, 1, 2, 3, 4])
def test_done_before_passed_out_any_predecessor_count(count):
    ts = TopologicalSorter({"n": [f"p{i}" for i in range(count)]})
    ts.prepare()
    with pytest.raises(ValueError) as excinfo:
        ts.done("n")
    assert str(excinfo.value) == "node 'n' was not passed out (still not ready)"


def test_done_twice():
    ts = TopologicalSorter({"n": []})
    ts.prepare()
    ts.get_ready()
    ts.done("n")
    with pytest.raises(ValueError) as excinfo:
        ts.done("n")
    assert str(excinfo.value) == "node 'n' was already marked done"


def test_done_duplicate_in_one_call_keeps_first():
    ts = TopologicalSorter({2: [1]})
    ts.prepare()
    ts.get_ready()
    with pytest.raises(ValueError, match="already marked done"):
        ts.done(1, 1)
    assert ts.get_ready() == (2,)


@pytest.mark.parametrize(
    "graph",
    [
        {1: [1]},
        {1: [2], 2: [1]},
        {1: [2], 2: [3], 3: [1]},
        {0: [], 1: [0, 3], 2: [1], 3: [2], 4: [3]},
        {1: [2], 2: [1], 3: [4], 4: [3]},
        {1: [0], 2: [1], 3: [1, 2], 4: [3, 5], 5: [4]},
    ],
)
def test_prepare_reports_cycle(graph):
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError) as excinfo:
        ts.prepare()
    message, cycle = excinfo.value.args
    assert message == "nodes are in a cycle"
    assert_valid_cycle(cycle, edges_of(graph))


def test_static_order_cycle():
    order = TopologicalSorter({1: [2], 2: [1]}).static_order()
    with pytest.raises(CycleError):
        next(order)


def test_progress_after_cycle_error():
    ts = TopologicalSorter({"b": ["a"], "c": ["b", "d"], "d": ["c"], "e": ["a"]})
    with pytest.raises(CycleError):
        ts.prepare()
    assert drain(ts) == [{"a"}, {"b", "e"}]
    assert not ts
    with pytest.raises(ValueError, match="cannot be added"):
        ts.add("z")
    with pytest.raises(ValueError, match="more than once"):
        ts.prepare()


def test_static_order_is_lazy():
    ts = TopologicalSorter({2: [1]})
    order = ts.static_order()
    ts.add(1, 0)
    assert list(order) == [0, 1, 2]


def test_static_order_marks_done_only_after_yielding():
    ts = TopologicalSorter({2: [1]})
    order = ts.static_order()
    assert next(order) == 1
    assert ts.is_active()
    assert ts.get_ready() == ()
    assert list(order) == [2]


def test_static_order_after_prepare():
    ts = TopologicalSorter()
    ts.prepare()
    with pytest.raises(ValueError, match="more than once"):
        list(ts.static_order())


def test_long_chain_does_not_recurse():
    size = 10_000
    graph = {i: [i - 1] for i in range(1, size)}
    assert list(TopologicalSorter(graph).static_order()) == list(range(size))


def test_long_cycle_does_not_recurse():
    size = 10_000
    graph = {i: [(i - 1) % size] for i in range(size)}
    with pytest.raises(CycleError) as excinfo:
        TopologicalSorter(graph).prepare()
    cycle = excinfo.value.args[1]
    assert len(cycle) == size + 1
    assert_valid_cycle(cycle, edges_of(graph))
