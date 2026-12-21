# [#307] 등록 양식 보강과 GitHub 하위 이슈·의존 관계

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/307 (에픽 #297)
- PR: https://github.com/timonPark/TradingAgents-KR/pull/322
- 브랜치: docs/307-registration-template
- 작업 기간: 2026-12-21 ~ 2026-12-21

## 진행 이력

- 2026-12-21 13:05 이슈·에픽 읽음. 선행 #301 CLOSED 확인. worktree `.claude/worktrees/307-registration-template` 만듦
- 2026-12-21 13:05 브레인스토밍: 등록 양식에 절 넷 더하기, 발행에 GitHub 관계 명령, 처리 시작의 선행 확인이 그 값을 읽게, PR 전 출력 확인. 만들지 않을 것: 이미 등록된 이슈 본문 고치기. 검증 수단: grep, `gh issue view --json parent,blockedBy`. 지난 기록: `2026-12-16-241-registration.md` (등록 절차 이식, 양식 구조 참고)
- 2026-12-21 13:05 계획: 1. `gh` 2.94 플래그 확인 → 검증: `--help` 2. 문서 셋 고침 → 검증: grep 3. 에픽 26 남은 하위 이슈에 관계 걸기 → 검증: `gh issue view`. 판정: 적당 (완료 조건 셋에 하나씩 대응, 더한 기능 없음)
- 2026-12-21 13:06 구현과 관계 걸기 끝, ruff·pytest 통과
- 2026-12-21 13:06 PR #322 올림, 멈춤

## 수행한 변경

- `docs/workflow/registration.md`: 에픽 양식에 "놓치기 쉬운 경우"·"이러면 실패", 하위 이슈 양식에 "입력과 출력"·"확인 방법". 발행 4에 `--parent`·`--blocked-by`, 발행 6(관계 읽어 확인, 나중에 걸고 푸는 명령) 신규
- `docs/workflow/issue-start.md` 선행 확인: `gh issue view <n> --json blockedBy` 를 먼저 읽고, 관계가 없는 예전 이슈는 본문 `선행:` 줄로
- `docs/workflow/result-report.md`: "출력이 다 있는지 확인한다" 절 (PR 전에 이슈 "입력과 출력" 의 출력을 하나하나 확인)

## 설계 결정 변경 사항

- "처리를 마치기 전 출력 확인" 규칙은 처리 시작 문서가 아니라 PR 전 검사 문서(`result-report.md`)에 넣었다. 확인 시점이 PR 전이기 때문

## 검증 결과

- `gh` 2.94: `gh issue create --parent/--blocked-by`, `gh issue edit --add-sub-issue/--add-blocked-by/--remove-*` 가 `--help` 에 있음 (2026-12-21 확인)
- 실제로 건 관계 (에픽 26 의 열린 하위 이슈 #307·#309, 테스트용 이슈는 만들지 않음):
  - `gh issue edit 297 --add-sub-issue 307,309`, `gh issue edit 309 --add-blocked-by 307`
  - 읽은 결과: `#307 parent=297 blockedBy=` / `#309 parent=297 blockedBy=307:OPEN` / 에픽 `subIssues=309,307`
- 완료 조건 grep: `registration.md` 113 "놓치기 쉬운 경우", 117 "이러면 실패", 149 "입력과 출력", 154 "확인 방법", 90 `--parent`·`--blocked-by`. `issue-start.md` 23 `blockedBy`. `result-report.md` 23 "출력이 다 있는지 확인한다"
- `../../../.venv/bin/ruff check tradingagents cli tests` — 통과
- `../../../.venv/bin/pytest tests` — 1480 passed, 26 deselected (`-m "not integration"`, 문서만 바꾼 이슈라 해당 없음)
- `CLAUDE.md` 193줄 (바꾸지 않음)

## 위험도

risk:low — ① 파급 범위: 이후 이슈 등록·처리 시작 절차. ②·③ 해당 없음. 문서만이라 `git revert` 로 되돌릴 수 있다. 걸어 둔 GitHub 관계는 `--remove-sub-issue`·`--remove-blocked-by` 로 풀 수 있다

## 다음 작업 핸드오프

- 다음 하위 이슈: #309 (26l. `/issue` 스킬). GitHub 의존 관계로 #307 에 막혀 있어, 이 PR 머지 뒤 #307 이 닫히면 시작할 수 있다

## 회고

없음. 이 이슈에서 따로 겪은 환경 문제 없음.

| 멈춤 시각 | 이유 | 다시 시작 시각 |
|---|---|---|
| 2026-12-21 13:06 | PR #322 올림, 리뷰·머지 승인 대기 | |
