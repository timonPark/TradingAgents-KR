# [#330] 실수 문제집에 거짓 보고·open-issue 미확인 추가

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/330 (에픽 #325)
- PR: https://github.com/timonPark/TradingAgents-KR/pull/332
- 브랜치: docs/330-mistakes-false-report
- 작업 기간: 2026-12-21 ~ 2026-12-21

## 진행 이력

- 2026-12-21 13:27 이슈·에픽 읽음, 선행 없음 확인, worktree 만듦
- 2026-12-21 13:29 계획 사용자 확인, `mistakes.md` 17·18 추가
- 2026-12-21 13:29 PR #332 올림, 멈춤

## 멈춤 표

| 멈춤 시각 | 이유 | 다시 시작 시각 |
|---|---|---|
| 2026-12-21 13:29 | PR #332 올림, 리뷰·머지 승인 대기 | |

## 처리 시작 기록

- 만들 것: `work_history/mistakes.md` 끝의 17·18 항목 (기존 양식)
- 만들지 않을 것: "막힘" 줄 (27a·27c·27d 머지 뒤, 범위 밖)
- 완료 조건: 17·18 이 이어지는 번호로 있다 / `git diff` 에 추가 줄만 있다
- 검증 수단: `grep -n "^## 1[78]\." work_history/mistakes.md`, `git diff origin/main -- work_history/mistakes.md | grep -c '^-[^-]'`
- 지난 기록: `2026-12-21-312-blocker-rule.md` (같은 방식으로 14·15·16 추가)
- 계획 판정: 적당 — 문서 끝에 두 항목만 더하는 일

## 수행한 변경

- `work_history/mistakes.md`: 2026-12-21 실수 17(선행 설정 거짓 보고)·18(`open-issue` 미확인) 추가 (+16줄)

## 설계 결정 변경 사항

없음

## 검증 결과

- 완료 조건 1: `grep -n "^## 1[78]\." work_history/mistakes.md` → 138행 17, 146행 18
- 완료 조건 2: `git diff origin/main -- work_history/mistakes.md` 의 삭제 줄 0, 추가 16
- 코드 변경 없음 (ruff·pytest 대상 아님)

## 위험도

risk:low — 기록 문서에 항목만 추가. ①②③ 해당 없음에 가까우나 최소 라벨 적용

## 다음 작업 핸드오프

- 27a·27c·27d 머지 뒤 17·18 에 "막힘" 줄을 붙인다 (17 은 27a, 18 은 27c 가 대상일 것으로 보임, 확인 안 함)

## 회고

없음

제기하지 않음
