"""카카오 로컬(Local) API 키워드 검색 wrapper.

공식 문서: https://developers.kakao.com/docs/latest/ko/local/dev-guide
REST API 키는 서버(이 모듈)에서만 사용한다 — 프론트엔드/Git/로그에 노출하지 않는다.
"""
from __future__ import annotations

import os
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / '.env')

KEYWORD_SEARCH_URL = 'https://dapi.kakao.com/v2/local/search/keyword.json'
TIMEOUT_S = 5


class KakaoLocalError(Exception):
    """카카오 로컬 API 호출 실패(인증 오류, 쿼터 초과, 네트워크 오류 등)를 통합해 표현한다."""


def search_keyword(query: str, *, x: float | None = None, y: float | None = None,
                    radius: int | None = None, size: int = 10,
                    api_key: str | None = None) -> list[dict]:
    api_key = api_key or os.environ.get('KAKAO_REST_API_KEY')
    if not api_key:
        raise KakaoLocalError('KAKAO_REST_API_KEY가 설정되지 않았습니다.')
    if not query or not query.strip():
        raise KakaoLocalError('검색어가 비어 있습니다.')

    params: dict = {'query': query, 'size': size}
    if x is not None and y is not None:
        params['x'] = x
        params['y'] = y
    if radius is not None:
        params['radius'] = radius

    try:
        response = requests.get(
            KEYWORD_SEARCH_URL,
            headers={'Authorization': f'KakaoAK {api_key}'},
            params=params,
            timeout=TIMEOUT_S,
        )
    except requests.RequestException as exc:
        raise KakaoLocalError(f'카카오 로컬 API 호출에 실패했습니다: {exc}') from exc

    if response.status_code == 401:
        raise KakaoLocalError('카카오 API 인증에 실패했습니다(REST API 키를 확인하세요).')
    if response.status_code == 429:
        raise KakaoLocalError('카카오 API 호출 한도를 초과했습니다. 잠시 후 다시 시도하세요.')
    if response.status_code != 200:
        raise KakaoLocalError(f'카카오 API가 오류를 반환했습니다(status={response.status_code}).')

    return response.json().get('documents', [])
