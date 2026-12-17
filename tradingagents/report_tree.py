"""저장된 리포트 트리 읽기 (#223, #262).

``{results_dir}/reports/{ticker}_{YYYYMMDD_HHMMSS}/`` 아래 저장된 리포트를 찾고(목록·열기),
헤더(최종 등급, 분석 기준일)와 섹션 파일·에이전트별 등급을 읽는다. 리포트 id 검증과
경로 안전 검사는 여기 한 곳에만 있다. 웹 API(``api/``)와 백테스트 채점
(``tradingagents/backtest.py``)이 함께 쓰므로, CLI 가 ``api/`` 에 의존하지 않도록 여기에 둔다.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from tradingagents.agent_ratings import AGENT_REPORT_FILES, parse_agent_rating
from tradingagents.agent_registry import TEAMS
from tradingagents.agents.rating import canonical_rating

# `ticker_YYYYMMDD_HHMMSS` 디렉터리명 (영숫자 6자 한국 종목코드 + stamp).
# 종목코드 부분은 symbols.KRX_TICKER_PATTERN 과 같은 문자 집합 (#181).
REPORT_ID_PATTERN = re.compile(r"^([0-9A-Z]{6})_(\d{8})_(\d{6})$")

# 등급 파싱용: "- 등급: 비중 축소" / "- 등급: Underweight" 형태의 라인에서 등급 추출.
# 헤더는 한국어 표기(#145)로 쓰지만 이전에 저장된 보고서는 영어 값이라 둘 다 읽는다.
_RATING_PATTERN = re.compile(r"^-\s*등급\s*:\s*(\S.*)$")

# 헤더의 "- 분석일: 2026-11-05" 라인. 분석을 돌린 시각(report_id 의 stamp)과 다르다 (#174).
_TRADE_DATE_PATTERN = re.compile(r"^-\s*분석일\s*:\s*(\d{4}-\d{2}-\d{2})\s*$")


# 섹션 파일: 레지스트리 섹션 폴더 아래 이 패턴의 이름만 (임의 파일 접근 차단, #261).
_SECTION_FILE_PATTERN = re.compile(r"^[a-z_]+\.md$")


@dataclass(frozen=True)
class StoredReport:
    """디스크에 저장된 리포트 하나."""

    report_id: str
    ticker: str
    stamp: str  # ISO datetime (분석을 돌려 저장한 시각)
    path: Path


def reports_root(results_dir: str | Path) -> Path:
    return Path(results_dir).expanduser().resolve() / "reports"


def _parse_stamp(raw: str) -> str:
    """``YYYYMMDD_HHMMSS`` → ISO 8601 (초 단위)."""
    try:
        return datetime.strptime(raw, "%Y%m%d_%H%M%S").isoformat()
    except ValueError:
        return raw


def _stored(match: re.Match, path: Path) -> StoredReport:
    return StoredReport(
        report_id=match.group(0),
        ticker=match.group(1),
        stamp=_parse_stamp(f"{match.group(2)}_{match.group(3)}"),
        path=path,
    )


def iter_reports(results_dir: str | Path) -> Iterator[StoredReport]:
    """``results_dir/reports/`` 아래 리포트 디렉터리를 이름 순으로. id 패턴에 맞지 않으면 건너뛴다."""
    root = reports_root(results_dir)
    if not root.is_dir():
        return
    for child in sorted(root.iterdir()):
        match = REPORT_ID_PATTERN.match(child.name)
        if match and child.is_dir():
            yield _stored(match, child)


def open_report(results_dir: str | Path, report_id: str) -> StoredReport:
    """리포트 하나를 연다.

    Raises:
        ValueError: ``report_id`` 가 패턴에 맞지 않거나 결과 폴더 밖을 가리킴.
        FileNotFoundError: 디렉터리가 없음.
    """
    match = REPORT_ID_PATTERN.match(report_id)
    if not match:
        raise ValueError(f"invalid report_id: {report_id!r}")
    root = reports_root(results_dir)
    report_dir = (root / report_id).resolve()
    try:
        report_dir.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"report_id escapes results root: {report_id!r}") from exc
    if not report_dir.is_dir():
        raise FileNotFoundError(f"report not found: {report_id}")
    return _stored(match, report_dir)


def section_files(report_dir: Path) -> list[tuple[str, Path]]:
    """섹션 파일 ``(상대 경로, 파일)`` 목록. 폴더는 레지스트리 팀 순서, 폴더 안은 이름 순."""
    files = []
    for team in TEAMS:
        folder_dir = report_dir / team.folder
        if not folder_dir.is_dir():
            continue
        for md in sorted(folder_dir.iterdir()):
            if md.is_file() and _SECTION_FILE_PATTERN.match(md.name):
                files.append((f"{team.folder}/{md.name}", md))
    return files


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
