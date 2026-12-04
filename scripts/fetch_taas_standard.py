"""전국교통사고다발지역표준데이터 전체 수집 스크립트.

실행: python scripts/fetch_taas_standard.py
출력: data/raw/taas_standard/전국교통사고다발지역표준데이터.json
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data_sources.taas_standard import fetch_all_records, save_raw  # noqa: E402


def main() -> None:
    print("전국교통사고다발지역표준데이터 수집 시작 (publicDataPk=15029185)...")
    rows = fetch_all_records()
    print(f"수집 완료: {len(rows)}건")
    out_path = ROOT / "data" / "raw" / "taas_standard" / "전국교통사고다발지역표준데이터.json"
    save_raw(rows, out_path)
    print(f"저장: {out_path}")


if __name__ == "__main__":
    main()
