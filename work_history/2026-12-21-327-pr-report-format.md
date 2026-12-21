# [#327] PR 보고 형식: PR 링크·핵심 한 문장·확인 필요

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/327 (에픽 #325)
- PR: https://github.com/timonPark/TradingAgents-KR/pull/331
- 브랜치: docs/327-pr-report-format
- 작업 기간: 2026-12-21 ~ 2026-12-21

## 처리 시작

- 만들 것: `commit-pr.md` "PR 보고" 절(3줄 형식, 여러 PR 하나씩 나열, 뒤에 화면 변화·검사 결과·회고), `CLAUDE.md` §2 기존 PR 보고 줄(42행)에 가리키는 문장 덧붙임
- 만들지 않을 것: 커밋·PR 본문 양식 변경(#304 범위), 에픽이 다른 하위 이슈에 맡긴 파일
- 완료 조건: 절과 "하나씩 나열" 문장이 있음 / CLAUDE.md 가 그 절을 가리킴 / CLAUDE.md 200줄 이하
- 검증 수단: `grep`, `wc -l`
- 지난 기록: `2026-12-21-304-commit-pr-format.md` (commit-pr.md 를 만든 작업, 절 구성을 따름)
- 덧붙일 줄은 41행(PR 본문)이 아니라 PR 보고를 다루는 42행으로 정함 (사용자 확인, 2026-12-21)

## 수행한 변경

- `docs/workflow/commit-pr.md`: "화면 변화 보고" 앞에 "## PR 보고" 절 신규 (+13줄)
- `CLAUDE.md` §2 42행 끝에 "PR 보고는 PR 마다 링크·핵심 한 문장·확인 필요로 시작합니다" 와 링크 덧붙임 (줄 수 변화 없음)

## 설계 결정 변경 사항

없음. `code_artifact.md` 와 달라진 지점: 없음 (작업 규칙 문서만 바꿈).

## 검증 결과

외부 의존 없음 (문서만). 2026-12-21 이 worktree 에서 실제로 돌린 결과:

- `grep -n "## PR 보고\|하나씩 나열" docs/workflow/commit-pr.md` → 54행 `## PR 보고`, 64행 "위 형식을 PR 마다 하나씩 나열합니다"
- `grep -n '"PR 보고"' CLAUDE.md` → 42행
- `wc -l CLAUDE.md` → 193

## 다음 작업 핸드오프

- 이슈 "확인 방법" (다음 PR 보고가 이 형식으로 나오는지)은 이 PR 보고 자체와 이후 PR 보고에서 사용자가 확인.
- 27c 도 `CLAUDE.md` §2 에 한 줄을 더하므로, 먼저 머지되는 쪽 뒤에 충돌이 나면 `worktree.md` "충돌" 대로 merge 로 푼다.

## 회고

없음. 제기하지 않음.
