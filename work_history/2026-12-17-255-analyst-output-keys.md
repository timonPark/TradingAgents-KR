# [#255] 분석가 출력 키 한 곳 선언·누락 검사

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/255
- PR: https://github.com/timonPark/TradingAgents-KR/pull/259
- 브랜치: refactor/255-analyst-output-keys
- 작업 기간: 2026-12-17

## 수행한 변경

- `tradingagents/graph/analyst_execution.py` — `AnalystNodeSpec.output_keys` 속성 추가: 리포트 키 + `data_key` + `extra_data_keys` 를 한 묶음으로
- `tradingagents/graph/setup.py` — `_analyst_graph` 의 output_schema 를 `output_keys` 로 만들고, 필드 타입을 `AgentState.__annotations__` 에서 가져옴 (이전엔 리포트 `str`·데이터 `dict` 를 직접 적음). `AgentState` 에 없는 키면 그래프를 만들 때 `KeyError`
- `tests/test_analyst_output_keys.py` 신규 (9개)
  - spec 출력 키가 모두 `AgentState` 필드인지 (분석가 4명)
  - 분석가 노드를 가짜 LLM(`FakeListChatModel`)·가짜 사전조회로 돌려 반환 키(`messages` 제외)가 spec 출력 키와 **같은지** (분석가 4명)
  - `AgentState` 에 없는 키면 서브그래프 생성이 `KeyError`
- `GLOSSARY.md` — "에이전트 레지스트리" 항목에 "분석가 출력 키" 한 줄

## 설계 결정 변경 사항

- 이슈가 고르게 한 두 방법(spec 에서 state 를 만들기 / 일치 검사 테스트) 중 **테스트 쪽**을 골랐다. `AgentState` 를 spec 에서 동적으로 만들면 타입 검사·IDE 가 필드를 못 보고, 리서치·리스크 필드와 정의 방식이 갈린다. 대신 output_schema 타입을 `AgentState` 에서 읽게 해 "spec 에 있는데 `AgentState` 에 없음" 은 테스트 없이도 그래프 생성에서 터진다.
- 반환 키 검사는 부분집합이 아니라 **같음**으로 했다 — spec 에 선언했는데 분석가가 돌려주지 않는 키도 잡힌다.

## 검증 결과

- 완료 조건 대조
  - spec 에 키를 더하고 `AgentState` 에 빠뜨리면 실패 — 아래 2
  - 분석가가 spec 에 없는 키를 돌려주면 실패 — 아래 1
  - #151 같은 누락을 일부러 만들어 실패 확인 — 아래 1·4
  - 기존 테스트 단언 불변 — `tests/` 변경은 새 파일 하나
- 일부러 깨기 (scratchpad 에 복사 → 변경 → 실행 → 복원·`cmp` 동일)

  | # | 만든 누락 | 실패한 테스트 |
  |---|---|---|
  | 1 | **#151 형태:** 재무 분석가가 새 키 `fundamentals_extra` 를 반환, spec 미등록 | `test_analyst_returns_exactly_its_spec_output_keys[fundamentals]` 만 실패 — `spec 에 없는 반환 키 {'fundamentals_extra'}`. 기존 테스트는 통과(못 잡던 경우) |
  | 2 | news spec `extra_data_keys` 에 `news_extra` 추가, `AgentState` 누락 | `test_spec_output_keys_are_agent_state_fields[news]`, `test_analyst_returns_exactly_its_spec_output_keys[news]`, 기존 `test_chart_data_survives_the_analyst_subgraph` |
  | 3 | `AgentState` 에서 `company_issues` 삭제 | `test_spec_output_keys_are_agent_state_fields[news]`, 기존 `test_chart_data_survives_the_analyst_subgraph` |
  | 4 | market spec 에서 `data_key="market_data"` 삭제 | `test_analyst_returns_exactly_its_spec_output_keys[market]` + 기존 2개 |

- `.venv/bin/pytest -q tests` — 1388 passed, 26 deselected
- `.venv/bin/ruff check tradingagents cli tests` — 통과
- 실제 실행 — 외부 의존 경로(LLM·vendor) 변경 없음. 그래프 생성만 바뀌어, 가짜 LLM 으로 전체 그래프를 도는 `tests/test_graph_end_to_end.py` 16개 통과로 확인
- 코드 리뷰 (대화 맥락 없는 서브에이전트)

  | 지적한 도구 | 파일:줄 | 내용 | 판정 | 확인한 것 / 부적합 이유 |
  |---|---|---|---|---|
  | 서브에이전트 | `setup.py:52-53` | Annotated 타입으로 바뀐 output_schema 의 동작 | 지적 없음 | 리뷰어가 분석가 4명 서브그래프를 이전·새 스키마로 만들어 invoke 결과·output 채널 동일 확인 (문자열 metadata 는 reducer 로 안 읽힘) |
  | 서브에이전트 | (없음) | work_history 없음, 완료 조건 3의 "기록" 미충족 | 적합 | 이 파일 작성 |
  | 서브에이전트 | `tests/test_analyst_output_keys.py:51` | 실패 메시지에 차이가 안 보임 | 적합 | 두 차집합을 메시지에 넣음. 위 1 을 다시 깨서 `spec 에 없는 반환 키 {'fundamentals_extra'}` 출력 확인 |
  | 서브에이전트 | `tests/test_analyst_output_keys.py:36-37` | 감성 분석가 `get_news.func` patch 가 빗나가면 실제 네이버 호출이 예외 처리에 묻힘 | 부적합 | 이름이 바뀌면 `patch.object` 가 먼저 실패. 감성 분석가에 사전조회 seam 을 넣는 건 이 이슈 범위 밖 |
  | 서브에이전트 | `tests/test_analyst_output_keys.py:25-37` | 분석가 팩토리 표가 하드코딩 | 부적합 | 새 분석가가 생기면 `KeyError` 로 크게 실패해 놓치지 않음 |

## 위험도

`risk:low` — ① 파급 범위: 모든 실행의 분석가 서브그래프 생성. 변경 주기는 #144·#149·#166 으로 자주 바뀐 곳이라 해당 없음, 민감 영역(LLM·자격증명·vendor) 아님.

## 다음 작업 핸드오프

- Task 20 에픽(#251)의 마지막 하위 이슈. 머지되면 CLAUDE.md §2 에 따라 구조 점검 시점.
- 감성 분석가만 사전조회 seam(`prefetch=`)이 없어 테스트가 `get_news.func` 를 patch 한다 (#253 범위에서 제외됐던 부분).

## 회고

없음
