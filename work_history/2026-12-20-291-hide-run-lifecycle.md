# [#291] 실행 입구 뒤 생애 메서드를 그래프 안쪽으로

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/291 (에픽 #290)
- PR: https://github.com/timonPark/TradingAgents-KR/pull/293
- 브랜치: refactor/291-hide-run-lifecycle
- 작업 기간: 2026-12-20 ~ 2026-12-20

## 수행한 변경

- `tradingagents/graph/trading_graph.py`: 생애 메서드 8개(`begin_checkpoint` · `checkpoint_input` · `end_checkpoint` · `checkpoint_scope` · `create_run_state` · `stream_run` · `record_decision` · `clear_checkpoint_on_success`)에 `_` 를 붙임. "CLI 가 이것을 쓴다" 는 #267 이전 docstring 3곳을 지금 동작에 맞게 고침
- `tests/graph_doubles.py`: `CliRunMixin` 은 `run` 하나만 흉내 냄 (`steps` 걸음을 `on_step` 에 넘기고 `run_start`/`done` 을 낸 뒤 `RunResult`). `RunMixin.run` 은 tuple 대신 `RunResult` 를 돌려줌
- `tests/test_cli_memory_log.py`: 가짜 그래프가 생애 메서드 대신 `steps` 만 가짐. 순서 확인 테스트 `test_cli_run_uses_the_memory_log_like_propagate` 삭제 (`test_graph_end_to_end` 의 `test_a_completed_run_records_its_decision_and_clears_its_checkpoint` 가 실제 그래프로 확인). 실제 그래프의 `record_decision` 을 부르는 테스트 3개는 `test_memory_log.py` 로 이동
- `tests/test_rating_integrity.py`: CLI 가짜 그래프를 `steps` 한 줄로
- 그래프 자신의 테스트 7개 파일: 호출 이름만 새 이름으로

## 설계 결정 변경 사항

없음 (이슈에 적은 등록 시 결정대로: API 대역은 `propagate` 를 그대로 쓰고 반환값만 바꿈, 대상은 8개만)

## 검증 결과

- 생애 메서드 이름 grep (`grep -rnwE`, `cli/` `api/` `tradingagents/` 와 `graph_doubles` · `test_cli_memory_log` · `test_rating_integrity` · `test_api_runs`): 전 30곳(그래프 파일 제외) → 후 0곳. 그래프의 공개 정의 8개 → 0개
- `.venv/bin/pytest tests` — 전(main) 1481 passed → 후 1480 passed. 차이 1개는 지운 `test_cli_run_uses_the_memory_log_like_propagate`. 바뀐 assert 줄은 메서드 이름 `_` 붙이기와 옮긴 테스트 3개뿐 (전 결과는 2026-12-21 main 워크트리에서 측정)
- `.venv/bin/ruff check tradingagents cli tests` — 통과
- 제품 동작은 그래프 안 이름 바꾸기뿐이라 vendor 호출을 더하지 않음
- 실제 실행 (사용자 요청, 2026-12-20 18:50 KST): `tradingagents --ticker 005930 --date 2026-12-18 --analysts market --save --no-show --no-checkpoint` (간이 haiku / 심층 sonnet, 토론·리스크 1라운드, 결과·메모리 로그는 임시 폴더). 종료 코드 0, 208초. 리포트 트리(`1_analysts`~`5_portfolio`, `complete_report.md`/`.html`) 저장, 상태 로그 `full_states_log_2026-12-18.json` 기록, 메모리 로그에 `[2026-12-18 | 005930 | Underweight | pending]` 결정 기록 (등급 "비중 축소"). 로그에 error·Traceback·KrxBlocked 없음

## 위험도

risk:medium — ① 파급 범위: 분석 실행 핵심 경로(그래프) ② 변경 주기: #266·#267 로 최근 자주 바뀜. ③ 민감 영역(LLM 어댑터·자격증명·vendor)에는 닿지 않음

## 다음 작업 핸드오프

- #292 (25b. 분석일 검사 한 곳으로)
- 범위 밖 발견: `resolve_instrument_context` docstring 도 "CLI 가 부른다" 고 적혀 있음 (지금은 `run` 안에서만 불림)

## 회고

없음. 제기하지 않음
