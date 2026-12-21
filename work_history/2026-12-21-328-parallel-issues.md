# [#328] 27c. 여러 이슈 동시 처리는 open-issue 로

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/328 (에픽 #325)
- PR: https://github.com/timonPark/TradingAgents-KR/pull/333
- 브랜치: docs/328-parallel-issues
- 작업 기간: 2026-12-21 ~ 2026-12-21

## 진행 이력

- 2026-12-21 13:20 이슈·에픽 맥락(인계 메모) 읽음, `origin/main` 에서 worktree 만듦
- 2026-12-21 13:20 브레인스토밍: `open-issue` 는 저장소가 아니라 `~/.claude/commands/open-issue.md` 사용자 수준 커맨드. 인계 메모는 원래 폴더의 `.claude/issue-briefs/` 에 쓰이고 새 세션은 원래 폴더(옛 브랜치일 수 있음)에서 열림 → 새 문서에 "넘겨받은 세션은 `origin/main` worktree 의 규칙을 따른다" 를 넣기로 함. `worktree.md` 는 27d 몫이라 고치지 않음
- 2026-12-21 13:20 만들 것: `CLAUDE.md` §2 한 줄, `docs/workflow/parallel-issues.md`. 만들지 않을 것: `open-issue` 커맨드 수정, 훅(27d), `worktree.md`. 검증 수단: 완료 조건마다 `grep`·`wc -l`. 지난 기록: 겹치는 기록 없음 (`grep -ril "open-issue\|issue-briefs" work_history` 결과 없음)
- 2026-12-21 13:20 계획 판정 "적당" — 완료 조건 3개가 모두 한 줄과 새 문서로 채워지고, 요구하지 않은 장치는 없음. 사용자 확인("`open-issue` 를 사용자 수준 커맨드로 밝히고 위치만 적기") 받음
- 2026-12-21 13:29 구현 끝, 완료 조건 확인·ruff 통과
- 2026-12-21 13:33 PR #333 올림, 멈춤

## 수행한 변경

- `CLAUDE.md` §2 "이슈마다 worktree" 다음에 "여러 이슈 동시 처리는 `open-issue`" 한 줄 (193 → 194줄)
- `docs/workflow/parallel-issues.md` 신규: `open-issue` 위치와 하는 일, 메인 세션의 넘기는 순서, 넘겨받은 세션이 `origin/main` worktree 규칙을 따르는 것, 서브에이전트를 쓰는 곳·쓰지 않는 곳

## 설계 결정 변경 사항

없음

## 검증 결과

- 완료 조건 1: `grep -n "open-issue" CLAUDE.md` → 38행 (변경 전 `origin/main` 에는 0건)
- 완료 조건 2: `grep -n "보조 작업" CLAUDE.md docs/workflow/parallel-issues.md` → `CLAUDE.md:38`, `parallel-issues.md:27`
- 완료 조건 3: `wc -l CLAUDE.md` → 194
- `../../../.venv/bin/ruff check tradingagents cli tests` — 통과 (문서만 바꾼 이슈라 pytest 는 돌리지 않음)
- 이슈의 "다음 멀티 에이전트 지시 때 `open-issue` 로 넘기는지" 는 다음 지시 때 사용자가 본다

## 위험도

risk:low — ① 파급 범위: 여러 이슈를 동시에 처리하는 방식. ②·③ 해당 없음. 문서만 바꿔 `git revert` 로 되돌릴 수 있다

## 다음 작업 핸드오프

- 27d 의 상기 훅 문구가 규칙 이름 "여러 이슈 동시 처리는 `open-issue`" 를 가리킨다 (`CLAUDE.md` 38행 굵은 글씨 그대로)

## 회고

- 제안: `open-issue` 커맨드가 사용자 수준(`~/.claude/commands/`)에만 있어 이 저장소의 규칙이 저장소 밖 파일에 기대고, 인계 메모의 "진행 방식" 에 "`origin/main` worktree 의 규칙을 따른다" 가 없어 매번 메인이 "주의" 문단을 손으로 덧붙여야 한다. 커맨드를 저장소 `.claude/commands/` 로 옮기거나 메모 양식에 그 줄을 넣는 것을 제안한다 (이 이슈 범위 밖, 고치지 않음).
- 제기하지 않음
