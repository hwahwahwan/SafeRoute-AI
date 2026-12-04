"""Cache the Dongdaemun pedestrian network and accident hazards."""
import json
import pickle
from pathlib import Path

from src.common.geo import EquirectProjector
from src.graph.network import load_network
from src.graph.risk import PEDESTRIAN_TYPES, compute_edge_risk, load_hazards, severity_score

ROOT = Path(__file__).resolve().parents[1]
GRAPH_CACHE = ROOT / 'data/processed/dongdaemun_risk_graph.pickle'
HAZARD_CACHE = ROOT / 'data/processed/hazards.json'
RAW_GRAPH = ROOT / 'data/raw/osm/dongdaemun.graphml'
RAW_HAZARDS = ROOT / 'data/raw/taas_standard/전국교통사고다발지역표준데이터.json'


def preprocess():
    graph = load_network(RAW_GRAPH)
    with RAW_HAZARDS.open(encoding='utf-8') as f:
        rows = json.load(f)
    lons = [data['x'] for _, data in graph.nodes(data=True)]
    lats = [data['y'] for _, data in graph.nodes(data=True)]
    projector = EquirectProjector(sum(lons) / len(lons), sum(lats) / len(lats))
    hazards = load_hazards(rows, '동대문구', projector)
    compute_edge_risk(graph, hazards, projector)
    features = [
        {'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [float(row['LONGITUDE']), float(row['LATITUDE'])]},
         'properties': {'severity': severity_score(row), 'year': int(row['ACDNT_YEAR']), 'accident_type': row['ACDNT_TYPE_SE']}}
        for row in rows if '동대문구' in row.get('CTPRVN_SIGNGU_NM', '') and row.get('ACDNT_TYPE_SE') in PEDESTRIAN_TYPES
    ]
    GRAPH_CACHE.parent.mkdir(parents=True, exist_ok=True)
    with GRAPH_CACHE.open('wb') as f:
        pickle.dump(graph, f, protocol=pickle.HIGHEST_PROTOCOL)
    with HAZARD_CACHE.open('w', encoding='utf-8') as f:
        json.dump({'type': 'FeatureCollection', 'features': features}, f, ensure_ascii=False)
    print(f'Cached {graph.number_of_nodes()} nodes, {graph.number_of_edges()} edges, {len(features)} hazards')


if __name__ == '__main__':
    preprocess()
