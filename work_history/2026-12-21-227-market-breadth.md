# [#227] 시장 폭 계산 (상승·하락·보합 종목 수)

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/227
- PR: https://github.com/timonPark/TradingAgents-KR/pull/345
- 브랜치: feat/227-market-breadth
- 작업 기간: 2026-12-21

## 진행 이력

- 2026-12-21 22:45 이슈 읽기: 선행(blockedBy) 없음, 에픽 #221 의 하위 이슈. #226 머지됨.
- 2026-12-21 22:47 worktree `.claude/worktrees/227-market-breadth` 생성 (origin/main b860779).
- 2026-12-21 22:49 브레인스토밍
  - 다시 쓰기: 종목 하나만 보는 Market Analyst 에게 분석일에 시장 전체가 오른 날인지 내린 날인지를 주려고, KOSPI·KOSDAQ 의 상승·하락·보합 종목 수를 분석일 하루치 전종목 시세 1회씩(합계 KRX 2회)으로 센다. 블록 주입은 #228.
  - 어긋나는 곳: 이슈 제목에 "이동평균 위 종목 비율" 이 남아 있으나 본문 결정(2026-12-19)으로 범위에서 빠짐 — 본문을 따른다.
  - 빠뜨린 경우: 분석일이 휴일이면 전종목 시세가 비거나 0 으로 온다 → 로컬 영업일 달력(`krx_calendar`)으로 직전 영업일을 쓴다 (KRX 호출 없음). 거래정지(거래량 0) 종목은 등락률 0 이라 보합으로 잘못 세진다 → 집계에서 뺀다.
  - 구현 방식: #226 과 같은 계산(`compute_market_breadth`)·표시(`render_market_breadth`)·블록(`get_market_breadth`, 예외 없음) 3단을 `market_regime.py` 에 둔다. 조회는 `krx_query` 재사용(로그인 세션·실패 변환). 버린 대안: 새 모듈 — 같은 에픽의 블록이라 한 파일이 #228 주입에 단순하다.
- 2026-12-21 22:50 결과 기록
  - 만들 것: 시장 폭 계산·표시·블록 함수, 테스트, GLOSSARY "시장 폭" 항목.
  - 만들지 않을 것: 50일선 위 종목 비율, 프롬프트 주입(#228), 등급 강제 규칙.
  - 완료 조건: ① 상승·하락·보합 집계 테스트 + 분석일 이후 날짜를 조회하지 않는 테스트 통과 ② 분석 1회 KRX 호출 2회 테스트 통과 ③ 한 시장 실패·자격증명 없음에도 블록이 실패 문구로 나오는 테스트 통과 ④ 실제 KRX 확인 1회.
  - 검증 수단: ①~③ pytest(가짜 fetch), ④ `.env` KRX 계정으로 1회 실행(사용자 승인 22:5x).
- 2026-12-21 22:50 지난 기록: `2026-12-07-226-index-regime.md` — 같은 3단 구조와 실패 표시 방식을 따른다.
- 2026-12-21 22:50 계획 (판정: 적당 — 완료 조건마다 단계와 확인 방법이 있고, 요구 밖 기능 없음)
  1. 테스트 먼저 → 검증: 구현 전 실패 확인
  2. 구현 → 검증: pytest, ruff
  3. GLOSSARY → 검증: 읽어 확인
  4. 실제 확인 1회 → 검증: 출력 기록
- 2026-12-21 22:52 사용자 계획·실제 확인 1회 승인
- 2026-12-21 22:54 테스트 먼저 작성 — 구현 전 9 failed (AttributeError)
- 2026-12-21 22:56 구현 — 새 테스트·#226 테스트 22 passed, ruff 통과
- 2026-12-21 22:58 실제 확인 1회 (KRX 2회 호출). 첫 시도는 scratchpad 스크립트가 원래 폴더 코드를 불러 AttributeError 로 끝났고, 함수가 없어 KRX 호출은 없었다. PYTHONPATH 로 worktree 를 지정해 다시 실행.
- 2026-12-21 23:00 전체 pytest·ruff 통과, PR 작성

## 수행한 변경

- `tradingagents/dataflows/market_regime.py` — `BREADTH_MARKETS`, `MarketBreadth`, `compute_market_breadth`(순수 계산), `render_market_breadth`(한국어 블록), `get_market_breadth(trade_date)`(시장별 `krx_query` 1회, 예외 없음) 추가
- `tests/test_market_breadth.py` 신규 — 테스트 9개
- `GLOSSARY.md` — "시장 폭" 항목 추가

## 설계 결정 변경 사항

- 이슈 제목의 "이동평균 위 종목 비율" 은 본문 결정(2026-12-19)대로 넣지 않았다.
- 거래량 0 종목(거래정지)은 집계에서 뺀다. 등락률이 0 으로 와서 보합으로 잘못 세지기 때문.
- 분석일이 휴일이면 `krx_calendar` 로 직전 영업일을 쓴다 (KRX 호출 없음).
- 거래된 종목이 하나도 없는 응답(빈 표, 장 시작 전 등)은 조회 실패로 표시한다.
- `code_artifact.md` 에는 Task 17 항목이 없어 반영할 곳이 없다.

## 검증 결과

- `pytest tests/test_market_breadth.py tests/test_market_regime.py` — 22 passed
- `pytest tests` — 1515 passed, 26 deselected (`integration` 마커, pyproject `addopts` 로 기본 제외)
- `ruff check tradingagents cli tests` — 통과
- 실데이터 (`.env` 의 KRX 계정, 1회, KRX 호출 2회, 2.7초), 분석일 2026-12-18:
  - KOSPI: 상승 389 · 하락 468 · 보합 50 (거래 종목 907)
  - KOSDAQ: 상승 936 · 하락 716 · 보합 95 (거래 종목 1747)
  - 다른 출처와 숫자 대조는 하지 않음 (확인 안 함)

## 위험도

`risk:low` — 민감 영역(데이터 vendor 연동) 1개. 아직 호출처가 없어 파급 범위 해당 없음, 새 코드라 변경 주기 해당 없음.

## 다음 작업 핸드오프

- #228 블록 주입: `get_index_regimes(trade_date)` 와 `get_market_breadth(trade_date)` 를 이어 붙이면 된다. 둘 다 예외 없이 실패 문구를 돌려준다.
- 분석일이 장중의 오늘이면 장중 등락률이 들어간다. #226 지수 국면과 같은 동작이다.

## 회고

- scratchpad 에 둔 확인 스크립트는 editable 설치 때문에 원래 폴더 코드를 불러온다. `worktree.md` "검사와 실행" 에 `python -m` 만 있고 스크립트 실행 경우는 없다 → `PYTHONPATH=$PWD` 를 붙이라는 한 줄 제안. 실제 확인 횟수 제한이 있는 vendor 에서 헛 실행 1회를 쓸 뻔했다 (이번에는 KRX 호출 전에 실패).
- 제기하지 않음

| 멈춤 시각 | 이유 | 다시 시작 시각 |
|---|---|---|
| 22:51 | 계획·실제 확인 승인 대기 | 22:52 |
| 23:02 | PR #345 올림, 사용자 지시 대기 | |
