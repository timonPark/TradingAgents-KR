"""Task 14f (#111): 디스크 리포트 트리 조회.

``{results_dir}/reports/{ticker}_{YYYYMMDD_HHMMSS}/`` 아래 저장된 완료 run 의
리포트를 스캔/읽어온다. 프로세스 수명과 무관한 **디스크** 가 소스 오브 트루스.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path

from tradingagents.report_tree import (
    StoredReport,
    iter_reports,
    open_report,
    read_agent_ratings,
    read_header,
    section_files,
)


@dataclass(frozen=True)
class ReportSummary:
    """사이드바 이력 항목."""

    report_id: str
    ticker: str
    stamp: str  # ISO datetime (분석을 돌려 저장한 시각)
    decision: str | None
    trade_date: str | None = None  # 분석 기준일. 헤더에 없으면 None (#174)
    agent_ratings: dict[str, str] = field(default_factory=dict)  # 에이전트 → 내부 등급 값 (#174)


@dataclass(frozen=True)
class ReportFile:
    """리포트 트리 내 단일 파일."""

    path: str  # "complete_report.md" or "1_analysts/market.md"
    content: str


def read_report_meta(report: StoredReport) -> tuple[str | None, str | None, dict[str, str]]:
    """한 리포트의 (최종 등급, 분석 기준일, 에이전트별 등급)."""
    decision, trade_date = read_header(report.path / "complete_report.md")
    return decision, trade_date, read_agent_ratings(report.path)


def list_reports(
    results_dir: str | Path,
    limit: int = 50,
    *,
    ticker: str | None = None,
    trade_date: str | None = None,
) -> list[ReportSummary]:
    """``results_dir/reports/`` 아래 리포트 디렉터리를 최근 순으로 반환.

    ``ticker``/``trade_date`` 를 주면 **먼저 거른 뒤** ``limit`` 을 적용한다 (#174).
    에이전트별 등급은 남은 ``limit`` 개만 읽는다.
    """
    summaries: list[tuple[ReportSummary, Path]] = []
    for report in iter_reports(results_dir):
        if ticker is not None and report.ticker != ticker:
            continue
        decision, report_date = read_header(report.path / "complete_report.md")
        if trade_date is not None and report_date != trade_date:
            continue
        summaries.append((
            ReportSummary(
                report_id=report.report_id,
                ticker=report.ticker,
                stamp=report.stamp,
                decision=decision,
                trade_date=report_date,
            ),
            report.path,
        ))

    summaries.sort(key=lambda pair: pair[0].stamp, reverse=True)
    return [
        replace(summary, agent_ratings=read_agent_ratings(path))
        for summary, path in summaries[:limit]
    ]


def get_report(results_dir: str | Path, report_id: str) -> tuple[StoredReport, list[ReportFile]]:
    """단일 리포트와 그 트리의 마크다운 파일 전체 (``complete_report.md`` 먼저, 그다음 섹션 파일).

    Raises:
        ValueError: ``report_id`` 가 패턴에 맞지 않거나 결과 폴더 밖을 가리킴.
        FileNotFoundError: 디렉터리가 없음.
    """
    report = open_report(results_dir, report_id)
    files: list[ReportFile] = []
    complete = report.path / "complete_report.md"
    if complete.is_file():
        files.append(ReportFile(path="complete_report.md", content=complete.read_text(encoding="utf-8")))
    for relative, md in section_files(report.path):
        files.append(ReportFile(path=relative, content=md.read_text(encoding="utf-8")))
    return report, files
