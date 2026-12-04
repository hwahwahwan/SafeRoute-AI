from fastapi.testclient import TestClient
from src.api.main import app


def test_api(graph):
    nodes = list(graph.nodes)
    a, b = graph.nodes[nodes[100]], graph.nodes[nodes[2000]]
    with TestClient(app) as client:
        response = client.post('/route', json={'origin': {'lat': a['y'], 'lon': a['x']}, 'destination': {'lat': b['y'], 'lon': b['x']}})
        assert response.status_code == 200, response.text
        data = response.json()
        for key in ('baseline', 'risk_weighted'):
            assert set(('coords', 'length_m', 'risk_exposure', 'nodes_expanded', 'elapsed_ms')) <= data[key].keys()
        assert '실제 안전을 보장하지 않는다' in data['notice']
        assert client.post('/route', json={'origin': {'lat': 0, 'lon': 0}, 'destination': {'lat': b['y'], 'lon': b['x']}}).status_code == 400
        assert client.get('/accidents').status_code == 200
        assert client.get('/accidents').json()['type'] == 'FeatureCollection'
        assert client.get('/network/info').status_code == 200
