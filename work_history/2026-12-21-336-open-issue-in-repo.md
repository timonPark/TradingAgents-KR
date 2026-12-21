# [#336] 27f. open-issue 인계 메모에 worktree 줄, 문제집 2건

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/336
- PR: https://github.com/timonPark/TradingAgents-KR/pull/339
- 브랜치: chore/336-open-issue-in-repo
- 작업 기간: 2026-12-21

## 수행한 변경

- 사용자 수준 `~/.claude/commands/open-issue.md` (저장소 밖, 커밋 대상 아님): 인계 메모 "진행 방식" 에 `origin/main` worktree 줄 추가
- `docs/workflow/parallel-issues.md` "## `open-issue`" 절: 같은 이름 우선순위 근거, 저장소에 사본을 두지 않는 이유, 인계 메모의 worktree 줄
- `work_history/mistakes.md`: 19(#329 커밋 본문 양식), 20(#326 머지 뒤 정리 누락) 추가

## 설계 결정 변경 사항

- 이슈 본문은 저장소에 `.claude/commands/open-issue.md` 를 두라고 했으나, 같은 이름이면 사용자 수준이 쓰여 고친 양식이 적용되지 않는다. 사용자 결정(①, 2026-12-21)으로 사용자 수준 파일에 일반 문장 한 줄을 넣었다. 다른 프로젝트에도 해가 없도록 "worktree 를 쓰지 않는 저장소는 건너뛴다" 를 붙였다. 완료 조건 1과 범위 밖 첫 항목이 이에 따라 바뀐다.
- 우선순위 근거: https://code.claude.com/docs/en/skills.md — "personal over project" / "A skill and a file in `.claude/commands/` | The skill." (에픽 댓글에서 확인). 두 커맨드 파일 사이의 규칙은 문서에 없다.

## 검증 결과

- `grep -n origin/main ~/.claude/commands/open-issue.md` — 42행에 추가 확인
- `git diff origin/main -- work_history/mistakes.md` — 삭제된 줄 없음, 18 다음에 19·20
- 실제 `/open-issue` 실행 확인은 다음 이슈를 넘길 때 (확인 안 함)

## 다음 작업 핸드오프

- 다음 `/open-issue <번호>` 실행 때 `.claude/issue-briefs/issue-<번호>.md` 의 "진행 방식" 에 worktree 줄이 있는지 본다.

## 회고

없음. 제기하지 않음.
