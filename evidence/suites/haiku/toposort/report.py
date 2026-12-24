import sys
from types import GenericAlias

import pytest

from toposort import CycleError, TopologicalSorter
import toposort as toposort_module


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def drain(ts):
    """Repeatedly call get_ready()/done() until no progress is possible."""
    order = []
    while ts.is_active():
        batch = ts.get_ready()
        assert batch, "is_active() reported progress but get_ready() returned nothing"
        order.extend(batch)
        ts.done(*batch)
    return order


def assert_valid_topological_order(order, graph):
    """graph maps node -> iterable of predecessors."""
    position = {node: i for i, node in enumerate(order)}
    assert len(position) == len(order), "a node appeared more than once"

    all_nodes = set(graph)
    for preds in graph.values():
        all_nodes.update(preds)
    assert set(position) == all_nodes, "order does not contain exactly the graph's nodes"

    for node, preds in graph.items():
        for pred in preds:
            assert position[pred] < position[node], (
                f"{pred!r} must come before {node!r}"
            )


def assert_cycle_is_valid(cycle, graph):
    """Each consecutive pair (u, v) must have u as an immediate predecessor of v,
    and the first and last nodes must be the same."""
    assert len(cycle) >= 2
    assert cycle[0] == cycle[-1]
    for u, v in zip(cycle, cycle[1:]):
        assert u in graph.get(v, ()), f"{u!r} is not an immediate predecessor of {v!r}"


def prepare_within_budget(ts, max_steps=1_000_000):
    """Call ts.prepare(), but fail the test instead of hanging if it executes
    more than max_steps lines of Python (e.g. an endless loop in cycle search).
    Any exception from prepare() (such as CycleError) propagates unchanged."""
    steps = 0

    class _BudgetExceeded(Exception):
        pass

    def local_trace(frame, event, arg):
        nonlocal steps
        if event == "line":
            steps += 1
            if steps > max_steps:
                raise _BudgetExceeded()
        return local_trace

    def global_trace(frame, event, arg):
        return local_trace if event == "call" else None

    previous = sys.gettrace()
    sys.settrace(global_trace)
    try:
        ts.prepare()
    except _BudgetExceeded:
        pytest.fail(
            f"prepare() did not finish within {max_steps} lines (probable infinite loop)"
        )
    finally:
        sys.settrace(previous)


def build(graph):
    return TopologicalSorter(graph)


DIAMOND = {"a": [], "b": ["a"], "c": ["a"], "d": ["b", "c"]}

VALID_GRAPHS = {
    "empty": {},
    "single": {"a": []},
    "implicit_predecessor": {"b": ["a"]},
    "diamond": DIAMOND,
    "fan_in": {"z": ["x", "y"], "x": [], "y": []},
    "two_chains": {"c": ["b"], "b": ["a"], "a": [], "e": ["d"], "d": []},
    "duplicate_predecessors": {"b": ["a", "a"], "a": []},
    "tuple_nodes": {(1, 2): [(0, 0)], (0, 0): []},
    "mixed_hashable_types": {"x": [1, 2.5], 1: [], 2.5: []},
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
# Sentinel states (white-box: they are only observable via per-node state)
# ---------------------------------------------------------------------------

def test_sentinel_constants_have_documented_values():
    assert toposort_module._NODE_OUT == -1
    assert toposort_module._NODE_DONE == -2


def test_node_state_transitions_use_exact_sentinel_values():
    # White-box pin: the state of a node is -1 once passed out and -2 once done.
    ts = TopologicalSorter({"b": ["a"]})
    ts.prepare()
    assert ts._node2info["b"].npredecessors == 1
    assert ts.get_ready() == ("a",)
    assert ts._node2info["a"].npredecessors == -1
    ts.done("a")
    assert ts._node2info["a"].npredecessors == -2
    assert ts.get_ready() == ("b",)
    assert ts._node2info["b"].npredecessors == -1
    ts.done("b")
    assert ts._node2info["b"].npredecessors == -2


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


def test_add_after_prepare_raises():
    ts = TopologicalSorter()
    ts.add("a")
    ts.prepare()
    with pytest.raises(ValueError, match=r"Nodes cannot be added after a call to prepare\(\)"):
        ts.add("b")


def test_add_after_failed_prepare_raises():
    ts = TopologicalSorter({"a": ["b"], "b": ["a"]})
    with pytest.raises(CycleError):
        prepare_within_budget(ts)
    with pytest.raises(ValueError):
        ts.add("c")


def test_nodes_can_be_any_hashable_type():
    ts = TopologicalSorter()
    ts.add((1, "x"), frozenset({"p"}))
    ts.prepare()
    assert ts.get_ready() == (frozenset({"p"}),)


@pytest.mark.parametrize("graph", VALID_GRAPHS.values(), ids=VALID_GRAPHS.keys())
def test_constructor_builds_graph_from_mapping(graph):
    ts = TopologicalSorter(graph)
    order = list(ts.static_order())
    assert_valid_topological_order(order, graph)


def test_constructor_accepts_set_predecessors():
    graph = {"c": {"a", "b"}, "a": set(), "b": set()}
    order = list(TopologicalSorter(graph).static_order())
    assert_valid_topological_order(order, graph)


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
        prepare_within_budget(ts)
    with pytest.raises(ValueError, match=r"cannot prepare\(\) more than once"):
        ts.prepare()


def test_prepare_acyclic_graph_does_not_raise():
    ts = TopologicalSorter(DIAMOND)
    prepare_within_budget(ts)  # must not raise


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


def test_done_root_never_returned_by_get_ready_raises():
    # A root has zero outstanding predecessors but has not been passed out yet.
    ts = TopologicalSorter({"a": []})
    ts.prepare()
    with pytest.raises(ValueError, match=r"was not passed out"):
        ts.done("a")
    # State must be intact: the root is still returned by get_ready()
    assert ts.get_ready() == ("a",)


def test_done_successor_released_but_not_returned_raises_and_leaves_state_intact():
    # b's predecessor count has reached zero, but b has not been passed out yet.
    ts = TopologicalSorter({"b": ["a"]})
    prepare_within_budget(ts)
    assert ts.get_ready() == ("a",)
    ts.done("a")
    with pytest.raises(ValueError, match=r"was not passed out"):
        ts.done("b")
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


def test_is_active_false_when_graph_finished():
    ts = TopologicalSorter(DIAMOND)
    ts.prepare()
    drain(ts)
    assert ts.is_active() is False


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
    while ts:
        batch = ts.get_ready()
        seen.extend(batch)
        ts.done(*batch)
    assert sorted(seen) == ["a", "b", "c", "d"]


# ---------------------------------------------------------------------------
# static_order()
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("graph", VALID_GRAPHS.values(), ids=VALID_GRAPHS.keys())
def test_static_order_is_topological(graph):
    order = list(TopologicalSorter(graph).static_order())
    assert_valid_topological_order(order, graph)


def test_static_order_yields_each_node_exactly_once():
    order = list(TopologicalSorter(DIAMOND).static_order())
    assert sorted(order) == ["a", "b", "c", "d"]


def test_static_order_on_chain_has_single_valid_order():
    graph = {"c": ["b"], "b": ["a"], "a": []}
    assert list(TopologicalSorter(graph).static_order()) == ["a", "b", "c"]


def test_static_order_is_lazy_and_does_not_raise_until_consumed():
    ts = TopologicalSorter({"a": ["b"], "b": ["a"]})
    gen = ts.static_order()  # no exception yet
    with pytest.raises(CycleError):
        list(gen)


def test_static_order_after_prepare_raises():
    ts = TopologicalSorter({"a": []})
    ts.prepare()
    with pytest.raises(ValueError, match=r"cannot prepare\(\) more than once"):
        list(ts.static_order())


def test_static_order_twice_on_same_instance_raises():
    ts = TopologicalSorter({"a": []})
    assert list(ts.static_order()) == ["a"]
    with pytest.raises(ValueError, match=r"cannot prepare\(\) more than once"):
        list(ts.static_order())


def test_static_order_on_empty_graph_yields_nothing():
    assert list(TopologicalSorter().static_order()) == []


def test_drain_and_static_order_both_produce_valid_orders():
    ts = TopologicalSorter(DIAMOND)
    prepare_within_budget(ts)
    manual = drain(ts)
    assert_valid_topological_order(manual, DIAMOND)
    assert_valid_topological_order(list(TopologicalSorter(DIAMOND).static_order()), DIAMOND)


# ---------------------------------------------------------------------------
# Cycle detection
# ---------------------------------------------------------------------------

def test_self_loop_is_cycle():
    graph = {"a": ["a"]}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError) as excinfo:
        prepare_within_budget(ts)
    cycle = excinfo.value.args[1]
    assert_cycle_is_valid(cycle, graph)
    assert cycle == ["a", "a"]


def test_two_node_cycle_is_reported():
    graph = {"a": ["b"], "b": ["a"]}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError) as excinfo:
        prepare_within_budget(ts)
    cycle = excinfo.value.args[1]
    assert_cycle_is_valid(cycle, graph)
    assert set(cycle) == {"a", "b"}


def test_three_node_cycle_is_reported():
    graph = {"a": ["c"], "b": ["a"], "c": ["b"]}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError) as excinfo:
        prepare_within_budget(ts)
    cycle = excinfo.value.args[1]
    assert_cycle_is_valid(cycle, graph)
    assert set(cycle) == {"a", "b", "c"}


def test_cycle_error_message_and_args():
    ts = TopologicalSorter({"a": ["b"], "b": ["a"]})
    with pytest.raises(CycleError) as excinfo:
        prepare_within_budget(ts)
    assert excinfo.value.args[0] == "nodes are in a cycle"
    assert isinstance(excinfo.value.args[1], list)


def test_cycle_behind_acyclic_prefix_is_detected():
    graph = {"y": ["x"], "x": [], "c": ["d"], "d": ["c"]}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError) as excinfo:
        prepare_within_budget(ts)
    assert_cycle_is_valid(excinfo.value.args[1], graph)


def test_cycle_in_disconnected_component_is_detected():
    graph = {"a": [], "b": ["a"], "x": ["y"], "y": ["z"], "z": ["x"]}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError) as excinfo:
        prepare_within_budget(ts)
    assert_cycle_is_valid(excinfo.value.args[1], graph)


def test_cycle_found_after_finished_dead_end_sibling_is_detected():
    # r's first successor x is a dead end; the cycle p<->q is reachable only
    # through r's second successor y. The search must resume r's iteration
    # after x finishes, otherwise the cycle is missed.
    graph = {"r": [], "x": ["r"], "y": ["r"], "p": ["y", "q"], "q": ["p"]}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError) as excinfo:
        prepare_within_budget(ts)
    assert_cycle_is_valid(excinfo.value.args[1], graph)


def test_cycle_detection_on_dag_with_many_shared_paths_is_linear():
    # The number of root-to-leaf paths is 2**depth; cycle search must visit
    # each node once rather than once per path.
    depth = 30
    graph = {("L", 0, "a"): [], ("L", 0, "b"): []}
    for i in range(1, depth + 1):
        for side in "ab":
            graph[("L", i, side)] = [("L", i - 1, "a"), ("L", i - 1, "b")]
    ts = TopologicalSorter(graph)
    prepare_within_budget(ts)
    order = drain(ts)
    assert_valid_topological_order(order, graph)


def test_cycle_does_not_block_independent_nodes():
    graph = {"a": ["b"], "b": ["a"], "free": []}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError):
        prepare_within_budget(ts)
    assert ts.get_ready() == ("free",)
    ts.done("free")
    assert ts.is_active() is False


def test_partial_progress_before_cycle_is_available():
    graph = {"y": ["x"], "c": ["d"], "d": ["c"]}
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError):
        prepare_within_budget(ts)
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
        prepare_within_budget(ts)
    assert ts.get_ready() == ()
    assert ts.is_active() is False
    assert bool(ts) is False


def test_static_order_raises_cycle_error_for_cyclic_graph():
    ts = TopologicalSorter({"a": ["b"], "b": ["a"], "ok": []})
    with pytest.raises(CycleError):
        list(ts.static_order())


def test_long_chain_with_cycle_at_end_is_detected():
    n = 1000
    graph = {i: [i - 1] for i in range(1, n)}
    graph[0] = [n - 1]
    ts = TopologicalSorter(graph)
    with pytest.raises(CycleError) as excinfo:
        prepare_within_budget(ts)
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
    assert list(ts.static_order()) == list(range(n))


def test_wide_graph_all_roots_ready_at_once():
    n = 1000
    ts = TopologicalSorter({i: [] for i in range(n)})
    ts.prepare()
    batch = ts.get_ready()
    assert sorted(batch) == list(range(n))
    ts.done(*batch)
    assert ts.is_active() is False
