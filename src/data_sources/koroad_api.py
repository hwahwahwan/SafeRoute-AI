"""한국도로교통공단 사고다발지역 Open API 클라이언트 (data.go.kr, 제공기관 B552061).

세 개 엔드포인트가 동일한 요청 파라미터 구조를 공유한다 (실제 data.go.kr 상세페이지에서
확인한 공식 스펙 — 15057467 기준. child/oldman 은 동일 패턴으로 확인됨, 세부 응답
필드는 실제 키 발급 후 1회 호출로 재확인 필요):

- searchYearCd : 검색 연도 (예: "2023")
- siDo         : 법정동 시도코드 2자리 (예: 서울 "11")
- guGun        : 법정동 시군구코드 3자리 (예: 동대문구 "230" — 정확한 코드는 호출 전 검증 필요)
- type         : "json" 또는 "xml" (기본 xml)
- numOfRows / pageNo : 페이지네이션

주의(REQ-009 핵심 한계): 이 세 API는 모두 "지자체(시군구)별 상위 3개 지점(TOP3)"만
제공한다. 전국 비교 밀도 분석에는 data_sources/taas_standard.py 쪽(전국교통사고다발지역
표준데이터, 파일 다운로드, 인증키 불필요)이 훨씬 촘촘하다. 이 API들은 "최신 연도 TOP3
지점의 정확한 폴리곤·상세 사상자 통계"를 보완적으로 가져오는 용도로 쓴다.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

BASE = "https://apis.data.go.kr/B552061"
ENDPOINTS = {
    "all": f"{BASE}/frequentzoneLg/getRestFrequentzoneLg",          # 전체 사고(연령 구분 없음), 15057467
    "child": f"{BASE}/frequentzoneChild/getRestFrequentzoneChild",   # 12세 이하 보행어린이, 15058925
    "oldman": f"{BASE}/frequentzoneOldman/getRestFrequentzoneOldman", # 65세 이상 보행노인, 15057666
}


class MissingApiKeyError(RuntimeError):
    """`.env`의 DATA_GO_KR_API_KEY 가 비어 있을 때 발생."""


def _get_api_key() -> str:
    key = os.environ.get("DATA_GO_KR_API_KEY", "").strip()
    if not key:
        raise MissingApiKeyError(
            "DATA_GO_KR_API_KEY 가 설정되지 않았습니다. 프로젝트 루트의 .env 파일에 "
            "발급받은 인증키를 입력한 뒤 다시 실행하세요."
        )
    return key


def fetch_frequentzone(
    kind: Literal["all", "child", "oldman"],
    search_year_cd: str,
    si_do: str,
    gu_gun: str,
    num_of_rows: int = 100,
    page_no: int = 1,
    timeout: int = 20,
) -> dict:
    """사고다발지역 API 호출. 인증키는 .env 에서 읽는다 (코드에 하드코딩하지 않음).

    예외를 조용히 삼키지 않는다 — 호출자가 HTTP 오류/타임아웃/인증 오류를 구분해서 처리한다.
    """
    key = _get_api_key()
    url = ENDPOINTS[kind]
    params = {
        "serviceKey": key,
        "searchYearCd": search_year_cd,
        "siDo": si_do,
        "guGun": gu_gun,
        "type": "json",
        "numOfRows": num_of_rows,
        "pageNo": page_no,
    }
    try:
        resp = requests.get(url, params=params, timeout=timeout)
    except requests.exceptions.Timeout as e:
        raise TimeoutError(f"{kind} API 호출 타임아웃({timeout}s)") from e
    except requests.exceptions.ConnectionError as e:
        raise ConnectionError(f"{kind} API 연결 실패: {e}") from e

    if resp.status_code >= 500:
        raise RuntimeError(f"{kind} API 서버 오류 (HTTP {resp.status_code}): {resp.text[:300]}")
    if resp.status_code >= 400:
        raise ValueError(f"{kind} API 요청 오류 (HTTP {resp.status_code}): {resp.text[:300]}")

    data = resp.json()
    # 인증키 로그 노출 방지: 에러 메시지에 params 를 그대로 덤프하지 않는다.
    header = data.get("response", {}).get("header") or data.get("OpenAPI_ServiceResponse", {}).get("cmmMsgHeader")
    if header and header.get("resultCode") not in (None, "00") :
        raise RuntimeError(f"{kind} API 응답 오류: {header}")
    if header and header.get("errMsg"):
        raise RuntimeError(f"{kind} API 인증/서비스 오류: {header}")
    return data
