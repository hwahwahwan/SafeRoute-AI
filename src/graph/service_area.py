"""동대문구 서비스 범위 검증: 행정경계 포함 여부 + 실제 도로망 연결 가능성.

단순 bbox 체크만으로는 경계 밖 좌표가 사각형 모서리 쪽에서 통과될 수 있고, 도로망에서
너무 먼 좌표(예: 하천·공원 내부)는 경계 안이라도 실제로는 보행 경로를 잡을 수 없다. 두
조건을 모두 만족해야 서비스 가능 지점으로 판단한다.
"""
from __future__ import annotations

from dataclasses import dataclass

import networkx as nx
from shapely.geometry import Point
from shapely.geometry.base import BaseGeometry

from src.graph.network import nearest_node_with_distance

MAX_ROAD_DISTANCE_M = 150.0


@dataclass
class ServiceAreaCheck:
    in_boundary: bool
    road_connected: bool
    nearest_node: str | None
    road_distance_m: float

    @property
    def ok(self) -> bool:
        return self.in_boundary and self.road_connected


def validate_point(graph: nx.DiGraph, boundary: BaseGeometry, lon: float, lat: float,
                    max_road_distance_m: float = MAX_ROAD_DISTANCE_M) -> ServiceAreaCheck:
    in_boundary = boundary.contains(Point(lon, lat))
    node, distance = nearest_node_with_distance(graph, lon, lat)
    return ServiceAreaCheck(in_boundary=in_boundary, road_connected=distance <= max_road_distance_m,
                             nearest_node=node, road_distance_m=distance)
