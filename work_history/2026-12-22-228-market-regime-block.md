# [#228] 17c. Market Analyst 사전조회에 시장 국면 블록 주입

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/228
- PR: https://github.com/timonPark/TradingAgents-KR/pull/351
- 브랜치: feat/228-market-regime-block
- 작업 기간: 2026-12-22

## 진행 이력

- 2026-12-22 처리 시작. 선행 #226·#227·#233 모두 닫힘, 에픽 #221 의 마지막 하위 이슈.
- 브레인스토밍: 세 함수(`get_index_regimes`·`get_market_breadth`·`get_sector_relative_strength`)는 이미 main 에 있고 모두 예외를 던지지 않는다. 이번엔 `_prefetch_market_data` 에서 불러 한 블록으로 묶고, 렌더와 프롬프트 지침만 더한다.
  - 어긋나는 곳: 실패 표기가 지수 국면·시장 폭 "조회 실패", 업종 상대강도만 "조회 불가". → 사용자 결정: "조회 실패" 로 통일 (기존 `[KRX 수급 조회 실패 …]`·GLOSSARY 와 같은 말).
  - GLOSSARY 의 "구현 중" 표시는 이미 없음 (grep 확인).
  - 구현 방식: `_prefetch_market_regime(ticker, trade_date)` 로 세 결과를 이어 붙여 `market_regime` 키에 담는다. 호출 수 테스트가 이 함수만 겨냥할 수 있게 따로 둠. 버린 대안: 세 키로 나눠 담기(렌더에서 다시 묶을 뿐이라 이득 없음).
- 만들 것: 블록 사전조회·렌더, 프롬프트 해석 지침, 렌더 테스트, 블록 전체 KRX HTTP 호출 수 테스트, 실패 표기 통일(코드·테스트·GLOSSARY).
- 만들지 않을 것: 팔로스루 데이, 등급 강제 규칙, 새 지표, 차트용 `market_data` 에 블록 추가.
- 완료 조건·검증 수단: 블록에 세 요소(렌더 테스트) / KRX 8회 이내(HTTP 층 모의 호출 수 테스트 + 실제 1회 URL별 요청 수) / 실패 시 표시·계속(테스트) / 기존 테스트 통과(pytest) / 실제 effort low 1회(리포트 확인).
- 지난 기록: `2026-12-21-233-sector-relative-strength.md` (HTTP 층 호출 수 테스트 방식), `2026-12-22-349-http-call-count.md` (요청 수 세는 조각).
- 계획: 1. 사전조회·렌더·지침 → 검증: 테스트 2. 호출 수 → 검증: 테스트 3. 표기 통일·GLOSSARY → 검증: grep·테스트 4. ruff·pytest·실제 1회 → 검증: 출력 기록. 판정: 적당 (완료 조건마다 단계와 확인 수단, 이슈 밖 기능 없음).
- 2026-12-22 계획 확정 (사용자 답: "조회 실패" 통일)

| 멈춤 시각 | 이유 | 다시 시작 시각 |
|---|---|---|

## 수행한 변경

- `tradingagents/agents/analysts/market_analyst.py` — `_prefetch_market_regime(ticker, trade_date)` 추가(세 함수 결과를 이어 붙임), `_prefetch_market_data` 에 `market_regime` 키, `_render_prefetched` 끝에 "### 시장 국면" 절, 시스템 프롬프트에 해석 지침 3줄(배경 맥락으로만·기계적 변경 금지·"조회 실패" 면 추정 금지). 차트용 `market_data` 에는 넣지 않음.
- `tradingagents/dataflows/sector_strength.py` — 실패 문구 "조회 불가" → "조회 실패" (사용자 결정, 표기 통일).
- `tests/test_market_regime_block.py` 신규 5개 — 렌더 위치, 프롬프트 지침, 세 블록 결합, 자격증명 없음 시 다섯 항목 모두 "조회 실패", KRX 웹 조회 층 모의 호출 수 7회·분석일 이후 날짜 미조회.
- `tests/test_sector_strength.py` — 실패 문구 단언 5곳 갱신. `tests/test_structured_agents.py` — 사전조회 고정값에 `market_regime` 키 추가.
- `GLOSSARY.md` "시장 국면" — 블록 위치·실제 호출 7회, "업종 상대강도" — 실패 표기.

## 설계 결정 변경 사항

- 실패 표기를 "조회 실패" 하나로 통일 (에픽 남은 결정, 사용자 결정 2026-12-22). `code_artifact.md` 에는 Task 17 절이 없어 반영할 곳 없음.

## 검증 결과

- `../../../.venv/bin/pytest tests/test_market_regime_block.py` — 5 passed.
- 테스트가 실패할 수 있는지: `load_index_ohlcv` 를 `name_display=True` 로 되돌리면 호출 수 테스트 실패(숨은 지수 목록 조회가 조회 실패로 드러남), 업종 문구를 "조회 불가" 로 되돌리면 자격증명 테스트 실패. 둘 다 확인 뒤 원복.
- `../../../.venv/bin/ruff check tradingagents cli tests` — All checks passed.
- `../../../.venv/bin/pytest tests` — 1540 passed, 26 deselected (integration 마커, 기본 `-m "not integration"`). 처음엔 `test_structured_agents.py::test_market_analyst_keeps_prefetched_data_for_report_charts` 가 고정값에 새 키가 없어 KeyError 로 실패 → 고정값에 키 추가.
- 실제 확인 (2026-12-22, 005930, 분석일 2026-12-21, Market Analyst 노드만, haiku · quick_effort low, `.env` 의 KRX·DART 계정):
  - 1회차: 시장 국면 블록 구간 HTTP 요청 — KRX `getJsonData` **7회**, DART 2회(corpCode·company), 네이버 1회, 6.3초. 노드 전체 KRX `getJsonData` 10회 + 로그인 3회. 단, 내 확인 스크립트가 `messages: []` 로 불러 `claude -p ""` 가 되고 claude 가 stdin(heredoc 스크립트)을 프롬프트로 읽어 리포트가 스크립트 설명으로 오염 → 리포트 무효.
  - 2회차 (사용자 승인 재실행): stdin 을 `/dev/null` 로 막자 `-p ""` 라 claude 가 "Input must be provided" 로 실패. 원인은 빈 messages (실제 그래프는 `propagation.py:31` 에서 `[("human", 종목)]` 로 시작). 이때 블록 원문은 정상 생성되어 저장(KOSPI 종가 5,290.34·200일선 18.4% 아래·분산일 4일, KOSDAQ 분산일 5일, 시장 폭 KOSPI 576/286/45·KOSDAQ 1080/578/90, 업종 전기·전자 20일 8.6%p 약함). 이 회차 요청 수는 출력 전 예외로 못 남김.
  - 3회차 (사용자 승인, 2회차 블록 원문 재사용으로 블록 KRX 재호출 없음, messages 고침): 리포트 2,985자, 34.8초. 리포트 "시장 국면"·"업종 상대강도" 항목과 요약 표에 KOSPI 20/60/200일선 위치, 시장 폭 576 대 286, 업종 대비 20일 8.6%p 약함이 블록 값 그대로 인용됨. 요청: KRX `getJsonData` 3회 + 로그인 3회, 네이버 13회.
  - 오늘 이 이슈의 KRX 요청 합계: `getJsonData` 약 20회 + 로그인 9회 (2회차 수는 1회차와 같다고 가정).
  - 수치를 다른 출처와 대조하지는 않음 (확인 안 함).
- 리뷰 반영 뒤: `pytest tests/test_market_regime_block.py` 6 passed, `ruff` 통과, `pytest tests` 1541 passed · 26 deselected (integration). 리뷰 반영분은 실제 조회를 다시 하지 않음 (KRX 반복 조회 금지).

### 코드 리뷰 (서브에이전트 1회)

| 리뷰어 | 위치 | 지적 | 판정 | 처리 |
|---|---|---|---|---|
| 서브에이전트 | `tests/test_market_regime_block.py` 호출 수 테스트 | 분석일 이후 미사용을 요청 인자로만 확인 | 적합 | `text.count("기준 거래일 2025-04-04") == 5` 추가. 지수 국면 날짜 거르기 하나만 빼면 로더(`krx_query`)가 또 걸러 통과, 둘 다 빼면 실패함 확인 |
| 서브에이전트 | `market_analyst.py:99` | 기본 사전조회가 `market_regime` 키를 채우는지 테스트 없음 | 적합 | `test_the_default_prefetch_fills_the_regime_block` 추가. 99줄을 지우면 실패함 확인 |
| 서브에이전트 | `market_analyst.py` 프롬프트 지침 | "데이터 부족"·"매칭 업종 지수 없음" 결측 문구 지침 없음 | 적합 | 지침 한 문장 추가, 프롬프트 테스트에 단언 추가 (실제 실행으로는 확인 안 함) |
| 서브에이전트 | `market_analyst.py:115` | 하위 소제목이 "### 시장 국면" 과 같은 수준 | 보류 | 세 dataflow 모듈의 렌더를 바꿔야 해 범위가 넓어짐. 3회차 리포트 해석에 문제 없음. 핸드오프에 기록 |
| 서브에이전트 | 에픽 #221 본문 | #233·#229 체크 안 됨 | 머지 뒤 처리 | PR diff 밖. 머지 뒤 에픽 갱신 때 체크 |

## 다음 작업 핸드오프

- 에픽 #221 의 마지막 하위 이슈. 머지 뒤 에픽 체크리스트·완료 조건 확인.
- 범위 밖 발견: 어댑터는 대화 메시지가 비면 `claude -p ""` 를 보내고 stdin 을 막지 않아, 부모 stdin 이 프롬프트로 들어간다. 실제 그래프는 늘 human 메시지로 시작하므로 정상 경로에선 생기지 않는다.
- 블록 안 소제목이 `### KOSPI 지수 국면` 처럼 "### 시장 국면" 과 같은 수준이다. 모델 해석에는 문제가 없었지만(3회차) 원하면 후속에서 조정.

## 회고

- 작업 환경 제안: `docs/workflow/real-check.md` 에 "분석가 노드 하나만 실제로 돌리는 법" 조각을 둔다. 초기 상태는 `propagation` 에서 가져오고, `python -c "$(cat 스크립트)" < /dev/null` 로 실행한다. 이번에 빈 messages 로 부른 탓에 실제 실행을 두 번 더 했다 (mistakes 23).
- 제기하지 않음: 어댑터가 빈 `-p` 를 막지 않는 것. 정상 그래프 경로에선 생기지 않아 핸드오프에만 적음.
