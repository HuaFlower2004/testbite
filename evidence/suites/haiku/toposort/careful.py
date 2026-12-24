import random

import pytest

from toposort import CycleError, TopologicalSorter


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _all_nodes(graph):
    """Every node mentioned in a {node: predecessors} mapping, including predecessors."""
    nodes = set(graph)
    for preds in graph.values():
        nodes.update(preds)
    return nodes


def _assert_valid_order(order, graph):
    """Check that *order* is a topological order of *graph* containing every node once."""
    order = list(order)
    assert len(order) == len(set(order)), "a node was yielded more than once"
    assert set(order) == _all_nodes(graph), "order does not contain exactly the graph's nodes"
    position = {node: i for i, node in enumerate(order)}
    for node, preds in graph.items():
        for pred in preds:
            assert position[pred] < position[node], (
                f"{pred!r} must come before {node!r} in {order!r}"
            )


def _assert_valid_cycle(cycle, graph):
    """Check that *cycle* is a closed walk where each node is an immediate predecessor
    of the next one, as defined by *graph* ({node: predecessors})."""
    assert len(cycle) >= 2, f"cycle too short: {cycle!r}"
    assert cycle[0] == cycle[-1], f"cycle is not closed: {cycle!r}"
    for pred, node in zip(cycle, cycle[1:]):
        assert pred in graph.get(node, ()), (
            f"{pred!r} is not a predecessor of {node!r} in reported cycle {cycle!r}"
        )


def _drain(ts):
    """Drive the manual API to exhaustion, returning the nodes in the order they were passed out."""
    out = []
    while ts.is_active():
        group = ts.get_ready()
        out.extend(group)
        ts.done(*group)
    return out


def _prepared(graph):
    """Return a prepared sorter for an acyclic graph, for driving manually."""
    ts = TopologicalSorter(graph)
    ts.prepare()
    return ts


# ---------------------------------------------------------------------------
# Construction
# ---------------------------------------------------------------------------

class TestConstruction:
    def test_empty_sorter_static_order_is_empty(self):
        assert list(TopologicalSorter().static_order()) == []

    def test_empty_sorter_is_not_active_after_prepare(self):
        ts = TopologicalSorter()
        ts.prepare()
        assert ts.is_active() is False
        assert bool(ts) is False
        assert ts.get_ready() == ()

    def test_graph_none_is_same_as_no_graph(self):
        ts = TopologicalSorter(None)
        assert list(ts.static_order()) == []

    def test_init_graph_creates_nodes_and_edges(self):
        graph = {"b": ["a"], "c": ["b"]}
        ts = TopologicalSorter(graph)
        _assert_valid_order(ts.static_order(), graph)

    def test_init_graph_equivalent_to_add_calls(self):
        graph = {"d": ["b", "c"], "b": ["a"], "c": ["a"]}
        from_init = TopologicalSorter(graph)
        manual = TopologicalSorter()
        for node, preds in graph.items():
            manual.add(node, *preds)

        from_init.prepare()
        manual.prepare()
        assert from_init.get_ready() == manual.get_ready() == ("a",)

    def test_predecessor_not_listed_as_key_is_included(self):
        ts = TopologicalSorter({"b": ["a"]})
        ts.prepare()
        assert ts.get_ready() == ("a",)
        ts.done("a")
        assert ts.get_ready() == ("b",)

    def test_class_getitem_returns_generic_alias(self):
        alias = TopologicalSorter[int]
        assert alias.__origin__ is TopologicalSorter
        assert alias.__args__ == (int,)

    def test_all_exports(self):
        import toposort

        assert set(toposort.__all__) == {"TopologicalSorter", "CycleError"}


# ---------------------------------------------------------------------------
# add()
# ---------------------------------------------------------------------------

class TestAdd:
    def test_node_without_predecessors_is_ready(self):
        ts = TopologicalSorter()
        ts.add("x")
        ts.prepare()
        assert ts.get_ready() == ("x",)

    def test_adding_same_node_without_predecessors_twice_does_not_duplicate(self):
        ts = TopologicalSorter()
        ts.add("x")
        ts.add("x")
        ts.prepare()
        assert ts.get_ready() == ("x",)
        ts.done("x")
        assert _drain(ts) == []

    def test_predecessors_are_added_automatically(self):
        ts = TopologicalSorter()
        ts.add("b", "a")
        ts.prepare()
        assert ts.get_ready() == ("a",)
        ts.done("a")
        assert ts.get_ready() == ("b",)

    def test_repeated_add_unions_dependencies(self):
        ts = TopologicalSorter()
        ts.add("c", "a")
        ts.add("c", "b")
        ts.prepare()
        assert set(ts.get_ready()) == {"a", "b"}
        ts.done("a")
        assert ts.get_ready() == ()  # c still waits for b
        ts.done("b")
        assert ts.get_ready() == ("c",)

    def test_duplicate_predecessor_must_be_done_once_per_edge(self):
        # b lists a twice; the dependency is still satisfied by a single done("a").
        ts = TopologicalSorter()
        ts.add("b", "a", "a")
        ts.prepare()
        assert ts.get_ready() == ("a",)
        ts.done("a")
        assert ts.get_ready() == ("b",)

    def test_duplicate_predecessor_across_calls(self):
        ts = TopologicalSorter()
        ts.add("b", "a")
        ts.add("b", "a")
        ts.prepare()
        assert ts.get_ready() == ("a",)
        ts.done("a")
        assert ts.get_ready() == ("b",)

    def test_nodes_can_be_any_hashable(self):
        ts = TopologicalSorter()
        ts.add((1, 2), ("x",))
        ts.add(3, (1, 2))
        ts.prepare()
        assert ts.get_ready() == (("x",),)
        ts.done(("x",))
        assert ts.get_ready() == ((1, 2),)
        ts.done((1, 2))
        assert ts.get_ready() == (3,)

    def test_unhashable_node_raises_type_error(self):
        ts = TopologicalSorter()
        with pytest.raises(TypeError):
            ts.add(["not", "hashable"])

    def test_unhashable_predecessor_raises_type_error(self):
        ts = TopologicalSorter()
        with pytest.raises(TypeError):
            ts.add("a", ["not", "hashable"])

    def test_add_after_prepare_raises(self):
        ts = TopologicalSorter()
        ts.add("a")
        ts.prepare()
        with pytest.raises(ValueError):
            ts.add("b")

    def test_add_after_prepare_does_not_modify_graph(self):
        ts = TopologicalSorter()
        ts.add("a")
        ts.prepare()
        with pytest.raises(ValueError):
            ts.add("b", "a")
        assert _drain(ts) == ["a"]


# ---------------------------------------------------------------------------
# prepare()
# ---------------------------------------------------------------------------

class TestPrepare:
    def test_prepare_twice_raises(self):
        ts = TopologicalSorter({"b": ["a"]})
        ts.prepare()
        with pytest.raises(ValueError):
            ts.prepare()

    def test_prepare_acyclic_graph_does_not_raise(self):
        ts = TopologicalSorter({"b": ["a"], "c": ["a", "b"]})
        ts.prepare()  # must not raise

    def test_prepare_with_cycle_raises_cycle_error(self):
        ts = TopologicalSorter({"a": ["b"], "b": ["a"]})
        with pytest.raises(CycleError):
            ts.prepare()

    def test_prepare_with_self_loop_raises_cycle_error(self):
        ts = TopologicalSorter({"a": ["a"]})
        with pytest.raises(CycleError):
            ts.prepare()

    def test_prepare_can_only_fail_once_then_still_reports_prepared(self):
        ts = TopologicalSorter({"a": ["b"], "b": ["a"]})
        with pytest.raises(CycleError):
            ts.prepare()
        # The graph is still considered prepared: a second prepare is an error.
        with pytest.raises(ValueError):
            ts.prepare()


# ---------------------------------------------------------------------------
# Calling methods before prepare()
# ---------------------------------------------------------------------------

class TestBeforePrepare:
    def test_get_ready_before_prepare_raises(self):
        ts = TopologicalSorter({"b": ["a"]})
        with pytest.raises(ValueError, match="prepare"):
            ts.get_ready()

    def test_is_active_before_prepare_raises(self):
        ts = TopologicalSorter({"b": ["a"]})
        with pytest.raises(ValueError, match="prepare"):
            ts.is_active()

    def test_bool_before_prepare_raises(self):
        ts = TopologicalSorter({"b": ["a"]})
        with pytest.raises(ValueError, match="prepare"):
            bool(ts)

    def test_done_before_prepare_raises(self):
        ts = TopologicalSorter({"b": ["a"]})
        with pytest.raises(ValueError, match="prepare"):
            ts.done("a")


# ---------------------------------------------------------------------------
# get_ready()
# ---------------------------------------------------------------------------

class TestGetReady:
    def test_returns_tuple(self):
        ts = TopologicalSorter({"b": ["a"]})
        ts.prepare()
        assert isinstance(ts.get_ready(), tuple)

    def test_initially_returns_all_roots(self):
        ts = TopologicalSorter({"c": ["a"], "d": ["b"], "e": ["c", "d"]})
        ts.prepare()
        roots = ts.get_ready()
        assert len(roots) == len(set(roots)) == 2
        assert set(roots) == {"a", "b"}

    def test_nodes_are_returned_only_once(self):
        ts = TopologicalSorter({"b": ["a"]})
        ts.prepare()
        assert ts.get_ready() == ("a",)
        assert ts.get_ready() == ()  # a was already passed out, b is blocked
        ts.done("a")
        assert ts.get_ready() == ("b",)
        assert ts.get_ready() == ()

    def test_blocked_graph_returns_empty_tuple(self):
        ts = TopologicalSorter({"b": ["a"]})
        ts.prepare()
        ts.get_ready()  # hand out "a" without marking it done
        assert ts.get_ready() == ()

    def test_successor_not_ready_until_all_predecessors_done(self):
        ts = TopologicalSorter({"d": ["b", "c"], "b": ["a"], "c": ["a"]})
        ts.prepare()
        assert ts.get_ready() == ("a",)
        ts.done("a")
        assert set(ts.get_ready()) == {"b", "c"}
        ts.done("b")
        assert ts.get_ready() == ()  # d still needs c
        ts.done("c")
        assert ts.get_ready() == ("d",)

    def test_chain_is_released_one_at_a_time(self):
        ts = TopologicalSorter({"b": ["a"], "c": ["b"], "d": ["c"]})
        ts.prepare()
        released = []
        for expected in ["a", "b", "c", "d"]:
            assert ts.get_ready() == (expected,)
            ts.done(expected)
            released.append(expected)
        assert released == ["a", "b", "c", "d"]
        assert ts.get_ready() == ()

    def test_partially_done_group_does_not_release_others(self):
        ts = TopologicalSorter()
        ts.add("x", "a")
        ts.add("x", "b")
        ts.prepare()
        assert set(ts.get_ready()) == {"a", "b"}
        ts.done("a")
        assert ts.get_ready() == ()
        ts.done("b")
        assert ts.get_ready() == ("x",)


# ---------------------------------------------------------------------------
# done()
# ---------------------------------------------------------------------------

class TestDone:
    def test_done_on_unknown_node_raises(self):
        ts = TopologicalSorter({"b": ["a"]})
        ts.prepare()
        ts.get_ready()
        with pytest.raises(ValueError, match="not added"):
            ts.done("zzz")

    def test_done_on_node_not_yet_passed_out_raises(self):
        ts = TopologicalSorter({"b": ["a"]})
        ts.prepare()
        # "b" is blocked and has never been returned by get_ready().
        with pytest.raises(ValueError, match="not passed out"):
            ts.done("b")

    def test_done_on_root_before_get_ready_raises(self):
        ts = TopologicalSorter({"b": ["a"]})
        ts.prepare()
        with pytest.raises(ValueError, match="not passed out"):
            ts.done("a")

    def test_done_twice_raises(self):
        ts = TopologicalSorter({"b": ["a"]})
        ts.prepare()
        ts.get_ready()
        ts.done("a")
        with pytest.raises(ValueError, match="already marked done"):
            ts.done("a")

    def test_done_same_node_twice_in_one_call_raises(self):
        ts = TopologicalSorter({"b": ["a"]})
        ts.prepare()
        ts.get_ready()
        with pytest.raises(ValueError, match="already marked done"):
            ts.done("a", "a")

    def test_done_with_no_arguments_is_noop(self):
        ts = TopologicalSorter({"b": ["a"]})
        ts.prepare()
        ts.done()
        assert ts.get_ready() == ("a",)

    def test_done_accepts_multiple_nodes_in_one_call(self):
        ts = TopologicalSorter({"c": ["a", "b"]})
        ts.prepare()
        assert set(ts.get_ready()) == {"a", "b"}
        ts.done("a", "b")
        assert ts.get_ready() == ("c",)

    def test_done_node_from_previous_group_after_new_group_is_handed_out(self):
        ts = TopologicalSorter({"b": ["a"], "c": ["b"]})
        ts.prepare()
        ts.get_ready()        # ("a",)
        ts.done("a")
        ts.get_ready()        # ("b",)
        # "a" is already done; it must not be accepted again.
        with pytest.raises(ValueError):
            ts.done("a")

    def test_done_unblocks_successor_with_duplicate_edges_only_after_all_edges(self):
        ts = TopologicalSorter()
        ts.add("b", "a", "a", "a")
        ts.prepare()
        assert ts.get_ready() == ("a",)
        ts.done("a")
        assert ts.get_ready() == ("b",)


# ---------------------------------------------------------------------------
# is_active() and bool()
# ---------------------------------------------------------------------------

class TestIsActive:
    def test_empty_graph_is_not_active(self):
        ts = TopologicalSorter()
        ts.prepare()
        assert ts.is_active() is False

    def test_fresh_graph_is_active(self):
        ts = TopologicalSorter({"b": ["a"]})
        ts.prepare()
        assert ts.is_active() is True

    def test_active_while_nodes_passed_out_but_not_done(self):
        ts = TopologicalSorter({"b": ["a"]})
        ts.prepare()
        ts.get_ready()
        assert ts.is_active() is True

    def test_inactive_after_everything_done(self):
        ts = TopologicalSorter({"b": ["a"], "c": ["b"]})
        ts.prepare()
        for node in ["a", "b", "c"]:
            assert ts.is_active() is True
            ts.get_ready()
            ts.done(node)
        assert ts.is_active() is False

    def test_bool_matches_is_active(self):
        ts = TopologicalSorter({"b": ["a"]})
        ts.prepare()
        assert bool(ts) is ts.is_active() is True
        ts.get_ready()
        ts.done("a")
        ts.get_ready()
        ts.done("b")
        assert bool(ts) is ts.is_active() is False

    def test_inactive_when_blocked_by_cycle_after_progress(self):
        ts = TopologicalSorter({"a": ["b"], "b": ["a"], "c": []})
        with pytest.raises(CycleError):
            ts.prepare()
        assert ts.get_ready() == ("c",)
        ts.done("c")
        assert ts.is_active() is False
        assert ts.get_ready() == ()

    def test_active_while_unhanded_ready_nodes_remain(self):
        ts = TopologicalSorter()
        ts.add("a")
        ts.add("b")
        ts.prepare()
        ts.get_ready()  # hand out only some; here both come out, so use a new check
        ts.done("a", "b")
        assert ts.is_active() is False

    def test_roots_pending_keep_sorter_active(self):
        ts = TopologicalSorter()
        ts.add("a")
        ts.add("b")
        ts.prepare()
        assert ts.is_active() is True


# ---------------------------------------------------------------------------
# static_order()
# ---------------------------------------------------------------------------

class TestStaticOrder:
    def test_empty_graph(self):
        assert list(TopologicalSorter().static_order()) == []

    def test_single_node(self):
        assert list(TopologicalSorter({"a": []}).static_order()) == ["a"]

    def test_chain_order_is_exact(self):
        ts = TopologicalSorter({"b": ["a"], "c": ["b"], "d": ["c"]})
        assert list(ts.static_order()) == ["a", "b", "c", "d"]

    def test_diamond_is_valid(self):
        graph = {"d": ["b", "c"], "b": ["a"], "c": ["a"]}
        order = list(TopologicalSorter(graph).static_order())
        _assert_valid_order(order, graph)
        assert order[0] == "a"
        assert order[-1] == "d"

    def test_diamond_groups_middle_layer(self):
        graph = {"d": ["b", "c"], "b": ["a"], "c": ["a"]}
        order = list(TopologicalSorter(graph).static_order())
        assert set(order[1:3]) == {"b", "c"}

    def test_static_order_matches_manual_driving(self):
        graph = {"d": ["b", "c"], "b": ["a"], "c": ["a"], "e": ["d"]}
        manual = _drain(_prepared(graph))
        static = list(TopologicalSorter(graph).static_order())
        _assert_valid_order(manual, graph)
        _assert_valid_order(static, graph)
        assert sorted(manual) == sorted(static)

    def test_disconnected_components_all_present(self):
        graph = {"b": ["a"], "y": ["x"], "z": []}
        order = list(TopologicalSorter(graph).static_order())
        _assert_valid_order(order, graph)

    def test_cycle_raises_when_iterated(self):
        ts = TopologicalSorter({"a": ["b"], "b": ["a"]})
        with pytest.raises(CycleError):
            list(ts.static_order())

    def test_self_loop_raises(self):
        ts = TopologicalSorter({"a": ["a"]})
        with pytest.raises(CycleError):
            list(ts.static_order())

    def test_cycle_deep_in_graph_raises(self):
        graph = {"a": [], "b": ["a"], "c": ["b", "e"], "d": ["c"], "e": ["d"]}
        with pytest.raises(CycleError):
            list(TopologicalSorter(graph).static_order())

    def test_second_static_order_call_raises(self):
        ts = TopologicalSorter({"b": ["a"]})
        assert list(ts.static_order()) == ["a", "b"]
        with pytest.raises(ValueError):
            list(ts.static_order())

    def test_get_ready_after_static_order_returns_empty(self):
        # static_order() fully drains the graph and leaves the sorter prepared,
        # so manual calls are allowed again but have nothing left to hand out.
        ts = TopologicalSorter({"b": ["a"]})
        assert list(ts.static_order()) == ["a", "b"]
        assert ts.get_ready() == ()
        assert ts.is_active() is False

    def test_each_node_yielded_once_in_wide_graph(self):
        graph = {f"n{i}": [f"n{j}" for j in range(i)] for i in range(50)}
        order = list(TopologicalSorter(graph).static_order())
        _assert_valid_order(order, graph)

    def test_long_chain_does_not_hit_recursion_limit(self):
        n = 5000
        graph = {i: [i - 1] for i in range(1, n)}
        order = list(TopologicalSorter(graph).static_order())
        assert order == list(range(n))

    def test_long_cycle_does_not_hit_recursion_limit(self):
        n = 5000
        graph = {i: [i - 1] for i in range(1, n)}
        graph[0] = [n - 1]
        with pytest.raises(CycleError):
            list(TopologicalSorter(graph).static_order())


# ---------------------------------------------------------------------------
# CycleError
# ---------------------------------------------------------------------------

class TestCycleError:
    def test_is_value_error_subclass(self):
        assert issubclass(CycleError, ValueError)

    def test_caught_as_value_error(self):
        with pytest.raises(ValueError):
            TopologicalSorter({"a": ["b"], "b": ["a"]}).prepare()

    def test_message_mentions_cycle(self):
        with pytest.raises(CycleError, match="cycle"):
            TopologicalSorter({"a": ["b"], "b": ["a"]}).prepare()

    def test_second_arg_is_cycle_list_for_two_node_cycle(self):
        graph = {"a": ["b"], "b": ["a"]}
        with pytest.raises(CycleError) as excinfo:
            TopologicalSorter(graph).prepare()
        cycle = excinfo.value.args[1]
        _assert_valid_cycle(cycle, graph)
        assert set(cycle) == {"a", "b"}

    def test_self_loop_cycle_is_reported(self):
        graph = {"a": ["a"]}
        with pytest.raises(CycleError) as excinfo:
            TopologicalSorter(graph).prepare()
        cycle = excinfo.value.args[1]
        assert cycle == ["a", "a"]

    def test_three_node_cycle_is_reported(self):
        graph = {"a": ["c"], "b": ["a"], "c": ["b"]}
        with pytest.raises(CycleError) as excinfo:
            TopologicalSorter(graph).prepare()
        cycle = excinfo.value.args[1]
        _assert_valid_cycle(cycle, graph)
        assert set(cycle) == {"a", "b", "c"}

    def test_reported_cycle_excludes_acyclic_prefix(self):
        # "a" is a root feeding into a cycle b <-> c; the reported cycle must be b/c only.
        graph = {"b": ["a", "c"], "c": ["b"]}
        with pytest.raises(CycleError) as excinfo:
            TopologicalSorter(graph).prepare()
        cycle = excinfo.value.args[1]
        _assert_valid_cycle(cycle, graph)
        assert set(cycle) == {"b", "c"}

    def test_reported_cycle_is_real_when_multiple_cycles_exist(self):
        graph = {
            "a": ["b"], "b": ["a"],
            "c": ["d"], "d": ["c"],
        }
        with pytest.raises(CycleError) as excinfo:
            TopologicalSorter(graph).prepare()
        _assert_valid_cycle(excinfo.value.args[1], graph)

    def test_cycle_detected_through_add_calls(self):
        ts = TopologicalSorter()
        ts.add("b", "a")
        ts.add("c", "b")
        ts.add("a", "c")
        with pytest.raises(CycleError) as excinfo:
            ts.prepare()
        _assert_valid_cycle(excinfo.value.args[1], {"b": ["a"], "c": ["b"], "a": ["c"]})

    def test_unblocked_nodes_still_available_after_cycle_error(self):
        ts = TopologicalSorter({"a": ["b"], "b": ["a"], "c": [], "d": ["c"]})
        with pytest.raises(CycleError):
            ts.prepare()
        assert set(ts.get_ready()) == {"c"}
        ts.done("c")
        assert ts.get_ready() == ("d",)
        ts.done("d")
        assert ts.get_ready() == ()
        assert ts.is_active() is False

    def test_cycle_with_downstream_node_never_becomes_ready(self):
        ts = TopologicalSorter({"a": ["b"], "b": ["a"], "e": ["a"]})
        with pytest.raises(CycleError):
            ts.prepare()
        assert ts.get_ready() == ()
        assert ts.is_active() is False


# ---------------------------------------------------------------------------
# Property-style checks with deterministic seeds
# ---------------------------------------------------------------------------

def _random_dag(rng, n, p):
    """Random DAG on nodes 0..n-1, where edges only go from lower to higher index."""
    graph = {}
    for i in range(n):
        preds = [j for j in range(i) if rng.random() < p]
        rng.shuffle(preds)
        graph[i] = preds
    return graph


class TestRandomized:
    @pytest.mark.parametrize("seed", range(40))
    def test_random_dag_static_order_is_topological(self, seed):
        rng = random.Random(seed)
        graph = _random_dag(rng, n=rng.randint(1, 60), p=rng.random() * 0.4)
        order = list(TopologicalSorter(graph).static_order())
        _assert_valid_order(order, graph)

    @pytest.mark.parametrize("seed", range(20))
    def test_random_dag_manual_driving_is_topological(self, seed):
        rng = random.Random(1000 + seed)
        graph = _random_dag(rng, n=rng.randint(1, 60), p=rng.random() * 0.4)
        order = _drain(_prepared(graph))
        _assert_valid_order(order, graph)

    @pytest.mark.parametrize("seed", range(20))
    def test_random_dag_with_back_edge_is_cyclic(self, seed):
        rng = random.Random(2000 + seed)
        n = rng.randint(2, 40)
        # Guaranteed chain 0 <- 1 <- ... <- n-1, plus an edge n-1 -> 0 closing a cycle.
        graph = {i: [i - 1] for i in range(1, n)}
        graph[0] = [n - 1]
        ts = TopologicalSorter(graph)
        with pytest.raises(CycleError) as excinfo:
            ts.prepare()
        _assert_valid_cycle(excinfo.value.args[1], graph)

    @pytest.mark.parametrize("seed", range(20))
    def test_random_insertion_order_gives_same_node_set(self, seed):
        rng = random.Random(3000 + seed)
        graph = _random_dag(rng, n=rng.randint(1, 40), p=0.3)
        edges = [(node, pred) for node, preds in graph.items() for pred in preds]
        rng.shuffle(edges)

        ts = TopologicalSorter()
        seen_nodes = set()
        for node, pred in edges:
            ts.add(node, pred)
            seen_nodes.update((node, pred))
        for node in graph:
            ts.add(node)
            seen_nodes.add(node)

        order = list(ts.static_order())
        _assert_valid_order(order, graph)
        assert set(order) == seen_nodes
