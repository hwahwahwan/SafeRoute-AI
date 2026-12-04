import random
import networkx as nx
import pytest
from src.graph.astar import find_route


def test_baseline_shortest_path(graph):
    nodes = list(graph.nodes)
    for source, target in [(nodes[100], nodes[900]), (nodes[2000], nodes[5000]), (nodes[7000], nodes[10000])]:
        result = find_route(graph, source, target, 0)
        expected = nx.shortest_path_length(graph, source, target, weight='length')
        assert result.length_m == pytest.approx(expected)


def test_risk_nonincreasing(graph):
    rng = random.Random(42)
    nodes = list(graph.nodes)
    pairs = [tuple(rng.sample(nodes, 2)) for _ in range(5)]
    base = [find_route(graph, a, b, 0).risk_exposure for a, b in pairs]
    weighted = [find_route(graph, a, b, 5).risk_exposure for a, b in pairs]
    assert sum(weighted) <= sum(base) + 1e-8
