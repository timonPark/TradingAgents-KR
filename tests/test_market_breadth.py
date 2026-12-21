"""#227: KOSPI·KOSDAQ 시장 폭 (상승·하락·보합 종목 수).

pykrx / KRX 는 호출하지 않는다. 전종목 시세는 만든 DataFrame 으로 대신한다.
"""

from __future__ import annotations

from contextlib import nullcontext
from unittest.mock import patch

import pandas as pd
import pytest

from tradingagents.dataflows import market_regime as mr
from tradingagents.dataflows.errors import VendorNotConfiguredError


def _tickers(changes, volumes=None):
    """pykrx ``get_market_ohlcv_by_ticker`` 모양: 티커 인덱스, 한국어 열."""
    n = len(changes)
    return pd.DataFrame(
        {
            "시가": [1000] * n, "고가": [1000] * n, "저가": [1000] * n, "종가": [1000] * n,
            "거래량": volumes if volumes is not None else [100] * n,
            "거래대금": [0] * n,
            "등락률": changes,
        },
        index=pd.Index([f"{i:06d}" for i in range(n)], name="티커"),
    )


def _fake_fetch(frames, calls):
    def fetch(date, market):
        calls.append((date, market))
        frame = frames[market]
        if isinstance(frame, Exception):
            raise frame
        return frame
    return fetch


@pytest.fixture
def no_login():
    with patch("tradingagents.dataflows.vendors.krx_session.authenticated_pykrx", nullcontext):
        yield


# --- 집계 ------------------------------------------------------------------------

@pytest.mark.unit
def test_counts_rising_falling_and_flat_stocks():
    breadth = mr.compute_market_breadth("KOSPI", _tickers([1.5, 0.1, -2.0, 0.0, -0.3]), "2026-12-04")

    assert (breadth.advancing, breadth.declining, breadth.unchanged) == (2, 2, 1)
    assert breadth.as_of == "2026-12-04"


@pytest.mark.unit
def test_suspended_stocks_with_no_volume_are_not_counted_as_flat():
    breadth = mr.compute_market_breadth("KOSDAQ", _tickers([0.0, 0.0, 1.0], volumes=[0, 50, 50]), "2026-12-04")

    assert (breadth.advancing, breadth.declining, breadth.unchanged) == (1, 0, 1)


@pytest.mark.unit
def test_an_empty_table_is_an_error():
    with pytest.raises(ValueError):
        mr.compute_market_breadth("KOSPI", _tickers([]), "2026-12-04")


@pytest.mark.unit
def test_the_block_reads_in_korean():
    text = mr.render_market_breadth(mr.compute_market_breadth("KOSPI", _tickers([1.0, 1.0, -1.0, 0.0]), "2026-12-04"))

    assert "### KOSPI 시장 폭 (기준 거래일 2026-12-04)" in text
    assert "- 상승 2 · 하락 1 · 보합 1 (거래 종목 4)" in text


# --- 조회: 분석일 하루치, 시장별 1회 ------------------------------------------------------

@pytest.mark.unit
def test_one_analysis_calls_krx_twice_for_the_analysis_date_only(krx_web):
    calls: list = []
    krx_web["tickers"].side_effect = _fake_fetch({"KOSPI": _tickers([1.0]), "KOSDAQ": _tickers([-1.0])}, calls)

    text = mr.get_market_breadth("2026-12-04")

    assert sum(m.call_count for m in krx_web.values()) == 2       # KRX 웹 조회 층에서 센다 (#353)
    assert calls == [("20261204", "KOSPI"), ("20261204", "KOSDAQ")]
    assert "### KOSDAQ 시장 폭 (기준 거래일 2026-12-04)" in text


@pytest.mark.unit
def test_a_holiday_uses_the_previous_trading_day_not_a_later_one(no_login):
    calls: list = []
    fetch = _fake_fetch({"KOSPI": _tickers([1.0]), "KOSDAQ": _tickers([1.0])}, calls)

    with patch("pykrx.stock.get_market_ohlcv_by_ticker", fetch):
        text = mr.get_market_breadth("2026-12-06")   # 일요일

    assert [date for date, _ in calls] == ["20261204", "20261204"]   # 금요일
    assert "기준 거래일 2026-12-04" in text


# --- 실패해도 분석은 계속 ------------------------------------------------------------

@pytest.mark.unit
def test_one_failed_market_does_not_hide_the_other(no_login):
    calls: list = []
    fetch = _fake_fetch({"KOSPI": _tickers([1.0]), "KOSDAQ": KeyError("등락률")}, calls)

    with patch("pykrx.stock.get_market_ohlcv_by_ticker", fetch):
        text = mr.get_market_breadth("2026-12-04")

    assert "### KOSPI 시장 폭 (기준 거래일 2026-12-04)" in text
    assert "[KOSDAQ 시장 폭 조회 실패:" in text


@pytest.mark.unit
def test_missing_krx_credentials_are_reported_not_raised():
    def login():
        raise VendorNotConfiguredError("KRX 로그인 자격증명이 없습니다")

    with patch("tradingagents.dataflows.vendors.krx_session.authenticated_pykrx", login):
        text = mr.get_market_breadth("2026-12-04")

    assert text.count("조회 실패: KRX 로그인 자격증명이 없습니다") == 2


@pytest.mark.unit
def test_an_empty_krx_answer_is_reported_as_a_failure(no_login):
    fetch = _fake_fetch({"KOSPI": _tickers([]), "KOSDAQ": _tickers([1.0])}, [])

    with patch("pykrx.stock.get_market_ohlcv_by_ticker", fetch):
        text = mr.get_market_breadth("2026-12-04")

    assert "[KOSPI 시장 폭 조회 실패:" in text
