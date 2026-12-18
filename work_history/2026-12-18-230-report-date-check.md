# [#230] 리포트 날짜·요일·휴장일 정합성 검사

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/230
- PR: https://github.com/timonPark/TradingAgents-KR/pull/283
- 브랜치: feat/230-report-date-check
- 작업 기간: 2026-12-18

## 수행한 변경

- `tradingagents/report_checks.py` 신규
  - `check_dates(text, trade_date)` — 본문 날짜를 찾아 두 가지를 검사해 한국어 경고 문장으로
    - 요일 불일치: 날짜 바로 뒤 `(월)`·`(월요일)`·`월요일` 이 달력과 다름
    - 휴장일 시세: 분석일 이전 휴장일 날짜 바로 뒤 15글자 안에 시세 낱말(종가·거래량·급락 등)
  - 읽는 날짜: `2026-11-03`, `2026.11.03`, `2026/11/03`, `2026년 11월 3일`, `11월 3일` (연도 없는 날짜는 분석일에 가장 가까운 해)
  - `report_date_warnings(parts, trade_date)`, `render_warnings_md(warnings)`
- `tradingagents/reporting.py` — `write_report_tree` 가 경고가 있으면 `complete_report.md` 끝에 "## 정합성 점검 경고" 절. 섹션 파일 본문은 그대로
- `tradingagents/report_html.py` — `render_report(..., warnings=())`: 같은 경고를 마지막 절과 목차에
- `tests/test_report_checks.py` 신규 — 27개

## 설계 결정 변경 사항

- **휴장일 검사 범위를 좁혔다.** 처음엔 "시세 낱말이 같은 줄에 있거나 표의 행" 이면 휴장일 날짜를 경고했다. 저장된 리포트 677개에 돌려 보니 54개 리포트에서 58건이 걸렸고 대부분 오탐이었다 (주말 날짜 뉴스 기사 표, 재무제표 기준일 2025-12-31, 상장일·합병일). 날짜 바로 뒤 15글자 안의 시세 낱말만 보도록 바꿨다.
- 휴장일 언급 자체는 경고하지 않는다 (주말 기사, 예정된 발표는 정상).
- 경고 위치는 리포트 끝 (헤더 바로 뒤에 두면 `read_header` 가 읽는 머리 줄과 섞일 수 있어 피함).
- 연도가 없는 `11/3` 같은 표기는 분수·비율과 구분이 안 돼 읽지 않는다.

## 검증 결과

- `.venv/bin/pytest` — 1477 통과
- `.venv/bin/ruff check tradingagents cli tests` — 통과
- 새 테스트가 실패할 수 있는지: 요일 비교 제거(8개 실패), 분석일 이전 조건 제거(1개), 시세 조건 제거(2개), 리포트 절 추가 제거(1개) 확인 후 되돌림
- 완료 조건 대조
  - 날짜·요일 추출 및 검사 함수 — `check_dates`
  - 위반 시 한국어 경고, 위반 없으면 리포트 변화 없음 — `test_warnings_are_listed_at_the_end_of_the_report_and_the_text_is_kept`, `test_a_report_without_problems_has_no_warning_section`
  - 유닛 테스트 — 27개
- 실제 데이터 (저장된 리포트 677개, 외부 호출 없음 — 달력은 `exchange_calendars` 내장)
  - 좁히기 전: 54개 리포트 58건 (대부분 오탐)
  - 좁힌 뒤: 4개 리포트 4건. 실제 오류 3건, 오탐 1건
    - 039440 "2026-11-11 (화)" → 수요일 (실제 오류)
    - 212560 "12월 1일 월요일" → 화요일 (실제 오류)
    - 058610 "11월 22일 **7% 급락**" → 일요일 (실제 오류)
    - 053300 표 "2026-11-15 | 상승 폭·거래량 정보 없음" → 기사 날짜 옆 칸의 "거래량" (오탐)
- 웹·CLI 화면: 경고는 `complete_report.md`·HTML 에 글로 들어간다. 웹 "전체" 탭은 `complete_report.md` 를 그대로 보여 준다. 화면 확인은 하지 않았다

## 다음 작업 핸드오프

- #231 (인용 종가 비교)이 같은 `report_checks.py` 에 검사를 더하면 된다. 경고 절 제목·안내문은 날짜 검사 기준으로 썼으니 그때 넓힌다.

## 회고

- 제안: 없음
