# [#265] 수집 실패 판정 함수 하나로 — 실패가 '관측 데이터 없음' 으로 보이는 결함

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/265
- PR: https://github.com/timonPark/TradingAgents-KR/pull/272
- 브랜치: fix/265-failure-reason
- 작업 기간: 2026-12-17

## 수행한 변경

- `tradingagents/dataflows/failures.py` 신규 — `PREFETCH_FAILED`(prefetch.py 에서 옮김), `failure_reason(text) -> str | None` (`[prefetch failed`·`DATA_UNAVAILABLE`·`NO_DATA_AVAILABLE`·`[KRX 수급 조회 실패` 면 첫 줄 160자, 아니면 None)
- `tradingagents/agents/analysts/prefetch.py` — `PREFETCH_FAILED` 를 위 모듈에서 import (기존 import 경로 유지)
- `tradingagents/charts.py` — 수급 파싱(`startswith("[")`), 시장 차트 사유(`_FAILED_MARK`), 거시 차트 사유(`_macro_gap_reason`)가 `failure_reason` 사용
- `tradingagents/agents/tools.py` — 뉴스 캐시가 `DATA_UNAVAILABLE` 뿐 아니라 모든 수집 실패 문구를 저장하지 않음
- `GLOSSARY.md` — "수집 실패 문구" 항목
- 테스트: `tests/test_failures.py` 신규, `test_charts.py`(거시 라우터 실패 2, 시장 NO_DATA 1), `test_run_cache.py`(실패 문구 3종 미저장)

## 설계 결정 변경 사항

- HTML 회사 개요(`report_html._business`)와 재무 차트(`build_financial_charts`)는 `failure_reason` 을 쓰지 않았다. JSON 이 아니면 실패든 정상 빈 결과("조회된 … 없습니다")든 첫 줄을 그대로 보여 주는 코드라 앞머리 판정이 필요 없고, 실패 앞머리 리터럴도 없다 (완료 조건은 충족). 이슈 본문의 "HTML 리포트가 쓴다" 와 다른 점.
- 시장 차트 사유가 전에는 실패 문구 전체 앞 160자, 지금은 첫 줄 160자. 실제 실패 문구는 한 줄이라 차이 없음 (거시 차트는 원래 첫 줄).

## 검증 결과

- 완료 조건 대조
  - 실패 앞머리 리터럴이 차트·HTML·캐시에 없음 — grep (`charts.py`, `report_html.py`, `tools.py` 에 0건)
  - 거시 지표가 `DATA_UNAVAILABLE`·`NO_DATA_AVAILABLE` 로 실패하면 실패 사유 — `test_macro_router_failures_show_the_failure_not_no_observations` (main 판 `charts.py` 로 `NO_DATA_AVAILABLE` 케이스 실패)
  - 캐시가 모든 실패 문구를 저장하지 않음 — `test_get_news_tool_does_not_keep_any_failure_text` (main 판 `tools.py` 로 `NO_DATA_AVAILABLE`·`[prefetch failed` 케이스 실패)
- 일부러 깨기: 판정에서 `NO_DATA_AVAILABLE` 제거 → 3개 실패, `charts.py` main 판 → 시장 NO_DATA 테스트 실패 (복원·`cmp` 동일)
- **실제 데이터 전후 비교 (LLM 없음, 같은 렌더링 방법, main 은 별도 worktree):** 실제 사전조회로 가격 데이터 없는 종목 `000000` 시장 데이터와 ECOS 키 없는 거시 지표를 받아 차트 사유 비교
  - 시장 차트 4개: "가격/볼린저/MACD/RSI 지표 데이터가 없어 그리지 못했습니다" → `NO_DATA_AVAILABLE: No usable market data for '000000' …`
  - 거시 차트 2개: `DATA_UNAVAILABLE: optional macro_data …` 전후 동일 (#264 이후 ECOS 실패는 이미 인식되는 문구)
- **화면:** 위 실제 데이터로 확인용 리포트를 scratchpad 의 별도 결과 폴더에 만들고(본문은 LLM 없이 "(화면 확인용)"), API 를 그 폴더로 띄워 웹 `/report?id=000000_20261217_000000` 의 차트 보고서 탭 빈칸 사유를 사용자가 확인. 브라우저는 띄우지 않음. 확인 후 서버 종료
- `.venv/bin/pytest -q tests` — 1424 passed, 26 deselected
- `.venv/bin/ruff check tradingagents cli tests api` — 통과
- 코드 리뷰 (대화 맥락 없는 서브에이전트)

  | 지적한 도구 | 파일:줄 | 내용 | 판정 | 확인한 것 / 부적합 이유 |
  |---|---|---|---|---|
  | 서브에이전트 | `charts.py:126,363` | `_reason` 첫 줄만, 수급 파싱이 "[" 전체를 거르지 않음 | 지적 없음 | 리뷰어가 모든 생산자 문구를 확인, 회귀 없음 |
  | 서브에이전트 | `tests/test_charts.py` | 실데이터로 본 시장 차트 변화(NO_DATA 사유)에 테스트 없음 | 적합 | 테스트 추가, main 판 `charts.py` 로 실패 확인 |
  | 서브에이전트 | `GLOSSARY.md` | "수집 실패 문구" 가 개념이 됐는데 항목 없음 | 적합 | 항목 추가 (§4.4) |
  | 서브에이전트 | `report_html.py:341` | HTML 이 판정 함수 대신 첫 줄 로직을 직접 | 부적합 | 실패·정상 빈 결과 모두 첫 줄을 보이는 코드라 판정이 필요 없음. 설계 결정에 기록 |
  | 서브에이전트 | `naver_news.py:292,375`, `naver_api_hub.py:143` | `[네이버뉴스 조회 실패` 등은 판정 밖 | 부적합 (범위 밖) | 이슈가 정한 네 가지 표지만. 잘못된 날짜 입력에서만 나오는 결정적 결과라 캐시돼도 무해. 핸드오프에 기록 |
  | 서브에이전트 | `tools.py:66-73` | 지표 일부만 실패하면 해당 차트는 기본 사유 | 부적합 (범위 밖) | 이 변경 전부터. 핸드오프에 기록 |

## 위험도

`risk:low` — ① 파급 범위: 리포트 차트 빈칸 사유와 뉴스 캐시. 변경 주기·민감 영역 해당 없음 (vendor 호출은 그대로).

## 다음 작업 핸드오프

- Task 21 다음: #266 (21f, 분석 실행 입구 `graph.run`).
- 범위 밖 발견:
  - 네이버 뉴스 vendor 의 `[네이버뉴스 조회 실패 …]`·`[네이버 주요뉴스 조회 실패 …]` 는 판정 함수가 모른다 (잘못된 날짜 입력일 때만).
  - 시장 지표 묶음(`indicators`)은 지표 11개 결과를 이어 붙인 것이라, 일부 지표만 실패하면 그 차트는 기본 사유로 보인다.
  - 종목 `000000` 에 대해 KRX 투자자 수급 조회가 실패하지 않고 표를 돌려줬다 (실데이터 확인 중 관찰).

## 회고

- 제안: 없음

제기하지 않음:
- 없음
