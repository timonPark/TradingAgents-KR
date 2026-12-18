"""#226: KOSPI·KOSDAQ 지수 국면 (이동평균 위치·분산일).

pykrx / KRX 는 호출하지 않는다. 지수 일봉은 만든 DataFrame 으로 대신한다.
"""

from __future__ import annotations

from contextlib import nullcontext
from unittest.mock import patch

import pandas as pd
import pytest

from tradingagents.dataflows import market_regime as mr
from tradingagents.dataflows.errors import NoMarketDataError, VendorNotConfiguredError
from tradingagents.dataflows.vendors import pykrx


def _frame(closes, volumes=None, start="2025-01-02"):
    dates = pd.bdate_range(start, periods=len(closes))
    return pd.DataFrame({
        "Date": dates,
        "Close": closes,
        "Volume": volumes if volumes is not None else [1000] * len(closes),
    })


# --- 이동평균 위치 ---------------------------------------------------------------

@pytest.mark.unit
def test_moving_averages_are_of_the_last_n_closes():
    frame = _frame([100.0] * 180 + [110.0] * 20)

    regime = mr.compute_index_regime("KOSPI", frame, "2030-01-01")

    assert regime.moving_averages[20] == pytest.approx(110.0)
    assert regime.moving_averages[60] == pytest.approx((100 * 40 + 110 * 20) / 60)
    assert regime.moving_averages[200] == pytest.approx((100 * 180 + 110 * 20) / 200)
    assert regime.close == 110.0


@pytest.mark.unit
def test_a_moving_average_without_enough_days_is_left_empty():
    regime = mr.compute_index_regime("KOSDAQ", _frame([100.0] * 59), "2030-01-01")

    assert regime.moving_averages[20] is not None
    assert regime.moving_averages[60] is None and regime.moving_averages[200] is None
    assert "60일 이동평균: 데이터 부족" in mr.render_index_regime(regime)


# --- 분산일 ---------------------------------------------------------------------

@pytest.mark.unit
def test_a_drop_on_higher_volume_is_a_distribution_day():
    # 2일째: -0.5%·거래량 증가 → 분산일. 3일째: -0.5%·거래량 감소 → 아님.
    # 4일째: -0.1%·거래량 증가 → 하락폭 미달. 5일째: +1%·거래량 증가 → 아님.
    frame = _frame([1000.0, 995.0, 990.025, 989.035, 998.925],
                   [1000, 1200, 1100, 1300, 1400])

    regime = mr.compute_index_regime("KOSPI", frame, "2030-01-01")

    assert regime.distribution_days == [frame["Date"][1].strftime("%Y-%m-%d")]


@pytest.mark.unit
def test_only_the_last_25_trading_days_are_counted():
    closes = [1000.0 * (0.99 ** i) for i in range(40)]   # 매일 -1%
    volumes = list(range(1000, 1040))                     # 매일 거래량 증가

    regime = mr.compute_index_regime("KOSPI", _frame(closes, volumes), "2030-01-01")

    assert len(regime.distribution_days) == mr.DISTRIBUTION_WINDOW
    assert regime.window_days == mr.DISTRIBUTION_WINDOW


# --- 분석일 이후 데이터 미사용 ------------------------------------------------------

@pytest.mark.unit
def test_rows_after_the_analysis_date_are_not_used():
    frame = _frame([100.0] * 30 + [50.0] * 5, [1000] * 30 + [5000] * 5)
    as_of = frame["Date"][29].strftime("%Y-%m-%d")

    regime = mr.compute_index_regime("KOSPI", frame, as_of)

    assert regime.as_of == as_of
    assert regime.close == 100.0
    assert regime.moving_averages[20] == pytest.approx(100.0)
    assert regime.distribution_days == []


@pytest.mark.unit
def test_the_index_loader_drops_rows_after_the_analysis_date():
    dates = pd.bdate_range("2025-01-02", periods=10)
    raw = pd.DataFrame({"시가": 1.0, "고가": 1.0, "저가": 1.0, "종가": range(10), "거래량": 1},
                       index=dates)
    raw.index.name = "날짜"
    with patch("tradingagents.dataflows.vendors.krx_session.authenticated_pykrx", nullcontext), \
            patch("pykrx.stock.get_index_ohlcv_by_date", return_value=raw) as fetch:
        frame = pykrx.load_index_ohlcv("1001", "2025-01-08")

    assert frame["Date"].max() == pd.Timestamp("2025-01-08")
    assert fetch.call_args.args[1:] == ("20250108", "1001")


@pytest.mark.unit
def test_the_index_loader_turns_a_pykrx_failure_into_a_vendor_error():
    with patch("tradingagents.dataflows.vendors.krx_session.authenticated_pykrx", nullcontext), \
            patch("pykrx.stock.get_index_ohlcv_by_date", side_effect=KeyError("종가")), \
            pytest.raises(NoMarketDataError):
        pykrx.load_index_ohlcv("1001", "2025-01-08")


# --- 실패해도 분석은 계속 ------------------------------------------------------------

@pytest.mark.unit
def test_one_failed_index_does_not_hide_the_other(monkeypatch):
    def load(code, trade_date):
        if code == mr.INDEX_CODES["KOSDAQ"]:
            raise NoMarketDataError(code, code, "응답 없음")
        return _frame([100.0] * 30)

    monkeypatch.setattr(pykrx, "load_index_ohlcv", load)

    text = mr.get_index_regimes("2030-01-01")

    assert "### KOSPI 지수 국면 (기준 거래일" in text
    assert "[KOSDAQ 지수 국면 조회 실패:" in text and "응답 없음" in text


@pytest.mark.unit
def test_missing_krx_credentials_are_reported_not_raised(monkeypatch):
    def load(code, trade_date):
        raise VendorNotConfiguredError("KRX 로그인 자격증명이 없습니다")

    monkeypatch.setattr(pykrx, "load_index_ohlcv", load)

    text = mr.get_index_regimes("2030-01-01")

    assert text.count("조회 실패: KRX 로그인 자격증명이 없습니다") == 2


@pytest.mark.unit
def test_the_block_reads_in_korean():
    frame = _frame([100.0] * 199 + [90.0])
    text = mr.render_index_regime(mr.compute_index_regime("KOSPI", frame, "2030-01-01"))

    assert "- 종가: 90.00" in text
    assert "- 20일 이동평균: 99.50 (종가가 9.5% 아래)" in text
    assert "- 최근 25거래일 분산일: 0일 (없음)" in text


# --- 백테스트 국면 구분: 200일선 위·아래 (#232) ----------------------------------

@pytest.mark.unit
def test_trend_side_is_where_the_close_sits_against_the_200_day_line():
    rising = mr.compute_index_regime("KOSPI", _frame([100.0] * 199 + [120.0]), "2030-01-01")
    falling = mr.compute_index_regime("KOSPI", _frame([100.0] * 199 + [80.0]), "2030-01-01")
    short = mr.compute_index_regime("KOSPI", _frame([100.0] * 199), "2030-01-01")

    assert mr.trend_side(rising) == "above"
    assert mr.trend_side(falling) == "below"
    assert mr.trend_side(short) is None   # 200일이 안 되면 판정하지 않는다


@pytest.mark.unit
def test_each_date_is_judged_only_on_the_index_up_to_that_date(monkeypatch):
    """한 번 받은 일봉으로 여러 날을 판정해도, 각 날은 그 날 이후 행을 보지 않는다."""
    frame = _frame([100.0] * 250 + [50.0] * 30)     # 250번째 거래일 뒤 폭락
    before_crash = frame["Date"].iloc[249].strftime("%Y-%m-%d")
    after_crash = frame["Date"].iloc[-1].strftime("%Y-%m-%d")
    calls = []

    def load(code, as_of, calendar_days=400):
        calls.append((code, as_of))
        return frame

    monkeypatch.setattr(pykrx, "load_index_ohlcv", load)

    sides = mr.trend_by_date([after_crash, before_crash])

    assert sides == {after_crash: "below", before_crash: "above"}
    assert calls == [("1001", after_crash)]   # KOSPI 일봉을 가장 늦은 분석일까지 한 번만


@pytest.mark.unit
def test_a_date_before_any_index_data_is_unknown(monkeypatch):
    monkeypatch.setattr(pykrx, "load_index_ohlcv", lambda code, as_of, calendar_days=400: _frame([100.0] * 300))

    assert mr.trend_by_date(["2024-06-03"]) == {"2024-06-03": None}
