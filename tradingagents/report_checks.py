"""리포트 정합성 점검 (#230, #231) — 모델이 쓴 본문의 날짜와 인용 종가를 규칙으로 검사해 경고만 붙인다.

모델은 날짜에 요일을 잘못 붙이거나, 휴장일(주말·공휴일)의 시세를 말할 수 있다. 여기서는
본문을 고치지도 막지도 않고, 걸린 곳을 경고 목록으로 돌려준다 (`company_themes` 의
"근거 문장이 발췌에 실제로 있는지 코드로 검사" 와 같은 방식).

날짜 검사 두 가지 (#230):
- 요일 불일치: 날짜 바로 뒤에 붙은 요일(``(월)``, ``(월요일)``, ``월요일``)이 달력과 다르다.
- 휴장일 시세: 분석일 이전의 휴장일 날짜 바로 뒤(``_PRICE_REACH`` 글자 안)에 시세 낱말이 온다.
  휴장일 언급 자체는 문제가 아니다 (주말 기사, 재무제표 기준일 12-31, 예정된 발표). 같은 줄이나
  표의 행 전체로 넓히면 이런 언급이 대부분 걸려서, "11월 22일 7% 급락" 처럼 그 날의 시세를 말하는
  곳만 본다 (저장된 리포트 677개로 확인, #230 작업 이력).

인용 종가 검사 (#231): 날짜를 붙여 인용한 종가가 사전조회 OHLCV 종가와 반올림 이상으로 다르다.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from tradingagents.dataflows.krx_calendar import is_trading_day

_WEEKDAYS = "월화수목금토일"   # date.weekday() 순서

_WEEKDAY = r"\s*(?:\(\s*(?P<w>[월화수목금토일])(?:요일)?\s*\)|(?P<w2>[월화수목금토일])요일)"
# 연도가 있는 날짜: 2026-11-03, 2026.11.03, 2026/11/03, 2026년 11월 3일
_FULL_DATE = re.compile(
    r"(?<!\d)(?P<y>(?:19|20)\d{2})(?:[-./](?P<m>\d{1,2})[-./](?P<d>\d{1,2})(?![\d,.%])"
    r"|\s*년\s*(?P<m2>\d{1,2})\s*월\s*(?P<d2>\d{1,2})\s*일)"
    + f"(?:{_WEEKDAY})?"
)
# 연도가 없는 날짜: 11월 3일. 연도는 분석일에 가장 가까운 해로 본다.
_SHORT_DATE = re.compile(
    r"(?<![\d년./-])(?<![\d년./-]\s)(?P<m>\d{1,2})\s*월\s*(?P<d>\d{1,2})\s*일" + f"(?:{_WEEKDAY})?"
)

# 날짜 바로 뒤에 오면 그 날의 시세를 말하는 것으로 보는 낱말과, 날짜 끝에서 그 낱말까지의 거리(글자)
_PRICE_WORDS = ("종가", "시가", "고가", "저가", "거래량", "거래대금", "장중", "마감", "체결", "등락",
                "급등", "급락", "상한가", "하한가")
_PRICE_REACH = 15


def _short_year(month: int, day: int, trade: date) -> date | None:
    candidates = []
    for year in (trade.year - 1, trade.year, trade.year + 1):
        try:
            candidates.append(date(year, month, day))
        except ValueError:
            continue
    return min(candidates, key=lambda d: abs((d - trade).days)) if candidates else None


def _is_trading_day(day: date) -> bool | None:
    """KRX 영업일인지. 달력이 다루지 않는 날짜면 ``None`` (판정하지 않는다)."""
    try:
        return is_trading_day(day.isoformat())
    except Exception:  # noqa: BLE001 — exchange_calendars 범위 밖 날짜
        return None


def check_dates(text: str, trade_date: str | None) -> list[str]:
    """본문 ``text`` 의 날짜 문제를 한국어 경고 문장으로. 문제가 없으면 빈 목록.

    ``trade_date`` 가 없으면 연도 없는 날짜와 휴장일 시세는 검사하지 않는다 (기준일이 없다).
    """
    trade = datetime.strptime(trade_date, "%Y-%m-%d").date() if trade_date else None
    warnings: list[str] = []
    for line in text.splitlines():
        found = [(m, None) for m in _FULL_DATE.finditer(line)]
        if trade:
            taken = [m.span() for m, _ in found]
            found += [(m, trade) for m in _SHORT_DATE.finditer(line)
                      if not any(start <= m.start() < end for start, end in taken)]
        for match, base in found:
            month = int(match["m"] if match["m"] else match["m2"]) if base is None else int(match["m"])
            day_of_month = int(match["d"] if match["d"] else match["d2"]) if base is None else int(match["d"])
            if base is None:
                try:
                    day = date(int(match["y"]), month, day_of_month)
                except ValueError:
                    continue
            else:
                day = _short_year(month, day_of_month, base)
                if day is None:
                    continue
            quote = match.group(0).strip()
            written = match["w"] or match["w2"]
            actual = _WEEKDAYS[day.weekday()]
            if written and written != actual:
                warnings.append(f'"{quote}" — {day.isoformat()} 은 {actual}요일입니다')
            after = line[match.end():match.end() + _PRICE_REACH]
            priced = any(word in after for word in _PRICE_WORDS)
            if priced and trade and day <= trade and _is_trading_day(day) is False:
                kind = f"{actual}요일" if day.weekday() >= 5 else "공휴일 등"
                warnings.append(f'"{quote}" — {day.isoformat()} 은 휴장일({kind})인데 시세와 함께 나옵니다')
    return list(dict.fromkeys(warnings))


def report_date_warnings(parts, trade_date: str | None) -> list[str]:
    """리포트 섹션들(``reporting.report_parts``)의 날짜 경고. 각 줄 앞에 에이전트 이름."""
    warnings = []
    for _heading, _folder, written in parts:
        for agent, _filename, text in written:
            warnings += [f"{agent}: {w}" for w in check_dates(str(text), trade_date)]
    return warnings


# --- 인용 종가 (#231) -------------------------------------------------------------
# 날짜 바로 뒤에 "종가" 와 숫자가 오는 곳만 읽는다: "11/18 종가 99,900원", "2026-11-05 종가는 9,100원",
# "24일 종가(12,190원)", "11월 26일(목) 종가 5.57만원". 날짜 없는 "종가 62,000원이 회복되면" 은
# 목표 가격 문장이 대부분이라 읽지 않는다 (저장된 리포트로 확인, #231 작업 이력).
# "11/3" 은 날짜 검사(#230)에서는 분수와 구분되지 않아 읽지 않지만, 바로 뒤에 "종가" 가 붙으면 날짜다.
_CLOSE_QUOTE = re.compile(
    r"(?<![\d./-])(?:"
    r"(?P<y>(?:19|20)\d{2})(?:[-./](?P<m>\d{1,2})[-./](?P<d>\d{1,2})|\s*년\s*(?P<m2>\d{1,2})\s*월\s*(?P<d2>\d{1,2})\s*일)"
    r"|(?P<m3>\d{1,2})(?:/(?P<d3>\d{1,2})|\s*월\s*(?P<d4>\d{1,2})\s*일)"
    r"|(?P<d5>\d{1,2})\s*일)"
    r"\s*(?:\(\s*[월화수목금토일](?:요일)?\s*\))?\s*종가\s*(?:[은는이가:]\s*)?\(?\s*(?:약\s*)?"
    r"(?P<num>\d{1,3}(?:,\d{3})+|\d+)(?:\.(?P<frac>\d+))?(?![\d.,]*\s*%)(?!\d)\s*(?P<man>만)?"
)


def _quoted_day(match: re.Match, trade: date | None) -> date | None:
    try:
        if match["y"]:
            return date(int(match["y"]), int(match["m"] or match["m2"]), int(match["d"] or match["d2"]))
        if trade is None:
            return None
        if match["m3"]:
            return _short_year(int(match["m3"]), int(match["d3"] or match["d4"]), trade)
        day = int(match["d5"])      # "24일" — 분석일 이전의 가장 가까운 그 날
        month_start = trade.replace(day=1)
        if day > trade.day:
            month_start = (month_start - timedelta(days=1)).replace(day=1)
        return month_start.replace(day=day)
    except ValueError:
        return None


def _within_rounding(quoted: Decimal, actual: float) -> bool:
    """``quoted`` 가 ``actual`` 을 반올림한 값인지. 자릿수는 인용값의 끝 0 개수로 보되
    유효숫자는 두 자리 이상 남긴다 ("10만원" 은 99,900 을 만 단위로 반올림한 값으로 인정,
    140,000 원을 "10만원" 으로 쓴 것은 아님)."""
    if quoted != quoted.to_integral_value():
        return quoted == Decimal(str(actual))
    digits = str(int(quoted))
    zeros = len(digits) - len(digits.rstrip("0"))
    step = Decimal(10) ** max(0, min(zeros, len(digits) - 2))
    rounded = (Decimal(str(actual)) / step).quantize(Decimal(1), rounding=ROUND_HALF_UP) * step
    return rounded == quoted


def check_closes(text: str, closes: dict[str, float], trade_date: str | None) -> list[str]:
    """본문 ``text`` 에서 날짜를 붙여 인용한 종가가 사전조회 종가 ``closes`` (``{"YYYY-MM-DD": 종가}``)
    와 반올림 이상으로 다르면 한국어 경고 문장으로. 사전조회에 없는 날짜는 검사하지 않는다."""
    trade = datetime.strptime(trade_date, "%Y-%m-%d").date() if trade_date else None
    warnings: list[str] = []
    for match in _CLOSE_QUOTE.finditer(text):
        day = _quoted_day(match, trade)
        actual = closes.get(day.isoformat()) if day else None
        if actual is None:
            continue
        quoted = Decimal(match["num"].replace(",", "") + (f".{match['frac']}" if match["frac"] else ""))
        if match["man"]:
            quoted *= 10_000
        if not _within_rounding(quoted, actual):
            warnings.append(f'"{match.group(0).strip()}" — {day.isoformat()} 종가는 {actual:,.0f}원입니다 (사전조회 시세)')
    return list(dict.fromkeys(warnings))


def report_close_warnings(parts, closes: dict[str, float], trade_date: str | None) -> list[str]:
    """리포트 섹션들의 인용 종가 경고. 각 줄 앞에 에이전트 이름."""
    if not closes:
        return []
    warnings = []
    for _heading, _folder, written in parts:
        for agent, _filename, text in written:
            warnings += [f"{agent}: {w}" for w in check_closes(str(text), closes, trade_date)]
    return warnings


WARNING_HEADING = "정합성 점검 경고"
WARNING_NOTE = "모델이 쓴 본문의 날짜와 인용 종가를 규칙으로 검사한 결과입니다. 본문은 고치지 않았습니다."


def render_warnings_md(warnings: list[str]) -> str:
    """경고 절 마크다운. 경고가 없으면 빈 문자열 (리포트가 바뀌지 않는다)."""
    if not warnings:
        return ""
    return f"## {WARNING_HEADING}\n\n{WARNING_NOTE}\n\n" + "\n".join(f"- {w}" for w in warnings)
