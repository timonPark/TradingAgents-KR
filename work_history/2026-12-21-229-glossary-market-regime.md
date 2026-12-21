# [#229] GLOSSARY.md 에 분산일·시장 폭·시장 국면 용어 추가

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/229
- PR: https://github.com/timonPark/TradingAgents-KR/pull/344
- 브랜치: docs/229-glossary-market-regime
- 작업 기간: 2026-12-21 ~ 2026-12-21
- 에픽: #221

## 처리 시작

- 선행 확인: 선행 이슈 없음 (본문에 `선행:` 줄 없음). 에픽 아님.
- 다시 쓰기: Task 17 시장 국면 블록이 새로 쓰는 용어 네 개를 GLOSSARY 에 정의와 계산 기준으로 남긴다. 분산일·지수 국면은 #226·#232 로 구현됨, 시장 폭(#227)·업종 상대강도(#233)는 구현 전.
- 결정 (사용자 확인 2026-12-21): 구현 전인 두 용어도 이슈에서 정한 계획대로 지금 정의하고 "(#227 구현 중)" 처럼 표시. 버린 대안: 구현된 둘만 넣고 나머지는 각 PR 에 맡김 (GLOSSARY 충돌·누락 위험).
- 만들 것: `GLOSSARY.md` 네 절. 만들지 않을 것: 코드 변경, code_artifact.md 변경.
- 완료 조건: 네 용어의 정의와 계산 기준이 GLOSSARY.md 에 있다. 검증 수단: 코드 상수(`DISTRIBUTION_DROP`, `DISTRIBUTION_WINDOW`, `MA_WINDOWS`, `TREND_WINDOW`)와 이슈 #227·#233 본문 대조.
- 지난 기록: `2026-12-07-226-index-regime.md`, `2026-12-18-232-regime-hit-rate.md` (정의 근거로 씀).
- 계획 판정: 적당 — 문서 한 파일, 네 절.

## 수행한 변경

- `GLOSSARY.md` 에 "시장 국면", "분산일", "시장 폭", "업종 상대강도" 네 절 추가.

## 설계 결정 변경 사항

없음.

## 검증 결과

- `../../../.venv/bin/ruff check tradingagents cli tests` — All checks passed
- `../../../.venv/bin/pytest tests -q` — 1506 passed, 26 deselected (integration 마커, pyproject addopts 로 기본 제외)
- 정의 대조: `market_regime.py` 상수 `DISTRIBUTION_DROP=0.002`, `DISTRIBUTION_WINDOW=25`, `MA_WINDOWS=(20,60,200)`, `TREND_WINDOW=200`, `backtest.py:198` 판정 불가 집계, 이슈 #227·#233 본문 결정을 읽어 확인

## 다음 작업 핸드오프

- #227·#233 PR 이 구현하면서 정의와 달라지는 점(호출 함수·표시 문구)이 생기면 그 PR 에서 GLOSSARY 해당 절과 "(구현 중)" 표시를 고친다.

## 회고

- 제안: 구현 전 용어를 GLOSSARY 에 먼저 넣을 때 "(#NNN 구현 중)" 표시를 구현 PR 에서 지우도록 `issue-start.md` 나 구현 이슈 본문에 한 줄 남기면 표시가 남아 버리는 일을 막을 수 있다. (제안만, 고치지 않음)
- 제기하지 않음: 없음

## 진행 이력

- 2026-12-21 22:49 계획 확정 (사용자 승인)

| 멈춤 시각 | 이유 | 다시 시작 시각 |
|---|---|---|
- 2026-12-21 22:55 GLOSSARY 네 절 작성, ruff·pytest 통과
- 2026-12-21 23:00 PR #344 올림, 사용자 지시 대기
