# [#275] PR 보고 때 회고 제안을 보여 주고 등록 여부를 묻는다

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/275
- PR: https://github.com/timonPark/TradingAgents-KR/pull/277
- 브랜치: docs/275-ask-retrospective
- 작업 기간: 2026-12-17

## 수행한 변경

- `docs/workflow/retrospective.md`
  - "회고" 에 **보여 주기** 문단: PR 을 보고하는 메시지에 회고 제안을 제안마다 한 줄(없으면 "회고: 없음")로 보여 주고 이슈로 등록할지 묻는다
  - "쓰는 법" 끝의 "매번 이슈 등록을 제안하지도 않습니다" → "PR 보고 때 제안을 보여 주고 등록 여부를 묻되, 고르는 것은 사용자" 로 (어긋나던 문장, 사용자 결정)
- `CLAUDE.md` §3 — 회고 문장에 "PR 을 보고할 때 회고 제안을 보여 주고 이슈로 등록할지 묻습니다"
- `work_history/mistakes.md` — 7번 항목(회고를 묻지 않음)과 "7 막힘" 줄

## 설계 결정 변경 사항

없음

## 검증 결과

- 완료 조건 대조
  - `retrospective.md`·CLAUDE.md §3 에 "PR 보고 때 보여 주고 묻는다" — 있음 (`grep -n "보여 주" CLAUDE.md docs/workflow/retrospective.md`)
  - `retrospective.md` 에 "매번 이슈 등록을 제안하지도 않습니다" 없음 — `grep -c` 0
  - 문제집 7번 항목과 채점표 — 아래
- 채점

  | 항목 | 실수 | 바뀐 것 | 판정 | 이유 |
  |---|---|---|---|---|
  | 7 | 회고를 기록에만 쓰고 묻지 않음 | retrospective.md "보여 주기", CLAUDE.md §3 | 막힘 | 바뀐 문서대로 하면 PR 보고 메시지에 회고 제안과 등록 질문이 들어간다 |
  | 3 | 묻지 않고 브라우저를 띄움 | (이 이슈 범위 아님) | 안 막힘 | #276 이 다룬다 |

- 외부 의존 없음 (문서만)
- `.venv/bin/ruff check tradingagents cli tests` — 통과 (코드 변경 없음)
- 코드 리뷰: 문서 브랜치(`docs`)라 `docs/workflow/code-review.md` 대상 아님

## 다음 작업 핸드오프

- #276 (22b) — 브라우저 등 화면에 띄우는 도구는 실행 전에 묻는다.

## 회고

- 제안: 없음

제기하지 않음:
- 없음
