# [#337] 27g. 모든 이슈는 open-issue 로 넘긴다

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/337
- PR: https://github.com/timonPark/TradingAgents-KR/pull/338
- 브랜치: docs/337-all-issues-open-issue
- 작업 기간: 2026-12-21 ~ 2026-12-21

## 처리 시작

- 선행: 없음 (#336 과 동시에 처리)
- 계획: `CLAUDE.md` 38행, `parallel-issues.md` 제목·첫 단락을 "개수와 상관없이 모든 이슈" 로 고침. 28행(서브에이전트 절)의 "여러 이슈를 동시에 처리할 때도 마찬가지" 는 완료 조건 grep 에 걸려 사용자 확인 후 함께 지움.
- 판정: 적당 (문장 교체만, 줄 수 변화 없음)

## 수행한 변경

- `CLAUDE.md` 38행: "여러 이슈 동시 처리는" → "이슈 처리는 `open-issue`. 개수와 상관없이 모든 이슈를…"
- `docs/workflow/parallel-issues.md`: 제목 `# 이슈 넘기기 (open-issue)`, 첫 단락 첫 문장 교체, 28행 둘째 문장 삭제. "## `open-issue`" 절은 건드리지 않음 (#336 몫).

## 설계 결정 변경 사항

없음.

## 검증 결과

- `grep -n "여러 이슈를 동시에" CLAUDE.md docs/workflow/parallel-issues.md` — 결과 없음 (exit 1)
- `grep -n "개수와 상관없이 모든 이슈" ...` — `CLAUDE.md:38`, `parallel-issues.md:3` 두 곳
- `wc -l CLAUDE.md` — 196줄 (변화 없음)

## 다음 작업 핸드오프

- `.claude/hooks/remind-subagent-scope.sh:7` 의 안내 문구가 아직 "여러 이슈 동시 처리는 `open-issue` 로 합니다" 이다. 이 이슈 범위 밖이라 고치지 않음.

## 회고

없음. 제기하지 않음.
