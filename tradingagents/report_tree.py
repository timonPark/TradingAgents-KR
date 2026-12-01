"""저장된 리포트 트리 읽기 (#223).

``{results_dir}/reports/{ticker}_{YYYYMMDD_HHMMSS}/`` 아래 저장된 리포트의 헤더(최종 등급,
분석 기준일)와 에이전트별 등급을 읽는다. 웹 API(``api/reports_store.py``)와 백테스트 채점
(``tradingagents/backtest.py``)이 함께 쓰므로, CLI 가 ``api/`` 에 의존하지 않도록 여기에 둔다.
"""

from __future__ import annotations

import re
from pathlib import Path

from tradingagents.agent_ratings import AGENT_REPORT_FILES, parse_agent_rating
from tradingagents.agents.rating import canonical_rating

# `ticker_YYYYMMDD_HHMMSS` 디렉터리명 (영숫자 6자 한국 종목코드 + stamp).
# 종목코드 부분은 symbols.KRX_TICKER_PATTERN 과 같은 문자 집합 (#181).
REPORT_ID_PATTERN = re.compile(r"^([0-9A-Z]{6})_(\d{8})_(\d{6})$")

# 등급 파싱용: "- 등급: 비중 축소" / "- 등급: Underweight" 형태의 라인에서 등급 추출.
# 헤더는 한국어 표기(#145)로 쓰지만 이전에 저장된 보고서는 영어 값이라 둘 다 읽는다.
_RATING_PATTERN = re.compile(r"^-\s*등급\s*:\s*(\S.*)$")

# 헤더의 "- 분석일: 2026-11-05" 라인. 분석을 돌린 시각(report_id 의 stamp)과 다르다 (#174).
_TRADE_DATE_PATTERN = re.compile(r"^-\s*분석일\s*:\s*(\d{4}-\d{2}-\d{2})\s*$")


def reports_root(results_dir: str | Path) -> Path:
    return Path(results_dir).expanduser().resolve() / "reports"


def rating_from_header_line(line: str) -> str | None:
    """헤더 라인에서 내부 등급 값(``Underweight`` 등)을 읽는다. 없으면 None."""
    match = _RATING_PATTERN.match(line.strip())
    return canonical_rating(match.group(1)) if match else None


def read_header(complete_report_path: Path) -> tuple[str | None, str | None]:
    """``complete_report.md`` 헤더에서 (최종 등급, 분석 기준일). 못 읽은 쪽은 None."""
    try:
        text = complete_report_path.read_text(encoding="utf-8")
    except OSError:
        return None, None
    decision: str | None = None
    trade_date: str | None = None
    for line in text.splitlines()[:20]:
        decision = decision or rating_from_header_line(line)
        if trade_date is None and (m := _TRADE_DATE_PATTERN.match(line.strip())):
            trade_date = m.group(1)
    return decision, trade_date


def read_agent_ratings(report_dir: Path) -> dict[str, str]:
    """에이전트별 섹션 파일에서 등급을 읽는다 (#174). 읽지 못한 에이전트는 빠진다.

    리포트 트리가 소스 오브 트루스라서 서버를 다시 켜도 같고, 이 기능 이전에 저장된
    리포트도 읽힌다. 파일이 없거나 등급이 없거나 엇갈리면 그 에이전트만 비운다.
    """
    ratings: dict[str, str] = {}
    for agent, relative in AGENT_REPORT_FILES.items():
        try:
            text = (report_dir / relative).read_text(encoding="utf-8")
        except OSError:
            continue
        rating = parse_agent_rating(text, agent)
        if rating is not None:
            ratings[agent] = rating
    return ratings
