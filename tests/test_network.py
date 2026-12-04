import networkx as nx


def test_graph_structure(graph):
    assert isinstance(graph, nx.DiGraph)
    assert not isinstance(graph, nx.MultiDiGraph)
    assert graph.number_of_nodes() > 0
    assert graph.number_of_edges() > 0
    assert all(d['length'] > 0 for _, _, d in graph.edges(data=True))
    assert len(set(graph.edges())) == graph.number_of_edges()
