import json
from scripts.preprocess_dongdaemun import HAZARD_CACHE
from src.graph.risk import severity_score


def test_severity_formula():
    assert severity_score({'DEATH_CO': '1', 'SWPSN_CO': '1', 'SINJPSN_CO': '1', 'INJPSN_CO': '1'}) == 14.5
    assert severity_score({}) == 0


def test_near_and_far_risk(graph):
    with HAZARD_CACHE.open(encoding='utf-8') as f:
        lon, lat = json.load(f)['features'][0]['geometry']['coordinates']
    nearby = [(u, v, d) for u, v, d in graph.edges(data=True)
              if abs(graph.nodes[u]['x'] - lon) < 0.003 and abs(graph.nodes[u]['y'] - lat) < 0.003]
    assert nearby and any(d['risk_norm'] > 0 for _, _, d in nearby)
    assert any(d['risk_norm'] == 0 for _, _, d in graph.edges(data=True))
