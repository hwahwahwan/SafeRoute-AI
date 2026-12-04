"""사고다발지역 공간결합 + 엣지별 위험가중치 계산.

설계 근거: docs/02-algorithm-design.md §3, §4.
"""
from __future__ import annotations

from dataclasses import dataclass

import networkx as nx
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree

from src.common.geo import (
    DEFAULT_HAZARD_RADIUS_M,
    EquirectProjector,
    polygon_json_to_wgs84_coords,
)

PEDESTRIAN_TYPES = {"보행노인", "보행어린이", "스쿨존어린이"}

# 심각도 가중치 — 공식 환산계수가 아니라 사망>중상>경상>신고 순서를 보존하는 자체 설계값
# (docs/02-algorithm-design.md §4). 경험적으로 조정 가능한 상수로 분리해 둔다.
SEVERITY_WEIGHTS = {"death": 10.0, "severe": 3.0, "light": 1.0, "reported": 0.5}

# 거리 감쇠 커널의 스케일 파라미터(m). edge-사고 거리가 이 값일 때 기여도가 절반이 된다.
DISTANCE_DECAY_D0 = 50.0

# edge와 사고 위험구역이 이 거리(m) 이내면 "인접"으로 보고 위험을 반영한다(보도가 위험 폴리곤
# 바로 옆 차도를 따라가는 경우까지 포함하기 위한 여유).
EDGE_PROXIMITY_BUFFER_M = 20.0


@dataclass
class Hazard:
    geom: object  # shapely geometry, 평면투영 좌표계
    severity: float


def severity_score(rec: dict) -> float:
    return (
        SEVERITY_WEIGHTS["death"] * float(rec.get("DEATH_CO", 0) or 0)
        + SEVERITY_WEIGHTS["severe"] * float(rec.get("SWPSN_CO", 0) or 0)
        + SEVERITY_WEIGHTS["light"] * float(rec.get("SINJPSN_CO", 0) or 0)
        + SEVERITY_WEIGHTS["reported"] * float(rec.get("INJPSN_CO", 0) or 0)
    )


def load_hazards(
    taas_rows: list[dict],
    district_keyword: str,
    projector: EquirectProjector,
    pedestrian_only: bool = True,
) -> list[Hazard]:
    """전국표준데이터 레코드 중 특정 자치구·보행자 유형만 걸러 위험구역 목록으로 변환한다."""
    hazards: list[Hazard] = []
    for rec in taas_rows:
        if district_keyword not in rec.get("CTPRVN_SIGNGU_NM", ""):
            continue
        if pedestrian_only and rec.get("ACDNT_TYPE_SE") not in PEDESTRIAN_TYPES:
            continue

        coords = polygon_json_to_wgs84_coords(rec.get("ACDNT_MLTTD_PYN_INFO", ""))
        if coords and len(coords) >= 3:
            xy = [projector.to_xy(lon, lat) for lon, lat in coords]
            geom = LineString(xy).convex_hull if len(xy) < 4 else _polygon_or_hull(xy)
        else:
            lat, lon = float(rec["LATITUDE"]), float(rec["LONGITUDE"])
            x, y = projector.to_xy(lon, lat)
            geom = Point(x, y).buffer(DEFAULT_HAZARD_RADIUS_M)

        hazards.append(Hazard(geom=geom, severity=severity_score(rec)))
    return hazards


def _polygon_or_hull(xy: list[tuple[float, float]]):
    from shapely.geometry import Polygon

    try:
        poly = Polygon(xy)
        return poly if poly.is_valid and poly.area > 0 else poly.buffer(0)
    except Exception:  # noqa: BLE001 - 기하 오류 시 convex hull로 대체
        return LineString(xy).convex_hull


def compute_edge_risk(G: nx.DiGraph, hazards: list[Hazard], projector: EquirectProjector) -> None:
    """그래프의 각 엣지에 risk_raw / risk_norm 속성을 추가한다(in-place).

    교차/인접하는 위험구역이 하나도 없는 엣지는 risk_norm=0.
    """
    if not hazards:
        for _, _, d in G.edges(data=True):
            d["risk_raw"] = 0.0
            d["risk_norm"] = 0.0
        return

    geoms = [h.geom for h in hazards]
    tree = STRtree(geoms)  # shapely>=2.0: query()는 geoms 배열에 대한 정수 인덱스를 반환한다

    raw_scores: dict[tuple[str, str], float] = {}
    max_raw = 0.0
    for u, v, d in G.edges(data=True):
        ux, uy = projector.to_xy(G.nodes[u]["x"], G.nodes[u]["y"])
        vx, vy = projector.to_xy(G.nodes[v]["x"], G.nodes[v]["y"])
        edge_line = LineString([(ux, uy), (vx, vy)])
        edge_buffer = edge_line.buffer(EDGE_PROXIMITY_BUFFER_M)

        candidate_idx = tree.query(edge_buffer)
        score = 0.0
        for i in candidate_idx:
            hz = hazards[i]
            if not edge_buffer.intersects(hz.geom):
                continue
            dist = edge_line.distance(hz.geom)
            score += hz.severity / (1.0 + dist / DISTANCE_DECAY_D0)

        raw_scores[(u, v)] = score
        max_raw = max(max_raw, score)

    for (u, v), score in raw_scores.items():
        G[u][v]["risk_raw"] = score
        G[u][v]["risk_norm"] = (score / max_raw) if max_raw > 0 else 0.0
