"""전국교통사고다발지역표준데이터 검증 실행 스크립트.

실행: python scripts/validate_taas_standard.py
출력: data/interim/taas_validation_report.json, data/interim/seoul_gu_pedestrian_ranking.csv
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.validation.taas_validate import run_all, seoul_gu_pedestrian_ranking  # noqa: E402

RAW_PATH = ROOT / "data" / "raw" / "taas_standard" / "전국교통사고다발지역표준데이터.json"
INTERIM_DIR = ROOT / "data" / "interim"


def main() -> None:
    if not RAW_PATH.exists():
        raise SystemExit(f"원본 파일이 없습니다. 먼저 scripts/fetch_taas_standard.py 를 실행하세요: {RAW_PATH}")

    rows = json.loads(RAW_PATH.read_text(encoding="utf-8"))
    report = run_all(rows)

    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    report_path = INTERIM_DIR / "taas_validation_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"검증 리포트 저장: {report_path}")

    ranking = seoul_gu_pedestrian_ranking(rows, pedestrian_only=True)
    ranking_path = INTERIM_DIR / "seoul_gu_pedestrian_ranking.csv"
    with ranking_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["자치구", "순수보행자사고건수", "최근4년(2021-2024)건수"])
        writer.writerows(ranking)
    print(f"자치구 랭킹 저장: {ranking_path}")

    print("\n=== 요약 ===")
    print(f"총건수: {report['총건수']}")
    print(f"결측치: {report['결측치']}")
    print(f"중복: {report['중복']}")
    print(f"좌표범위이상: {report['좌표범위']}")
    print(f"사고유형분포: {report['사고유형분포']}")
    print(f"폴리곤좌표계검증: {report['폴리곤좌표계검증']}")


if __name__ == "__main__":
    main()
