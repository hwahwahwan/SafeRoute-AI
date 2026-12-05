from src.graph.service_area import validate_point


def test_inside_boundary_and_road_connected(graph, boundary, inside_nodes):
    node = graph.nodes[inside_nodes[0]]
    check = validate_point(graph, boundary, node['x'], node['y'])
    assert check.in_boundary is True
    assert check.road_connected is True
    assert check.ok is True


def test_outside_boundary_rejected(graph, boundary):
    # 강남역 인근 — 동대문구 경계·도로망 모두 밖.
    check = validate_point(graph, boundary, 127.0276, 37.4979)
    assert check.in_boundary is False
    assert check.ok is False


def test_far_from_road_rejected_even_inside_boundary(graph, boundary):
    # 경계 안이지만 실제 도로망에서 비정상적으로 먼 가상의 지점은 거부되어야 한다.
    node = graph.nodes[next(iter(graph.nodes))]
    check = validate_point(graph, boundary, node['x'], node['y'], max_road_distance_m=-1.0)
    assert check.road_connected is False
    assert check.ok is False
