# [#254] 에이전트·노드 표를 레지스트리 하나로

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/254
- PR: https://github.com/timonPark/TradingAgents-KR/pull/258
- 브랜치: refactor/254-agent-registry
- 작업 기간: 2026-12-16

## 수행한 변경

- `tradingagents/agent_registry.py` 신규 — `Agent`(key·node·name·file·report_path·live_path), `Team`(heading·folder·agents), `TEAMS`, `AGENTS`, `AGENTS_BY_NODE`, `report_file(key)`. 다른 모듈을 import 하지 않음
- 레지스트리에서 값을 만들게 바꾼 곳
  - `reporting.py` — `_SECTIONS` 를 `TEAMS` 에서 생성, `_report_parts` → 공개 `report_parts`
  - `agent_ratings.py` — `AGENT_REPORT_FILES` 를 `report_file()` 로 (등급 줄을 쓰는 에이전트 목록 `_RATED_AGENTS` 만 남김)
  - `backtest.py` — `_AGENT_NAMES` 를 `AGENTS` 에서, 비공개 `reporting._SECTIONS` import 삭제
  - `graph/trading_graph.py` — `_NODE_LABELS`·`_NODE_CONTENT_PATHS` 를 `AGENTS_BY_NODE` 에서
  - `graph/analyst_execution.py` — `ANALYST_NODE_SPECS` 의 `agent_node`·`report_key` 를 레지스트리에서
  - `cli/display.py` — `_AGENT_DISPLAY_NAMES` 는 레지스트리, `ANALYST_MAPPING`·`ANALYST_AGENT_NAMES`·`ANALYST_REPORT_MAP`·`REPORT_SECTIONS`(분석가 줄)·`ANALYST_ORDER` 는 `ANALYST_NODE_SPECS` 에서. `display_complete_report` 는 `report_parts` 를 돌며 출력
  - `cli/run.py` — 진행 패널의 "### 강세 리서처 분석" 등 7곳을 `AGENTS[...].name` 으로
  - `charts.py` — 판정 흐름의 역할 이름 4곳을 `AGENTS[...].name` 으로
  - `report_html.py` — 차트를 붙일 섹션 판별(`"1_analysts"`·`"market.md"` 등)을 `report_file()` 비교로
- **화면 문구 변경 (이슈가 의도):** 진행 라벨의 리스크 3인 "공격적 리스크"·"보수적 리스크"·"중립적 리스크" → "공격적 분석가"·"보수적 분석가"·"중립적 분석가" (리포트·CLI 표기와 통일). 웹 진행 화면에 보이는 값
- `GLOSSARY.md` — "에이전트 레지스트리" 항목 추가, "에이전트별 등급" 의 파일 경로 원천 표기
- `tests/test_agent_registry.py` 신규 (6개)

## 설계 결정 변경 사항

- **분석가 노드 이름·리포트 키의 원천 방향:** 이슈는 "분석가 쪽은 `ANALYST_NODE_SPECS` 를 원천으로" 라고 했지만, 레지스트리가 원천이고 `ANALYST_NODE_SPECS` 가 레지스트리에서 가져오게 했다. 레지스트리가 `graph.analyst_execution` 을 import 하면 `graph/__init__` → `trading_graph` → `agent_registry` 로 순환이 생기고, 반대 방향은 순환이 없다. 원천이 하나라는 목표는 같고, #255(출력 키 한 곳 선언)도 원천 하나로 시작할 수 있다 (코드 리뷰 제안 (a)).
- **남긴 표:** `cli/display.py` 의 `FIXED_AGENTS`(팀별 노드 목록)와 `_TEAM_DISPLAY_NAMES` 는 그대로 뒀다. CLI 상태 표의 리스크 팀 순서가 Aggressive·Neutral·Conservative 로 리포트 순서와 달라, 레지스트리에서 만들면 CLI 표시 순서가 바뀐다 (동작 변경). 진행 패널 제목(`section_titles`, "시장 분석" 등)도 리포트 섹션 제목과 문구가 달라 그대로 뒀다.
- **`display_complete_report` 의 경계 차이:** 이전에는 `investment_debate_state` 가 비어 있으면 `investment_plan` 이 있어도 II 섹션 전체를 건너뛰었다. 이제 리포트 트리와 같은 규칙(`report_parts`)이라 리서치 매니저를 출력한다. 정상 실행에서는 생기지 않는 상태이고 리포트 파일과 일치하게 됐다.
- `_SECTION_BORDERS`(CLI 패널 테두리 색, 폴더별)는 새로 둔 화면 전용 표. 모르는 폴더면 기본색 `"blue"` (레지스트리 폴더명이 바뀌어도 KeyError 없음).

## 검증 결과

- 완료 조건 대조
  - 표시명·섹션 순서·파일명이 레지스트리 한 곳 — 코드에서 표시명 리터럴 grep (`"시장 분석가"` … `"포트폴리오 매니저"`) → `agent_registry.py` 외에는 `api/routes/runs.py` 주석 1곳뿐. 리스크 토론 프롬프트의 "공격적 리스크 분석가입니다" 는 모델 프롬프트라 범위 밖(프롬프트 불변). `backtest.py` 가 `_SECTIONS` 를 import 하지 않음
  - `cli/display.py` 분석가 키 매핑 중복 없음 — 모두 `ANALYST_NODE_SPECS` 에서 생성
  - 진행 라벨 = 리포트·CLI 표시명 — `test_progress_labels_match_report_and_cli_names`
  - 기존 테스트 단언 불변 — `tests/` 변경은 새 파일 하나
- **전후 출력 비교:** 고정 state 로 리포트 트리(파일 13개 내용, 생성 시각 줄 제외), CLI 종합 보고서 출력, `AGENT_REPORT_FILES`, backtest `_AGENT_NAMES`, CLI 표시명·분석가 매핑 4개, 진행 라벨, 진행 본문 12개, 차트 판정 흐름을 JSON 으로 만들어 diff → 차이는 진행 라벨 리스크 3줄뿐 (리뷰 반영 후 다시 비교해도 같음)
- `.venv/bin/pytest -q tests` — 1379 passed, 26 deselected
- `.venv/bin/ruff check tradingagents cli tests` — 통과
- 새 테스트 실패 확인 (복사 → 변경 → 실패 → 복원·`cmp` 동일)
  - 공격적 표시명을 "공격적 리스크" 로 → `test_progress_labels_match_report_and_cli_names` 실패
  - `report_file` 이 폴더를 빼게 → `test_report_file_joins_team_folder_and_agent_file` 실패
  - news 의 report_path 오타 → `test_every_graph_agent_node_is_registered` 실패
  - Trader 노드 이름 오타 → `test_graph_nodes_added_in_setup_are_registered` 실패
  - CLI 종합 보고서 에이전트 순서 뒤집기 → `test_complete_report_prints_sections_and_agents_in_report_order` 실패
- 실제 실행 확인 — 외부 의존 없음 (표·라벨 정리, vendor·LLM 호출 경로 변경 없음)
- 코드 리뷰 (대화 맥락 없는 서브에이전트)

  | 지적한 도구 | 파일:줄 | 내용 | 판정 | 확인한 것 / 부적합 이유 |
  |---|---|---|---|---|
  | 서브에이전트 | `report_html.py:523-527` | 폴더·파일명 사본 3개 | 적합 | `report_file()` 비교로 바꿈 |
  | 서브에이전트 | `cli/display.py` `_SECTION_BORDERS` | 폴더명 사본, 바뀌면 KeyError | 일부 적합 | 화면 전용 색 표라 남기고 `.get(folder, "blue")` 로 |
  | 서브에이전트 | `cli/display.py` `FIXED_AGENTS`·`_TEAM_DISPLAY_NAMES` | 팀 표 사본 | 부적합 (기록) | 레지스트리로 만들면 CLI 리스크 팀 순서가 바뀜 (동작 변경). 설계 결정에 기록 |
  | 서브에이전트 | `cli/display.py` `section_titles` | 진행 패널 제목 사본 | 부적합 | 리포트 제목과 문구가 다른 별개 문구 |
  | 서브에이전트 | `cli/display.py` `ANALYST_ORDER` | 분석가 키 사본 | 적합 | `list(ANALYST_NODE_SPECS)` 로 |
  | 서브에이전트 | `cli/display.py:406-414` | 리서치 debate 가 비면 이전엔 II 섹션 생략 | 적합 (기록) | 사실. 정상 실행엔 없는 상태, 리포트 트리와 일치. 설계 결정에 기록 |
  | 서브에이전트 | `GLOSSARY.md` | 새 개념 미반영 (§4.4) | 적합 | 항목 추가 |
  | 서브에이전트 | `agent_registry.py:35-44` | 분석가 노드·키 원천이 둘 | 적합 | `ANALYST_NODE_SPECS` 가 레지스트리에서 가져오게 (순환 없는 방향) |
  | 서브에이전트 | `tests/test_agent_registry.py` | 그래프 노드 전체 등록 검사 없음 | 적합 | setup.py 의 `add_node` 리터럴 비교 테스트 추가 |
  | 서브에이전트 | `tests/test_agent_registry.py` | 같은 원천끼리 비교라 항상 참 | 일부 적합 | 회귀는 `"공격적 분석가"` 단언과 CLI 표 비교가 지킴. 그대로 둠 |
  | 서브에이전트 | (없음) | CLI 종합 보고서 출력 테스트 없음 | 적합 | 순서 테스트 추가 |
  | 서브에이전트 | `agent_registry.py:38` | `sentiment` vs `social` 키 | 적합 (기록) | 기존 설정 호환으로 `social` 유지, 레지스트리 docstring·GLOSSARY 에 기록 |

## 위험도

`risk:medium` — ① 파급 범위: 리포트 트리·CLI·진행 화면·백테스트·HTML 리포트가 모두 이 표를 읽음 ② 변경 주기: 리포트 섹션 표는 Task 9 이후 오래 안정적이던 코드. 민감 영역(LLM·자격증명·vendor)은 아님.

## 다음 작업 핸드오프

- #255 (20d) — 분석가 출력 키의 원천: `report_key` 는 이제 레지스트리, `data_key`·`extra_data_keys` 는 `ANALYST_NODE_SPECS`. 출력 키 선언 위치를 정할 때 이 둘을 함께 본다.

## 회고

없음

제기하지 않음:
- 리뷰가 원천 방향(이슈 문구와 반대)을 짚기 전까지 기록하지 않음: 내 실수, 이번에 바로잡음. 되풀이 근거 없음
