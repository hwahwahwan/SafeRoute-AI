"""전국교통사고다발지역표준데이터(data.go.kr publicDataPk=15029185) 수집.

이 데이터셋은 공공데이터포털의 "표준데이터셋" 다운로드 기능을 쓴다. 포털 웹페이지가
브라우저에서 2단계 AJAX 호출(컬럼 메타 조회 → 실제 데이터 조회)로 내려받는 방식과
동일한 요청을 그대로 재현한다. **API 인증키가 필요 없다.**

주의: 이 엔드포인트는 data.go.kr이 공식 문서화한 Open API가 아니라 웹 다운로드
버튼이 호출하는 내부 엔드포인트를 그대로 재현한 것이다. 포털 개편 시 깨질 수 있다.
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

BASE = "https://www.data.go.kr"
REFERER = f"{BASE}/data/15029185/standard.do"
PUBLIC_DATA_PK = "15029185"


def _request_json(url: str, timeout: int = 60) -> Any:
    req = urllib.request.Request(
        url,
        headers={"Referer": REFERER, "User-Agent": "Mozilla/5.0 (SafeRoute-AI data collector)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - 공개 포털, HTTPS 고정
        return json.loads(resp.read())


def fetch_header() -> dict:
    """컬럼 메타데이터 + 전체 건수(totalCount)를 조회한다."""
    url = f"{BASE}/download/columList.json?pk={PUBLIC_DATA_PK}&ext=CSV"
    return _request_json(url)


def fetch_all_records(per_page: int = 10000, sleep_sec: float = 1.0) -> list[dict]:
    """전체 레코드를 페이지네이션으로 모두 가져온다."""
    header = fetch_header()
    col_nm_list = header["tableVO"]["colNmList"]
    total = header["totalCount"]
    svc_table = header["tableVO"]["svcTableNm"]

    n_pages = (total + per_page - 1) // per_page
    rows: list[dict] = []
    for page in range(1, n_pages + 1):
        params = {
            "colNmList": col_nm_list,
            "totalCount": total,
            "svcTableNm": svc_table,
            "perPage": per_page,
            "page": page,
        }
        qs = urllib.parse.urlencode(params, doseq=True)
        url = f"{BASE}/download/standard.json?{qs}"
        page_rows = _request_json(url)
        rows.extend(page_rows)
        if page < n_pages:
            time.sleep(sleep_sec)  # 포털에 과도한 연속 요청을 피한다
    if len(rows) != total:
        raise RuntimeError(f"수집 건수 불일치: 기대 {total}건, 실제 {len(rows)}건")
    return rows


def save_raw(rows: list[dict], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False)
