"""Task 6a (#52): pykrx vendor 유닛 테스트.

실제 pykrx / KRX API 는 호출하지 않고 전부 모킹. 통합 테스트 (네트워크) 는
파일 하단 ``@pytest.mark.integration`` 섹션 참조 (Task 11 #92).
"""

from __future__ import annotations

from datetime import datetime
from unittest.mock import patch

import pandas as pd
import pytest

from tradingagents.dataflows.errors import NoMarketDataError
from tradingagents.dataflows.vendors import pykrx


def _ohlcv_df(dates, closes=None):
    """pykrx `get_market_ohlcv_by_date` 가 돌려주는 전형적 DataFrame."""
    n = len(dates)
    frame = pd.DataFrame({
        "시가": [100 + i for i in range(n)],
        "고가": [105 + i for i in range(n)],
        "저가": [95 + i for i in range(n)],
        "종가": closes if closes else [100 + i * 0.5 for i in range(n)],
        "거래량": [1_000_000 + i * 1000 for i in range(n)],
        "등락률": [0.1 * (i + 1) for i in range(n)],
    }, index=pd.to_datetime(dates))
    frame.index.name = "날짜"
    return frame


@pytest.mark.unit
def test_get_stock_data_renders_csv_header():
    dates = pd.date_range("2025-01-02", periods=5, freq="B")
    with patch("pykrx.stock.get_market_ohlcv_by_date", return_value=_ohlcv_df(dates)):
        result = pykrx.get_stock_data("005930", "2025-01-02", "2025-01-10")

    assert "# KRX OHLCV for 005930 from 2025-01-02 to 2025-01-10" in result
    assert "Total records: 5" in result
    assert "Open,High,Low,Close,Volume" in result
    # Date 포맷 확인
    assert "2025-01-02" in result


@pytest.mark.unit
def test_get_stock_data_rejects_bad_date_format():
    with pytest.raises(NoMarketDataError):
        pykrx.get_stock_data("005930", "20250102", "2025-01-10")


@pytest.mark.unit
def test_get_stock_data_raises_when_empty():
    with patch("pykrx.stock.get_market_ohlcv_by_date", return_value=pd.DataFrame()), \
         pytest.raises(NoMarketDataError, match="no rows between"):
        pykrx.get_stock_data("005930", "2025-01-02", "2025-01-10")


@pytest.mark.unit
def test_load_ohlcv_filters_to_as_of_date():
    """``load_ohlcv`` 는 as_of_date 이후 행을 제외해야 함 (look-ahead 방지)."""
    dates = pd.date_range("2025-01-02", periods=10, freq="B")
    with patch("pykrx.stock.get_market_ohlcv_by_date", return_value=_ohlcv_df(dates)):
        frame = pykrx.load_ohlcv("005930", "2025-01-08")
    # as_of_date 포함, 그 이후 제외
    assert frame["Date"].max() <= pd.Timestamp("2025-01-08")
    assert set(frame.columns) >= {"Date", "Open", "High", "Low", "Close", "Volume"}


@pytest.mark.unit
def test_load_ohlcv_raises_on_bad_date():
    with pytest.raises(NoMarketDataError, match="invalid as_of_date"):
        pykrx.load_ohlcv("005930", "not-a-date")


@pytest.mark.unit
def test_load_ohlcv_raises_when_pykrx_empty():
    with patch("pykrx.stock.get_market_ohlcv_by_date", return_value=pd.DataFrame()), \
         pytest.raises(NoMarketDataError):
        pykrx.load_ohlcv("005930", "2025-01-10")


@pytest.mark.unit
def test_get_indicator_rejects_unsupported():
    with pytest.raises(ValueError, match="not supported"):
        pykrx.get_indicator("005930", "unknown_indicator", "2025-01-10", 5)


@pytest.mark.unit
def test_get_indicator_renders_window():
    """지원 지표에 대해 look_back_days 범위의 일별 값과 설명이 포함."""
    # stockstats 가 지표 계산할 수 있도록 충분한 OHLCV (최소 200개 bar 이상이면
    # SMA/EMA 가 안정) 제공.
    dates = pd.date_range("2024-01-01", "2025-01-10", freq="B")
    with patch("pykrx.stock.get_market_ohlcv_by_date", return_value=_ohlcv_df(dates)):
        result = pykrx.get_indicator("005930", "close_50_sma", "2025-01-10", 5)

    assert "close_50_sma" in result
    assert "50 SMA" in result or "중기 추세" in result  # 설명 포함
    # 창 범위 (최소 하루는 포함)
    assert "2025-01-10" in result


@pytest.mark.unit
def test_get_stock_stats_indicators_window_marks_non_trading_days():
    """영업일 아닌 날짜는 'N/A: 영업일 아님' 으로 표시."""
    # 2025-01-10 금요일 → 2025-01-11, 12 는 주말
    dates = pd.date_range("2024-01-01", "2025-01-10", freq="B")
    with patch("pykrx.stock.get_market_ohlcv_by_date", return_value=_ohlcv_df(dates)):
        result = pykrx.get_stock_stats_indicators_window(
            "005930", "rsi", "2025-01-12", look_back_days=3
        )
    # as_of_date 자체가 영업일이 아니면 N/A 로 표시
    assert "N/A" in result


# ---------- 투자자별 수급 (#139): KRX 로그인 세션 → 네이버 증권 폴백 → 조회 실패 ----------

FETCH_KRX = "tradingagents.dataflows.vendors.pykrx._fetch_krx_investor_table"
FETCH_NAVER = "tradingagents.dataflows.vendors.naver_investor.get_investor_flow"


def _investor_df():
    return pd.DataFrame({
        "매도": [100, 200, 300],
        "매수": [120, 180, 350],
        "순매수": [20_000_000, -20_000_000, 50_000_000],
    }, index=["외국인", "기관", "개인"])


@pytest.mark.unit
def test_investor_net_purchases_formats_krx_table():
    with patch(FETCH_KRX, return_value=_investor_df()):
        result = pykrx.get_investor_net_purchases("005930", "2025-01-10")
    assert "외국인" in result and "기관" in result
    assert "출처: KRX" in result
    assert "단위: 원" in result


@pytest.mark.unit
def test_investor_net_purchases_bad_date():
    result = pykrx.get_investor_net_purchases("005930", "bad-date")
    assert "잘못된 날짜 형식" in result


@pytest.mark.unit
def test_investor_net_purchases_handles_empty_table():
    with patch(FETCH_KRX, return_value=pd.DataFrame()):
        result = pykrx.get_investor_net_purchases("005930", "2025-01-10")
    assert "수급 데이터가 없습니다" in result


@pytest.mark.unit
def test_investor_falls_back_to_naver_when_krx_login_fails():
    from tradingagents.dataflows.vendors.krx_session import KrxLoginError

    with patch(FETCH_KRX, side_effect=KrxLoginError("거부", code="CD007")), patch(
        FETCH_NAVER, return_value="네이버 수급 표 (단위: 주)"
    ) as naver:
        result = pykrx.get_investor_net_purchases("001210", "2026-11-04")
    assert result == "네이버 수급 표 (단위: 주)"
    naver.assert_called_once_with("001210", "2026-11-04", 5)


@pytest.mark.unit
def test_investor_falls_back_to_naver_without_krx_credentials():
    from tradingagents.dataflows.errors import VendorNotConfiguredError

    with patch(FETCH_KRX, side_effect=VendorNotConfiguredError("KRX_ID 없음")), patch(
        FETCH_NAVER, return_value="네이버 수급 표"
    ):
        result = pykrx.get_investor_net_purchases("001210", "2026-11-04")
    assert result == "네이버 수급 표"


@pytest.mark.unit
def test_investor_reports_both_causes_when_every_source_fails():
    from tradingagents.dataflows.errors import VendorUnavailableError

    with patch(FETCH_KRX, side_effect=KeyError("거래대금")), patch(
        FETCH_NAVER, side_effect=VendorUnavailableError("네이버 증권 수급 HTTP 500")
    ):
        result = pykrx.get_investor_net_purchases("001210", "2026-11-04")
    assert result.startswith("[KRX 수급 조회 실패")
    assert "KeyError" in result and "거래대금" in result
    assert "네이버 증권: 네이버 증권 수급 HTTP 500" in result
    assert "수급을 추정하거나 언급하지 마세요" in result


@pytest.mark.unit
def test_investor_failure_with_plain_error_keeps_detail():
    from tradingagents.dataflows.errors import VendorUnavailableError

    with patch(FETCH_KRX, side_effect=RuntimeError("boom")), patch(
        FETCH_NAVER, side_effect=VendorUnavailableError("x")
    ):
        result = pykrx.get_investor_net_purchases("001210", "2026-11-04")
    assert "RuntimeError: boom" in result


# ---------- 조회 창: 정확히 최근 N 거래일 ----------

@pytest.mark.unit
def test_window_start_is_nth_trading_day_back():
    # 2026-11-04(수) 기준 5거래일 = 10/29, 10/30, 11/02, 11/03, 11/04
    start = pykrx._window_start(datetime(2026, 11, 4), 5)
    assert start.strftime("%Y-%m-%d") == "2026-10-29"


@pytest.mark.unit
def test_window_start_falls_back_to_weekdays_when_calendar_breaks(monkeypatch):
    def boom(*a, **k):
        raise ValueError("calendar broke")

    monkeypatch.setattr("tradingagents.dataflows.krx_calendar.trading_days_in_range", boom)
    start = pykrx._window_start(datetime(2026, 11, 4), 5)
    assert start.strftime("%Y-%m-%d") == "2026-10-29"  # 주말만 제외한 근사


@pytest.mark.unit
def test_investor_queries_the_exact_window():
    with patch(FETCH_KRX, return_value=_investor_df()) as fetch:
        pykrx.get_investor_net_purchases("001210", "2026-11-04", look_back_days=5)
    assert fetch.call_args.args == ("001210", "20261029", "20261104")


@pytest.mark.unit
def test_build_market_snapshot_renders_ground_truth_sections():
    """11개 지표 + 최근 종가 창을 Markdown 으로 반환."""
    dates = pd.date_range("2024-01-01", "2025-01-10", freq="B")
    with patch("pykrx.stock.get_market_ohlcv_by_date", return_value=_ohlcv_df(dates)):
        snapshot = pykrx.build_market_snapshot("005930", "2025-01-10", look_back_days=5)
    assert "검증 시장 데이터 스냅샷" in snapshot
    assert "005930" in snapshot
    assert "최근 검증 OHLCV" in snapshot
    assert "검증 기술지표" in snapshot
    assert "최근 검증 종가" in snapshot
    # 11개 지표 전부 포함
    for ind in ("close_10_ema", "rsi", "boll", "macd", "atr"):
        assert ind in snapshot


# ============================================================================
# Integration tests (Task 11a, #92) — 실제 KRX / pykrx 호출. CI 는 skip.
#   로컬 실행: ``pytest tests/test_pykrx_vendor.py -m integration``
#   keyless 라 환경변수 불필요.
# ============================================================================


@pytest.mark.integration
def test_live_ohlcv_for_005930_has_recent_rows():
    """2024-01-01 이후 005930 OHLCV 가 비어있지 않고 영어 컬럼으로 변환됨."""
    frame = pykrx.load_ohlcv("005930", "2026-11-03")
    assert not frame.empty
    assert set(frame.columns) >= {"Date", "Open", "High", "Low", "Close", "Volume"}
    # 최근 데이터가 as_of_date 범위 안
    assert frame["Date"].max() <= pd.Timestamp("2026-11-03")
    # 최소 몇 백 영업일 (5년 look-back 디폴트)
    assert len(frame) >= 100


@pytest.mark.integration
def test_live_stock_data_csv_for_005930():
    """get_stock_data 가 CSV 문자열을 돌려주고 KRX 헤더 포함."""
    out = pykrx.get_stock_data("005930", "2026-10-01", "2026-10-31")
    assert "# KRX OHLCV for 005930 from 2026-10-01 to 2026-10-31" in out
    assert "Open,High,Low,Close,Volume" in out


@pytest.mark.integration
def test_live_indicator_window_renders_rsi_values():
    """최근 영업일 RSI 창 — 숫자 값 또는 N/A 가 포함."""
    out = pykrx.get_indicator("005930", "rsi", "2026-11-03", 10)
    assert "rsi" in out.lower()
    # 영업일/주말 라인 둘 다 가능
    assert "2026-11-03" in out or "2026-11-02" in out


# --- KRX 로그인 조회 함수 (#263) ----------------------------------------------------

def _index_frame(days: int) -> pd.DataFrame:
    raw = pd.DataFrame({"시가": 1.0, "고가": 1.0, "저가": 1.0, "종가": range(days), "거래량": 1},
                       index=pd.bdate_range("2025-01-02", periods=days))
    raw.index.name = "날짜"
    return raw


@pytest.mark.unit
def test_krx_query_with_as_of_drops_rows_after_the_analysis_date():
    from contextlib import nullcontext

    with patch("tradingagents.dataflows.vendors.krx_session.authenticated_pykrx", nullcontext):
        frame = pykrx.krx_query(lambda *a: _index_frame(10), subject="1001", as_of="2025-01-08")
    assert frame["Date"].max() == pd.Timestamp("2025-01-08")


@pytest.mark.unit
def test_krx_query_with_as_of_and_nothing_left_is_no_market_data():
    from contextlib import nullcontext

    with patch("tradingagents.dataflows.vendors.krx_session.authenticated_pykrx", nullcontext), \
            pytest.raises(NoMarketDataError):
        pykrx.krx_query(lambda *a: _index_frame(3), subject="1001", as_of="2024-12-31")


@pytest.mark.unit
def test_krx_query_failure_carries_the_diagnosis():
    from contextlib import nullcontext

    def fetch(*args):
        raise KeyError("거래대금")

    with patch("tradingagents.dataflows.vendors.krx_session.authenticated_pykrx", nullcontext), \
            pytest.raises(NoMarketDataError) as caught:
        pykrx.krx_query(fetch, "20261029", subject="005930")
    assert caught.value.symbol == "005930"
    assert "KeyError" in caught.value.detail and "형식이 아닙니다" in caught.value.detail


@pytest.mark.unit
def test_krx_query_without_as_of_returns_an_empty_table_as_is():
    from contextlib import nullcontext

    empty = pd.DataFrame()
    with patch("tradingagents.dataflows.vendors.krx_session.authenticated_pykrx", nullcontext):
        assert pykrx.krx_query(lambda *a: empty, "a", "b", subject="005930") is empty


@pytest.mark.unit
def test_krx_query_lets_a_login_failure_through():
    from tradingagents.dataflows.vendors.krx_session import KrxLoginError

    with patch("tradingagents.dataflows.vendors.krx_session.get_session",
               side_effect=KrxLoginError("거부", code="CD007")), pytest.raises(KrxLoginError):
        pykrx.krx_query(lambda *a: pd.DataFrame(), subject="005930")


@pytest.mark.unit
def test_investor_failure_text_uses_the_krx_query_diagnosis():
    # krx_query 가 담은 원인 진단만 보여 준다 ("No market data for …" 머리말 없이).
    from tradingagents.dataflows.errors import VendorUnavailableError

    with patch(FETCH_KRX, side_effect=NoMarketDataError("005930", "005930", "KeyError: '거래대금'. 형식 진단")), \
            patch(FETCH_NAVER, side_effect=VendorUnavailableError("x")):
        result = pykrx.get_investor_net_purchases("005930", "2026-11-04")
    assert "KRX: KeyError: '거래대금'. 형식 진단;" in result
    assert "No market data" not in result


@pytest.mark.unit
def test_krx_query_failure_message_carries_block_notice():
    """#285: 조회 중 KRX 차단이 나면 실패 문구에 차단 안내가 실린다."""
    from contextlib import nullcontext

    from tradingagents.dataflows.vendors.krx_session import KrxBlockedError

    def _fetch(*_args):
        raise KrxBlockedError()

    with patch("tradingagents.dataflows.vendors.krx_session.authenticated_pykrx", nullcontext), \
            pytest.raises(NoMarketDataError, match="차단"):
        pykrx.krx_query(_fetch, subject="005930")

