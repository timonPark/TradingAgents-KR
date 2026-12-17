# [#276] 브라우저 등 화면에 띄우는 도구는 실행 전에 묻는다

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/276
- PR: https://github.com/timonPark/TradingAgents-KR/pull/278
- 브랜치: docs/276-ask-before-browser
- 작업 기간: 2026-12-17

## 수행한 변경

- `docs/workflow/real-check.md` — "실제 실행 확인" 아래 **화면 확인** 절: 브라우저 자동화 등 화면에 무언가를 열 수 있는 도구는 모드와 관계없이(headless 라도) 허락 전 실행 금지, 웹 화면은 서버·URL·볼 것을 알려 사용자에게 부탁(API 로 볼 수 있는 건 직접), 허락받아 띄운 도구가 실패를 알리면 다시 실행 전에 실제로 뜬 것 확인
- `CLAUDE.md` §4.3 — 실제 실행 문장에 위 규칙 한 구절
- `work_history/mistakes.md` — "3 막힘" 줄

## 설계 결정 변경 사항

없음 (headless 포함은 이슈 등록 때 사용자 결정)

## 검증 결과

- 완료 조건 대조
  - `real-check.md`·CLAUDE.md §4.3 에 규칙 있음 — `grep -n "허락" CLAUDE.md docs/workflow/real-check.md`
  - 채점표와 문제집 3번 판정 — 아래
- 채점

  | 항목 | 실수 | 바뀐 것 | 판정 | 이유 |
  |---|---|---|---|---|
  | 3 | 묻지 않고 브라우저를 띄우고 "실행 실패" 만 믿고 반복 | real-check.md "화면 확인", CLAUDE.md §4.3 | 막힘 | 허락 없이 실행하지 않고(headless 포함), 실패 응답이면 다시 실행 전에 실제로 뜬 것을 확인한다 |

- 외부 의존 없음 (문서만)
- `.venv/bin/ruff check tradingagents cli tests` — 통과 (코드 변경 없음)
- 코드 리뷰: 문서 브랜치(`docs`)라 `docs/workflow/code-review.md` 대상 아님

## 다음 작업 핸드오프

- Task 22 의 마지막 하위 이슈. 머지되면 에픽 #274 를 닫을 수 있다.
- Task 21 은 #267 (CLI 가 실행 입구 사용) 이 남아 있다.

## 회고

- 제안: 없음

제기하지 않음:
- 없음
