# [#243] 구조 점검 (/structure)

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/243
- PR: https://github.com/timonPark/TradingAgents-KR/pull/250
- 브랜치: docs/243-structure-review
- 작업 기간: 2026-12-16

## 수행한 변경

- `docs/workflow/structure-review.md` 신규 — 공통 하네스 `structure-review.md` 를 이식
  - 용어(모듈·인터페이스·깊은/얕은 모듈·삭제 테스트), 시점, 범위, 7단계 순서
  - 후보 찾는 법 5가지, 후보 아님 목록, 추천 강도 3단계, 보고서 양식
- `.claude/skills/structure/SKILL.md` 신규 — `/structure` 로 위 문서를 실행
- `CLAUDE.md` §2 에 요약 한 줄·링크

## 설계 결정 변경 사항

- 시점: 하네스의 "마일스톤 마지막 이슈를 닫을 때" → "에픽의 마지막 하위 이슈가 머지될 때" (이 저장소는 마일스톤 미사용, 이슈에서 정함).
- 범위·경계 문서: `tradingagents/`·`cli/`·`tests/`, `docs/adr/`·`GLOSSARY.md` (이슈에서 정함). 예시는 KRX 세션·`NoMarketDataError`·ADR-0001/0002 등 이 저장소 것으로 바꿨다.
- "후보 아님" 에 "ADR 이 금지한 방향 (ToolNode 복원, 새 LLM provider)" 을 더했다 (CLAUDE.md §4.6 금지 사항과 맞춤).
- 비용과 위험 칸의 "가장 위험한 실패" 설정 참조를 CLAUDE.md §4.8 민감 영역으로 바꿨다.
- 하네스의 "다음 마일스톤 첫 이슈 전에 처리" 는 "다음 이슈를 추천할 때 먼저 추천" 만 남겼다 (선행으로 걸지 않음, 진행은 사용자 지시).

## 검증 결과

- 완료 조건 대조
  - `docs/workflow/structure-review.md` 에 시점·범위·후보 기준·삭제 테스트·강도·보고서 양식 — 있음
  - `.claude/skills/structure/SKILL.md` 가 위 문서를 가리킴 — 있음 (`.gitignore` 대상 아님 확인)
  - `CLAUDE.md` 요약·링크 — §2 에 있음
- 하네스 전용 값 grep — "마일스톤 대신"(의도한 설명)·"설정 바꾸기"(일반 표현) 외 없음
- `.venv/bin/ruff check tradingagents cli tests` — 통과 (코드 변경 없음)
- 실제 실행 확인 — 외부 의존 없음 (문서 변경). `/structure` 실제 실행은 이슈 범위 밖
- 채점 (작업 규칙 변경 이슈): 실수 문제집 항목 1(zsh 글롭)은 관련 없음 → 관련 항목 없음

## 위험도

`risk:low` — 작업 규칙 문서·스킬 추가. 파급 범위(작업 절차) 1개.

## 다음 작업 핸드오프

- 에픽 #238 의 하위 이슈가 모두 끝나면 이 절차의 첫 실행 시점이 된다 (실행 여부는 사용자 지시).

## 회고

없음

제기하지 않음:
- 없음
