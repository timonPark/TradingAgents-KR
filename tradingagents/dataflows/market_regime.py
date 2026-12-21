"""시장 국면 — KOSPI·KOSDAQ 지수의 이동평균 위치와 분산일 (#226).

종목 하나만 보는 Market Analyst 사전조회에 시장 전체의 맥락을 더하기 위한 값이다.
모델을 부르지 않고 지수 일봉만으로 계산한다. 분석일 이후 데이터는 쓰지 않는다
(Task 8, 백테스트 시점 격리).

분산일(distribution day)은 W. O'Neil 의 방식을 따른다: 지수 종가가 전일보다
``DISTRIBUTION_DROP`` 이상 떨어졌고 거래량이 전일보다 많은 날. 기관의 매도 물량이
나오는 날로 읽으며, 최근 25거래일 안에 여러 번 쌓이면 고점 위험 신호로 쓴다.
O'Neil 의 소멸 규칙(그날 종가 대비 지수가 일정 폭 오르면 지우는 것)은 적용하지 않는다.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import pandas as pd

logger = logging.getLogger(__name__)

# 지수 이름 → KRX 지수 코드
INDEX_CODES: dict[str, str] = {"KOSPI": "1001", "KOSDAQ": "2001"}

MA_WINDOWS: tuple[int, ...] = (20, 60, 200)

# 분산일을 세는 기간 (거래일). O'Neil 이 쓰는 25거래일(약 5주).
DISTRIBUTION_WINDOW = 25

# 분산일 하락폭 기준: 전일 종가 대비 -0.2% 이하. O'Neil·IBD 가 쓰는 기준값이다.
# 이보다 작은 하락은 거래량이 늘어도 매도 압력으로 보기 어렵다.
DISTRIBUTION_DROP = 0.002


@dataclass
class IndexRegime:
    name: str
    as_of: str                              # 계산에 쓴 마지막 거래일
    close: float
    moving_averages: dict[int, float | None]  # 기간 → 이동평균 (데이터 부족이면 None)
    distribution_days: list[str]            # 최근 DISTRIBUTION_WINDOW 거래일 안의 분산일
    window_days: int                        # 분산일을 실제로 센 거래일 수


def compute_index_regime(name: str, frame: pd.DataFrame, as_of_date: str) -> IndexRegime:
    """지수 일봉(``Date``·``Close``·``Volume``)으로 국면을 계산한다. 분석일 이후 행은 버린다."""
    frame = frame[frame["Date"] <= pd.to_datetime(as_of_date)].sort_values("Date").reset_index(drop=True)
    if frame.empty:
        raise ValueError(f"{name}: {as_of_date} 이전 지수 데이터가 없습니다")
    closes, volumes = frame["Close"].astype(float), frame["Volume"].astype(float)

    moving_averages = {
        window: (float(closes.tail(window).mean()) if len(closes) >= window else None)
        for window in MA_WINDOWS
    }

    change = closes.pct_change()
    is_distribution = (change <= -DISTRIBUTION_DROP) & (volumes > volumes.shift(1))
    recent = frame.index[-DISTRIBUTION_WINDOW:]
    recent = recent[recent > 0]  # 첫 행은 전일이 없어 판단할 수 없다
    distribution_days = [frame.at[i, "Date"].strftime("%Y-%m-%d") for i in recent if is_distribution[i]]

    return IndexRegime(
        name=name,
        as_of=frame["Date"].iloc[-1].strftime("%Y-%m-%d"),
        close=float(closes.iloc[-1]),
        moving_averages=moving_averages,
        distribution_days=distribution_days,
        window_days=len(recent),
    )


def render_index_regime(regime: IndexRegime) -> str:
    lines = [f"### {regime.name} 지수 국면 (기준 거래일 {regime.as_of})", "",
             f"- 종가: {regime.close:,.2f}"]
    for window, average in regime.moving_averages.items():
        if average is None:
            lines.append(f"- {window}일 이동평균: 데이터 부족")
        else:
            gap = regime.close / average - 1
            side = "위" if gap >= 0 else "아래"
            lines.append(f"- {window}일 이동평균: {average:,.2f} (종가가 {abs(gap):.1%} {side})")
    days = ", ".join(regime.distribution_days) if regime.distribution_days else "없음"
    lines.append(f"- 최근 {regime.window_days}거래일 분산일: {len(regime.distribution_days)}일 ({days})")
    return "\n".join(lines)


# 시장 국면 구분 (#232): 분석일 지수 종가가 이 이동평균 위인지 아래인지. 1차는 두 구간으로 단순하게.
TREND_WINDOW = 200


def trend_side(regime: IndexRegime, window: int = TREND_WINDOW) -> str | None:
    """종가가 ``window`` 일 이동평균 위면 ``"above"``, 아래면 ``"below"``. 데이터 부족이면 ``None``."""
    average = regime.moving_averages.get(window)
    if average is None:
        return None
    return "above" if regime.close >= average else "below"


def trend_by_date(dates: list[str], name: str = "KOSPI") -> dict[str, str | None]:
    """분석일마다 ``name`` 지수의 ``trend_side`` (#232, 백테스트 국면별 적중률).

    가장 늦은 분석일까지의 일봉을 한 번에 받고, 날짜마다 ``compute_index_regime`` 이 그 날
    이후 행을 버린 뒤 계산한다. 조회 실패는 예외로 올라간다 (부르는 쪽이 표시를 정한다).
    그 날 이전 데이터가 없는 분석일은 ``None``.
    """
    from tradingagents.dataflows.vendors.pykrx import load_index_ohlcv

    if not dates:
        return {}
    first, last = min(dates), max(dates)
    span = (pd.Timestamp(last) - pd.Timestamp(first)).days + 400   # 첫 분석일에도 200일선이 나오게
    frame = load_index_ohlcv(INDEX_CODES[name], last, calendar_days=span)
    sides: dict[str, str | None] = {}
    for date in dict.fromkeys(dates):
        try:
            sides[date] = trend_side(compute_index_regime(name, frame, date))
        except ValueError:   # 그 날 이전 지수 데이터가 없다
            sides[date] = None
    return sides


def get_index_regimes(trade_date: str) -> str:
    """KOSPI·KOSDAQ 지수 국면 블록. 조회·계산이 실패한 지수는 실패 문구로 대신한다.

    예외를 던지지 않는다: 시장 국면은 맥락일 뿐이라 이것 때문에 분석이 멈추면 안 된다.
    """
    from tradingagents.dataflows.vendors.pykrx import load_index_ohlcv

    sections = []
    for name, code in INDEX_CODES.items():
        try:
            regime = compute_index_regime(name, load_index_ohlcv(code, trade_date), trade_date)
            sections.append(render_index_regime(regime))
        except Exception as exc:  # noqa: BLE001 — 로그인·네트워크·응답 형식 실패 모두 분석을 멈추지 않는다
            logger.warning("%s 지수 국면 조회 실패: %s", name, exc)
            sections.append(f"### {name} 지수 국면\n\n[{name} 지수 국면 조회 실패: {exc}]")
    sections.append(
        f"분산일: 종가가 전일보다 {DISTRIBUTION_DROP:.1%} 이상 하락하고 거래량이 전일보다 늘어난 날."
    )
    return "\n\n".join(sections)


# --- 시장 폭 (#227) -----------------------------------------------------------------
# 분석일 하루치 전종목 시세의 등락률로 상승·하락·보합 종목 수를 센다. KRX 호출은 시장마다
# 1회(합계 2회)다. 날짜를 도는 지표(50일선 위 종목 비율 등)는 호출 예산 때문에 쓰지 않는다
# (2026-12-19 IP 차단).

BREADTH_MARKETS: tuple[str, ...] = ("KOSPI", "KOSDAQ")


@dataclass
class MarketBreadth:
    market: str
    as_of: str       # 조회한 거래일
    advancing: int
    declining: int
    unchanged: int


def compute_market_breadth(market: str, frame: pd.DataFrame, as_of: str) -> MarketBreadth:
    """전종목 시세(``등락률``·``거래량`` 열)로 등락 종목 수를 센다.

    거래량이 0 인 종목(거래정지)은 등락률이 0 으로 와서 보합으로 잘못 세지므로 뺀다.
    """
    traded = frame[frame["거래량"] > 0]
    if traded.empty:
        raise ValueError(f"{market}: {as_of} 에 거래된 종목이 없습니다")
    change = traded["등락률"].astype(float)
    return MarketBreadth(
        market=market,
        as_of=as_of,
        advancing=int((change > 0).sum()),
        declining=int((change < 0).sum()),
        unchanged=int((change == 0).sum()),
    )


def render_market_breadth(breadth: MarketBreadth) -> str:
    total = breadth.advancing + breadth.declining + breadth.unchanged
    return "\n".join([
        f"### {breadth.market} 시장 폭 (기준 거래일 {breadth.as_of})", "",
        f"- 상승 {breadth.advancing} · 하락 {breadth.declining} · 보합 {breadth.unchanged} (거래 종목 {total})",
    ])


def get_market_breadth(trade_date: str) -> str:
    """KOSPI·KOSDAQ 시장 폭 블록. 조회·계산이 실패한 시장은 실패 문구로 대신한다.

    분석일이 휴일이면 직전 영업일을 쓴다 (로컬 달력, KRX 호출 없음). 분석일 이후 날짜는
    조회하지 않는다. 예외를 던지지 않는다: 시장 폭은 맥락일 뿐이라 분석을 멈추면 안 된다.
    """
    from pykrx import stock

    from tradingagents.dataflows import krx_calendar
    from tradingagents.dataflows.vendors.pykrx import krx_query

    as_of = trade_date if krx_calendar.is_trading_day(trade_date) else krx_calendar.previous_trading_day(trade_date)
    sections = []
    for market in BREADTH_MARKETS:
        try:
            frame = krx_query(stock.get_market_ohlcv_by_ticker, as_of.replace("-", ""), market,
                              subject=f"{market} 전종목 시세")
            sections.append(render_market_breadth(compute_market_breadth(market, frame, as_of)))
        except Exception as exc:  # noqa: BLE001 — 로그인·네트워크·응답 형식 실패 모두 분석을 멈추지 않는다
            logger.warning("%s 시장 폭 조회 실패: %s", market, exc)
            sections.append(f"### {market} 시장 폭\n\n[{market} 시장 폭 조회 실패: {exc}]")
    return "\n\n".join(sections)
