---
name: issue
description: GitHub 하위 이슈 하나를 docs/workflow/ 처리 문서대로 worktree 에서 처리해 PR 을 올리고 멈춥니다. 기록이 있으면 진행 이력 다음 단계부터 이어갑니다. 사용법 /issue <이슈 번호> [답]
disable-model-invocation: true
allowed-tools: Bash(date *) Bash(git fetch *) Bash(git worktree add *) Bash(git worktree list *) Bash(git worktree remove .claude/worktrees/*) Bash(git switch *) Bash(git status *) Bash(git diff *) Bash(git log *) Bash(git add *) Bash(git commit *) Bash(git merge origin/main) Bash(git push -u origin feat/*) Bash(git push -u origin fix/*) Bash(git push -u origin refactor/*) Bash(git push -u origin test/*) Bash(git push -u origin docs/*) Bash(git push -u origin chore/*) Bash(git push origin feat/*) Bash(git push origin fix/*) Bash(git push origin refactor/*) Bash(git push origin test/*) Bash(git push origin docs/*) Bash(git push origin chore/*) Bash(gh issue view *) Bash(gh issue list *) Bash(gh issue edit *) Bash(gh pr create *) Bash(gh pr view *) Bash(gh pr edit *) Bash(gh pr checks *) Bash(../../../.venv/bin/ruff check *) Bash(../../../.venv/bin/pytest *)
---

첫 인자의 이슈 번호를 처리 문서대로 처리합니다. 번호가 없으면 묻습니다. 번호 뒤의 글은 이 이슈가 멈춘 곳에 대한 사용자 답(피드백, 질문의 답, 머지 승인)입니다.

1. 처리 문서를 읽습니다: `CLAUDE.md`, `docs/workflow/issue-start.md`, `docs/workflow/worktree.md`, `docs/workflow/progress-log.md`, `docs/workflow/branch-types.md`, `docs/workflow/asking.md`, `docs/workflow/result-report.md`, `docs/workflow/code-review.md`, `docs/workflow/commit-pr.md`, `docs/workflow/real-check.md`, `docs/workflow/retrospective.md`.
2. 이 이슈의 worktree 와 기록을 찾습니다. 기록은 작업 브랜치에만 있으므로 worktree 안을 봅니다.
   - `git worktree list` 에서 `.claude/worktrees/<번호>-*` 를 찾고, 있으면 그 안의 `work_history/*-<번호>-*.md` 를 봅니다.
   - 둘 다 없으면 `issue-start.md` 의 1단계부터 시작합니다.
   - 기록이 있으면 "진행 이력" 의 마지막 항목과 "멈춤 표" 를 읽습니다. 멈춤 표 마지막 줄의 "다시 시작 시각" 이 비어 있으면 `date '+%Y-%m-%d %H:%M'` 으로 채웁니다. 번호 뒤의 답을 반영해 마지막 항목의 **다음 단계부터** 이어갑니다. 끝난 단계를 다시 하지 않습니다.
3. 문서의 순서를 따릅니다. 단계가 "끝난 상태" 에 이르면 진행 이력 끝에 한 줄을 더하고 다음 단계로 갑니다. 시각은 `date` 출력 그대로 씁니다.
4. `progress-log.md` "멈추는 곳" 에서만 멈춥니다. 멈출 때 멈춤 표에 한 줄을 쓰고 커밋·푸시한 뒤, 무엇을 기다리는지 한 줄로 알리고 답을 `/issue <번호> <답>` 형태로 달라고 합니다. 이 스킬의 `allowed-tools` 는 사용자의 다음 메시지까지만 유효해서, 그냥 답하면 뒤의 커밋·푸시·PR 에서 권한 확인이 뜹니다.
5. PR 을 올리면 멈춥니다. 다음 이슈를 시작하지 않습니다.
6. 머지(`gh pr merge`)와 에픽 닫기(`gh issue close`)는 `allowed-tools` 에 없습니다. 사용자가 승인한 뒤 `worktree.md` "머지 전" 을 확인하고 실행하며, 그때 뜨는 권한 확인을 그대로 둡니다. main 푸시와 강제 푸시는 하지 않습니다.
