# [#292] 25b. 분석일 검사를 한 곳으로, CLI 도 KST 기준

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/292
- PR: https://github.com/timonPark/TradingAgents-KR/pull/342
- 브랜치: refactor/292-analysis-date-kst
- 작업 기간: 2026-12-21 ~ 2026-12-21

## 수행한 변경

- `tradingagents/dataflows/date_window.py` — `validate_analysis_date(value, *, allow_future=False)` 신규. 정규형 `YYYY-MM-DD` 와 "KST 오늘보다 뒤면 거부" 를 여기서 정한다. 문구는 기존 그래프 문구 그대로.
- `tradingagents/graph/trading_graph.py` — `_validate_trade_date` 삭제, 세 호출처가 `validate_analysis_date` 를 부른다.
- `cli/prompts.py` — `parse_analysis_date` 가 느슨하게 읽어(공백 제거, `2026-9-3` → `2026-09-03`) 정규형으로 고친 뒤 공통 함수에 넘긴다. 미래 오류는 기존 CLI 문구(`... is in the future`)로 다시 낸다. `date.today()` 제거.
- `cli/selections.py` — 분석일 질문 기본값 두 곳을 `datetime.now()` → `get_current_date()`(KST). 쓰이지 않게 된 `import datetime` 삭제.
- `tradingagents/backtest.py` — `_canonical` 이 형식 검사를 베끼지 않고 `validate_analysis_date(..., allow_future=True)` 를 쓴다. 문구(`grid dates must ...`)와 끝 날짜 자르기는 그대로.
- `tests/test_analysis_date_kst.py` 신규 — TZ=UTC + 시계 UTC 15:30(KST 다음날 00:30) 고정에서 CLI 가 KST 오늘을 받고 내일을 거부, 질문 기본값이 KST 오늘, 그래프와 판정 일치, CLI 느슨한 입력/그래프 정규형만, 백테스트 형식 공유·미래 끝 날짜 자르기.
- `tests/test_cli_headless.py` — "내일" 계산을 로컬 `date.today()` → KST `get_current_date()` (준비 코드만).
- `tests/test_tool_date_enforcement.py` — `get_current_date` 바꿔 끼우는 위치를 `date_window` 로 (준비 코드만).

## 설계 결정 변경 사항

없음. (공통 함수 위치·CLI 느슨한 입력 유지는 이슈 등록 때 정한 대로.)

## 검증 결과

- `.venv/bin/pytest tests` — 1485 passed, 26 deselected
- `TZ=UTC .venv/bin/pytest tests/test_analysis_date_kst.py tests/test_cli_headless.py tests/test_tool_date_enforcement.py tests/test_backtest.py tests/test_memory_pointintime.py` — 146 passed
- 새 테스트가 실패할 수 있는지: `cli/prompts.py`·`cli/selections.py` 를 origin/main 으로 되돌리면 `test_the_cli_takes_kst_today_and_refuses_kst_tomorrow`, `test_the_cli_date_question_defaults_to_kst_today` 2건 실패 확인
- `.venv/bin/ruff check tradingagents cli tests` — 통과
- grep `date.today()|datetime.now()|strptime` in `cli/`·`backtest.py`: 남은 것은 로그 시각(`cli/display.py`), 결과 파일명 스탬프(`backtest.py:218`), KST 오늘 문자열 파싱(`backtest.py:62`), CLI 느슨한 읽기(`prompts.py`) — 분석일 판정·형식 검사 아님
- 외부 vendor 호출 없음 (실행 1회당 0회), 실제 실행 확인 대상 아님

## 위험도

- 파급 범위: 해당 (그래프 실행 입구의 날짜 검사) / 변경 주기: 낮음 / 민감도: 해당 없음 → `risk:low`

## 다음 작업 핸드오프

에픽 #290 의 마지막 하위 이슈. 머지 후 에픽 완료 조건 확인 및 구조 점검 시점 (직전 점검 2026-12-20 사실 먼저 알리기).

## 회고

- 제안: 워크트리(`.claude/worktrees/*`)에는 `.venv` 가 없어 CLAUDE.md §4.3 의 `.venv/bin/` 명령이 그대로는 실패한다. 원래 폴더의 `.venv` 절대경로를 쓰라는 한 줄이 있으면 헤맴이 준다.
- 제기하지 않음
