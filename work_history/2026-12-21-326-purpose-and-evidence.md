# [#326] 계획 첫 줄 목적·방식, 보고는 주장마다 근거

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/326 (에픽 #325)
- PR: https://github.com/timonPark/TradingAgents-KR/pull/334
- 브랜치: docs/326-purpose-and-evidence
- 작업 기간: 2026-12-21 ~ 2026-12-21

## 수행한 변경

- `CLAUDE.md` §4.7 ① 첫 항목: 계획·착수를 말할 때 답 첫 줄에 `목적:`·`방식:` 을 쓰고, 규칙이 목적을 막으면 목적을 앞세우고 그 사실을 말한다 (+1줄)
- `CLAUDE.md` §4.7 ④ 끝 항목: "했다" 는 주장마다 근거, 없으면 "확인 안 함", `result-report.md` 로 연결 (+1줄)
- `docs/workflow/result-report.md`: "주장마다 근거" 절 신설 (근거 두 종류, 여러 대상일 때, 나쁜 예·좋은 예)

## 설계 결정 변경 사항

없음. 목적·방식 규칙은 맡은 파일 범위 안에서 `CLAUDE.md` 한 줄로 완결했다 (`issue-start.md` 는 이 이슈의 맡는 곳이 아님, 사용자 확인 2026-12-21).

## 검증 결과

- 완료 조건 1: `grep -n "목적:" CLAUDE.md` → 156행 (§4.7 ①)
- 완료 조건 2: `grep -n "확인 안 함" docs/workflow/result-report.md` → 19행 ("주장마다 근거" 절), 182행 `CLAUDE.md` 에서 이 절로 연결
- 완료 조건 3: `wc -l CLAUDE.md` → 195 (변경 전 193)
- 출력 확인: 이슈의 출력 "주장마다 근거" → `grep -n "## 주장마다 근거" docs/workflow/result-report.md` → 12행
- `../../../.venv/bin/ruff check tradingagents cli tests` — All checks passed!
- `../../../.venv/bin/pytest tests -q -p no:cacheprovider` — 1480 passed, 26 deselected (pyproject `addopts` 의 `-m "not integration"`, 문서만 바꾼 이슈라 해당 없음)

채점 (`docs/workflow/retrospective.md` "채점"):

| 항목 | 실수 | 바뀐 것 | 판정 | 이유 |
|---|---|---|---|---|
| 14 | 지시의 목적을 놓치고 하위 이슈를 한 줄로 이어 혼자 처리 | §4.7 ① 첫 줄 `목적:` | 막힘 | 계획 첫 줄에 목적을 쓰고 계획이 목적을 이루는지 보며, 규칙이 막으면 목적을 앞세우게 했다 |
| (없음) | 선행 설정을 다 고치지 않고 고쳤다고 보고 | `result-report.md` "주장마다 근거" | — | 문제집에 아직 항목이 없다. `mistakes.md` 는 27e 가 맡아 이 이슈에서 고치지 않음 |

항목 14 "막힘" 줄(`- 14 막힘: ...`)은 `mistakes.md` 가 27e(#330) 의 맡는 곳이라 이 PR 에서 더하지 않았다. 27e 에 넘긴다.

## 위험도

risk:low — ① 파급 범위: 이후 모든 세션의 계획·보고 형식. ②·③ 해당 없음. 문서만 바뀌어 `git revert` 로 되돌릴 수 있다

## 진행 이력

- 2026-12-21 13:20 이슈·에픽 읽음, worktree 만듦, 계획 사용자 확인
- 2026-12-21 13:28 CLAUDE.md·result-report.md 수정, ruff·pytest 통과
- 2026-12-21 13:30 PR #334 올림, 에픽 #325 에 결과 댓글, 멈춤

## 다음 작업 핸드오프

- 27b(PR 보고 형식) 는 "주장마다 근거" 절 이름을 따른다
- 27e: 항목 14 "막힘" 줄과 "선행 고쳤다 거짓 보고" 항목 추가

## 회고

없음. 작업 중 기록에 `## 주장마다 근거` 행 번호를 grep 전에 짐작으로 10행이라 적었다가 grep 결과(12행)로 고쳤다. 이번에 더한 "주장마다 근거" 규칙이 바로 겨냥하는 모양이고, 보고 전에 잡혀 새 제안은 없다.

제기하지 않음
