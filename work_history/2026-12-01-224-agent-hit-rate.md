# [#224] 분석가별 등급 적중률·평균 알파 계산

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/224
- PR: https://github.com/timonPark/TradingAgents-KR/pull/235
- 브랜치: feat/224-agent-hit-rate
- 작업 기간: 2026-12-01

## 수행한 변경

- `tradingagents/backtest.py`
  - `_score(rating, alphas)` 분리 — `summarize()` 안의 한 등급 채점(적중률·평균 알파)을 떼어 최종 등급·분석가 등급 채점이 함께 쓴다. 동작 변경 없음 (커밋 분리).
  - `score_agent_ratings(pairs)` 추가 — `pair_agent_ratings`(#223) 결과로 분석가별·등급별 `RatingScore` 를 돌려준다.
    - 방향 규칙은 `_DIRECTION` 공유. Hold 는 `hit_rate=None`.
    - 등급을 못 읽은 분석가는 그 항목에서 빠진다. 알파를 읽을 수 없는 항목은 건너뛴다.
    - 순서 고정: 에이전트는 `AGENT_REPORT_FILES` 순서, 등급은 매수 → 매도.
- `tests/test_backtest.py` — 테스트 5개 추가.

## 설계 결정 변경 사항

- 최종 등급이 REVIEW(등급을 읽지 못함)인 항목도 분석가 채점에는 포함된다. 분석가 등급은 최종 등급과 별개로 각자 방향을 주장하기 때문. (`summarize()` 는 최종 등급 채점에서 REVIEW 를 빼는 기존 동작 유지.)

## 검증 결과

- `pytest tests/test_backtest.py` — 39 passed (리팩터 커밋 시점 34 passed)
- `pytest tests` — 1337 passed
- `ruff check tradingagents api cli tests` — 통과
- 실데이터 실행 (정산 짝 297건): 분석가 10명 모두 등급별 점수가 나온다. 예) market `Underweight` n=43 적중 44% / `Buy` n=1. 칸마다 표본 차이가 커서 #225 의 "표본 부족" 표시가 필요하다.

## 위험도

`risk:low` — 새 함수 추가와 순수 분리. 파급 범위·변경 주기·민감 영역 중 해당 없음에 가까우나, 백테스트 요약 경로(`summarize`)를 건드려 파급 범위 1개로 본다.

## 다음 작업 핸드오프

- #225 (16c): `score_agent_ratings` 와 `pair_agent_ratings().unmatched` 를 CLI `backtest` 요약에 한국어 표로 출력. 표본 부족 기준값 결정 필요.
- 범위 밖 발견 (#223 작업 중): `api/reports_store.py` 의 `_ALLOWED_FOLDERS` 는 `analysts` 등인데 실제 리포트 폴더는 `1_analysts`·`2_research` 처럼 번호가 붙어 있어, `/api/reports/{id}` 의 `files` 에 `complete_report.md` 하나만 담긴다. 웹 리포트 화면의 섹션 탭이 비어 보일 것으로 추정. 기존 동작이며 이번 범위에서 수정하지 않음.
