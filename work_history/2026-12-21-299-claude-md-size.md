# [#299] CLAUDE.md 분량 200줄 상한

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/299 (에픽 #297)
- PR: https://github.com/timonPark/TradingAgents-KR/pull/311
- 브랜치: docs/299-claude-md-size
- 작업 기간: 2026-12-21 ~ 2026-12-21

## 수행한 변경

- `CLAUDE.md` §4.4: 분량 규칙 한 줄. `CLAUDE.md` 와 `@` 로 가져오는 모든 파일(중첩 포함), `paths` 가 없는 `.claude/rules/` 파일을 합쳐 200줄 이하, 넘으면 링크 문서나 `paths` 가 있는 rules 파일로 옮김 (공통 하네스 `CLAUDE-snippet.md` "CLAUDE.md size", #69·#72)

## 설계 결정 변경 사항

없음

## 검증 결과

- 줄 수 (2026-12-21, worktree): `grep -c '^@' CLAUDE.md` → 0 (가져오는 파일 없음), `.claude/rules/` 없음, `wc -l < CLAUDE.md` → 191 (변경 전 190). 합계 191 ≤ 200
- `../../../.venv/bin/ruff check tradingagents cli tests` — 통과
- `../../../.venv/bin/pytest tests` — 1480 passed, 26 deselected (`-m "not integration"`, 문서만 바꾼 이슈라 해당 없음)

## 위험도

risk:low — ① 파급 범위: 이후 규칙 추가 방식. ②·③ 해당 없음. 문서 한 줄이라 `git revert` 로 되돌릴 수 있다

## 다음 작업 핸드오프

- 다음 하위 이슈: #300 (26c. 결과 보고). 남은 여유 9줄. 이후 하위 이슈는 자세한 절차를 `docs/workflow/` 에 두고 `CLAUDE.md` 에는 요약·링크만 더해야 한다

## 회고

없음. 이 이슈에서 따로 겪은 환경 문제 없음.
