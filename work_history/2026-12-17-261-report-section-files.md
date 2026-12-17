# [#261] 리포트 API 가 섹션 파일을 돌려주고 웹에 섹션 탭 표시

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/261
- PR: https://github.com/timonPark/TradingAgents-KR/pull/268
- 브랜치: fix/261-report-section-files
- 작업 기간: 2026-12-17

## 수행한 변경

- `api/reports_store.py` — 섹션 허용 폴더를 옛 이름(`analysts` …) 대신 에이전트 레지스트리 `TEAMS` 의 `folder`(`1_analysts` … `5_portfolio`)에서 가져옴. 경로 예시 주석 수정
- `web/src/components/ReportViewer.tsx` — 섹션 탭 키를 `1_analysts` … 로 (탭 이름은 그대로 분석가·리서치·트레이더·리스크·포트폴리오)
- `tests/test_api_reports.py`
  - `_seed` fixture 와 두 테스트의 폴더 이름을 실제 이름으로 (Fix 이슈라 단언의 경로 문자열이 바뀜)
  - 신규 `test_get_single_returns_the_section_files_save_writes` — 실제 저장 함수 `write_report_tree` 로 만든 리포트를 API 로 읽음
  - 신규 `test_get_single_skips_old_unnumbered_folders_and_odd_file_names` — 옛 폴더·패턴 밖 파일명은 돌려주지 않음

## 설계 결정 변경 사항

- 탭 순서는 레지스트리 팀 순서 (등록 시 구현 쪽 결정 그대로). 웹 탭 키는 레지스트리에서 가져오지 않고 폴더 이름을 적었다 — 웹은 Python 레지스트리를 import 할 수 없고, API 로 내려주는 건 이 이슈 범위 밖.

## 검증 결과

- 완료 조건 대조
  - 실제 저장 함수로 만든 리포트에 섹션 파일 — 신규 테스트
  - 레지스트리 밖 폴더·패턴 밖 파일명 미반환 — 신규 테스트
  - 웹 섹션 탭 5개와 본문 — 아래 실제 실행
- 일부러 깨기 (scratchpad 복사 → 변경 → 실행 → 복원·`cmp` 동일)
  - 허용 폴더를 옛 이름으로 → `test_get_single_returns_all_md_files`, `test_get_single_returns_the_section_files_save_writes`, `test_get_single_skips_old_unnumbered_folders…` 실패
  - 파일명 패턴을 `.*` 로 → `test_get_single_skips_old_unnumbered_folders_and_odd_file_names` 실패
- **실제 실행 (같은 리포트 `950160_20261128_213109`, 같은 방법 `get_report`):**
  - Before (main 의 `reports_store`): `['complete_report.md']`
  - After: `complete_report.md` + 섹션 파일 12개 (`1_analysts/` 4, `2_research/` 3, `3_trading/` 1, `4_risk/` 3, `5_portfolio/` 1)
  - 웹(`/report?id=950160_20261128_213109`): 탭 "차트 보고서·전체·분석가·리서치·트레이더·리스크·포트폴리오". 다섯 섹션 탭을 차례로 눌러 각 탭에 위 파일들이 나오는 것 확인. 사용자도 화면에서 확인
- `.venv/bin/pytest -q tests` — 1390 passed, 26 deselected
- `.venv/bin/ruff check tradingagents cli tests api` — 통과
- 코드 리뷰 (대화 맥락 없는 서브에이전트)

  | 지적한 도구 | 파일:줄 | 내용 | 판정 | 확인한 것 / 부적합 이유 |
  |---|---|---|---|---|
  | 서브에이전트 | `api/reports_store.py` | 경로 안전·파일 순서·다른 사용처 | 지적 없음 | id 정규식·`relative_to`·고정 폴더·파일명 패턴 유지. 순서는 전과 같음(알파벳 = 레지스트리 순) |
  | 서브에이전트 | `tests/test_api_reports.py` | 완료 조건 2 의 파일명 패턴을 검사하는 테스트 없음 | 적합 | 패턴 밖 파일명 케이스 추가. 패턴을 `.*` 로 바꾸면 실패 확인 |
  | 서브에이전트 | `api/reports_store.py:48` | 경로 예시 주석이 옛 폴더 | 적합 | `1_analysts/market.md` 로 |
  | 서브에이전트 | (없음) | work_history 없음 | 적합 | 이 파일 |
  | 서브에이전트 | (없음) | 웹 탭 실제 확인 미실시 | 이미 함 | 리뷰어에게 서버·브라우저를 띄우지 말라고 했음. 위 실제 실행에서 확인 |
  | 서브에이전트 | `api/routes/reports.py:64` | 테스트 로그의 종목명 조회 경고 `cannot access local variable 'r'` | 부적합 (범위 밖) | 이 브랜치가 건드리지 않은 `krx_symbol_search.search` 쪽. 아래 핸드오프에 기록 |

## 위험도

`risk:low` — ① 파급 범위: 웹 리포트 화면과 `GET /api/reports/{id}` 응답(섹션 파일이 새로 나옴). 변경 주기·민감 영역 해당 없음.

## 다음 작업 핸드오프

- #262 (21b) — 리포트 트리 읽기를 `report_tree` 한 곳으로. 이 이슈로 허용 폴더가 레지스트리에서 오므로 그대로 옮기면 됨.
- 범위 밖 발견: 테스트에서 종목명 조회(`krx_symbol_search.search`)가 `cannot access local variable 'r'` 경고를 남긴다. 리포트 열람은 이어지지만 종목명이 비어 나올 수 있다.

## 회고

- 웹 화면 확인을 하려고 사용자에게 묻지 않고 agent-browser 로 브라우저를 여러 번 띄웠다. 도구가 "실행 실패" 라고 답했지만 실제로는 창(Chrome Canary, `~/.agent-browser/config.json` 의 headed 설정)이 떠 있었고, 확인하지 않고 반복했다. 사용자가 해킹으로 오인할 만큼 놀랐다. `work_history/mistakes.md` 에 쌓을 항목. 제안: 화면에 무언가를 띄우는 도구는 실행 전에 묻는다는 규칙을 CLAUDE.md §4.3 실제 실행 확인 절에 둔다 (제안만, 고치지 않음).

제기하지 않음:
- 없음
