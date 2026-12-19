# [#288] 이슈 초안 점검에 외부 vendor 호출 수 항목 추가

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/288 (에픽 #287)
- PR: https://github.com/timonPark/TradingAgents-KR/pull/289
- 브랜치: docs/288-vendor-call-check
- 작업 기간: 2026-12-19 ~ 2026-12-19

## 수행한 변경

- `docs/workflow/registration.md`: 초안 점검 11번 (실행 1회당 외부 호출 수, 반복 호출 시 사용자에게 먼저 질문)
- `docs/workflow/real-check.md`: 외부 의존 표 아래 KRX 차단 사실 한 줄
- `work_history/mistakes.md`: 10 막힘 줄
- `work_history/2026-12-19-285-krx-block-detect.md`: 회고 절 바로잡는 줄

## 설계 결정 변경 사항

없음

## 검증 결과

- 문서 변경만, 외부 의존 없음
- `ruff check tradingagents cli tests` — 통과

## 다음 작업 핸드오프

없음

## 회고

없음
