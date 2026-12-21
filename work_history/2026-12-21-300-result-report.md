# [#300] 결과 보고: 지금 돌린 것만, 건너뛴 테스트, 전체 검사, 옛 이름 grep

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/300 (에픽 #297)
- PR: https://github.com/timonPark/TradingAgents-KR/pull/315
- 브랜치: docs/300-result-report
- 작업 기간: 2026-12-21 ~ 2026-12-21

## 수행한 변경

- `docs/workflow/result-report.md` 신규: 이슈의 다섯 규칙 (지금 돌린 것만 말하기, PR 전 `ruff`·전체 `pytest tests`, skipped·deselected 는 통과가 아님, 옛 이름 grep, PR·기록 근거는 이번 결과만)
- `CLAUDE.md` §4.3: 관련 테스트 줄에 "PR 전 `ruff` 와 전체 `pytest tests`" 를 붙이고, 결과 보고 요약과 링크 한 줄 추가 (191줄 → 192줄, 에픽 "동시 처리 조건" 의 한 줄 이내)

## 설계 결정 변경 사항

없음.

## 검증 결과

모두 2026-12-21 worktree 에서 이번에 돌린 결과입니다.

- 완료 조건 1: `CLAUDE.md` §4.3 112줄과 `docs/workflow/result-report.md` 에 다섯 규칙이 있다.
- 완료 조건 2: `grep -rn "deselected\|skipped" CLAUDE.md docs/workflow` — 변경 전 결과 없음(exit 1), 변경 후 `CLAUDE.md:112` 와 `docs/workflow/result-report.md` 10·23·25·27줄이 나와 위 규칙을 가리킨다.
- `wc -l CLAUDE.md` — 192
- `../../../.venv/bin/ruff check tradingagents cli tests` — All checks passed!
- `../../../.venv/bin/pytest tests -q -p no:cacheprovider` — 1480 passed, 26 deselected, 1 warning in 19.48s. deselected 26개는 `pyproject.toml` 의 `-m "not integration"` 이 뺀 외부 서비스 테스트이고, 이번 변경(문서만)에 걸린 것이 없어 돌리지 않음. skipped 0개.
- 외부 의존 없음 (문서만 변경).

## 위험도

`risk:low`. ① 파급 범위: 에이전트 작업 절차 문서라 모든 이후 이슈의 보고 방식에 영향 (해당). ② 변경 주기: 작업 규칙 문서는 에픽 #297 에서 자주 바뀌는 중 (해당 안 됨). ③ 민감도: 코드·자격증명·vendor 연동 변경 없음 (해당 안 됨).

## 다음 작업 핸드오프

- 같은 에픽의 다른 하위 이슈가 `CLAUDE.md` 를 동시에 고친다. 머지 때 충돌이 나면 `docs/workflow/worktree.md` "충돌" 대로 풀고 200줄 이하인지 다시 센다.
- #309 (26l) 의 `/issue` 스킬이 PR 전 전체 검사 단계를 넣을 때 이 문서를 가리키면 된다.

## 회고

없음. 제기하지 않음.
