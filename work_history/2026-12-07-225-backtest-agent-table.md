# [#225] backtest 요약에 분석가별 적중률 표 출력

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/225
- PR: https://github.com/timonPark/TradingAgents-KR/pull/236
- 브랜치: feat/225-backtest-agent-table
- 작업 기간: 2026-12-07

## 수행한 변경

- `tradingagents/backtest.py`
  - `run_backtest`: 셀마다 `graph.save_reports(final_state, ticker, html=False)` 호출. 리포트는 sweep 폴더(`results_dir/backtest/<run_id>/reports/`)에 남는다. 저장 실패는 `failures` 에 "리포트 저장 실패" 로 남기고 sweep 은 계속.
  - `MIN_AGENT_SAMPLES = 10` (표본 부족 기준), `_AGENT_NAMES` (에이전트 → 리포트 섹션 한국어 표시명, `reporting._SECTIONS` 에서 유도).
  - `BacktestSummary` 에 `by_agent`·`agent_paired`·`agent_unmatched` 추가, `render()` 끝에 분석가별 표(`_render_agents`).
  - `summarize(source, results_dir=None)`: 기본값은 로그와 같은 폴더(sweep 구조).
- `tests/test_backtest.py` — 테스트 9개 추가, `_FakeGraph` 에 `save_reports` 추가.
- CLI(`cli/main.py`) 변경 없음 — `summarize(result).render()` 가 표를 포함.

## 설계 결정 변경 사항

- **리포트 저장 추가 (사용자 승인).** 이슈에는 없었지만, `run_backtest` 가 리포트를 저장하지 않아(#223 발견) backtest 요약의 표가 늘 "짝 없음" 만 나오는 문제가 있었다. 마크다운이면 등급 판독에 충분하므로 HTML 은 쓰지 않는다.
- **표본 부족 기준 n < 10 (사용자 승인).** 10건 미만이면 한 건이 적중률을 10%p 넘게 움직여 비율로 읽기 어렵다.
- 표본 부족 칸은 적중률·평균 알파를 숨기고 "표본 부족" 과 n 만 보인다.
- 표는 rich Table 이 아니라 기존 `render()` 의 목록 형식을 따랐다 (CLI 와 기존 CLI 테스트의 가짜 요약을 건드리지 않기 위함).

## 검증 결과

- `pytest tests/test_backtest.py` — 48 passed
- `pytest tests` — 1346 passed
- `ruff check tradingagents cli tests` — 통과
- 실데이터: `summarize(~/.tradingagents/memory/trading_memory.md, results_dir=~/.tradingagents/logs)` — 짝 297건 · 짝 없음 1건, 분석가 10명 모두 표에 나옴. 예) 시장 분석가 비중 축소 n=43 적중 44% 평균 알파 +5.79%, 매수 n=1 표본 부족. #224 기록과 일치.
- 새 sweep 을 실제로 돌려 리포트가 저장되는지는 확인하지 않았다 (모델 호출 비용). 저장 경로는 `save_reports` 기본값(`results_dir/reports`)이고 sweep 의 `results_dir` 는 run 폴더이므로 `summarize` 기본값과 맞다.

## 위험도

`risk:low` — 파급 범위(백테스트 sweep·요약) 1개. 변경 주기·민감 영역 해당 없음.

## 다음 작업 핸드오프

- #232 (16d): 시장 국면별 적중률. #226(지수 국면) 선행.
- 범위 밖 발견:
  - `BacktestSummary.render()` 의 기존 최종 등급 요약 줄이 영어("Resolved cells", "called the direction" 등)다. i18n 경계(표준 출력 = 한국어)와 어긋난다. 이번 범위에서 수정하지 않음.
  - 실데이터에서 최종 등급(메모리 로그) 비중 축소 248건 vs 포트폴리오 매니저 리포트 등급 비중 축소 254건으로 차이가 있다. 로그의 등급과 리포트 섹션 등급의 판독 경로가 달라서로 추정, 확인 안 함.
- `code_artifact.md` 에 Task 16 절이 아직 없다.
