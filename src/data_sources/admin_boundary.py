"""동대문구 행정구역 경계(시군구) 로더.

데이터 출처: 통계청 SGIS 행정동 경계(공공누리 제1유형), 가공: vuski/admdongkor
(CC BY 4.0). 출처표시 문구는 docs/01-data-verification-report.md 및 프론트엔드
정보 패널에 반영한다.
"""
import json
from pathlib import Path

import admdongkor as adk
from shapely.geometry import mapping, shape
from shapely.geometry.base import BaseGeometry

ROOT = Path(__file__).resolve().parents[2]
BOUNDARY_CACHE = ROOT / 'data/processed/dongdaemun_boundary.json'
SGG_NAME = '동대문구'

ATTRIBUTION = (
    '행정구역 경계 출처: 통계청 SGIS 행정동 경계(공공누리 제1유형 출처표시), '
    '가공: vuski/admdongkor(CC BY 4.0)'
)


def fetch_boundary() -> dict:
    """admdongkor에서 동대문구 시군구 경계를 받아 WGS84 GeoJSON dict로 반환한다."""
    version = adk.get_list()[-1]
    gdf = adk.get(version, level='sgg', crs=4326)
    rows = gdf[gdf['sggnm'] == SGG_NAME]
    if rows.empty:
        raise ValueError(f'admdongkor {version} 버전에서 {SGG_NAME} 경계를 찾지 못했습니다.')
    row = rows.iloc[0]
    geometry = mapping(row.geometry)
    return {
        'type': 'Feature',
        'geometry': geometry,
        'properties': {
            'sggnm': row['sggnm'], 'sggcd': row['sggcd'], 'source_version': version,
            'attribution': ATTRIBUTION,
        },
    }


def save_boundary_cache(feature: dict | None = None) -> dict:
    feature = feature or fetch_boundary()
    BOUNDARY_CACHE.parent.mkdir(parents=True, exist_ok=True)
    with BOUNDARY_CACHE.open('w', encoding='utf-8') as f:
        json.dump(feature, f, ensure_ascii=False)
    return feature


def load_boundary_geometry() -> BaseGeometry:
    """캐시된 GeoJSON Feature를 shapely geometry로 로드한다."""
    with BOUNDARY_CACHE.open(encoding='utf-8') as f:
        feature = json.load(f)
    return shape(feature['geometry'])


def load_boundary_feature() -> dict:
    with BOUNDARY_CACHE.open(encoding='utf-8') as f:
        return json.load(f)


if __name__ == '__main__':
    saved = save_boundary_cache()
    print(f"동대문구 경계 캐싱 완료: {BOUNDARY_CACHE} (버전 {saved['properties']['source_version']})")
