# [#239] 리뷰 지적 검증·추가 테스트 실패 확인 규칙

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/239
- PR: https://github.com/timonPark/TradingAgents-KR/pull/244
- 브랜치: docs/239-review-verification
- 작업 기간: 2026-12-16

## 수행한 변경

- `docs/workflow/code-review.md` 신규 — 공통 하네스 `ko` 브랜치 `docs/issue-workflow/code-review.md` 의 "리뷰 검증·반영·기록" 을 이식
  - 적합 판정 세 조건(사실이다 · 이슈 범위 안 · 문서에 맞는다), 부적합 이유 기록
  - 반영하며 더한 테스트의 실패 확인 절차 (저장소 밖 복사 → 가드 줄 변경 → 실패 확인 → 복사본으로 복원·`cmp`)
  - `work_history/` "검증 결과" 에 남길 표 양식과 예시
- `CLAUDE.md` §4.3 에 한 줄 요약·링크, "참조 문서" 에 `docs/workflow/` 추가

## 설계 결정 변경 사항

- 하네스 문서의 "코드 리뷰" 절(리뷰 지시 본보기, 리뷰 도구 설정, 도구별 모델·시간 표)은 옮기지 않았다. 이슈 범위 밖("리뷰 도구 추가·교체")이고 기존 `code-review` 스킬이 리뷰 지시를 이미 갖고 있다.
- 하네스의 "설정" 참조는 이 저장소 문서(`CLAUDE.md`, `docs/adr/`, `GLOSSARY.md`)로 바꿨고, 부적합 예시로 ADR-0001·0002 를 넣었다.
- 검증 표는 하네스처럼 별도 이력 표가 아니라 기존 work_history 양식의 "검증 결과" 절에 둔다.

## 검증 결과

- 완료 조건 대조
  - `docs/workflow/code-review.md` 에 세 조건, 실패 확인 절차, 기록 표 양식 있음 — 확인
  - `CLAUDE.md` §4.3 요약·링크 있음 — 확인
  - 하네스 전용 값 grep (`설정`, `English`, `영어`, `issue/`, `work_history.sh`, `project-status`) — 일치 없음
- `ruff check tradingagents cli tests` — 통과 (코드 변경 없음)
- 코드 리뷰 — 문서만 바꾼 `docs` 이슈라 리뷰 절차 대상(`feat`·`fix`·`refactor`) 아님

## 위험도

`risk:low` — 작업 규칙 문서 변경. 코드·민감 영역 변경 없음. 파급 범위는 이후 이슈의 리뷰 반영 방식(1개).

## 다음 작업 핸드오프

- #240 (19b) 실제 실행 확인·수치 목표 측정 규칙 → 같은 `docs/workflow/` 에 추가.
