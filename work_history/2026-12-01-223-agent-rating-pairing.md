# [#223] 정산된 메모리 로그 항목과 리포트 분석가 등급 짝짓기

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/223
- PR: https://github.com/timonPark/TradingAgents-KR/pull/234
- 브랜치: feat/223-agent-rating-pairing
- 작업 기간: 2026-12-01

## 수행한 변경

- `tradingagents/report_tree.py` 신규 (68줄)
  - `api/reports_store.py` 의 리포트 헤더(최종 등급·분석일)·에이전트 등급 읽기 코드를 그대로 옮겼다.
  - 공개 이름: `REPORT_ID_PATTERN`, `reports_root`, `rating_from_header_line`, `read_header`, `read_agent_ratings`.
- `api/reports_store.py` 수정 — 옮긴 함수를 `report_tree` 에서 가져다 쓴다. 기존 비공개 이름(`_read_header` 등)으로 별칭을 붙여 본문은 바꾸지 않았다. `api/routes/reports.py` 가 가져가는 `rating_from_header_line` 도 그대로 노출.
- `tradingagents/backtest.py` 수정 — `AgentRatingPairs`, `pair_agent_ratings(entries, results_dir)` 추가.
- `tests/test_backtest.py` — 짝짓기 테스트 6개 추가.

## 설계 결정 변경 사항

- 같은 (종목, 분석일) 리포트가 여럿이면 **가장 최근 리포트** 하나를 쓴다 (이슈의 "결정 필요" 항목, 사용자 승인).
- 리포트 읽기 코드는 `tradingagents/` 로 옮겨 공유 (이슈의 "결정 필요" 항목, 사용자 승인). CLI 가 `api/` 에 의존하지 않게 하기 위함.
- 분석일 헤더가 없는 리포트는 어느 항목의 것인지 알 수 없어 짝이 되지 않는다.
- 발견: `run_backtest` 는 리포트를 저장하지 않는다(`save_reports` 는 CLI·웹 러너만 호출). 그래서 백테스트 전용 메모리 로그에서는 짝이 나오지 않고, 실사용 메모리 로그(`~/.tradingagents/memory/trading_memory.md`)와 `results_dir/reports` 에서만 나온다. #225 에서 출력 방식을 정할 때 고려.

## 검증 결과

- `pytest tests/test_backtest.py tests/test_api_reports.py tests/test_agent_ratings.py` — 통과
- `pytest tests` — 1332 passed
- `ruff check tradingagents api cli tests` — 통과
- 실데이터 실행: 메모리 로그 646건 중 정산 298건 → 짝 297건, unmatched 1건. 에이전트 10명 등급이 모두 읽힌 리포트 288건. 같은 (종목, 분석일)에 리포트가 여럿인 정산 항목 13건.

## 위험도

`risk:low` — 파급 범위(웹 리포트 API 가 옮긴 코드를 거침) 1개 해당. 변경 주기·민감 영역 해당 없음.

## 다음 작업 핸드오프

- #224 (16b): `pair_agent_ratings` 결과로 분석가별 적중률·평균 알파 계산. `_DIRECTION` 을 공유할 것.
- `code_artifact.md` 에 Task 16 절이 아직 없다. Task 15 때처럼 별도 docs 이슈로 반영 필요.
