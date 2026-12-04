"""기존 A* 및 위험가중 A* 경로 탐색.

admissibility 증명: docs/02-algorithm-design.md §5.
  cost(e) = length(e) * (1 + λ * risk_norm(e)),  λ≥0, risk_norm∈[0,1]
  → cost(e) ≥ length(e) 가 항상 성립 → 하버사인 직선거리 휴리스틱은 항상 admissible.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import networkx as nx

from src.common.geo import haversine_m


@dataclass
class RouteResult:
    path: list[str]
    length_m: float
    risk_exposure: float  # Σ risk_norm(e) * length(e) along path
    nodes_expanded: int
    elapsed_ms: float
    lam: float
    coords: list[tuple[float, float]] = field(default_factory=list)  # [(lon, lat), ...]


def _make_heuristic(G: nx.DiGraph):
    """networkx.astar_path는 heuristic(u, v) 형태(현재 노드, 목표 노드)로 호출한다."""

    def h(u: str, v: str) -> float:
        a, b = G.nodes[u], G.nodes[v]
        return haversine_m(a["x"], a["y"], b["x"], b["y"])

    return h


def _make_weight(lam: float):
    def w(u: str, v: str, data: dict) -> float:
        length = data["length"]
        risk = data.get("risk_norm", 0.0)
        return length * (1.0 + lam * risk)

    return w


def find_route(G: nx.DiGraph, source: str, target: str, lam: float = 0.0) -> RouteResult:
    """λ=0 이면 기존(거리만 최소화) A*, λ>0 이면 위험가중 A*."""
    heuristic = _make_heuristic(G)
    weight = _make_weight(lam)

    expanded = {"count": 0}

    def counted_h(u, v):
        expanded["count"] += 1
        return heuristic(u, v)

    t0 = time.perf_counter()
    path = nx.astar_path(G, source, target, heuristic=counted_h, weight=weight)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    length_m = sum(G[u][v]["length"] for u, v in zip(path, path[1:]))
    risk_exposure = sum(G[u][v].get("risk_norm", 0.0) * G[u][v]["length"] for u, v in zip(path, path[1:]))
    coords = [(G.nodes[n]["x"], G.nodes[n]["y"]) for n in path]

    return RouteResult(
        path=path,
        length_m=length_m,
        risk_exposure=risk_exposure,
        nodes_expanded=expanded["count"],
        elapsed_ms=elapsed_ms,
        lam=lam,
        coords=coords,
    )
