"""Run the graph over a grid of tickers and dates, and score what came back.

One run yields one decision, so it cannot say whether the system decides well.
This runs the same machinery over many (ticker, date) cells and reads the
aggregate. The memory log is the results table: every run already records its
rating and later settles it with realized and alpha return against the
instrument's regional benchmark, so there is nothing to record separately.

Scope: this evaluates decision quality. It is not a portfolio simulator, and
must not grow one. Turning a rating into a filled order needs a quantity, a fill
price and a cash ledger, none of which the system has; inventing them here would
put an execution model behind an evaluation tool. Cells are therefore
independent, and a portfolio, when given, is the same standing book for every
cell rather than a position carried forward.
"""

from __future__ import annotations

import itertools
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from tradingagents.agent_ratings import AGENT_REPORT_FILES
from tradingagents.agent_registry import AGENTS
from tradingagents.agents.rating import (
    RATING_REVIEW,
    RATINGS_5_TIER,
    display_rating,
    rating_direction,
)
from tradingagents.dataflows.date_window import get_current_date
from tradingagents.dataflows.krx_calendar import is_trading_day
from tradingagents.dataflows.symbols import safe_ticker_component
from tradingagents.graph.trading_graph import TradingAgentsGraph
from tradingagents.memory import TradingMemoryLog
from tradingagents.report_tree import iter_reports, read_agent_ratings, read_header

logger = logging.getLogger(__name__)


def iter_grid(start_date: str, end_date: str, every_n_days: int = 1) -> list[str]:
    """``start_date`` 부터 ``every_n_days`` 캘린더 간격으로, KRX 영업일만 반환.

    Task 8 (#74): 캘린더 간격으로 샘플링한 뒤 KRX 영업일 (주말/공휴일 제외) 만
    유지. ``--every 7`` 로 월요일 샘플링 시 그 월요일이 광복절·추석 같은 공휴일
    이면 해당 셀만 자동 생략. 미래 날짜는 settle 할 결과가 없고 그래프가 거부하
    므로 그리드가 오늘에서 멈춤.

    Args:
        start_date, end_date: ``YYYY-MM-DD``. 범위 끝점 포함.
        every_n_days: 캘린더 일 간격. 1 → 매일 (영업일만), 7 → 주간 샘플.
    """
    start, end = _canonical(start_date), _canonical(end_date)
    if every_n_days < 1:
        raise ValueError("every_n_days must be at least 1")
    if end < start:
        raise ValueError(f"the grid ends before it starts: {end_date} is before {start_date}")

    last = min(end, datetime.strptime(get_current_date(), "%Y-%m-%d"))
    dates, cursor = [], start
    while cursor <= last:
        date_str = cursor.strftime("%Y-%m-%d")
        if is_trading_day(date_str):
            dates.append(date_str)
        cursor += timedelta(days=every_n_days)
    return dates


def _canonical(date: str) -> datetime:
    """Parse a grid bound, rejecting anything the run date would also reject."""
    try:
        parsed = datetime.strptime(str(date), "%Y-%m-%d")
    except (TypeError, ValueError) as exc:
        raise ValueError(f"grid dates must be in YYYY-MM-DD format, got {date!r}") from exc
    if parsed.strftime("%Y-%m-%d") != str(date):
        raise ValueError(f"grid dates must be in YYYY-MM-DD format, got {date!r}")
    return parsed


def _alpha(entry: dict) -> float | None:
    """Alpha return of a settled entry, or None when it has not settled.

    The log stores it as a percentage rounded to one decimal, so aggregates here
    are accurate to 0.1 of a percentage point, not to the raw quote.
    """
    text = (entry.get("alpha") or "").strip().rstrip("%")
    try:
        return float(text) / 100
    except ValueError:
        return None


@dataclass
class BacktestResult:
    run_id: str
    log_path: Path
    cells_run: int = 0
    skipped: int = 0
    failures: list[tuple[str, str, str]] = field(default_factory=list)
    settlement_failures: list[tuple[str, str]] = field(default_factory=list)


# An agent × rating cell with fewer calls than this is shown as too few to read:
# below 10, one call moves the hit rate by more than 10 percentage points (#225).
MIN_AGENT_SAMPLES = 10

# 에이전트 → 리포트 섹션의 한국어 표시명. 리포트와 같은 이름으로 보여준다.
_AGENT_NAMES = {agent: AGENTS[agent].name for agent in AGENT_REPORT_FILES}


@dataclass
class RatingScore:
    count: int
    hit_rate: float | None
    mean_alpha: float


# 시장 국면 표시명 (#232). 국면은 분석일 KOSPI 종가가 200일선 위인지 아래인지
# (``market_regime.trend_side``). ``None`` 은 지수 데이터가 모자라 판정하지 못한 날.
REGIME_INDEX = "KOSPI"
_REGIME_NAMES = {"above": "200일선 위", "below": "200일선 아래"}


@dataclass
class RegimeScores:
    """한 시장 국면에 속한 정산 항목의 최종 등급·분석가 등급 채점 (#232)."""
    count: int
    by_rating: dict[str, RatingScore]
    by_agent: dict[str, dict[str, RatingScore]]


@dataclass
class BacktestSummary:
    resolved: int
    pending: int
    by_rating: dict[str, RatingScore]
    unscored: int = 0
    holding: str = ""
    by_agent: dict[str, dict[str, RatingScore]] = field(default_factory=dict)
    agent_paired: int = 0
    agent_unmatched: int = 0
    by_regime: dict[str, RegimeScores] = field(default_factory=dict)
    regime_unknown: int = 0
    regime_error: str = ""

    def render(self) -> str:
        lines = [f"Resolved cells: {self.resolved} · pending: {self.pending}"
                 + (f" · unscored: {self.unscored}" if self.unscored else "")]
        for rating, score in self.by_rating.items():
            called = (f"called the direction {score.hit_rate:.0%}"
                      if score.hit_rate is not None else "no direction claimed")
            lines.append(
                f"- {rating}: n={score.count}, {called}, "
                f"mean alpha {score.mean_alpha:+.2%} vs the benchmark"
            )
        lines.append("")
        if self.pending:
            lines.append("Pending cells are not scored above; re-run to settle them.")
        lines.append(
            f"Alpha is measured over {self.holding} from the first close after each analysis date. "
            "One model sampling per cell, and text feeds are not archived, so "
            "these figures are indicative rather than repeatable."
        )
        if self.agent_paired or self.agent_unmatched:
            lines += ["", *self._render_agents()]
        if self.by_regime or self.regime_unknown or self.regime_error:
            lines += ["", *self._render_regimes()]
        return "\n".join(lines)

    def _render_agents(self) -> list[str]:
        """분석가별 표: 에이전트마다 등급별 표본 수·적중률·평균 알파 (#225)."""
        lines = [f"분석가별 등급 적중률 — 리포트와 짝지은 정산 항목 {self.agent_paired}건"
                 f" · 짝 없음 {self.agent_unmatched}건"]
        if not self.by_agent:
            lines.append("채점할 분석가 등급이 없습니다 (짝지은 리포트에서 등급을 읽지 못함).")
        for agent, scores in self.by_agent.items():
            lines.append(f"- {_AGENT_NAMES.get(agent, agent)}")
            lines += _render_scores(scores, "  ")
        lines.append(f"표본이 {MIN_AGENT_SAMPLES}건 미만인 칸은 적중률·평균 알파를 내지 않습니다. "
                     "짝 없음은 같은 종목·분석일의 리포트가 없는 정산 항목입니다.")
        return lines


    def _render_regimes(self) -> list[str]:
        """시장 국면별 표: 국면마다 최종 등급과 분석가 등급의 적중률 (#232)."""
        lines = [f"시장 국면별 적중률 — 분석일 {REGIME_INDEX} 종가가 200일선 위·아래"]
        if self.regime_error:
            lines.append(f"{REGIME_INDEX} 지수를 조회하지 못해 국면별로 나누지 못했습니다: {self.regime_error}")
            return lines
        for regime, scores in self.by_regime.items():
            lines.append(f"- {_REGIME_NAMES[regime]}: 정산 {scores.count}건")
            lines.append("  - 최종 등급")
            lines += _render_scores(scores.by_rating, "    ")
            for agent, agent_scores in scores.by_agent.items():
                lines.append(f"  - {_AGENT_NAMES.get(agent, agent)}")
                lines += _render_scores(agent_scores, "    ")
        if self.regime_unknown:
            lines.append(f"- 판정 불가 (지수 데이터 부족): 정산 {self.regime_unknown}건")
        lines.append(f"표본이 {MIN_AGENT_SAMPLES}건 미만인 칸은 적중률·평균 알파를 내지 않습니다.")
        return lines


def _render_scores(scores: dict[str, RatingScore], indent: str) -> list[str]:
    """등급별 표본 수·적중률·평균 알파 줄. 표본이 ``MIN_AGENT_SAMPLES`` 미만이면 숫자 대신 "표본 부족"."""
    lines = []
    for rating, score in scores.items():
        if score.count < MIN_AGENT_SAMPLES:
            detail = "표본 부족"
        else:
            called = f"적중 {score.hit_rate:.0%}" if score.hit_rate is not None else "방향 없음"
            detail = f"{called}, 평균 알파 {score.mean_alpha:+.2%}"
        lines.append(f"{indent}- {display_rating(rating)}: n={score.count}, {detail}")
    return lines


def _new_run(runs: Path) -> str:
    """A new run's id, stamped now, and its directory, claimed so no other sweep shares it."""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    runs.mkdir(parents=True, exist_ok=True)
    for n in itertools.count(1):
        run_id = stamp if n == 1 else f"{stamp}_{n}"
        try:
            (runs / run_id).mkdir()
            return run_id
        except FileExistsError:
            continue


def run_backtest(
    tickers: list[str],
    dates: list[str],
    config: dict,
    asset_type: str = "stock",
    portfolio=None,
    selected_analysts=("market", "social", "news", "fundamentals"),
    run_id: str | None = None,
    progress: Callable[[int, int, str, str], None] | None = None,
) -> BacktestResult:
    """Analyze every ticker on every date, into a memory log of this run's own.

    The live log stays untouched: a sweep would otherwise flood the context that
    real runs read back. Cells already in this run's log are skipped, so an
    interrupted sweep resumes by being run again. ``progress(done, total,
    ticker, date)`` is called before each cell that runs.
    """
    runs = Path(config["results_dir"]) / "backtest"
    if run_id:
        # run_id becomes a path segment, so it is validated like a ticker: an
        # absolute or dotted value would otherwise place the run outside results_dir.
        run_id = safe_ticker_component(run_id)
        (runs / run_id).mkdir(parents=True, exist_ok=True)
    else:
        run_id = _new_run(runs)
    run_dir = runs / run_id
    run_config = {**config, "results_dir": str(run_dir),
                  "memory_log_path": str(run_dir / "trading_memory.md")}

    graph = TradingAgentsGraph(selected_analysts, config=run_config)
    result = BacktestResult(run_id=run_id, log_path=Path(run_config["memory_log_path"]))
    done = {(e["ticker"], e["date"]) for e in graph.memory_log.load_entries()}

    # A ticker or date given twice is one cell, run and settled once.
    tickers, dates = list(dict.fromkeys(tickers)), list(dict.fromkeys(dates))
    cells = [(ticker, date) for ticker in tickers for date in dates]
    todo = [cell for cell in cells if cell not in done]
    result.skipped = len(cells) - len(todo)
    for index, (ticker, date) in enumerate(todo, 1):
        if progress:
            progress(index, len(todo), ticker, date)
        try:
            final_state, _ = graph.propagate(ticker, date, asset_type, portfolio=portfolio)
            result.cells_run += 1
        except Exception as exc:  # one unreachable vendor must not end the sweep
            logger.warning("Backtest cell %s %s failed: %s", ticker, date, exc)
            result.failures.append((ticker, date, str(exc)))
            continue
        # The agents' ratings live only in the report, so the sweep keeps one per
        # cell to score them by (#225). Markdown is enough to read them; HTML is not
        # written. The decision is already in the log, so a failed save loses only
        # this cell's agent scores.
        try:
            graph.save_reports(final_state, ticker, html=False)
        except Exception as exc:
            logger.warning("Saving the report of %s %s failed: %s", ticker, date, exc)
            result.failures.append((ticker, date, f"리포트 저장 실패: {exc}"))

    # Settlement runs at the start of the next run for a ticker, so each ticker's
    # last cell would stay pending without this pass.
    for ticker in tickers:
        try:
            settlement = graph.settle_pending(ticker)
            result.settlement_failures.extend(
                (failed_ticker, f"{date}: {reason}")
                for failed_ticker, date, reason in settlement.failed
            )
        except Exception as exc:  # reflection calls an LLM; one failure is not the sweep's
            logger.warning("Settling %s failed: %s", ticker, exc)
            result.settlement_failures.append((ticker, str(exc)))
    return result


def _score(rating: str, alphas: list[float]) -> RatingScore:
    """Score the alphas of the calls made with one rating, by the direction it claims."""
    # Hold claims no direction, so nothing about alpha proves it right or wrong.
    direction = rating_direction(rating) or 0
    return RatingScore(
        count=len(alphas),
        hit_rate=(sum(a * direction > 0 for a in alphas) / len(alphas)) if direction else None,
        mean_alpha=sum(alphas) / len(alphas),
    )


def _score_by_rating(resolved: list[tuple[dict, float]]) -> dict[str, RatingScore]:
    return {rating: _score(rating, [a for e, a in resolved if e["rating"] == rating])
            for rating in dict.fromkeys(e["rating"] for e, _ in resolved)}


def summarize(source: BacktestResult | str | Path, results_dir: str | Path | None = None,
              regimes: Callable[[list[str]], dict[str, str | None]] | None = None) -> BacktestSummary:
    """Score the settled decisions of a backtest, or of a memory log at a path, by rating.

    Each agent's ratings are scored too, from the reports under ``results_dir``.
    It defaults to the log's directory, which is where a sweep keeps both (#225).

    ``regimes(dates)`` gives each analysis date's market regime (``"above"``/``"below"``
    the 200-day line, ``None`` when unknown); with it the scores are split by regime as
    well (#232). The CLI passes ``market_regime.trend_by_date``. It queries KRX, so a
    failure is shown in the summary instead of ending it.
    """
    if isinstance(source, BacktestResult):
        path = source.log_path      # a run whose cells all failed wrote no log: nothing to score
    elif Path(source).is_file():
        path = Path(source)
    else:
        raise FileNotFoundError(f"no memory log at {source}")
    entries = TradingMemoryLog({"memory_log_path": str(path)}).load_entries()
    # A decision with no readable rating has no direction, so it can neither
    # count for nor against the system; it is reported as unscored instead.
    resolved = [(e, _alpha(e)) for e in entries
                if not e["pending"] and e["rating"] != RATING_REVIEW]
    resolved = [(e, a) for e, a in resolved if a is not None]
    by_rating = _score_by_rating(resolved)
    unscored = sum(1 for e in entries if e["rating"] == RATING_REVIEW)
    # Report the window the outcomes were actually measured over, from the log.
    windows = {f"{e['holding'][:-1]} trading days" for e, _ in resolved
               if (e.get("holding") or "").endswith("d")}
    pairs = pair_agent_ratings(entries, results_dir if results_dir is not None else path.parent)
    summary = BacktestSummary(resolved=len(resolved),
                              pending=len(entries) - len(resolved) - unscored,
                              by_rating=by_rating, unscored=unscored,
                              holding=", ".join(sorted(windows)) or "the configured window",
                              by_agent=score_agent_ratings(pairs),
                              agent_paired=len(pairs.paired), agent_unmatched=pairs.unmatched)
    if regimes is not None and resolved:
        _split_by_regime(summary, resolved, pairs, regimes)
    return summary


def _split_by_regime(summary: BacktestSummary, resolved: list[tuple[dict, float]],
                     pairs: AgentRatingPairs, regimes: Callable[[list[str]], dict[str, str | None]]) -> None:
    """Fill the summary's per-regime scores (#232), or the reason they could not be had."""
    try:
        side = regimes(sorted({e["date"] for e, _ in resolved}))
    except Exception as exc:  # noqa: BLE001 — KRX 로그인·네트워크 실패가 요약 전체를 막지 않는다
        logger.warning("Market regime lookup for the backtest summary failed: %s", exc)
        summary.regime_error = str(exc)
        return
    for regime in _REGIME_NAMES:
        in_regime = [(e, a) for e, a in resolved if side.get(e["date"]) == regime]
        if not in_regime:
            continue
        agent_pairs = [(e, r) for e, r in pairs.paired if side.get(e["date"]) == regime]
        summary.by_regime[regime] = RegimeScores(
            count=len(in_regime), by_rating=_score_by_rating(in_regime),
            by_agent=score_agent_ratings(AgentRatingPairs(paired=agent_pairs, unmatched=0)))
    summary.regime_unknown = sum(1 for e, _ in resolved if side.get(e["date"]) not in _REGIME_NAMES)


@dataclass
class AgentRatingPairs:
    """Settled entries joined with the agent ratings of their saved report (#223)."""
    paired: list[tuple[dict, dict[str, str]]]
    unmatched: int


def pair_agent_ratings(entries: list[dict], results_dir: str | Path) -> AgentRatingPairs:
    """Join each settled memory-log entry with the agent ratings of its report.

    An entry knows only its ticker and analysis date, so a report is found by
    those two. Re-running the same cell saves another report, and the log keeps
    one entry per cell, so the newest report of a (ticker, date) is the one used.
    A report whose header carries no analysis date cannot be placed and is
    skipped. Agents whose rating cannot be read are left out of the mapping.
    Pending entries have no outcome yet and are neither paired nor counted.
    """
    newest: dict[tuple[str, str], Path] = {}
    # Names are ``ticker_YYYYMMDD_HHMMSS`` and come sorted: a later run overwrites an earlier one.
    for report in iter_reports(results_dir):
        trade_date = read_header(report.path / "complete_report.md")[1]
        if trade_date:
            newest[(report.ticker, trade_date)] = report.path

    paired, unmatched = [], 0
    for entry in entries:
        if entry["pending"]:
            continue
        report_dir = newest.get((entry["ticker"], entry["date"]))
        if report_dir is None:
            unmatched += 1
        else:
            paired.append((entry, read_agent_ratings(report_dir)))
    return AgentRatingPairs(paired=paired, unmatched=unmatched)


def score_agent_ratings(pairs: AgentRatingPairs) -> dict[str, dict[str, RatingScore]]:
    """Score each agent's own ratings against the outcome of the call it fed (#224).

    The rule is the final rating's: a call scores by the direction its rating
    claims, and Hold claims none. An agent whose rating was not read for an
    entry is simply not scored on it. Agents come in report order and ratings
    from Buy to Sell, so the table reads the same from run to run.
    """
    alphas: dict[str, dict[str, list[float]]] = {}
    for entry, ratings in pairs.paired:
        alpha = _alpha(entry)
        if alpha is None:
            continue
        for agent, rating in ratings.items():
            alphas.setdefault(agent, {}).setdefault(rating, []).append(alpha)
    return {
        agent: {rating: _score(rating, alphas[agent][rating])
                for rating in RATINGS_5_TIER if rating in alphas[agent]}
        for agent in AGENT_REPORT_FILES if agent in alphas
    }
