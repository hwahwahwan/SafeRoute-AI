import pickle
import pytest
from scripts.preprocess_dongdaemun import GRAPH_CACHE
from src.data_sources.admin_boundary import load_boundary_geometry


@pytest.fixture(scope='session')
def graph():
    with GRAPH_CACHE.open('rb') as f:
        return pickle.load(f)


@pytest.fixture(scope='session')
def boundary():
    return load_boundary_geometry()


@pytest.fixture(scope='session')
def inside_nodes(graph, boundary):
    """행정경계(동대문구) 안쪽에 실제로 있는 노드만 골라 둔다.

    OSM 수집은 bbox 기준이라 그래프에 인접 구 노드가 일부 섞여 있을 수 있어, 테스트에서
    임의 인덱스를 쓰면 우연히 경계 밖 노드가 걸려 서비스범위 검증에 실패할 수 있다.
    """
    from shapely.geometry import Point
    return [n for n, data in graph.nodes(data=True) if boundary.contains(Point(data['x'], data['y']))]
