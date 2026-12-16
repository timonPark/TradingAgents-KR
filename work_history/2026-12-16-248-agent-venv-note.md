# [#248] 검사 명령에 에이전트 셸용 실행 안내 추가

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/248
- PR: https://github.com/timonPark/TradingAgents-KR/pull/249
- 브랜치: docs/248-agent-venv-note
- 작업 기간: 2026-12-16

## 수행한 변경

- `CLAUDE.md` §4.3 — 기존 명령 두 줄 아래에 에이전트 셸용 실행 안내 한 줄 추가 (`.venv/bin/ruff`, `.venv/bin/pytest`)

## 설계 결정 변경 사항

- #242 회고의 원래 제안은 "§4.3 명령 자체를 `.venv/bin/ruff` 로 바꾸기" 였다. 재검토에서 사람(README 대로 가상환경 활성화)과 CI(`ruff check .`, `pytest -q`) 기준 명령까지 바뀌는 문제가 있어, 명령은 두고 안내 한 줄만 더하는 형태로 사용자와 합의했다.
- 이슈는 Task 19 회고에서 나온 일이라 에픽 #238 의 19f 로 넣었다 (등록 시 구현 쪽에서 정함).

## 검증 결과

- 완료 조건 대조
  - §4.3 에 에이전트 셸용 안내 있음 — `git diff main -- CLAUDE.md` 추가 1줄
  - 기존 명령 문구 불변 — diff 에 삭제 줄 없음
  - 안내대로 실행: `ruff check tradingagents cli tests` → `command not found: ruff` (재현), `.venv/bin/ruff check tradingagents cli tests` → All checks passed!, `.venv/bin/pytest -q tests/test_market_regime.py` → 10 passed
- 실제 실행 확인 — 외부 의존 없음 (문서 변경)
- 채점 (작업 규칙 변경 이슈): 실수 문제집 항목 1(zsh 글롭)은 이 변경과 관련 없음 → 관련 항목 없음

## 위험도

`risk:low` — 작업 규칙 문서 한 줄 추가. 파급 범위(작업 절차) 1개.

## 다음 작업 핸드오프

- 에픽 #238 남은 하위 이슈: #243 (19e) 구조 점검.
- 검토 중 발견(범위 밖): CI 의 ruff 는 `ruff check .` (저장소 전체), §4.3 은 `tradingagents cli tests` 세 폴더만 검사한다.

## 회고

없음

제기하지 않음:
- #242 회고 제안의 원래 형태(명령 자체 교체)가 사람·CI 기준을 고려하지 않았다: 사용자 재검토 요청으로 바로잡았고, 회고 제안을 낸 뒤 "더 작은 방법" 을 따져 보지 않은 내 실수. 되풀이 근거는 아직 없음
