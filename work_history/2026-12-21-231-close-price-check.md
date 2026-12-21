# [#231] 리포트 인용 종가와 사전조회 종가 비교

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/231
- PR: https://github.com/timonPark/TradingAgents-KR/pull/343
- 브랜치: feat/231-close-price-check
- 작업 기간: 2026-12-21

## 수행한 변경

- `tradingagents/report_checks.py`
  - `check_closes(text, closes, trade_date)` — 날짜 바로 뒤에 "종가" 와 숫자가 오는 인용을 찾아, 사전조회 종가와 반올림 이상으로 다르면 한국어 경고 문장으로
    - 읽는 날짜: `2026-11-05`, `2026년 11월 5일`, `11/5`, `11월 5일`, `24일`(분석일 이전의 가장 가까운 24일), 뒤에 `(화)` 허용
    - 읽는 값: `99,900원`, `종가는 99,900`, `종가(99,900원)`, `약 10만원`, `9.99만원`. 뒤에 `%` 가 붙으면 등락률로 보고 읽지 않음
    - 사전조회에 없는 날짜는 검사하지 않음
  - `report_close_warnings(parts, closes, trade_date)` — 섹션별 경고에 에이전트 이름
  - 경고 절 안내문을 "날짜와 인용 종가" 로 넓힘
- `tradingagents/reporting.py` — `write_report_tree` 가 `final_state["market_data"]["ohlcv"]` 를 `charts.parse_ohlcv` 로 읽어 날짜 경고 뒤에 종가 경고를 붙임. HTML 은 같은 경고 목록을 그대로 씀
- `tests/test_report_checks.py` — 종가 검사 21개 추가 (파일 전체 48개)

## 설계 결정 변경 사항

- **비교 기준을 `build_market_snapshot` 대신 사전조회 OHLCV 로 했다 (사용자 확인).** 스냅샷은 state 에 남지 않고 프롬프트에만 들어간다. 같은 사전조회의 OHLCV(`get_stock_data`, 같은 pykrx 출처, 약 1년치)가 이미 `market_data` 로 state 에 있어 state 변경·KRX 추가 호출 없이 쓸 수 있고, 30일 밖 날짜도 검사된다.
- **허용 오차: 반올림만 (사용자 확인).** 인용값 끝의 0 개수만큼 실제 종가를 반올림해 같으면 통과. 유효숫자는 두 자리 이상 남긴다 (99,900 → "10만원" 통과, 13,410 → "10,000원" 경고).
- **날짜 붙은 인용만 검사 (사용자 확인).** 날짜 없는 "종가 62,000원이 이틀 이상 회복되면" 은 목표 가격 문장이 대부분이다.
- `11/3` 표기는 #230 에서 분수와 구분이 안 돼 읽지 않았지만, 바로 뒤에 "종가" 가 붙으면 날짜로 읽는다.
- 이슈의 "원·억·조 단위": 종가에 맞는 단위는 원·만원이라 이 둘만 읽는다. 억·조는 시가총액·거래대금 단위라 종가 인용에 나오지 않는다.

## 검증 결과

- `.venv/bin/pytest` — 1506 통과 (worktree 라 원래 폴더의 `.venv` 사용, 모듈은 worktree 것을 읽음 확인)
- `.venv/bin/ruff check tradingagents cli tests` — 통과
- 새 테스트가 실패할 수 있는지: 반올림 제거(정확 비교) → 2개 실패, 유효숫자 두 자리 하한 제거 → 2개 실패, `reporting` 연결 제거 → 1개 실패. 확인 후 되돌림
- 완료 조건 대조
  - 종가 인용 추출 및 비교 함수 — `check_closes`
  - 위반 시 한국어 경고, 리포트는 막지 않음 — `test_a_quoted_close_is_checked_against_the_prefetched_ohlcv`, `test_a_correct_close_or_no_prefetched_data_adds_no_warning`
  - 유닛 테스트 — 21개
- 실제 데이터
  - 저장된 리포트 678개 중 404개에서 날짜 붙은 종가 인용 1,115건을 읽음 (외부 호출 없음)
  - 저장 상태에는 `market_data` 가 없어 종목 10개만 골라 `get_stock_data` 로 실제 pykrx OHLCV 를 받아 비교 (KRX 11회, 1초 간격): 인용 34건, 경고 0건 (오탐 없음)
  - 136540 리포트에서 인용 7건이 모두 실제 날짜 종가와 맞춰짐을 확인. "11/23 종가 11,900" 은 실제 11,910 으로 반올림 통과. 첫 인용을 500원 바꾸면 `"2026-11-27 종가 13,560" — 2026-11-27 종가는 13,060원입니다 (사전조회 시세)` 경고
- 화면 확인은 하지 않았다. 경고는 #230 과 같은 절·같은 HTML 경로로 나간다

## 다음 작업 핸드오프

- 에픽 #222 의 마지막 하위 이슈. 머지 후 에픽 완료 조건 대조와 구조 점검 차례.
- `code_artifact.md` 에 Task 18 절이 없다 (#230 도 추가하지 않음).

## 회고

- 제안: worktree 에 `.venv` 가 없어 `.venv/bin/...` 규칙(§4.3)이 그대로는 실패한다. 원래 폴더의 `.venv` 경로를 쓰면 된다는 한 줄을 §4.3 에 두면 매번 헤매지 않는다.
- 제기하지 않음: 없음
