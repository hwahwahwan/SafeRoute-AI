# SafeRoute AI 지도 화면 디자인 검토

확인일: 2026-12-05. 출처: [Contra Labs 연구](https://contralabs.com/research/frontier-design-benchmark) (2026-11-18), [Rubric](https://contralabs.com/frontierdesign/rubric), [Leaderboard](https://contralabs.com/frontierdesign/leaderboard) (2026-11 갱신). 연구의 관찰 패턴과 이 프로젝트의 디자인 선택은 구분했다. 루트 `docs/`는 이 작업의 수정 금지 범위여서 이 기록을 `frontend/docs/`에 둔다.

## 검토 항목

- [x] 반복적인 작은 영문 대문자 라벨과 기계적인 번호 섹션을 피한다 — 화면 제목과 섹션 제목 확인 (Contra Labs AI Slop Detector). 브랜드 맥락을 나타내는 작은 지역 라벨은 한 번 사용했다.
- [x] 정보를 카드 여러 개에 가두지 않는다 — 독립 사이드바 내 검색·경로·지도 옵션을 얇은 구분선으로 구성 (Contra Labs AI Slop Detector).
- [x] 장식용 화살표와 과도한 그라데이션을 피한다 — 버튼 아이콘은 실제 이동 동작에만 사용하고 단색 경로를 사용 (Contra Labs AI Slop Detector).
- [x] 지도와 경로의 시각적 위계를 확인한다 — Positron 지도와 에메랄드 경로, 회색 점선 대조 (Rubric D1/D3/D4).
- [x] 데스크톱·태블릿·모바일에서 넘침과 가림을 확인한다 — 1440×900, 820×1000, 390×844 브라우저 렌더링 확인 (Rubric D8/D11, 자체 검토).
- [x] 버튼·입력의 클릭 영역과 정렬을 확인한다 — 메뉴, 출발/도착 입력, 교환, 토글, 경로 탐색 (Rubric D6/D8, 자체 검토).

## 실제 화면 검수 및 수정

- 최초 모바일 390px 화면에서 열린 사이드바가 지도의 대부분을 가렸다. 모바일 기본 상태를 접힘으로 바꾸고 다시 렌더링하여 전체 지도, 메뉴 토글, 검색 패널을 확인했다.
- 기본 OpenFreeMap 스타일은 로마자 지명이 많았다. MapLibre 심볼 레이어가 `name:ko`를 우선 사용하도록 바꾼 뒤 한국어 도로명이 표시되는 것을 확인했다.
- Bright와 Liberty는 노란색 주요 도로가 경로의 시각적 우선순위를 약화했다. Positron은 한글 지명을 유지하면서 에메랄드 경로와 붉은 위험지역이 분명해 최종 선택했다.
- 1440×900에서 실제 렌더링과 모의 API 경로 결과를 확인했다. 콘솔 `pageerror` 0건. 820×1000과 390×844에서도 수평 넘침 0건. 사이드바 접기 후 지도 영역 확장을 확인했다.

독립 에이전트 시각 검수는 작업 지시에서 helper worker를 금지했으므로 실시하지 않았다. 백엔드가 아직 실행되지 않아 실제 API 통합과 실제 사고 데이터 표시는 검증하지 못했다. 모의 API로 경로 연출과 수치 바인딩을 확인했다.
