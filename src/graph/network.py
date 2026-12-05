"""보행자 도로망 그래프 로드 및 정규화.

pyrosm으로 받은 원본은 MultiDiGraph(평행 엣지 가능)다. A* 비용함수 설계를 단순하게 유지하기
위해(AGENTS.md "불필요한 복잡성 회피") 평행 엣지 중 더 짧은 쪽만 남겨 단순 DiGraph로 접는다 —
같은 두 교차점을 잇는 중복 구간은 드물고, 더 짧은 쪽을 쓰는 것은 경로탐색 관점에서 합리적인
단순화다.
"""
from __future__ import annotations

from pathlib import Path

import networkx as nx

from src.common.geo import haversine_m


def load_raw_graph(path: str | Path) -> nx.MultiDiGraph:
    return nx.read_graphml(path)


def to_simple_digraph(G: nx.MultiDiGraph) -> nx.DiGraph:
    """평행 엣지를 최단 길이 기준으로 접어 단순 DiGraph로 변환. length 결측치는 haversine으로 보정.

    A*의 하버사인 휴리스틱이 항상 허용적(admissible)이려면 모든 엣지의 length가 그 양 끝점의
    하버사인 거리 이상이어야 한다. 그런데 OSM 원본 length는 좌표·길이 정밀도 차이로 극히 일부
    엣지에서 하버사인 거리보다 최대 0.0015m 작게 기록되어 있다(실측 확인: 40,488개 엣지 중
    11,560개). 도로 형태를 반영한 OSM length를 버리고 전부 직선 하버사인으로 재계산하면 곡선
    구간의 실제 거리를 과소추정하게 되므로, 대신 "저장된 length와 하버사인 거리 중 더 큰 값"을
    쓰는 최소한의 보정으로 length ≥ 하버사인 거리를 항상 성립시킨다.
    """
    H = nx.DiGraph()
    for n, data in G.nodes(data=True):
        H.add_node(n, x=float(data["x"]), y=float(data["y"]))

    best: dict[tuple[str, str], dict] = {}
    for u, v, data in G.edges(data=True):
        straight = haversine_m(H.nodes[u]["x"], H.nodes[u]["y"], H.nodes[v]["x"], H.nodes[v]["y"])
        length = data.get("length")
        if length is None or length == "":
            length = straight
        else:
            length = max(float(length), straight)
        key = (u, v)
        if key not in best or length < best[key]["length"]:
            best[key] = {"length": length, "highway": data.get("highway", "unknown")}

    for (u, v), attrs in best.items():
        H.add_edge(u, v, **attrs)
    return H


def load_network(path: str | Path) -> nx.DiGraph:
    return to_simple_digraph(load_raw_graph(path))


def nearest_node_with_distance(G: nx.DiGraph, lon: float, lat: float) -> tuple[str, float]:
    """가장 가까운 노드 id와 그 노드까지의 haversine 거리(m)를 함께 반환한다."""
    best_node, best_dist = None, float("inf")
    for n, data in G.nodes(data=True):
        d = haversine_m(lon, lat, data["x"], data["y"])
        if d < best_dist:
            best_node, best_dist = n, d
    return best_node, best_dist


def nearest_node(G: nx.DiGraph, lon: float, lat: float) -> str:
    """주어진 좌표에서 가장 가까운 그래프 노드 id를 반환한다(선형 탐색 — 네트워크 규모가 수만 노드
    수준이라 공간 인덱스 없이도 API 응답시간(수십 ms) 안에 충분하다)."""
    node, _ = nearest_node_with_distance(G, lon, lat)
    return node
