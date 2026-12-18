"""#230: 리포트 본문의 날짜·요일·휴장일 정합성 검사. 경고만 붙이고 본문은 고치지 않는다.

달력은 exchange_calendars 의 XKRX (네트워크 없음). 2026-11-03 은 화요일, 2026-10-09 는 한글날.
"""

from __future__ import annotations

import pytest

from tradingagents.report_checks import check_dates
from tradingagents.reporting import write_report_tree

TRADE = "2026-11-13"


# --- 요일 불일치 -----------------------------------------------------------------

@pytest.mark.unit
@pytest.mark.parametrize("text", [
    "2026-11-03(월) 종가는 5,000원",
    "2026년 11월 3일(월요일) 발표",
    "2026.11.03 월요일에 공시",
    "11월 3일(월) 외국인 순매수",
])
def test_a_weekday_that_does_not_match_the_date_is_warned(text):
    warnings = check_dates(text, TRADE)
    assert len(warnings) == 1 and warnings[0].endswith("2026-11-03 은 화요일입니다")


@pytest.mark.unit
@pytest.mark.parametrize("text", [
    "2026-11-03(화) 종가는 5,000원",
    "2026년 11월 3일 화요일",
    "11월 3일(화) 외국인 순매수",
    "2026-11-03 종가 5,000원",          # 요일을 쓰지 않으면 검사할 것이 없다
])
def test_a_matching_or_absent_weekday_is_fine(text):
    assert check_dates(text, TRADE) == []


@pytest.mark.unit
def test_the_warning_quotes_the_text_and_names_the_real_weekday():
    assert check_dates("11월 3일(월) 외국인 순매수", TRADE) == ['"11월 3일(월)" — 2026-11-03 은 화요일입니다']


@pytest.mark.unit
def test_a_date_without_a_year_takes_the_year_nearest_the_analysis_date():
    # 2027-01 분석에서 "12월 31일" 은 2026-12-31 (목요일)
    assert check_dates("12월 31일(목) 폐장", "2027-01-05") == []
    assert check_dates("12월 31일(금) 폐장", "2027-01-05") == ['"12월 31일(금)" — 2026-12-31 은 목요일입니다']


# --- 휴장일 시세 -----------------------------------------------------------------

@pytest.mark.unit
@pytest.mark.parametrize("text, kind", [
    ("2026-11-08 종가 50,000원", "일요일"),
    ("같은 주에 11월 7일 **7% 급락**이 있었다", "토요일"),
    ("10월 9일 거래량이 급증했다", "공휴일 등"),
])
def test_a_holiday_quoted_with_prices_is_warned(text, kind):
    warnings = check_dates(text, TRADE)
    assert len(warnings) == 1 and f"휴장일({kind})인데 시세와 함께 나옵니다" in warnings[0]


@pytest.mark.unit
@pytest.mark.parametrize("text", [
    "11월 8일 실적 발표가 있었다",          # 시세 낱말이 없다
    "11월 21일 종가 기준 편입 예정",         # 분석일 뒤 날짜 (예정)
    "2026-11-06 종가 50,000원",           # 영업일
    # 저장된 리포트에서 걸렸던 시세 아닌 언급 (#230 작업 이력)
    "| 2026-11-08 | 조선일보 | 자사주 매수 신청 공시 | 장중 확인 필요 |",
    "## 재무상태표 및 자금조달 (2026-09-30 vs 2025-12-31)",
    "- 2026-11-08 보도에 따르면 공매도 과열종목으로 지정되어 **11월 9일 거래가 금지**되었습니다.",
])
def test_a_holiday_mention_without_prices_or_a_trading_day_is_fine(text):
    assert check_dates(text, TRADE) == []


@pytest.mark.unit
def test_without_an_analysis_date_only_full_dates_are_checked_for_weekdays():
    assert check_dates("11월 3일(월) 종가, 2026-11-08 종가", None) == []
    assert check_dates("2026-11-03(월)", None) == ['"2026-11-03(월)" — 2026-11-03 은 화요일입니다']


@pytest.mark.unit
@pytest.mark.parametrize("text", [
    "2026-02-30(월) 종가", "1/2 수준, 3월 결산", "1999-01-02(토) 종가",
    "2025년 11월 2.5%에서 상승 후 동결 상태, 종가",     # 날짜가 아니라 "11월" 과 금리
    "2026년 8월 1,000원대에서 5,500원 부근까지 급등",   # 날짜가 아니라 "8월" 과 가격
])
def test_text_that_is_not_a_checkable_date_is_left_alone(text):
    assert check_dates(text, TRADE) == []


# --- 리포트에 붙는 경고 ------------------------------------------------------------

def _state(market):
    return {"trade_date": TRADE, "market_report": market, "news_report": "뉴스 요약",
            "final_trade_decision": "Rating: Hold"}


@pytest.mark.unit
def test_warnings_are_listed_at_the_end_of_the_report_and_the_text_is_kept(tmp_path):
    market = "2026-11-03(월) 종가 5,000원\n2026-11-08 종가 5,100원"

    complete = write_report_tree(_state(market), "005930", tmp_path).read_text(encoding="utf-8")

    assert complete.rstrip().endswith(
        "## 정합성 점검 경고\n\n모델이 쓴 본문의 날짜를 규칙으로 검사한 결과입니다. 본문은 고치지 않았습니다.\n\n"
        '- 시장 분석가: "2026-11-03(월)" — 2026-11-03 은 화요일입니다\n'
        '- 시장 분석가: "2026-11-08" — 2026-11-08 은 휴장일(일요일)인데 시세와 함께 나옵니다')
    assert (tmp_path / "1_analysts" / "market.md").read_text(encoding="utf-8") == market
    html = (tmp_path / "complete_report.html").read_text(encoding="utf-8")
    assert '<section id="s-checks"><h2>정합성 점검 경고</h2>' in html
    assert "2026-11-03 은 화요일입니다" in html


@pytest.mark.unit
def test_a_report_without_problems_has_no_warning_section(tmp_path):
    complete = write_report_tree(_state("2026-11-03(화) 종가 5,000원"), "005930", tmp_path).read_text(
        encoding="utf-8")

    assert "정합성 점검" not in complete
    assert "정합성 점검" not in (tmp_path / "complete_report.html").read_text(encoding="utf-8")
