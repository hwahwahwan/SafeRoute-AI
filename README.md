# SafeRoute-AI

사고다발지역을 회피하는 안전 귀갓길을 A* 탐색으로 추천하는 인공지능개론 기말 프로젝트.

> 현재 단계: **동대문구 경로 추천 API와 비교 실험 구현 완료.**

## Git 추적 정책

이 저장소는 **재현 가능한 소스코드만** 추적한다. 다음은 의도적으로 Git에서 제외했다(로컬에는
그대로 존재한다):

| 제외 대상 | 이유 | 대신 보는 곳 |
|---|---|---|
| `data/` (원본·중간·가공) | 용량이 크고, 공공 API/OSM에서 다시 받으면 되는 재현 가능 자료 | 아래 "데이터 재현 방법" |
| `docs/` (조사·검증 보고서) | 로컬 작업 기록. 대표 발췌는 이 README에 반영 | 로컬 `docs/` 폴더 |
| `requirements/` (요구사항 추적 문서) | 로컬 작업 진행 기록 | 로컬 `requirements/` 폴더 |
| `AGENTS.md` / `CLAUDE.md` | 개인 에이전트 작업 지침 | 로컬 루트 |
| `.env` | API 인증키 | `.env.example` 참고 |

## 환경 설정

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env   # 이미 되어 있으면 생략
# .env 를 열어 DATA_GO_KR_API_KEY= 뒤에 공공데이터포털 인증키를 입력한다
```

## 프로젝트 구조

```
src/
├── data_sources/   # 외부 API/파일 수집 (koroad_api.py, taas_standard.py)
├── validation/     # 수집 데이터 검증 로직 (taas_validate.py)
├── graph/          # 도로망 그래프·위험도·A*
├── api/            # FastAPI 경로 추천
└── common/         # 공유 유틸리티
scripts/            # 수집·검증 실행 스크립트
tests/              # pytest 단위 테스트
```

## 데이터 재현 방법

원본 데이터는 저장소에 없다. 아래 스크립트로 직접 받는다(결과는 로컬 `data/` 아래 저장되며
Git에는 올라가지 않는다).

### 1) 전국교통사고다발지역표준데이터 (인증키 불필요)

data.go.kr `publicDataPk=15029185`. 보행노인·보행어린이·스쿨존어린이·자전거 4개 유형, 전국
12,780건(2026-12-05 기준 실측).

```bash
python scripts/fetch_taas_standard.py      # data/raw/taas_standard/ 에 원본 저장
python scripts/validate_taas_standard.py   # data/interim/ 에 검증 리포트 생성
```

### 2) 한국도로교통공단 사고다발지역 Open API (인증키 필요)

- 전체 사고(연령 무관) TOP3/시군구: `15057467` → `src/data_sources/koroad_api.py`의 `fetch_frequentzone(kind="all", ...)`
- 보행어린이: `15058925` → `kind="child"`
- 보행노인: `15057666` → `kind="oldman"`

`.env`에 `DATA_GO_KR_API_KEY`를 입력한 뒤 위 함수를 호출한다. 시군구코드는 호출 전
[법정동코드 조회](https://www.code.go.kr)로 대상 지역에 맞게 확인한다.

### 3) 보행자 도로망 (OpenStreetMap, 인증키 불필요)

```bash
python scripts/fetch_osm_network.py   # data/raw/osm/*.graphml 저장, data/interim/ 에 요약 CSV 생성
```

Overpass API(기본 서버 + 대체 미러 5곳)가 지속 장애 상태라 **Geofabrik 한국 전역 추출본(.osm.pbf,
최초 1회 280MB 다운로드) + pyrosm 로컬 파싱** 방식으로 바꿨다. 지역당 3~5초로 더 빠르고 안정적이다.
기본 후보 지역은 스크립트 상단 `CANDIDATES` 목록에서 바꿀 수 있다.

## 현재까지의 핵심 발견 (요약 — 전체 분석은 로컬 `docs/01-data-verification-report.md` 참고)

- 사용자가 처음 지정한 `15057467`은 **연령 무관 전체 사고**이며 **시군구당 상위 3개 지점만** 제공해
  밀도가 낮다. 실제 키로 호출 검증 완료(동대문구 2024년 TOP3 확인). 8년치(2017-2024)를 누적해도
  표준데이터셋에 없는 신규 지점은 **0개** — 보조 자료 이상의 역할은 없다.
- `15058925`(어린이)·`15057666`(노인) API는 **이 키로는 아직 호출 불가**(403, 활용신청 안 됨) —
  data.go.kr에서 두 API를 별도로 추가 신청해야 한다.
- 인증키 없이 받을 수 있는 `15029185`(전국표준데이터)가 보행노인·보행어린이 중심으로 훨씬 촘촘하며
  **이 프로젝트의 주력 데이터**다. 단, **일반 성인 보행자 사고 유형은 포함하지 않는다** — 중요한
  데이터 공백으로 계속 명시한다.
- OSM 보행자 도로망: 서울 5개 자치구(관악·서대문·종로·강남·**동대문**) **전부 완전 연결 확인**
  (A* 탐색 가능).
- 서울 25개 자치구를 "순수 보행자"(자전거 제외) 사고 밀도로 비교한 결과 **동대문구 1위(133건)**.

## 최종 확정안

**대상 지역: 동대문구.** 사용할 데이터는 ① 전국표준데이터(주력, 보행노인·보행어린이·스쿨존어린이
130개 고유 좌표) ② `15057467`(보조, 8개 지점 — 전부 ①과 중복) ③ pyrosm 기반 OSM 보행자 네트워크
(14,636노드·40,800엣지, 완전연결). 상세 근거는 `docs/01-data-verification-report.md` §8 참고.

## 개발 지침

이 프로젝트에서 작업하는 모든 에이전트(Claude Code, Codex 등)는 로컬의 `AGENTS.md`를 먼저 읽고
따른다(Git에는 포함되지 않으므로 저장소를 새로 클론한 경우 별도로 안내받아야 한다).

## 경로 API와 재현

동대문구 보행 도로망은 Geofabrik OSM 추출본, 사고지점은 전국교통사고다발지역표준데이터(15029185)의 2012~2024년 보행노인·보행어린이·스쿨존어린이 자료를 쓴다. 일반 성인 보행자 사고는 포함되지 않으며 추천 경로가 실제 안전을 보장하지 않는다. 서비스 범위(동대문구) 판정에는 통계청 SGIS 행정동 경계(공공누리 제1유형, 가공: vuski/admdongkor, CC BY 4.0)를 쓴다. 원본 자료는 아래 스크립트로 확보한다.

```bash
python -m scripts.preprocess_dongdaemun        # 도로망 + 사고 위험가중 그래프 캐싱
python -m src.data_sources.admin_boundary       # 동대문구 행정경계 캐싱(admdongkor)
python -m pytest -q
python -m scripts.run_experiments
uvicorn src.api.main:app --reload
```

카카오 로컬 API를 쓰려면 `.env`에 `KAKAO_REST_API_KEY`를 입력한다(REST API 키는 백엔드에서만 쓰고 프론트엔드·Git·로그에 노출하지 않는다).

API 엔드포인트:
- `POST /route` — `origin`, `destination`, 선택적 `risk_lambda`(기본 5). 응답에 두 경로(`baseline`/`risk_weighted`)의 `duration_min`(도보속도 4km/h 가정 추정치)과 `risk_reduction_rate`, `extra_distance_m`, `same_route`(두 경로가 동일하면 true) 포함. 서비스범위(행정경계+도로망 연결성) 밖이면 400, 경로가 없으면 404.
- `GET /places/search?query=` — 카카오 로컬 키워드 검색을 백엔드에서 대신 호출(REST 키 비노출). 결과마다 `in_service_area`로 동대문구 서비스범위 여부를 표시.
- `GET /service-area` — 동대문구 행정경계 GeoJSON Feature(`properties.attribution`에 출처표시 문구 포함).
- `GET /accidents`, `GET /network/info` — 기존과 동일.

전처리 캐시와 실험 결과는 `data/processed/`에 남으며 Git에는 추적하지 않는다.

## 프론트엔드 실행

Node.js 20 이상에서 다음 명령을 실행한다.

```bash
cd frontend
npm install
npm run dev
```

브라우저에서 `http://localhost:5173`을 연다. API 서버는 저장소 루트에서 `uvicorn src.api.main:app --reload`로 실행한다(기본 포트 8000). Vite가 `/route`, `/places`, `/accidents`, `/service-area`, `/network` 요청을 로컬 API로 전달한다. 지도 스타일은 기본 OpenFreeMap Positron이며 `frontend/.env`의 `VITE_MAP_STYLE_URL`로 교체할 수 있다. 인증키는 프론트엔드에 넣지 않는다.
