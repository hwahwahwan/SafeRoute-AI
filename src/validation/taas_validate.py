"""전국교통사고다발지역표준데이터 검증 로직.

검증 항목(요구사항 REQ-009 대응):
- 결측치 / 중복
- 사고유형구분·연도·제공기관 분포
- 좌표(위경도) 범위 및 폴리곤 좌표계(CRS) 확인
- 자치구별 "순수 보행자"(자전거 제외) 밀도 랭킹
"""
from __future__ import annotations

import collections
import re
from typing import Any

PEDESTRIAN_TYPES = {"보행노인", "보행어린이", "스쿨존어린이"}
KEY_FIELDS = [
    "LATITUDE", "LONGITUDE", "ACDNT_TYPE_SE", "ACDNT_YEAR",
    "OCCRRNC_CO", "CTPRVN_SIGNGU_NM", "ACDNT_AREA_LC_NM",
]
# 대한민국 대략적 위경도 범위 (제주/독도 포함 여유있게)
KOREA_LAT_RANGE = (32.5, 39.5)
KOREA_LON_RANGE = (124.0, 132.0)


def check_missing(rows: list[dict]) -> dict[str, int]:
    return {
        field: sum(1 for r in rows if not r.get(field))
        for field in KEY_FIELDS
    }


def check_duplicates(rows: list[dict]) -> dict:
    keys = [(r["ACDNT_AREA_MANAGE_NO"], r["ACDNT_TYPE_SE"], r["LATITUDE"], r["LONGITUDE"]) for r in rows]
    return {"총건수": len(keys), "고유키수": len(set(keys)), "중복건수": len(keys) - len(set(keys))}


def check_coordinate_range(rows: list[dict]) -> dict:
    out_of_range = []
    for r in rows:
        lat, lon = float(r["LATITUDE"]), float(r["LONGITUDE"])
        if not (KOREA_LAT_RANGE[0] <= lat <= KOREA_LAT_RANGE[1] and
                KOREA_LON_RANGE[0] <= lon <= KOREA_LON_RANGE[1]):
            out_of_range.append(r["ACDNT_AREA_MANAGE_NO"])
    return {"범위밖건수": len(out_of_range), "ids": out_of_range[:20]}


def type_distribution(rows: list[dict]) -> dict:
    return dict(collections.Counter(r["ACDNT_TYPE_SE"] for r in rows))


def year_distribution(rows: list[dict]) -> dict:
    return dict(sorted(collections.Counter(r["ACDNT_YEAR"] for r in rows).items()))


def _extract_gu(name: str) -> str:
    name = name.replace("서울특별시 ", "")
    return re.sub(r"\d+$", "", name).strip()


def seoul_gu_pedestrian_ranking(rows: list[dict], pedestrian_only: bool = True) -> list[tuple[str, int, int]]:
    """(자치구, 건수, 최근4년(2021-2024)건수) 내림차순 리스트."""
    seoul = [r for r in rows if "서울" in r["CTPRVN_SIGNGU_NM"]]
    counter: dict[str, int] = collections.Counter()
    recent: dict[str, int] = collections.Counter()
    for r in seoul:
        if pedestrian_only and r["ACDNT_TYPE_SE"] not in PEDESTRIAN_TYPES:
            continue
        gu = _extract_gu(r["CTPRVN_SIGNGU_NM"])
        counter[gu] += 1
        if r["ACDNT_YEAR"] in ("2021", "2022", "2023", "2024"):
            recent[gu] += 1
    return sorted(((gu, cnt, recent[gu]) for gu, cnt in counter.items()), key=lambda x: -x[1])


def verify_polygon_crs(sample_row: dict, expected_epsg: str = "EPSG:5179") -> dict:
    """폴리곤(ACDNT_MLTTD_PYN_INFO)의 좌표계가 위경도(LATITUDE/LONGITUDE)와 정합하는지 확인.

    pyproj 로 LATITUDE/LONGITUDE(WGS84)를 expected_epsg로 변환한 값이
    폴리곤 첫 번째 정점과 가까운지(반경 수백 m 이내) 확인한다.
    """
    from pyproj import Transformer

    lat, lon = float(sample_row["LATITUDE"]), float(sample_row["LONGITUDE"])
    t = Transformer.from_crs("EPSG:4326", expected_epsg, always_xy=True)
    x, y = t.transform(lon, lat)

    m = re.search(r"\[\s*([\-\d.]+),\s*([\-\d.]+)\s*\]", sample_row["ACDNT_MLTTD_PYN_INFO"])
    if not m:
        return {"검증됨": False, "사유": "폴리곤 좌표 파싱 실패"}
    px, py = float(m.group(1)), float(m.group(2))
    dist = ((px - x) ** 2 + (py - y) ** 2) ** 0.5
    return {
        "검증됨": dist < 500,  # 반경 150~200m 선정기준이므로 500m 이내면 동일 좌표계로 판단
        "위경도변환좌표": (round(x, 1), round(y, 1)),
        "폴리곤첫정점": (px, py),
        "거리차(m)": round(dist, 1),
        "epsg": expected_epsg,
    }


def run_all(rows: list[dict]) -> dict[str, Any]:
    return {
        "총건수": len(rows),
        "결측치": check_missing(rows),
        "중복": check_duplicates(rows),
        "좌표범위": check_coordinate_range(rows),
        "사고유형분포": type_distribution(rows),
        "연도분포": year_distribution(rows),
        "폴리곤좌표계검증": verify_polygon_crs(rows[0]),
        "서울자치구_순수보행자_랭킹_상위15": seoul_gu_pedestrian_ranking(rows, pedestrian_only=True)[:15],
    }
