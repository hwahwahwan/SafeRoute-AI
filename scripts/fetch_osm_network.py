"""후보 지역별 보행자 도로망(OSM) 수집 및 기초 검증 — pyrosm + Geofabrik 방식.

실행: python scripts/fetch_osm_network.py

왜 Overpass API 대신 pyrosm인가 (개발 기록):
  처음에는 osmnx의 기본 수집 경로(Overpass API 실시간 질의)를 썼다. 관악구·서대문구·종로구·
  강남구 4곳은 성공했지만, 동대문구 수집 중 overpass-api.de 가 수 시간째 연결 거부 상태가
  됐고 대체 공개 미러 5곳(kumi.systems, osm.ch, private.coffee, monicz.dev, nchc.org.tw)도
  타임아웃/빈 응답/백엔드 오류로 모두 실패했다(2026-12-05, 원인 미확인 — Overpass 공개
  인프라 전반의 일시적 문제로 추정, 확정하지 않음).
  대안으로 Geofabrik의 한국 전역 OSM 추출본(.osm.pbf, 약 280MB, 1회 다운로드)을 내려받아
  pyrosm으로 로컬에서 바운딩박스 파싱하는 방식으로 전환했다 — Overpass 하나에 의존하지
  않고, 지역당 처리 시간도 수 분에서 수 초로 줄었다(동대문구 기준 3.5초).

출력:
  - data/raw/osm_pbf/south-korea-latest.osm.pbf (1회만 다운로드, 재실행 시 재사용)
  - data/raw/osm/<slug>.graphml (지역별 보행자 네트워크)
  - data/interim/osm_candidates_summary.csv (노드/엣지/연결성 요약)
"""
from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

import networkx as nx
import osmnx as ox
from pyrosm import OSM

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw" / "osm"
PBF_DIR = ROOT / "data" / "raw" / "osm_pbf"
INTERIM_DIR = ROOT / "data" / "interim"
PBF_PATH = PBF_DIR / "south-korea-latest.osm.pbf"
PBF_URL = "https://download.geofabrik.de/asia/south-korea-latest.osm.pbf"

for d in (RAW_DIR, PBF_DIR, INTERIM_DIR):
    d.mkdir(parents=True, exist_ok=True)

CANDIDATES = [
    ("gwanak", "Gwanak-gu, Seoul, South Korea", "대학가(서울대) — 심야 귀가 수요 뚜렷"),
    ("seodaemun", "Seodaemun-gu, Seoul, South Korea", "대학가(연세대/이화여대) — 좁은 골목 혼재"),
    ("jongno", "Jongno-gu, Seoul, South Korea", "구도심 — 좁고 불규칙한 골목 밀집"),
    ("gangnam", "Gangnam-gu, Seoul, South Korea", "번화가/유흥가 — 유동인구·심야활동 많음"),
    ("dongdaemun", "Dongdaemun-gu, Seoul, South Korea", "대학가(경희대/한국외대/서울시립대) — 순수 보행자 사고 서울 1위"),
]


def ensure_pbf() -> None:
    if PBF_PATH.exists() and PBF_PATH.stat().st_size > 1_000_000:
        print(f"기존 PBF 재사용: {PBF_PATH} ({PBF_PATH.stat().st_size / 1e6:.1f}MB)")
        return
    print(f"한국 OSM 추출본 다운로드 중... ({PBF_URL})")
    import urllib.request

    urllib.request.urlretrieve(PBF_URL, PBF_PATH)  # noqa: S310 - 공개 정적 파일
    print(f"다운로드 완료: {PBF_PATH.stat().st_size / 1e6:.1f}MB")


def _clean_for_graphml(G: nx.MultiDiGraph) -> None:
    """GraphML이 직렬화하지 못하는 Shapely geometry 등 비기본형 속성을 제거/문자열화."""
    for _, _, d in G.edges(data=True):
        d.pop("geometry", None)
        for k in list(d.keys()):
            if d[k] is not None and not isinstance(d[k], (str, int, float, bool)):
                d[k] = str(d[k])
    for _, d in G.nodes(data=True):
        d.pop("geometry", None)
        for k in list(d.keys()):
            if d[k] is not None and not isinstance(d[k], (str, int, float, bool)):
                d[k] = str(d[k])


def summarize(G: nx.MultiDiGraph) -> dict:
    n_nodes, n_edges = G.number_of_nodes(), G.number_of_edges()
    Gu = G.to_undirected() if G.is_directed() else G
    components = list(nx.connected_components(Gu))
    largest = max(components, key=len) if components else set()
    largest_ratio = len(largest) / n_nodes if n_nodes else 0.0

    highway_counts: dict[str, int] = {}
    for _, _, data in G.edges(data=True):
        hw = data.get("highway", "unknown")
        highway_counts[hw] = highway_counts.get(hw, 0) + 1
    return {
        "n_nodes": n_nodes,
        "n_edges": n_edges,
        "n_components": len(components),
        "largest_component_ratio": round(largest_ratio, 4),
        "top_highway_tags": sorted(highway_counts.items(), key=lambda x: -x[1])[:6],
    }


def main() -> None:
    ensure_pbf()
    rows = []
    for slug, place, note in CANDIDATES:
        print(f"\n=== {place} ({note}) ===")
        t0 = time.time()
        try:
            gdf = ox.geocode_to_gdf(place)
            bounds = list(gdf.total_bounds)
            osm = OSM(str(PBF_PATH), bounding_box=bounds)
            nodes, edges = osm.get_network(network_type="walking", nodes=True)
            G = osm.to_graph(nodes, edges, graph_type="networkx")
        except Exception as e:  # noqa: BLE001 - 실패 사유를 그대로 남긴다
            print(f"수집 실패: {type(e).__name__}: {e}")
            rows.append({"slug": slug, "place": place, "note": note, "error": str(e)})
            continue
        elapsed = time.time() - t0
        stats = summarize(G)
        print(f"노드 {stats['n_nodes']} / 엣지 {stats['n_edges']} / "
              f"최대연결비율 {stats['largest_component_ratio']} / 수집 {elapsed:.1f}s")
        print("상위 highway 태그:", stats["top_highway_tags"])

        _clean_for_graphml(G)
        out_path = RAW_DIR / f"{slug}.graphml"
        nx.write_graphml(G, out_path)
        print(f"저장: {out_path}")

        rows.append({
            "slug": slug, "place": place, "note": note, "error": "",
            "n_nodes": stats["n_nodes"], "n_edges": stats["n_edges"],
            "n_components": stats["n_components"],
            "largest_component_ratio": stats["largest_component_ratio"],
            "top_highway_tags": str(stats["top_highway_tags"]),
            "fetch_seconds": round(elapsed, 1),
            "method": "pyrosm+geofabrik",
        })

    out_csv = INTERIM_DIR / "osm_candidates_summary.csv"
    fieldnames = ["slug", "place", "note", "error", "n_nodes", "n_edges", "n_components",
                  "largest_component_ratio", "top_highway_tags", "fetch_seconds", "method"]
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})
    print(f"\n요약 저장: {out_csv}")


if __name__ == "__main__":
    main()
