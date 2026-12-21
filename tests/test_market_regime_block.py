"""#228: Market Analyst 사전조회의 시장 국면 블록.

pykrx / KRX / DART / 네이버는 호출하지 않는다. KRX 웹 조회 층을 모의해 HTTP 요청 수를 센다.
"""

from __future__ import annotations

from contextlib import nullcontext
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from tradingagents.agents.analysts import market_analyst as ma
from tradingagents.dataflows.errors import VendorNotConfiguredError
from tradingagents.dataflows.vendors import dart

_PREFETCHED = {
    "ohlcv": "O", "indicators": "I", "snapshot": "S", "investor_flow": "F",
    "market_regime": "### KOSPI 지수 국면\n\nREGIME",
}


# --- 렌더·프롬프트 ------------------------------------------------------------------

@pytest.mark.unit
def test_the_regime_block_is_rendered_after_the_stock_data():
    block = ma._render_prefetched(_PREFETCHED)

    assert "### 시장 국면 (시장 전체 맥락 — 종목 판단의 배경으로만)\n### KOSPI 지수 국면\n\nREGIME" in block
    assert block.index("### 투자자별 수급") < block.index("### 시장 국면")


@pytest.mark.unit
def test_the_prompt_carries_the_block_and_how_to_read_it():
    with patch.object(ma, "invoke_once", return_value=(MagicMock(), "리포트")) as invoked:
        ma.create_market_analyst(MagicMock(), prefetch=lambda t, d: _PREFETCHED)(
            {"company_of_interest": "005930", "trade_date": "2026-12-18", "messages": []})

    text = "\n".join(m.content for m in invoked.call_args.args[0].format_messages(messages=[]))
    assert "REGIME" in text
    assert "배경 맥락" in text and "기계적으로 바꾸지 말고" in text
    assert "`[... 조회 실패: ...]`" in text
    assert "\"데이터 부족\", \"매칭 업종 지수 없음\" 도 값이 없다는 뜻" in text


@pytest.mark.unit
def test_the_default_prefetch_fills_the_regime_block(monkeypatch):
    # 렌더는 market_regime 키를 읽으므로 기본 사전조회가 이 키를 빠뜨리면 실제 실행에서만 멈춘다.
    monkeypatch.setattr(ma, "safe_invoke", lambda tool, args: "x")
    monkeypatch.setattr(ma, "_prefetch_market_regime", lambda t, d: f"REGIME {t} {d}")

    assert ma._prefetch_market_data("005930", "2026-12-18")["market_regime"] == "REGIME 005930 2026-12-18"


@pytest.mark.unit
def test_the_block_joins_index_regime_breadth_and_sector_strength(monkeypatch):
    monkeypatch.setattr(ma, "get_index_regimes", lambda d: f"REGIME {d}")
    monkeypatch.setattr(ma, "get_market_breadth", lambda d: f"BREADTH {d}")
    monkeypatch.setattr(ma, "get_sector_relative_strength", lambda t, d: f"SECTOR {t} {d}")

    assert ma._prefetch_market_regime("005930", "2026-12-18") == (
        "REGIME 2026-12-18\n\nBREADTH 2026-12-18\n\nSECTOR 005930 2026-12-18")


# --- 실패 표시 ----------------------------------------------------------------------

@pytest.mark.unit
def test_missing_krx_credentials_fill_the_block_with_failures_not_errors(monkeypatch):
    def login():
        raise VendorNotConfiguredError("KRX 로그인 자격증명이 없습니다")

    monkeypatch.setattr(dart, "get_company_profile", lambda ticker: {"exchange": "KOSPI"})
    with patch("tradingagents.dataflows.vendors.krx_session.authenticated_pykrx", login):
        text = ma._prefetch_market_regime("005930", "2026-12-18")

    for label in ("KOSPI 지수 국면", "KOSDAQ 지수 국면", "KOSPI 시장 폭", "KOSDAQ 시장 폭", "업종 상대강도"):
        assert f"[{label} 조회 실패: KRX 로그인 자격증명이 없습니다]" in text
    assert "조회 불가" not in text                                  # 표기는 "조회 실패" 하나 (#228)


# --- KRX 호출 수 ----------------------------------------------------------------------

def _raw_ohlcv(closes, start="2025-01-02"):
    raw = pd.DataFrame({"시가": closes, "고가": closes, "저가": closes, "종가": closes,
                        "거래량": 1, "거래대금": 1, "상장시가총액": 1},
                       index=pd.bdate_range(start, periods=len(closes)))
    raw.index.name = "날짜"
    return raw


def _tickers():
    return pd.DataFrame({"시가": [1, 1], "고가": [1, 1], "저가": [1, 1], "종가": [1, 1],
                         "거래량": [1, 1], "거래대금": [1, 1], "등락률": [1.0, -1.0]},
                        index=pd.Index(["005930", "000660"], name="티커"))


@pytest.mark.unit
def test_one_block_makes_seven_krx_requests_within_the_budget_of_eight(monkeypatch):
    """지수 국면 2 + 시장 폭 2 + 업종 상대강도 3 (종목 일봉은 네이버). 예산 8회 (에픽 #221).

    pykrx 공개 함수가 안에서 더 보내는 조회도 세도록 KRX 웹 조회 층을 모의하고, 지수 목록
    캐시(`IndexTicker` 싱글턴)를 비운다 (docs/workflow/real-check.md 호출 수 테스트).
    """
    from pykrx.website.krx.market.ticker import IndexTicker

    monkeypatch.setattr(IndexTicker, "_instance", None)
    monkeypatch.setattr(dart, "get_company_profile", lambda ticker: {"exchange": "KOSPI"})
    krx = {
        "index_ohlcv": MagicMock(return_value=_raw_ohlcv([100.0] * 70, start="2025-01-02")),
        "tickers": MagicMock(return_value=_tickers()),
        "classifications": MagicMock(return_value=pd.DataFrame(
            {"종목명": ["삼성전자"], "업종명": ["전기·전자"], "종가": [1]},
            index=pd.Index(["005930"], name="종목코드"))),
        "index_list": MagicMock(return_value=pd.DataFrame(
            {"IND_TP_CD": ["1"], "IDX_IND_CD": ["013"], "IDX_NM": ["전기·전자"]})),
        "portfolio": MagicMock(),
    }
    stock_ohlcv = MagicMock(return_value=_raw_ohlcv([100.0] * 70))
    with patch("tradingagents.dataflows.vendors.krx_session.authenticated_pykrx", nullcontext), \
            patch("pykrx.website.krx.get_index_ohlcv_by_date", krx["index_ohlcv"]), \
            patch("pykrx.website.krx.get_market_ohlcv_by_ticker", krx["tickers"]), \
            patch("pykrx.website.krx.get_market_sector_classifications", krx["classifications"]), \
            patch("pykrx.website.krx.market.core.전체지수기본정보.fetch", krx["index_list"]), \
            patch("pykrx.website.krx.get_index_portfolio_deposit_file", krx["portfolio"]), \
            patch("pykrx.stock.get_market_ohlcv_by_date", stock_ohlcv):
        text = ma._prefetch_market_regime("005930", "2025-04-04")

    assert "조회 실패" not in text
    assert text.count("기준 거래일 2025-04-04") == 5        # 지수 2·시장 폭 2·업종 1, 분석일 뒤 행(~04-09) 미사용
    calls = {name: m.call_count for name, m in krx.items()}
    assert calls == {"index_ohlcv": 3, "tickers": 2, "classifications": 1, "index_list": 1, "portfolio": 0}
    assert sum(calls.values()) == 7
    # 분석일 이후 날짜는 조회하지 않는다 (Task 8).
    assert all(c.args[1] <= "20250404" for c in krx["index_ohlcv"].call_args_list)
    assert all(c.args[0] == "20250404" for c in krx["tickers"].call_args_list)
