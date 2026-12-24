import random

import pytest

from toposort import CycleError, TopologicalSorter
import toposort as toposort_module
from types import GenericAlias


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def take_all(iterable, limit=10_000):
    """Exhaust an iterable, failing instead of hanging if it never ends."""
    out = []
    for item in iterable:
        out.append(item)
        if len(out) > limit:
            pytest.fail(f"more than {limit} items produced; possible infinite loop")
    return out


def drain(ts, limit=10_000):
    """Repeatedly call get_ready()/done() until no progress is possible."""
    order = []
    while ts.is_active():
        batch = ts.get_ready()
        assert batch, "is_active() reported progress but get_ready() returned nothing"
        order.extend(batch)
        ts.done(*batch)
        if len(order) > limit:
            pytest.fail(f"more than {limit} nodes passed out; possible infinite loop")
    return order


def graph_nodes(graph):
    nodes = set(graph)
    for preds in graph.values():
        nodes.update(preds)
    return nodes


def assert_valid_topological_order(order, graph):
    """graph maps node -> iterable of predecessors."""
    position = {node: i for i, node in enumerate(order)}
    assert len(position) == len(order), "a node appeared more than once"
    assert set(position) == graph_nodes(graph), \
        "order does not contain exactly the graph's nodes"

    for node, preds in graph.items():
        for pred in preds:
            assert position[pred] < position[node], (
                f"{pred!r} must come before {node!r}"
            )


def assert_cycle_is_valid(cycle, graph):
    """Each consecutive pair (u, v) must have u as an immediate predecessor of v,
    and the first and last nodes must be the same."""
    assert isinstance(cycle, list)
    assert len(cycle) >= 2
    assert cycle[0] == cycle[-1]
    for u, v in zip(cycle, cycle[1:]):
        assert u in graph.get(v, ()), f"{u!r} is not an immediate predecessor of {v!r}"


def reference_is_acyclic(graph):
    """Independent Kahn's-algorithm oracle used to validate cycle detection."""
    nodes = graph_nodes(graph)
    indeg = {n: 0 for n in nodes}
    succ = {n: [] for n in nodes}
    for node, preds in graph.items():
        for pred in preds:
            indeg[node] += 1
            succ[pred].append(node)
    queue = [n for n in nodes if indeg[n] == 0]
    seen = 0
    while queue:
        n = queue.pop()
        seen += 1
        for s in succ[n]:
            indeg[s] -= 1
            if indeg[s] == 0:
                queue.append(s)
    return seen == len(nodes)


def random_graph(rng):
    n = rng.randint(0, 12)
    items = []
    for node in range(n):
        if rng.random() < 0.7:
            preds = [rng.randrange(n) for _ in range(rng.randint(0, 3))]
        else:
            preds = []
        items.append((node, preds))
    rng.shuffle(items)  # vary insertion order, which affects internal traversal
    return dict(items)


DIAMOND = {"a": [], "b": ["a"], "c": ["a"], "d": ["b", "c"]}

VALID_GRAPHS = {
    "empty": {},
    "single": {"a": []},
    "implicit_predecessor": {"b": ["a"]},
    "diamond": DIAMOND,
    "fan_in": {"z": ["x", "y"], "x": [], "y": []},
    "fan_out": {"a": [], "b": ["a"], "c": ["a"], "d": ["a"]},
    "two_chains": {"c": ["b"], "b": ["a"], "a": [], "e": ["d"], "d": []},
    "duplicate_predecessors": {"b": ["a", "a"], "a": []},
    "tuple_nodes": {(1, 2): [(0, 0)], (0, 0): []},
    "mixed_hashable_types": {"x": [1, 2.5], 1: [], 2.5: []},
    "shared_subgraph_reached_twice": {
        "e": ["c", "d"], "c": ["a"], "d": ["a", "b"], "a": [], "b": [],
    },
}


# ---------------------------------------------------------------------------
# Module surface
# ---------------------------------------------------------------------------

def test_all_exports_public_names():
    assert set(toposort_module.__all__) == {"TopologicalSorter", "CycleError"}


def test_cycle_error_is_value_error_subclass():
    assert issubclass(CycleError, ValueError)


def test_class_getitem_returns_generic_alias():
    alias = TopologicalSorter[int]
    assert isinstance(alias, GenericAlias)
    assert alias.__origin__ is TopologicalSorter
    assert alias.__args__ == (int,)


# ---------------------------------------------------------------------------
# Construction and add()
# ---------------------------------------------------------------------------

def test_empty_sorter_prepares_and_is_inactive():
    ts = TopologicalSorter()
    ts.prepare()
    assert ts.get_ready() == ()
    assert ts.is_active() is False


def test_constructor_with_none_is_same_as_no_argument():
    ts = TopologicalSorter(None)
    ts.prepare()
    assert ts.get_ready() == ()


def test_single_node_without_predecessors_is_ready():
    ts = TopologicalSorter()
    ts.add("a")
    ts.prepare()
    assert ts.get_ready() == ("a",)


def test_predecessor_is_implicitly_added():
    ts = TopologicalSorter()
    ts.add("b", "a")
    ts.prepare()
    assert ts.get_ready() == ("a",)


def test_predecessor_added_implicitly_is_not_ready_before_its_own_predecessors():
    ts = TopologicalSorter()
    ts.add("c", "b")
    ts.add("b", "a")
    ts.prepare()
    assert ts.get_ready() == ("a",)
    ts.done("a")
    assert ts.get_ready() == ("b",)
    ts.done("b")
    assert ts.get_ready() == ("c",)


def test_add_accumulates_dependencies_across_calls():
    ts = TopologicalSorter()
    ts.add("c", "a")
    ts.add("c", "b")
    ts.prepare()
    assert set(ts.get_ready()) == {"a", "b"}
    ts.done("a")
    assert ts.get_ready() == ()
    ts.done("b")
    assert ts.get_ready() == ("c",)


def test_add_same_predecessor_across_calls_counts_once_per_occurrence():
    ts = TopologicalSorter()
    ts.add("b", "a")
    ts.add("b", "a")
    ts.prepare()
    assert ts.get_ready() == ("a",)
    ts.done("a")
    assert ts.get_ready() == ("b",)
    ts.done("b")
    assert ts.is_active() is False


def test_duplicate_predecessor_must_be_done_only_once_to_unblock():
    ts = TopologicalSorter()
    ts.add("b", "a", "a")
    ts.prepare()
    assert ts.get_ready() == ("a",)
    ts.done("a")
    # b must be released exactly once, not twice
    assert ts.get_ready() == ("b",)
    assert ts.get_ready() == ()
    ts.done("b")
    assert ts.is_active() is False


def test_duplicate_predecessor_does_not_release_successor_early():
    ts = TopologicalSorter({"b": ["a", "a", "x"], "a": [], "x": []})
    ts.prepare()
    assert set(ts.get_ready()) == {"a", "x"}
    ts.done("a")
    assert ts.get_ready() == ()  # still waiting on x
    ts.done("x")
    assert ts.get_ready() == ("b",)


def test_add_after_prepare_raises():
    ts = TopologicalSorter()
    ts.add("a")
    ts.prepare()
    with pytest.raises(ValueError, match=r"Nodes cannot be added after a call to prepare\(\)"):
        ts.add("b")


def test_add_of_existing_node_after_prepare_raises():
    ts = TopologicalSorter({"a": []})
    ts.prepare()
    with pytest.raises(ValueError, match=r"Nodes cannot be added after a call to prepare\(\)"):
        ts.add("a")


def test_add_after_failed_prepare_raises():
    ts = TopologicalSorter({"a": ["b"], "b": ["a"]})
    with pytest.raises(CycleError):
        ts.prepare()
    with pytest.raises(ValueError, match=r"Nodes cannot be added after a call to prepare\(\)"):
        ts.add("c")


def test_nodes_can_be_any_hashable_type():
    ts = TopologicalSorter()
    ts.add((1, "x"), frozenset({"p"}))
    ts.prepare()
    assert ts.get_ready() == (frozenset({"p"}),)


@pytest.mark.parametrize("graph", list(VALID_GRAPHS.values()), ids=list(VALID_GRAPHS))
def test_constructor_builds_graph_from_mapping(graph):
    ts = TopologicalSorter(graph)
    order = take_all(ts.static_order())
    assert_valid_topological_order(order, graph)


def test_constructor_accepts_set_predecessors():
    graph = {"c": {"a", "b"}, "a": set(), "b": set()}
    order = take_all(TopologicalSorter(graph).static_order())
    assert_valid_topological_order(order, graph)


def test_constructor_with_predecessor_tuple_is_handled_as_separate_args():
    graph = {"c": ("a", "b"), "a": (), "b": ()}
    ts = TopologicalSorter(graph)
    ts.prepare()
    assert set(ts.get_ready()) == {"a", "b"}
    ts.done("a", "b")
    assert ts.get_ready() == ("c",)


# ---------------------------------------------------------------------------
# prepare()
# ---------------------------------------------------------------------------

def test_prepare_twice_raises():
    ts = TopologicalSorter({"a": []})
    ts.prepare()
    with pytest.raises(ValueError, match=r"cannot prepare\(\) more than once"):
        ts.prepare()


def test_prepare_after_cycle_error_raises_value_error_not_cycle_error():
    ts = TopologicalSorter({"a": ["b"], "b": ["a"]})
    with pytest.raises(CycleError):
        ts.prepare()
    with pytest.raises(ValueError, match=r"cannot prepare\(\) more than once"):
        ts.prepare()


def test_prepare_acyclic_graph_does_not_raise():
    ts = TopologicalSorter(DIAMOND)
    ts.prepare()  # must not raise


def test_prepare_acyclic_graph_with_shared_successors_does_not_raise():
    # Shared nodes reached via several paths must not be mistaken for cycles.
    graph = {"e": ["c", "d"], "c": ["a"], "d": ["a", "b"], "a": [], "b": []}
    ts = TopologicalSorter(graph)
    ts.prepare()
    assert_valid_topological_order(drain(ts), graph)


@pytest.mark.parametrize("method", ["get_ready", "is_active", "done"])
def test_methods_requiring_prepare_raise_before_prepare(method):
    ts = TopologicalSorter({"a": []})
    with pytest.raises(ValueError, match=r"prepare\(\) must be called first"):
        if method == "done":
            ts.done("a")
        else:
            getattr(ts, method)()


def test_bool_before_prepare_raises():
    ts = TopologicalSorter({"a": []})
    with pytest.raises(ValueError, match=r"prepare\(\) must be called first"):
        bool(ts)


# ---------------------------------------------------------------------------
# get_ready()
# ---------------------------------------------------------------------------

def test_get_ready_returns_tuple():
    ts = TopologicalSorter({"a": []})
    ts.prepare()
    assert isinstance(ts.get_ready(), tuple)


def test_get_ready_returns_tuple_when_empty():
    ts = TopologicalSorter({"b": ["a"], "a": ["b"]})
    with pytest.raises(CycleError):
        ts.prepare()
    result = ts.get_ready()
    assert isinstance(result, tuple)
    assert result == ()


def test_get_ready_returns_nodes_once_only():
    ts = TopologicalSorter({"a": []})
    ts.prepare()
    assert ts.get_ready() == ("a",)
    assert ts.get_ready() == ()


def test_get_ready_releases_nodes_only_after_predecessors_done():
    ts = TopologicalSorter({"a": [], "b": ["a"], "c": ["b"]})
    ts.prepare()
    assert ts.get_ready() == ("a",)
    assert ts.get_ready() == ()
    ts.done("a")
    assert ts.get_ready() == ("b",)
    assert ts.get_ready() == ()
    ts.done("b")
    assert ts.get_ready() == ("c",)


def test_get_ready_returns_all_independent_roots_together():
    ts = TopologicalSorter({"x": [], "y": [], "z": []})
    ts.prepare()
    assert set(ts.get_ready()) == {"x", "y", "z"}


def test_get_ready_returns_newly_unblocked_nodes_in_batch():
    ts = TopologicalSorter(DIAMOND)
    ts.prepare()
    assert ts.get_ready() == ("a",)
    ts.done("a")
    assert set(ts.get_ready()) == {"b", "c"}
    ts.done("b")
    assert ts.get_ready() == ()  # d still waits on c
    ts.done("c")
    assert ts.get_ready() == ("d",)


def test_get_ready_does_not_return_node_with_remaining_predecessors():
    ts = TopologicalSorter({"c": ["a", "b"], "a": [], "b": []})
    ts.prepare()
    assert set(ts.get_ready()) == {"a", "b"}
    ts.done("a")
    assert ts.get_ready() == ()
    assert ts.is_active() is True


def test_get_ready_returns_each_root_exactly_once_across_calls():
    graph = {"a": [], "b": [], "c": ["a"], "d": ["b"]}
    ts = TopologicalSorter(graph)
    ts.prepare()
    seen = []
    for _ in range(3):
        batch = ts.get_ready()
        seen.extend(batch)
        ts.done(*batch)
    assert sorted(seen) == ["a", "b", "c", "d"]
    assert len(seen) == len(set(seen))


# ---------------------------------------------------------------------------
# done()
# ---------------------------------------------------------------------------

def test_done_unknown_node_raises():
    ts = TopologicalSorter({"a": []})
    ts.prepare()
    with pytest.raises(ValueError, match=r"was not added using add\(\)"):
        ts.done("nope")


def test_done_node_not_yet_passed_out_raises():
    ts = TopologicalSorter({"b": ["a"]})
    ts.prepare()
    with pytest.raises(ValueError, match=r"was not passed out"):
        ts.done("b")


def test_done_root_before_get_ready_raises():
    # "a" is ready (zero predecessors) but has not been passed out yet.
    ts = TopologicalSorter({"a": [], "b": ["a"]})
    ts.prepare()
    with pytest.raises(ValueError, match=r"was not passed out"):
        ts.done("a")
    # State must be intact afterwards
    assert ts.get_ready() == ("a",)
    ts.done("a")
    assert ts.get_ready() == ("b",)


def test_done_node_still_blocked_raises_and_leaves_state_intact():
    ts = TopologicalSorter({"b": ["a"]})
    ts.prepare()
    assert ts.get_ready() == ("a",)
    with pytest.raises(ValueError, match=r"was not passed out"):
        ts.done("b")
    # State must be unchanged: marking a done still unblocks b
    ts.done("a")
    assert ts.get_ready() == ("b",)


def test_done_twice_raises_already_marked_done():
    ts = TopologicalSorter({"a": []})
    ts.prepare()
    ts.get_ready()
    ts.done("a")
    with pytest.raises(ValueError, match=r"was already marked done"):
        ts.done("a")


def test_done_same_node_twice_in_one_call_raises():
    ts = TopologicalSorter({"a": []})
    ts.prepare()
    ts.get_ready()
    with pytest.raises(ValueError, match=r"was already marked done"):
        ts.done("a", "a")


def test_done_already_done_node_does_not_release_successors_again():
    ts = TopologicalSorter({"b": ["a"], "c": ["a"], "a": []})
    ts.prepare()
    ts.get_ready()
    ts.done("a")
    assert set(ts.get_ready()) == {"b", "c"}
    with pytest.raises(ValueError, match=r"was already marked done"):
        ts.done("a")
    assert ts.get_ready() == ()


def test_done_with_no_arguments_is_noop():
    ts = TopologicalSorter({"a": []})
    ts.prepare()
    ts.done()
    assert ts.get_ready() == ("a",)


def test_done_multiple_nodes_in_one_call_unblocks_successor():
    ts = TopologicalSorter({"c": ["a", "b"], "a": [], "b": []})
    ts.prepare()
    assert set(ts.get_ready()) == {"a", "b"}
    ts.done("a", "b")
    assert ts.get_ready() == ("c",)


def test_done_on_node_from_other_sorter_raises():
    ts1 = TopologicalSorter({"a": []})
    ts2 = TopologicalSorter({"b": []})
    ts1.prepare()
    ts2.prepare()
    with pytest.raises(ValueError, match=r"was not added using add\(\)"):
        ts1.done("b")


# ---------------------------------------------------------------------------
# is_active() and __bool__
# ---------------------------------------------------------------------------

def test_is_active_true_when_nodes_are_ready():
    ts = TopologicalSorter({"a": []})
    ts.prepare()
    assert ts.is_active() is True


def test_is_active_true_while_nodes_are_outstanding():
    ts = TopologicalSorter({"a": []})
    ts.prepare()
    ts.get_ready()
    assert ts.is_active() is True
    ts.done("a")
    assert ts.is_active() is False


def test_is_active_true_when_only_outstanding_nodes_remain_blocked():
    ts = TopologicalSorter({"b": ["a"], "a": []})
    ts.prepare()
    ts.get_ready()  # "a" is out, "b" is blocked
    assert ts.is_active() is True
    ts.done("a")
    assert ts.is_active() is True  # "b" is now ready
    ts.get_ready()
    ts.done("b")
    assert ts.is_active() is False


def test_is_active_false_when_graph_finished():
    ts = TopologicalSorter(DIAMOND)
    ts.prepare()
    drain(ts)
    assert ts.is_active() is False


def test_is_active_false_for_empty_graph():
    ts = TopologicalSorter()
    ts.prepare()
    assert ts.is_active() is False


def test_is_active_returns_bool_type():
    ts = TopologicalSorter({"a": []})
    ts.prepare()
    assert type(ts.is_active()) is bool
    ts.get_ready()
    assert type(ts.is_active()) is bool


def test_bool_mirrors_is_active():
    ts = TopologicalSorter({"a": []})
    ts.prepare()
    assert bool(ts) is True
    ts.get_ready()
    ts.done("a")
    assert bool(ts) is False


def test_while_bool_loop_drains_graph():
    ts = TopologicalSorter(DIAMOND)
    ts.prepare()
    seen = []
    steps = 0
    while ts:
        batch = ts.get_ready()
        seen.extend(batch)
        ts.done(*batch)
        steps += 1
        assert steps < 100, "bool() never became False"
    assert sorted(seen) == ["a", "b", "c", "d"]


# ---------------------------------------------------------------------------
# static_order()
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("graph", list(VALID_GRAPHS.values()), ids=list(VALID_GRAPHS))
def test_static_order_is_topological(graph):
    order = take_all(TopologicalSorter(graph).static_order())
    assert_valid_topological_order(order, graph)


def test_static_order_yields_each_node_exactly_once():
    order = take_all(TopologicalSorter(DIAMOND).static_order())
    assert sorted(order) == ["a", "b", "c", "d"]


def test_static_order_on_chain_has_single_valid_order():
    graph = {"c": ["b"], "b": ["a"], "a": []}
    assert take_all(TopologicalSorter(graph).static_order()) == ["a", "b", "c"]


def test_static_order_yields_nodes_as_they_become_ready():
    # Yielding must happen between done() calls; a node unblocked by an
    # earlier batch must appear after that batch's nodes.
    graph = {"c": ["b"], "b": ["a"], "a": []}
    gen = TopologicalSorter(graph).static_order()
    assert next(gen) == "a"
    assert next(gen) == "b"
    assert next(gen) == "c"
    with pytest.raises(StopIteration):
        next(gen)


def test_static_order_is_lazy_and_does_not_raise_until_consumed():
    ts = TopologicalSorter({"a": ["b"], "b": ["a"]})
    gen = ts.static_order()  # no exception yet
    with pytest.raises(CycleError):
        take_all(gen)


def test_static_order_after_prepare_raises():
    ts = TopologicalSorter({"a": []})
    ts.prepare()
    with pytest.raises(ValueError, match=r"cannot prepare\(\) more than once"):
        take_all(ts.static_order())


def test_static_order_twice_on_same_instance_raises():
    ts = TopologicalSorter({"a": []})
    assert take_all(ts.static_order()) == ["a"]
    with pytest.raises(ValueError, match=r"cannot prepare\(\) more than once"):
        take_all(ts.static_order())


def test_static_order_on_empty_graph_yields_nothing():
    assert take_all(TopologicalSorter().static_order()) == []


def test_static_order_matches_manual_drain_validity():
    graph = DIAMOND
    ts = TopologicalSorter(graph)
    ts.prepare()
    manual = drain(ts)
    static = take_all(TopologicalSorter(graph).static_order())
    assert_valid_topological_order(manual, graph)
    assert_valid_topological_order(static, graph)
    assert sorted(manual) == sorted(static)


# ---------------------------------------------------------------------------
# Cycle detection
# ---------------------------------------------------------------------------

def test_self_loop_is_cycle():
    graph = {"a": ["a"]}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError) as excinfo:
        ts.prepare()
    cycle = excinfo.value.args[1]
    assert_cycle_is_valid(cycle, graph)
    assert cycle == ["a", "a"]


def test_two_node_cycle_is_reported():
    graph = {"a": ["b"], "b": ["a"]}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError) as excinfo:
        ts.prepare()
    cycle = excinfo.value.args[1]
    assert_cycle_is_valid(cycle, graph)
    assert set(cycle) == {"a", "b"}


def test_three_node_cycle_is_reported():
    graph = {"a": ["c"], "b": ["a"], "c": ["b"]}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError) as excinfo:
        ts.prepare()
    cycle = excinfo.value.args[1]
    assert_cycle_is_valid(cycle, graph)
    assert set(cycle) == {"a", "b", "c"}


def test_reported_cycle_excludes_acyclic_prefix_on_traversal_path():
    # DFS reaches the cycle through "p"; "p" is not part of the cycle and
    # must not appear in the reported cycle.
    graph = {"p": [], "q": ["p", "r"], "r": ["q"]}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError) as excinfo:
        ts.prepare()
    cycle = excinfo.value.args[1]
    assert_cycle_is_valid(cycle, graph)
    assert "p" not in cycle
    assert set(cycle) == {"q", "r"}


def test_cycle_error_message_and_args():
    ts = TopologicalSorter({"a": ["b"], "b": ["a"]})
    with pytest.raises(CycleError) as excinfo:
        ts.prepare()
    assert len(excinfo.value.args) == 2
    assert excinfo.value.args[0] == "nodes are in a cycle"
    assert isinstance(excinfo.value.args[1], list)


def test_cycle_behind_acyclic_prefix_is_detected():
    graph = {"y": ["x"], "x": [], "c": ["d"], "d": ["c"]}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError) as excinfo:
        ts.prepare()
    assert_cycle_is_valid(excinfo.value.args[1], graph)


def test_cycle_in_disconnected_component_is_detected():
    graph = {"a": [], "b": ["a"], "x": ["y"], "y": ["z"], "z": ["x"]}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError) as excinfo:
        ts.prepare()
    assert_cycle_is_valid(excinfo.value.args[1], graph)


def test_cycle_does_not_block_independent_nodes():
    graph = {"a": ["b"], "b": ["a"], "free": []}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError):
        ts.prepare()
    assert ts.get_ready() == ("free",)
    ts.done("free")
    assert ts.is_active() is False


def test_cycle_only_graph_is_inactive_after_prepare_error():
    ts = TopologicalSorter({"a": ["b"], "b": ["a"]})
    with pytest.raises(CycleError):
        ts.prepare()
    assert ts.get_ready() == ()
    assert ts.is_active() is False


def test_partial_progress_before_cycle_is_available():
    graph = {"y": ["x"], "c": ["d"], "d": ["c"]}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError):
        ts.prepare()
    assert ts.get_ready() == ("x",)
    ts.done("x")
    assert ts.get_ready() == ("y",)
    ts.done("y")
    assert ts.get_ready() == ()
    assert ts.is_active() is False


def test_cycle_nodes_are_never_returned_by_get_ready():
    graph = {"a": ["b"], "b": ["a"]}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError):
        ts.prepare()
    assert ts.get_ready() == ()
    assert ts.is_active() is False
    assert bool(ts) is False


def test_cycle_downstream_of_cycle_is_never_released():
    graph = {"a": ["b"], "b": ["a"], "down": ["a"]}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError):
        ts.prepare()
    assert ts.get_ready() == ()
    assert ts.is_active() is False


def test_static_order_raises_cycle_error_for_cyclic_graph():
    ts = TopologicalSorter({"a": ["b"], "b": ["a"], "ok": []})
    with pytest.raises(CycleError):
        take_all(ts.static_order())


def test_long_chain_with_cycle_at_end_is_detected():
    n = 1000
    graph = {i: [i - 1] for i in range(1, n)}
    graph[0] = [n - 1]
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError) as excinfo:
        ts.prepare()
    assert_cycle_is_valid(excinfo.value.args[1], graph)


@pytest.mark.parametrize("seed", range(300))
def test_random_graphs_agree_with_reference_oracle(seed):
    rng = random.Random(seed)
    graph = random_graph(rng)
    ts = TopologicalSorter(graph)
    if reference_is_acyclic(graph):
        ts.prepare()
        order = drain(ts)
        assert_valid_topological_order(order, graph)
    else:
        with pytest.raises(CycleError) as excinfo:
            ts.prepare()
        assert_cycle_is_valid(excinfo.value.args[1], graph)


# ---------------------------------------------------------------------------
# Larger inputs
# ---------------------------------------------------------------------------

def test_long_chain_static_order_is_exact():
    n = 2000
    ts = TopologicalSorter()
    ts.add(0)
    for i in range(1, n):
        ts.add(i, i - 1)
    assert take_all(ts.static_order(), limit=n + 1) == list(range(n))


def test_wide_graph_all_roots_ready_at_once():
    n = 1000
    ts = TopologicalSorter({i: [] for i in range(n)})
    ts.prepare()
    batch = ts.get_ready()
    assert sorted(batch) == list(range(n))
    ts.done(*batch)
    assert ts.is_active() is False


def test_wide_graph_single_sink_released_only_after_all_sources():
    n = 500
    graph = {"sink": list(range(n))}
    for i in range(n):
        graph[i] = []
    ts = TopologicalSorter(graph)
    ts.prepare()
    batch = ts.get_ready()
    assert "sink" not in batch
    for i, node in enumerate(batch):
        ts.done(node)
        if i < len(batch) - 1:
            assert ts.get_ready() == ()
    assert ts.get_ready() == ("sink",)
