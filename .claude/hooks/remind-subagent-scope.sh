#!/usr/bin/env bash
# PreToolUse(Agent) 훅: 서브에이전트 호출을 막지 않고 쓰임새를 상기시킨다 (#329).
# permissionDecision 을 비워 두어 권한 확인은 평소대로 진행되고,
# additionalContext 만 도구 결과 옆에 Claude 에게 보인다.
# 근거: https://code.claude.com/docs/en/hooks "PreToolUse decision control", "Add context for Claude"
cat >/dev/null
jq -n --arg msg "여러 이슈 동시 처리는 \`open-issue\` 로 합니다 (이슈마다 \`/open-issue <번호>\`). 서브에이전트(Agent 도구)는 한 이슈 안의 보조 작업(코드 리뷰, 새 눈 검토, 문서 비교 조사)에만 쓰고 이슈를 통째로 맡기지 않습니다. 절차: docs/workflow/parallel-issues.md" \
  '{hookSpecificOutput: {hookEventName: "PreToolUse", additionalContext: $msg}}'
exit 0
