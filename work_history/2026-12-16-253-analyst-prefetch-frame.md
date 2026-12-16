# [#253] 분석가 사전조회 공통 틀과 사전조회 교체 seam

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/253
- PR: https://github.com/timonPark/TradingAgents-KR/pull/257
- 브랜치: refactor/253-analyst-prefetch-frame
- 작업 기간: 2026-12-16

## 수행한 변경

- `tradingagents/agents/analysts/prefetch.py` 신규 — `PREFETCH_FAILED` (실패 문구 표지), `prefetch_failed(exc)`, `safe_invoke(tool, payload)`, `build_prefetched_prompt(system_message, current_date, instrument_context, prefetched_block)`
- `market_analyst.py`·`news_analyst.py`·`fundamentals_analyst.py` — 자체 `_safe` 와 프롬프트 조립 삭제, 공통 모듈 사용. 팩토리에 `prefetch=None` 인자 (주면 기본 사전조회 대신 사용)
- `sentiment_analyst.py` — 실패 문구를 `prefetch_failed(exc)` 로 (머리말·호출 방식은 그대로)
- `charts.py` — `[prefetch failed` 리터럴 2곳을 `PREFETCH_FAILED` 로
- 테스트: `test_structured_agents.py`·`test_fundamentals_overview.py` 의 private 사전조회 patch 를 `prefetch=` 인자로 (단언 불변). `tests/test_analyst_prefetch.py` 신규 (8개)

## 설계 결정 변경 사항

- **`invoke_once` 호출은 공통 틀에 넣지 않았다.** 이슈 "내용" 은 "감싸기·머리말·`invoke_once` 호출" 을 모은다고 했지만, 세 분석가는 `invoke_once` 를 한 줄로 부르고 기존 테스트가 `patch.object(분석가 모듈, "invoke_once")` 로 이 줄을 바꿔 끼운다. 호출까지 공통 함수로 옮기면 patch 대상만 바뀌고 줄어드는 것은 없어, 프롬프트 조립까지만 모았다. 완료 조건(감싸기·머리말)은 채운다.
- `charts.py` 가 module 수준에서 `tradingagents.agents.analysts.prefetch` 를 import 한다. 순환 import 는 없음을 확인했다 (agents·dataflows 쪽에 charts/report_html import 없음). `report_html.py` 가 이미 `tradingagents.agents.rating` 을 import 해 실제 경로의 무게는 같지만, `charts` 를 단독 import 하면 이제 에이전트 패키지가 따라온다. 분석가 모듈이 `charts` 를 import 하게 되면 순환이 생기므로 #254 에서 레지스트리 위치를 정할 때 주의.

## 검증 결과

- 완료 조건 대조
  - 세 분석가에 `_safe`·머리말 조립 없음, 공통 모듈 사용 — diff 확인
  - `[prefetch failed` 표지 — 코드 리터럴은 `prefetch.py:15` 상수 한 곳 (`grep -rn '"\[prefetch failed' tradingagents cli`). 세 분석가·sentiment·`charts.py` 가 상수를 씀
  - 테스트의 private 사전조회 patch — 남은 곳 없음 (grep)
  - **프롬프트 불변**: 고정 입력(005930, 2026-11-05, 고정 사전조회 dict)으로 세 분석가의 프롬프트 메시지를 리팩터 전후 JSON 으로 만들어 `cmp` → 바이트 동일 (market 2,890자 · news 1,630자 · fundamentals 1,493자). 이후 변경을 막도록 공통 머리말 전체 문자열 고정 테스트(`test_shared_header_is_pinned`) 추가
  - 기존 테스트 단언 불변 — 바뀐 것은 patch 줄과 팩토리 호출 줄
- `.venv/bin/pytest -q tests` — 1373 passed, 26 deselected
- `.venv/bin/ruff check tradingagents cli tests` — 통과
- 새 테스트 실패 확인 (복사 → 변경 → 실패 → 복원·`cmp` 동일)
  - 실패 문구에서 예외 타입 제거 → `test_failure_text_format_is_unchanged`, `test_safe_invoke_turns_a_failure_into_text` 실패
  - `safe_invoke` 가 예외를 다시 던지게 → `test_safe_invoke_turns_a_failure_into_text` 실패
  - 머리말에서 `{system_message}` 제거 → `test_prompt_injects_date_context_instructions_and_block` 실패
  - news 기본 사전조회 연결 끊기 → `test_analyst_uses_its_own_prefetch_by_default[news…]` 실패
  - 머리말 한 글자 변경 → `test_shared_header_is_pinned` 실패
- **실제 실행 확인** (`docs/workflow/real-check.md`): 005930 · 분석일 2026-12-15, 실데이터(KRX·DART·ECOS·네이버) + 실제 `claude` quick 티어(haiku)로 분석가 네 노드 실행
  - market: 리포트 생성 ("# 005930 (삼성전자) 기술적 분석 리포트"). 출력이 잘려 시간 줄은 못 봄, 사전조회는 따로 다시 돌려 ohlcv 16,408자 · indicators 11,078자 · snapshot 1,467자 · 수급 535자, 실패 없음
  - news: 76.7초, 4,030자, 사전조회 실패 섹션 없음
  - fundamentals: 95.5초, 5,034자, 사전조회 실패 섹션 없음
  - sentiment: 47.1초, 3,274자 ("전체 센티먼트: 혼조 (점수: 4.6/10)")
- 코드 리뷰 (대화 맥락 없는 서브에이전트)

  | 지적한 도구 | 파일:줄 | 내용 | 판정 | 확인한 것 / 부적합 이유 |
  |---|---|---|---|---|
  | 서브에이전트 | `prefetch.py` | 이슈 본문은 `invoke_once` 호출까지 모은다고 했는데 구현은 프롬프트까지 | 적합 (기록) | 사실. 의도한 차이라 설계 결정 변경 사항·PR 에 이유 기록 |
  | 서브에이전트 | `charts.py:23` | module 수준 import 로 charts 단독 import 가 무거워지고 향후 순환 위험 | 일부 적합 (기록) | 순환 없음 확인. 실제 경로의 무게 동일. 코드는 그대로, 위험은 설계 결정·핸드오프에 기록 |
  | 서브에이전트 | `market_analyst.py:105` | 빈 줄 두 개 | 적합 | 한 줄로 수정 |
  | 서브에이전트 | `tests/test_analyst_prefetch.py` | `prefetch=None` 기본 경로 테스트 없음 | 적합 | `test_analyst_uses_its_own_prefetch_by_default` 추가, 연결 끊으면 실패 확인 |
  | 서브에이전트 | `tests/test_analyst_prefetch.py` | 머리말 전체를 고정하는 테스트 없음 | 적합 | `test_shared_header_is_pinned` 추가, 한 글자 바꾸면 실패 확인 |
  | 서브에이전트 | (PR 라벨) | `risk:medium` 이 맞다 | 적합 | 아래 위험도 |

## 위험도

`risk:medium` — ① 파급 범위: 모든 실행이 지나는 분석가 세 노드와 실패 표시(차트) ③ 민감도: LLM 호출 경로(프롬프트 조립)와 데이터 vendor 사전조회 경로. 변경 주기는 해당 없음.

## 다음 작업 핸드오프

- #254 (20c) 에이전트 레지스트리 — `charts.py` 의 표를 옮길 때 레지스트리를 분석가 모듈이 import 하는 곳에 두면 charts → agents → charts 순환이 생길 수 있다.
- #228 이 `_render_prefetched` 에 새 키(예: 시장 국면)를 더하면 `test_structured_agents.py` 의 고정 사전조회 dict(키 4개)에 그 키를 더해야 한다 (단언 변경 아님).

## 회고

없음

제기하지 않음:
- 실데이터 확인 출력의 첫 분석가 줄이 `tail` 로 잘림: 내 명령 선택 문제, 되풀이 근거 없음
