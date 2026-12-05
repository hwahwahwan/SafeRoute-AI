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
    """평행 엣지를 최단 길이 기준으로 접어 단순 DiGraph로 변환. length 결측치는 haversine으로 보정."""
    H = nx.DiGraph()
    for n, data in G.nodes(data=True):
        H.add_node(n, x=float(data["x"]), y=float(data["y"]))

    best: dict[tuple[str, str], dict] = {}
    for u, v, data in G.edges(data=True):
        length = data.get("length")
        if length is None or length == "":
            length = haversine_m(H.nodes[u]["x"], H.nodes[u]["y"], H.nodes[v]["x"], H.nodes[v]["y"])
        else:
            length = float(length)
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
