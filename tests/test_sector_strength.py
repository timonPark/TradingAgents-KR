"""#233: 종목의 업종 지수 대비 상대강도.

pykrx / KRX / DART 는 호출하지 않는다. 일봉과 업종 분류·지수 목록은 만든 값으로 대신한다.
"""

from __future__ import annotations

from contextlib import nullcontext
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from tradingagents.dataflows import sector_strength as ss
from tradingagents.dataflows.errors import NoMarketDataError, VendorNotConfiguredError
from tradingagents.dataflows.vendors import dart, pykrx


def _frame(closes, start="2025-01-02"):
    dates = pd.bdate_range(start, periods=len(closes))
    return pd.DataFrame({"Date": dates, "Close": closes})


INDEX_NAMES = {"1001": "코스피", "1013": "전기·전자", "1028": "코스피 200"}


# --- 업종 → 업종 지수 매핑 ---------------------------------------------------------

@pytest.mark.unit
def test_the_sector_is_matched_to_the_index_of_the_same_name():
    assert ss.match_sector_index("전기·전자", INDEX_NAMES) == "1013"


@pytest.mark.unit
def test_spacing_and_middle_dots_do_not_break_the_match():
    assert ss.match_sector_index("전기 ㆍ 전자", INDEX_NAMES) == "1013"


@pytest.mark.unit
def test_a_sector_without_a_same_named_index_has_no_match():
    assert ss.match_sector_index("기타금융", INDEX_NAMES) is None


# --- 20·60일 수익률 비교 -------------------------------------------------------------

@pytest.mark.unit
def test_returns_compare_the_stock_with_its_sector_index():
    stock = _frame([100.0] * 40 + [110.0] * 20 + [121.0])      # 20일 +10%, 60일 +21%
    index = _frame([100.0] * 40 + [105.0] * 20 + [105.0])      # 20일 0%,  60일 +5%

    result = ss.compute_sector_strength("전기·전자", "1013", "전기·전자", stock, index, "2030-01-01")

    assert result.returns[20] == (pytest.approx(0.10), pytest.approx(0.0))
    assert result.returns[60] == (pytest.approx(0.21), pytest.approx(0.05))


@pytest.mark.unit
def test_rows_after_the_analysis_date_are_not_used():
    stock = _frame([100.0] * 61 + [500.0] * 5)                 # 분석일 뒤 급등
    index = _frame([100.0] * 61 + [10.0] * 5)                  # 분석일 뒤 폭락
    as_of = stock["Date"].iloc[60].strftime("%Y-%m-%d")

    result = ss.compute_sector_strength("전기·전자", "1013", "전기·전자", stock, index, as_of)

    assert result.as_of == as_of
    assert result.returns[20] == (pytest.approx(0.0), pytest.approx(0.0))
    assert result.returns[60] == (pytest.approx(0.0), pytest.approx(0.0))


@pytest.mark.unit
def test_a_return_without_enough_days_is_left_empty():
    result = ss.compute_sector_strength("전기·전자", "1013", "전기·전자",
                                        _frame([100.0] * 30), _frame([100.0] * 30), "2030-01-01")

    assert result.returns[20] is not None
    assert result.returns[60] is None


@pytest.mark.unit
def test_both_series_end_on_the_same_trading_day():
    """종목이 거래정지로 일봉이 먼저 끊기면, 업종 지수도 그 날까지만 본다."""
    stock = _frame([100.0] * 21)
    index = _frame([100.0] * 21 + [200.0] * 3)

    result = ss.compute_sector_strength("전기·전자", "1013", "전기·전자", stock, index, "2030-01-01")

    assert result.as_of == stock["Date"].iloc[-1].strftime("%Y-%m-%d")
    assert result.returns[20] == (pytest.approx(0.0), pytest.approx(0.0))


@pytest.mark.unit
def test_a_halt_inside_the_window_does_not_stretch_the_stock_period():
    """종목이 기간 중간에 거래정지로 빠진 날은 업종 지수에서도 빼고, 같은 날들끼리 비교한다."""
    index = _frame([100.0] * 10 + [200.0] * 21)
    stock = index.drop(index=[12, 13]).assign(Close=100.0)       # 정지 이틀

    result = ss.compute_sector_strength("전기·전자", "1013", "전기·전자", stock, index, "2030-01-01")

    # 종목 20행 전은 원래 8행(100) — 지수도 같은 날을 기준으로 삼아 +100%
    assert result.returns[20] == (pytest.approx(0.0), pytest.approx(1.0))


@pytest.mark.unit
def test_an_even_return_reads_as_similar():
    text = ss.render_sector_strength(
        ss.compute_sector_strength("화학", "1008", "화학", _frame([100.0] * 21), _frame([100.0] * 21),
                                   "2030-01-01"))

    assert "- 20일 수익률: 종목 +0.0%, 업종 지수 +0.0% → 업종과 비슷함" in text


@pytest.mark.unit
def test_the_block_reads_in_korean():
    stock = _frame([100.0] * 40 + [110.0] * 20 + [121.0])
    index = _frame([100.0] * 40 + [105.0] * 20 + [105.0])
    text = ss.render_sector_strength(
        ss.compute_sector_strength("전기·전자", "1013", "전기·전자", stock, index, "2030-01-01"))

    assert text.startswith("### 업종 상대강도 (기준 거래일 ")
    assert "- 업종: 전기·전자 → 업종 지수 '전기·전자' (1013)" in text
    assert "- 20일 수익률: 종목 +10.0%, 업종 지수 +0.0% → 업종보다 10.0%p 강함" in text
    assert "- 60일 수익률: 종목 +21.0%, 업종 지수 +5.0% → 업종보다 16.0%p 강함" in text


@pytest.mark.unit
def test_a_weaker_stock_and_missing_days_read_in_korean():
    text = ss.render_sector_strength(
        ss.compute_sector_strength("화학", "1008", "화학",
                                   _frame([100.0] * 20 + [95.0]), _frame([100.0] * 20 + [100.0]),
                                   "2030-01-01"))

    assert "- 20일 수익률: 종목 -5.0%, 업종 지수 +0.0% → 업종보다 5.0%p 약함" in text
    assert "- 60일 수익률: 데이터 부족" in text


# --- 조회: 호출 수·실패 표시 ----------------------------------------------------------

def _sector_table(ticker="005930", sector="전기·전자"):
    return pd.DataFrame({"종목명": ["삼성전자"], "업종명": [sector], "종가": [1]},
                        index=pd.Index([ticker], name="종목코드"))


def _index_list():
    return pd.DataFrame({"IND_TP_CD": ["1", "1"], "IDX_IND_CD": ["001", "013"],
                         "IDX_NM": ["코스피", "전기·전자"]})


def _raw_ohlcv(closes, start="2025-01-02"):
    raw = pd.DataFrame({"시가": closes, "고가": closes, "저가": closes, "종가": closes, "거래량": 1},
                       index=pd.bdate_range(start, periods=len(closes)))
    raw.index.name = "날짜"
    return raw


@pytest.mark.unit
def test_one_analysis_makes_at_most_four_krx_calls(monkeypatch):
    """업종 분류 1 + 지수 목록 1 + 업종 지수 일봉 1 + 종목 일봉 1. 업종·지수마다 도는 조회 없음.

    종목 일봉은 pykrx 안에서 네이버로 가므로 KRX 호출은 셋이다. pykrx 공개 함수가 안에서 더 부르는
    조회(지수 이름을 붙이려는 지수 목록 4회 등)도 세도록 KRX 웹 조회 층을 모의한다.
    """
    from pykrx.website.krx.market.ticker import IndexTicker

    monkeypatch.setattr(IndexTicker, "_instance", None)   # 앞선 조회로 만들어진 지수 목록 캐시를 비운다
    monkeypatch.setattr(dart, "get_company_profile", lambda ticker: {"exchange": "KOSPI"})
    classifications = MagicMock(return_value=_sector_table())
    index_list = MagicMock(return_value=_index_list())
    index_ohlcv = MagicMock(return_value=_raw_ohlcv([100.0] * 70))
    stock_ohlcv = MagicMock(return_value=_raw_ohlcv([100.0] * 70))
    portfolio = MagicMock()
    with patch("tradingagents.dataflows.vendors.krx_session.authenticated_pykrx", nullcontext), \
            patch("pykrx.website.krx.get_market_sector_classifications", classifications), \
            patch("pykrx.website.krx.market.core.전체지수기본정보.fetch", index_list), \
            patch("pykrx.website.krx.get_index_ohlcv_by_date", index_ohlcv), \
            patch("pykrx.stock.get_market_ohlcv_by_date", stock_ohlcv), \
            patch("pykrx.website.krx.get_index_portfolio_deposit_file", portfolio):
        text = ss.get_sector_relative_strength("005930", "2025-04-04")

    assert "### 업종 상대강도 (기준 거래일 " in text
    krx_calls = [classifications, index_list, index_ohlcv, portfolio]
    assert sum(m.call_count for m in krx_calls) == 3
    assert stock_ohlcv.call_count == 1
    assert classifications.call_args.args == ("20250404", "KOSPI")
    assert index_list.call_args.args[-1] == "02"                   # KOSPI 지수 목록만
    assert index_ohlcv.call_args.args[-1] == "1013"


@pytest.mark.unit
def test_a_holiday_is_classified_on_the_previous_trading_day(monkeypatch):
    """업종 분류는 분석일 이전 마지막 영업일로 조회한다 (분석일 이후 날짜 아님)."""
    monkeypatch.setattr(dart, "get_company_profile", lambda ticker: {"exchange": "KOSPI"})
    load = MagicMock(return_value=_sector_table("000660"))
    monkeypatch.setattr(pykrx, "load_sector_classifications", load)

    ss.get_sector_relative_strength("005930", "2025-04-06")         # 일요일

    assert load.call_args.args == ("2025-04-04", "KOSPI")


@pytest.mark.unit
def test_an_empty_classification_is_reported_as_empty(monkeypatch):
    """종가가 모두 0 인 날(장 시작 전 등) pykrx 는 빈 표를 준다. 종목이 없다고 하지 않는다."""
    monkeypatch.setattr(dart, "get_company_profile", lambda ticker: {"exchange": "KOSPI"})
    monkeypatch.setattr(pykrx, "load_sector_classifications", lambda date, market: pd.DataFrame())

    text = ss.get_sector_relative_strength("005930", "2025-04-04")

    assert "[업종 상대강도 조회 실패: 2025-04-04 KOSPI 업종 분류가 비어 있음 (장 시작 전이거나 휴장)]" in text


@pytest.mark.unit
def test_the_index_loader_does_not_look_up_the_index_name():
    """#226 지수 국면도 같은 로더를 쓴다: 이름 조회(지수 목록 4회)를 하지 않는다."""
    with patch("tradingagents.dataflows.vendors.krx_session.authenticated_pykrx", nullcontext), \
            patch("pykrx.stock.get_index_ohlcv_by_date", return_value=_raw_ohlcv([1.0] * 5)) as fetch:
        pykrx.load_index_ohlcv("1001", "2025-01-08")

    assert fetch.call_args.kwargs.get("name_display") is False


@pytest.mark.unit
def test_an_unmatched_sector_is_shown_without_querying_an_index(monkeypatch):
    monkeypatch.setattr(dart, "get_company_profile", lambda ticker: {"exchange": "KOSDAQ"})
    monkeypatch.setattr(pykrx, "load_sector_classifications",
                        lambda date, market: _sector_table("086520", "기타금융"))
    monkeypatch.setattr(pykrx, "load_index_names", lambda market: INDEX_NAMES)
    load_index = MagicMock()
    monkeypatch.setattr(pykrx, "load_index_ohlcv", load_index)

    text = ss.get_sector_relative_strength("086520", "2025-04-04")

    assert "- 업종: 기타금융 — 매칭 업종 지수 없음" in text
    assert load_index.call_count == 0


@pytest.mark.unit
def test_missing_krx_credentials_are_reported_not_raised(monkeypatch):
    monkeypatch.setattr(dart, "get_company_profile", lambda ticker: {"exchange": "KOSPI"})

    def load(date, market):
        raise VendorNotConfiguredError("KRX 로그인 자격증명이 없습니다")

    monkeypatch.setattr(pykrx, "load_sector_classifications", load)

    text = ss.get_sector_relative_strength("005930", "2025-04-04")

    assert "[업종 상대강도 조회 실패: KRX 로그인 자격증명이 없습니다]" in text


@pytest.mark.unit
def test_a_failed_index_query_is_reported_not_raised(monkeypatch):
    monkeypatch.setattr(dart, "get_company_profile", lambda ticker: {"exchange": "KOSPI"})
    monkeypatch.setattr(pykrx, "load_sector_classifications", lambda date, market: _sector_table())
    monkeypatch.setattr(pykrx, "load_index_names", lambda market: INDEX_NAMES)

    def load(code, as_of, calendar_days=400):
        raise NoMarketDataError(code, code, "응답 없음")

    monkeypatch.setattr(pykrx, "load_index_ohlcv", load)
    monkeypatch.setattr(pykrx, "load_ohlcv", lambda ticker, as_of: _frame([100.0] * 70))

    text = ss.get_sector_relative_strength("005930", "2025-04-04")

    assert "[업종 상대강도 조회 실패:" in text and "응답 없음" in text


@pytest.mark.unit
def test_an_unknown_market_is_reported_without_krx_calls(monkeypatch):
    monkeypatch.setattr(dart, "get_company_profile", lambda ticker: {})
    load = MagicMock()
    monkeypatch.setattr(pykrx, "load_sector_classifications", load)

    text = ss.get_sector_relative_strength("005930", "2025-04-04")

    assert "[업종 상대강도 조회 실패: 종목의 시장(KOSPI/KOSDAQ)을 알 수 없음]" in text
    assert load.call_count == 0


@pytest.mark.unit
def test_a_ticker_missing_from_the_classification_is_reported(monkeypatch):
    monkeypatch.setattr(dart, "get_company_profile", lambda ticker: {"exchange": "KOSPI"})
    monkeypatch.setattr(pykrx, "load_sector_classifications", lambda date, market: _sector_table("000660"))

    text = ss.get_sector_relative_strength("005930", "2025-04-04")

    assert "[업종 상대강도 조회 실패: 2025-04-04 KOSPI 업종 분류에 005930 없음]" in text
