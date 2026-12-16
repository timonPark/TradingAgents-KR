# [#242] 회고·실수 문제집

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/242
- PR: https://github.com/timonPark/TradingAgents-KR/pull/247
- 브랜치: docs/242-retrospective
- 작업 기간: 2026-12-16

## 수행한 변경

- `docs/workflow/retrospective.md` 신규 — 공통 하네스 `docs/issue-workflow/README.md` 의 "회고" 와 "실수 문제집" 을 이식
  - 회고 시점·대상·근거, 볼 영역 8개, 걸러내기 질문 3개, 쓰는 법, "제안만 한다"
  - 실수 문제집 양식(`work_history/mistakes.md`), 더하기·쌓기 규칙, 채점 표와 "막힘" 줄
- `CLAUDE.md` §3 — work_history 양식에 "회고" 절 추가, 요약 한 줄·링크
- `work_history/mistakes.md` 신규 — 이번 회고에서 나온 항목 1개

## 설계 결정 변경 사항

- **회고 시점**: 하네스는 머지 뒤 회고하고 최종 기록을 기본 브랜치에 커밋하지만, 이 저장소는 `main` 직접 커밋 금지(§4.6)라 PR 을 올린 뒤 작업 브랜치 기록에 써서 PR 과 함께 머지한다.
- **"막힘" 줄**도 머지 뒤가 아니라 같은 PR 에서 더한다 (같은 이유).
- **후속 이슈 제안**: 회고는 매번 이슈 등록을 제안하지 않는다. 사용자가 회고를 읽고 채택한 것만 등록한다 (사용자 피드백 "후속 이슈 후보 제안 금지" 와 맞춤).
- 하네스의 after 단계 번호(after 1·5·6) 참조는 이 저장소에 없는 단계라 "PR 을 올린 뒤", "검증 결과" 로 바꿨다.

## 검증 결과

- 완료 조건 대조
  - 회고 영역·걸러내기 질문·작성 양식·실수 문제집 양식·채점 표 — `docs/workflow/retrospective.md` 에 있음
  - `CLAUDE.md` §3 기록 양식에 "회고" 절 — 있음
  - `mistakes.md` 를 언제 만들고 어떻게 쌓는지 — "실수 문제집" 절에 있음
- 하네스 전용 값 grep (`영어`, `issue/`, `work_history.sh`, `project-status`, 마일스톤, `after N`) — 일치 없음
- `ruff check tradingagents cli tests` (`.venv/bin/ruff`) — 통과 (코드 변경 없음)
- 실제 실행 확인 — 외부 의존 없음 (문서 변경)
- 채점 (작업 규칙 변경 이슈) — 이 PR 전에는 실수 문제집이 없어 관련 항목 없음

## 위험도

`risk:low` — 작업 규칙 문서 변경. 파급 범위(작업 절차) 1개.

## 다음 작업 핸드오프

- #243 (19e) 구조 점검 — #241(PR #246) 머지 후 시작.

## 회고

1. 도구: `CLAUDE.md` §4.3 의 검사 명령을 실제로 도는 형태(`.venv/bin/ruff check tradingagents cli tests` 또는 가상환경 활성화 후)로 적는다
   - 일어난 일: #239 에서 `ruff check ...` 가 "command not found" 로 실패해 `.venv/bin/ruff` 로 다시 돌렸다. #240·#241·#242 에서도 처음부터 `.venv/bin/ruff` 를 써야 했다
   - 고칠 곳: `CLAUDE.md` §4.3 첫 줄 (`pytest` 도 같은 방식)
   - 이미 막혀 있나: 아니오. README 는 `source .venv/bin/activate` 를 안내하지만 CLAUDE.md 의 명령은 활성화를 전제로 해 에이전트 셸에서는 그대로 실패한다
   - 환경 탓인가: 예. 문서의 명령을 그대로 치면 실패한다
   - 되풀이되나: 예. 세션마다 셸이 새로 시작돼 활성화가 유지되지 않는다 (오늘 이슈 4개 모두 해당)

제기하지 않음:
- zsh 에서 따옴표 없는 글롭(`--include=*.py`)으로 grep 이 실패: 내 실수(셸 규칙대로 따옴표를 썼으면 피함). 실수 문제집 1번에 기록
- #241 에서 하네스에 없는 예외 규칙(목록 확인 생략)을 넣었다가 스스로 지움: 커밋 전에 바로잡았고 되풀이 근거 없음
