from unittest.mock import patch

from fastapi.testclient import TestClient
from src.api.main import app


def test_api(graph, inside_nodes):
    # 경계 안쪽 노드로만 골라야 서비스범위 검증(폴리곤+도로망)을 안정적으로 통과한다.
    a, b = graph.nodes[inside_nodes[0]], graph.nodes[inside_nodes[-1]]
    with TestClient(app) as client:
        response = client.post('/route', json={'origin': {'lat': a['y'], 'lon': a['x']}, 'destination': {'lat': b['y'], 'lon': b['x']}})
        assert response.status_code == 200, response.text
        data = response.json()
        for key in ('baseline', 'risk_weighted'):
            assert set(('coords', 'length_m', 'risk_exposure', 'heuristic_calls', 'elapsed_ms', 'lam', 'duration_min')) <= data[key].keys()
        assert set(('risk_reduction_rate', 'extra_distance_m', 'same_route', 'notice')) <= data.keys()
        assert '실제 안전을 보장하지 않는다' in data['notice']
        # (0, 0)은 동대문구 경계·도로망 밖 — 서비스범위 검증에서 400이어야 한다.
        assert client.post('/route', json={'origin': {'lat': 0, 'lon': 0}, 'destination': {'lat': b['y'], 'lon': b['x']}}).status_code == 400
        assert client.get('/accidents').status_code == 200
        assert client.get('/accidents').json()['type'] == 'FeatureCollection'
        assert client.get('/network/info').status_code == 200

        area = client.get('/service-area')
        assert area.status_code == 200
        assert area.json()['properties']['sggnm'] == '동대문구'


def test_places_search(graph):
    fake_documents = [{
        'id': '111', 'place_name': '경동시장', 'address_name': '서울 동대문구 제기동 849',
        'road_address_name': '', 'x': '127.0394', 'y': '37.5790', 'category_name': '시장',
    }]
    with patch('src.api.main.search_keyword', return_value=fake_documents):
        with TestClient(app) as client:
            response = client.get('/places/search', params={'query': '경동시장'})
            assert response.status_code == 200, response.text
            results = response.json()['results']
            assert results[0]['name'] == '경동시장'
            assert results[0]['in_service_area'] is True

            assert client.get('/places/search', params={'query': ''}).status_code == 400


def test_places_search_out_of_service_area(graph):
    fake_documents = [{
        'id': '222', 'place_name': '강남역', 'address_name': '서울 강남구 역삼동',
        'road_address_name': '', 'x': '127.0276', 'y': '37.4979', 'category_name': '지하철역',
    }]
    with patch('src.api.main.search_keyword', return_value=fake_documents):
        with TestClient(app) as client:
            results = client.get('/places/search', params={'query': '강남역'}).json()['results']
            assert results[0]['in_service_area'] is False


def test_places_search_kakao_error(graph):
    from src.data_sources.kakao_local import KakaoLocalError
    with patch('src.api.main.search_keyword', side_effect=KakaoLocalError('카카오 API 인증에 실패했습니다.')):
        with TestClient(app) as client:
            response = client.get('/places/search', params={'query': '아무거나'})
            assert response.status_code == 502
