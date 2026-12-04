"""좌표계 변환 및 공간 기하 공용 유틸리티."""
from __future__ import annotations

import json
import math
import re

from pyproj import Transformer

# 전국교통사고다발지역표준데이터의 폴리곤(ACDNT_MLTTD_PYN_INFO) 좌표계.
# docs/01-data-verification-report.md §2-2 에서 역산 검증(거리차 200.1m = 아동사고 반경 200m 기준과 일치)
ACCIDENT_POLYGON_CRS = "EPSG:5179"
WGS84 = "EPSG:4326"

_to_wgs84 = Transformer.from_crs(ACCIDENT_POLYGON_CRS, WGS84, always_xy=True)

# 유형별 정확한 선정 반경이 전부 공개되어 있지 않다. 실측 확인된 값(보행어린이 200m) 중 가장 넓은
# 값을 과소추정 방지를 위해 보수적으로 전 유형에 동일 적용한다(docs/02-algorithm-design.md §3).
DEFAULT_HAZARD_RADIUS_M = 200.0


def polygon_json_to_wgs84_coords(geom_json_str: str) -> list[tuple[float, float]] | None:
    """ACDNT_MLTTD_PYN_INFO 문자열(JSON 유사 포맷, EPSG:5179)을 WGS84 (lon, lat) 좌표 리스트로 변환.

    원본 필드가 완전한 JSON이 아닐 수 있어(따옴표 없는 키 등) 정규식으로 좌표 쌍만 추출한다.
    파싱 실패 시 None을 반환한다 — 호출자가 포인트+반경 버퍼로 대체해야 한다.
    """
    if not geom_json_str:
        return None
    pairs = re.findall(r"\[\s*([\-\d.]+),\s*([\-\d.]+)\s*\]", geom_json_str)
    if len(pairs) < 3:
        return None
    coords = []
    for xs, ys in pairs:
        x, y = float(xs), float(ys)
        lon, lat = _to_wgs84.transform(x, y)
        coords.append((lon, lat))
    return coords


class EquirectProjector:
    """작은 지역(자치구 규모) 안에서만 쓰는 근사 평면 투영.

    위경도(도) 좌표를 기준점(lat0) 근방에서 미터 단위 평면 좌표로 변환한다. 자치구 규모
    (수 km 범위)에서는 오차가 0.1% 수준으로 무시 가능하며, 매 호출마다 pyproj 변환을 거치지
    않아도 되므로 공간 인덱스(STRtree) 질의에 적합하다.
    """

    def __init__(self, lon0: float, lat0: float):
        self.lon0, self.lat0 = lon0, lat0
        self._m_per_deg_lat = 110_540.0
        self._m_per_deg_lon = 111_320.0 * math.cos(math.radians(lat0))

    def to_xy(self, lon: float, lat: float) -> tuple[float, float]:
        return ((lon - self.lon0) * self._m_per_deg_lon, (lat - self.lat0) * self._m_per_deg_lat)


def haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """두 WGS84 좌표 사이의 대권거리(미터). A* 휴리스틴 및 거리 감쇠 계산에 쓴다."""
    r = 6371000.0  # 지구 평균 반지름(m)
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))
