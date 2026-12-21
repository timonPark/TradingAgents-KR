# [#347] 27i. worktree 확인 스크립트는 stdin 으로 실행

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/347 (에픽 #325)
- PR: https://github.com/timonPark/TradingAgents-KR/pull/348
- 브랜치: docs/347-worktree-stdin-script
- 작업 기간: 2026-12-21 ~ 2026-12-21

## 처리 시작

- 만들 것: `worktree.md` "검사와 실행" 에 stdin 실행 예시·파일 경로 실행 금지·이유 한 줄, `-c` 확인의 한계 설명. `mistakes.md` 21번 항목과 채점
- 만들지 않을 것: editable 설치 변경, `PYTHONPATH=$PWD` 방식, `real-check.md` 수정 (이슈 "범위 밖")
- 완료 조건 / 검증 수단: 이슈의 완료 조건 네 개. 문서는 다시 읽어 확인하고, 네 방식 출력은 이 worktree 에서 직접 찍어 아래에 남긴다
- 지난 기록: `2026-12-21-298-worktree.md` (editable finder MAPPING 이 원래 폴더를 가리킨다는 확인), `2026-12-21-227-market-breadth.md` (회고 출처)
- 계획 판정: 적당 — 맡은 파일 세 개, 이슈가 정한 내용만

## 수행한 변경

- `docs/workflow/worktree.md` "검사와 실행": `-c` 확인 아래에 "`-c` 로는 스크립트 파일 실행을 확인하지 못한다" 설명, 확인 스크립트는 맨 위 폴더에서 stdin(`python - <<'EOF'`)으로 넘기고 파일 경로로 실행하지 않는다는 항목과 이유, 예시
- `work_history/mistakes.md`: 21번 항목과 `- 21 막힘` 줄 추가 (기존 항목 변경 없음, `git diff` 가 추가 줄만)

## 설계 결정 변경 사항

없음 (`code_artifact.md` 와 무관한 작업 규칙 문서)

## 검증 결과

- 이 worktree 에서 같은 가상환경(`../../../.venv/bin/python`)으로 `import tradingagents; print(tradingagents.__file__)` 출력 (2026-12-21):

  | 방식 | 출력 |
  |---|---|
  | `-c` | `…/.claude/worktrees/347-worktree-stdin-script/tradingagents/__init__.py` (worktree) |
  | stdin (`python - <<'EOF'`) | `…/.claude/worktrees/347-worktree-stdin-script/tradingagents/__init__.py` (worktree) |
  | worktree 밖 파일 (scratchpad `where.py`) | `/Users/2309-n0018/Project/TradingAgents-KR/tradingagents/__init__.py` (원래 폴더) |
  | worktree 하위 폴더 파일 (`tests/_tmp_where/where.py`, 확인 뒤 지움) | `/Users/2309-n0018/Project/TradingAgents-KR/tradingagents/__init__.py` (원래 폴더) |

  문서에 쓴 내용(stdin·`-c` 는 worktree, 파일 실행은 위치와 상관없이 원래 폴더)과 맞다.

- 채점 (`docs/workflow/retrospective.md` "채점"):

  | 항목 | 실수 | 바뀐 것 | 판정 | 이유 |
  |---|---|---|---|---|
  | 21 | worktree 밖 확인 스크립트를 실행해 원래 폴더 코드를 불렀다 | `worktree.md` "검사와 실행" 에 stdin 실행·파일 경로 실행 금지 | 막힘 | 문서대로 stdin 으로 넘기면 worktree 코드를 부른다 (위 표) |

- `../../../.venv/bin/ruff check tradingagents cli tests` — All checks passed
- `../../../.venv/bin/pytest tests -q` — 1535 passed, 26 deselected (`-m "not integration"` addopts, 문서만 바꾼 이슈라 해당 없음)

## 위험도

risk:low — ① 파급 범위: 이후 worktree 에서 돌리는 확인 스크립트의 실행 방식. ② 변경 주기·③ 민감 영역에는 닿지 않음. 문서만 바뀌어 `git revert` 로 되돌릴 수 있다

## 다음 작업 핸드오프

- 에픽 #325 의 마지막 하위 이슈. 머지 뒤 에픽 체크리스트·완료 조건 확인

## 회고

- 제안 없음. 제기하지 않음.

## 진행 이력

- 2026-12-21 23:00 worktree 생성, 네 방식 재현
- 2026-12-21 23:03 계획 확정 (사용자 승인)
- 2026-12-21 23:08 문서·문제집 변경
- 2026-12-21 23:12 PR #348 생성, 사용자 지시 대기

| 멈춤 시각 | 이유 | 다시 시작 시각 |
|---|---|---|
| 2026-12-21 23:03 | 계획 확인 대기 | 2026-12-21 23:06 |
| 2026-12-21 23:12 | PR 리뷰·머지 대기 | |
