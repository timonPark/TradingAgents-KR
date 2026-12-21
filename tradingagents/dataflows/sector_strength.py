"""업종 상대강도 — 종목과 그 종목이 속한 KRX 업종 지수의 20·60일 수익률 비교 (#233).

시장 국면 블록(Task 17)의 한 부분이다. 같은 업종 안에서 이 종목이 강한지 약한지를
모델을 부르지 않고 일봉만으로 계산한다. 분석일 이후 데이터는 쓰지 않는다 (Task 8).

호출 예산(분석 1회 4회): 업종 분류 1 + 지수 목록 1 + 업종 지수 일봉 1 + 종목 일봉 1. 종목 일봉은
pykrx 안에서 네이버로 가므로 KRX 호출은 셋이다.
업종 지수마다 구성종목을 도는 조회는 IP 차단 위험이 있어 쓰지 않고, 종목의 업종명과
이름이 같은 업종 지수를 찾는다. 이름이 맞지 않는 업종은 "매칭 업종 지수 없음" 으로 둔다.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

import pandas as pd

logger = logging.getLogger(__name__)

RETURN_WINDOWS: tuple[int, ...] = (20, 60)

_NAME_NOISE = re.compile(r"[\s·ㆍ.]")


def match_sector_index(sector: str, index_names: dict[str, str]) -> str | None:
    """업종명과 이름이 같은 지수의 코드. 공백·가운뎃점은 무시한다. 없으면 ``None``."""
    key = _NAME_NOISE.sub("", sector)
    for code, name in index_names.items():
        if _NAME_NOISE.sub("", name) == key:
            return code
    return None


@dataclass
class SectorStrength:
    sector: str
    index_code: str
    index_name: str
    as_of: str                                                 # 계산에 쓴 마지막 거래일
    returns: dict[int, tuple[float, float] | None]            # 기간 → (종목, 업종 지수), 데이터 부족이면 None


def compute_sector_strength(sector: str, index_code: str, index_name: str,
                            stock: pd.DataFrame, index: pd.DataFrame, as_of_date: str) -> SectorStrength:
    """종목·업종 지수 일봉(``Date``·``Close``)으로 기간 수익률을 낸다.

    분석일 이후 행은 버리고, 두 일봉에 모두 있는 날만 쓴다. 종목이 거래정지로 빠진 날은 업종
    지수에서도 빠지므로, N일 수익률은 두 쪽 모두 같은 시작일·끝일 사이의 값이다.
    """
    joined = (stock[["Date", "Close"]]
              .merge(index[["Date", "Close"]], on="Date", suffixes=("_stock", "_index"))
              .loc[lambda frame: frame["Date"] <= pd.to_datetime(as_of_date)]
              .sort_values("Date"))
    if joined.empty:
        raise ValueError(f"{as_of_date} 이전 일봉이 없습니다")
    closes = [joined["Close_stock"].astype(float), joined["Close_index"].astype(float)]
    cutoff = joined["Date"].iloc[-1]

    def trailing(series: pd.Series, window: int) -> float | None:
        return float(series.iloc[-1] / series.iloc[-1 - window] - 1) if len(series) > window else None

    returns = {}
    for window in RETURN_WINDOWS:
        pair = (trailing(closes[0], window), trailing(closes[1], window))
        returns[window] = None if None in pair else pair
    return SectorStrength(sector, index_code, index_name, cutoff.strftime("%Y-%m-%d"), returns)


def render_sector_strength(result: SectorStrength) -> str:
    lines = [f"### 업종 상대강도 (기준 거래일 {result.as_of})", "",
             f"- 업종: {result.sector} → 업종 지수 '{result.index_name}' ({result.index_code})"]
    for window, pair in result.returns.items():
        if pair is None:
            lines.append(f"- {window}일 수익률: 데이터 부족")
            continue
        stock, index = pair
        gap = stock - index
        if abs(gap) < 0.0005:                       # 0.1%p 표기로 반올림하면 0.0
            verdict = "업종과 비슷함"
        else:
            verdict = f"업종보다 {abs(gap) * 100:.1f}%p {'강함' if gap > 0 else '약함'}"
        lines.append(f"- {window}일 수익률: 종목 {stock:+.1%}, 업종 지수 {index:+.1%} → {verdict}")
    return "\n".join(lines)


def _classification_date(trade_date: str) -> str:
    """업종 분류는 휴장일엔 비어 오므로 분석일 이전 마지막 영업일로 조회한다."""
    from tradingagents.dataflows import krx_calendar

    return trade_date if krx_calendar.is_trading_day(trade_date) else krx_calendar.previous_trading_day(trade_date)


def _sector_relative_strength(ticker: str, trade_date: str) -> str:
    from tradingagents.dataflows.vendors import dart, pykrx

    market = dart.get_company_profile(ticker).get("exchange")
    if market not in ("KOSPI", "KOSDAQ"):
        raise ValueError("종목의 시장(KOSPI/KOSDAQ)을 알 수 없음")

    date = _classification_date(trade_date)
    table = pykrx.load_sector_classifications(date, market)
    if table.empty:
        raise ValueError(f"{date} {market} 업종 분류가 비어 있음 (장 시작 전이거나 휴장)")
    if ticker not in table.index:
        raise ValueError(f"{date} {market} 업종 분류에 {ticker} 없음")
    sector = str(table.at[ticker, "업종명"])

    index_names = pykrx.load_index_names(market)
    code = match_sector_index(sector, index_names)
    if code is None:
        return f"### 업종 상대강도\n\n- 업종: {sector} — 매칭 업종 지수 없음"

    result = compute_sector_strength(sector, code, index_names[code],
                                     pykrx.load_ohlcv(ticker, trade_date),
                                     pykrx.load_index_ohlcv(code, trade_date), trade_date)
    return render_sector_strength(result)


def get_sector_relative_strength(ticker: str, trade_date: str) -> str:
    """업종 상대강도 블록. 조회·계산이 실패하면 "조회 실패" 문구를 돌려준다.

    예외를 던지지 않는다: 시장 국면은 맥락일 뿐이라 이것 때문에 분석이 멈추면 안 된다.
    """
    try:
        return _sector_relative_strength(ticker, trade_date)
    except Exception as exc:  # noqa: BLE001 — DART·KRX 로그인·네트워크·응답 형식 실패 모두 분석을 멈추지 않는다
        logger.warning("%s 업종 상대강도 조회 실패: %s", ticker, exc)
        return f"### 업종 상대강도\n\n[업종 상대강도 조회 실패: {exc}]"
