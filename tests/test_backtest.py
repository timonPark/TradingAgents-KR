"""Backtesting: many single-shot decisions, scored by the memory log.

A run already records its rating and later settles it with realized and alpha
return against the regional benchmark. A backtest is that machinery over a grid
of tickers and dates, aggregated. It evaluates decision quality; it does not
simulate a portfolio, so there is no execution, no fees and no equity curve.
"""

from __future__ import annotations

import pytest

from tradingagents.backtest import (
    AgentRatingPairs,
    iter_grid,
    pair_agent_ratings,
    run_backtest,
    score_agent_ratings,
    summarize,
)
from tradingagents.memory import TradingMemoryLog
from tradingagents.memory.settlement import Settlement

DECISION = "Rating: Buy\n\nbuy it"


@pytest.mark.unit
def test_grid_spacing_and_canonical_dates():
    assert iter_grid("2026-01-05", "2026-01-20", every_n_days=7) == ["2026-01-05", "2026-01-12", "2026-01-19"]


@pytest.mark.unit
def test_grid_stops_at_today(monkeypatch):
    """Task 8 (#74): KRX 영업일만 반환하므로 "today" 는 영업일로 고정 — 토요일인
    2026-01-10 은 그리드에 포함되지 않음."""
    import tradingagents.backtest as bt

    # 2026-01-12 (Mon, 영업일) 를 today 로 고정. Jan 5 Mon → +5 days → Jan 10 Sat (제외) → +5 → Jan 15 Thu (today 넘김).
    monkeypatch.setattr(bt, "get_current_date", lambda: "2026-01-12")
    assert iter_grid("2026-01-05", "2026-02-20", every_n_days=7) == ["2026-01-05", "2026-01-12"]


@pytest.mark.unit
def test_grid_rejects_a_non_canonical_date():
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        iter_grid("2026-1-5", "2026-01-20")


class _FakeGraph:
    """Stands in for TradingAgentsGraph, writing to the log the harness gave it."""

    instances: list = []
    fail_on: set = set()

    def __init__(self, selected_analysts=None, config=None, **kw):
        self.analysts = list(selected_analysts) if selected_analysts else None
        self.config = config
        self.memory_log = TradingMemoryLog(config)
        self.calls = []
        self.settled = []
        self.saved = []
        _FakeGraph.instances.append(self)

    def propagate(self, ticker, trade_date, asset_type="stock", portfolio=None):
        self.calls.append((ticker, trade_date))
        if (ticker, trade_date) in _FakeGraph.fail_on:
            raise RuntimeError("vendor exploded")
        self.memory_log.store_decision(ticker, trade_date, DECISION)
        return {"final_trade_decision": DECISION, "trade_date": trade_date}, "Buy"

    def save_reports(self, final_state, ticker, save_path=None, html=True):
        self.saved.append((ticker, final_state["trade_date"], html))

    def settle_pending(self, ticker):
        self.settled.append(ticker)
        return Settlement()


@pytest.fixture(autouse=True)
def _fake_graph(monkeypatch, tmp_path):
    import tradingagents.backtest as bt

    _FakeGraph.instances = []
    _FakeGraph.fail_on = set()
    monkeypatch.setattr(bt, "TradingAgentsGraph", _FakeGraph)
    return _FakeGraph


def _config(tmp_path):
    return {"results_dir": str(tmp_path / "results"),
            "memory_log_path": str(tmp_path / "live_trading_memory.md")}


@pytest.mark.unit
def test_the_live_memory_log_is_never_written(tmp_path):
    config = _config(tmp_path)
    result = run_backtest(["NVDA"], ["2026-01-05", "2026-01-12"], config)

    assert not (tmp_path / "live_trading_memory.md").exists()
    assert result.log_path.exists() and result.cells_run == 2


@pytest.mark.unit
def test_a_cell_already_in_the_log_is_not_run_again(tmp_path):
    config = _config(tmp_path)
    first = run_backtest(["NVDA"], ["2026-01-05"], config)

    again = run_backtest(["NVDA"], ["2026-01-05", "2026-01-12"], config, run_id=first.run_id)

    assert again.cells_run == 1 and again.skipped == 1
    assert _FakeGraph.instances[-1].calls == [("NVDA", "2026-01-12")]


@pytest.mark.unit
def test_every_ticker_is_settled_after_the_grid(tmp_path):
    """Settlement runs at the start of the next same-ticker run, so the last
    date of each ticker would stay pending without an explicit pass."""
    run_backtest(["NVDA", "AAPL"], ["2026-01-05", "2026-01-12"], _config(tmp_path))
    assert sorted(_FakeGraph.instances[-1].settled) == ["AAPL", "NVDA"]


@pytest.mark.unit
def test_a_failed_cell_does_not_abort_the_sweep(tmp_path):
    _FakeGraph.fail_on = {("NVDA", "2026-01-05")}
    result = run_backtest(["NVDA"], ["2026-01-05", "2026-01-12"], _config(tmp_path))

    assert result.cells_run == 1
    assert result.failures == [("NVDA", "2026-01-05", "vendor exploded")]


@pytest.mark.unit
def test_each_cell_that_runs_saves_its_report_without_html(tmp_path):
    """The agents' ratings are read from the report, so a sweep keeps one per cell (#225)."""
    _FakeGraph.fail_on = {("NVDA", "2026-01-05")}
    run_backtest(["NVDA"], ["2026-01-05", "2026-01-12"], _config(tmp_path))

    assert _FakeGraph.instances[-1].saved == [("NVDA", "2026-01-12", False)]


@pytest.mark.unit
def test_a_failed_report_save_keeps_the_cell_and_the_sweep(tmp_path, monkeypatch):
    def _explode(self, final_state, ticker, save_path=None, html=True):
        raise OSError("disk full")

    monkeypatch.setattr(_FakeGraph, "save_reports", _explode)
    result = run_backtest(["NVDA"], ["2026-01-05", "2026-01-12"], _config(tmp_path))

    assert result.cells_run == 2
    assert [f[:2] for f in result.failures] == [("NVDA", "2026-01-05"), ("NVDA", "2026-01-12")]
    assert "리포트 저장 실패" in result.failures[0][2]


# --- reading the result ------------------------------------------------------

def _log_with(tmp_path, rows):
    log = TradingMemoryLog({"memory_log_path": str(tmp_path / "m.md")})
    for ticker, date, decision, outcome in rows:
        log.store_decision(ticker, date, decision)
        if outcome is not None:
            log.update_with_outcome(ticker, date, outcome[0], outcome[1], 5, "note", "2026-02-01")
    return tmp_path / "m.md"


@pytest.mark.unit
def test_summary_scores_resolved_cells_and_keeps_pending_out_of_the_average(tmp_path):
    log = _log_with(tmp_path, [
        ("NVDA", "2026-01-05", "Rating: Buy\n\nx", (0.10, 0.04)),
        ("NVDA", "2026-01-12", "Rating: Buy\n\nx", (-0.02, -0.02)),
        ("AAPL", "2026-01-05", "Rating: Sell\n\nx", None),
    ])

    summary = summarize(log)

    assert summary.resolved == 2 and summary.pending == 1
    buys = summary.by_rating["Buy"]
    assert buys.count == 2 and buys.hit_rate == 0.5 and round(buys.mean_alpha, 4) == 0.01
    assert "Sell" not in summary.by_rating  # unsettled: nothing to score yet


@pytest.mark.unit
def test_summary_states_what_it_cannot_prove(tmp_path):
    text = summarize(_log_with(tmp_path, [("NVDA", "2026-01-05", DECISION, (0.1, 0.05))])).render()
    assert "not archived" in text
    assert "one" in text.lower() and "sampl" in text.lower()


@pytest.mark.unit
def test_the_analyst_set_under_test_is_the_one_that_runs(tmp_path):
    """A backtest of a two-analyst setup must not silently run four."""
    run_backtest(["NVDA"], ["2026-01-05"], _config(tmp_path), selected_analysts=["market", "news"])
    assert _FakeGraph.instances[-1].analysts == ["market", "news"]


@pytest.mark.unit
def test_sweeps_started_in_the_same_second_get_their_own_runs(tmp_path, monkeypatch):
    import tradingagents.backtest as backtest

    class _Frozen(backtest.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 1, 20, 9, 30, 0)

    monkeypatch.setattr(backtest, "datetime", _Frozen)
    first = run_backtest(["NVDA"], ["2026-01-05"], _config(tmp_path))
    second = run_backtest(["NVDA"], ["2026-01-05"], _config(tmp_path))

    assert first.run_id == "20260120_093000" and second.run_id == "20260120_093000_2"
    assert first.cells_run == second.cells_run == 1


@pytest.mark.unit
def test_a_run_id_cannot_escape_the_results_directory(tmp_path):
    """run_id becomes a path segment, so it is validated like a ticker is."""
    with pytest.raises(ValueError):
        run_backtest(["NVDA"], ["2026-01-05"], _config(tmp_path), run_id="../../escaped")
    with pytest.raises(ValueError):
        run_backtest(["NVDA"], ["2026-01-05"], _config(tmp_path), run_id="/etc/cron.d/x")


@pytest.mark.unit
def test_a_failed_settlement_does_not_lose_the_remaining_tickers(tmp_path, monkeypatch):
    """Settlement reflects with an LLM, so it can fail; the sweep still returns
    its result and every other ticker still gets settled."""
    settled = []

    def _settle(self, ticker):
        if ticker == "NVDA":
            raise RuntimeError("reflector timed out")
        settled.append(ticker)
        return Settlement()

    monkeypatch.setattr(_FakeGraph, "settle_pending", _settle, raising=False)
    result = run_backtest(["NVDA", "AAPL"], ["2026-01-05"], _config(tmp_path))

    assert result.cells_run == 2
    assert settled == ["AAPL"]
    assert result.settlement_failures == [("NVDA", "reflector timed out")]


@pytest.mark.unit
@pytest.mark.parametrize("failure", ["prices", "reflection"])
def test_handled_settlement_failures_reach_the_backtest_result(tmp_path, monkeypatch, failure):
    from types import SimpleNamespace

    from tradingagents.memory import settlement

    def returns(ticker, *args, **kwargs):
        if ticker == "AAPL":
            return None, None, None, None  # an incomplete window is not a failure
        if failure == "prices":
            raise RuntimeError("vendor unavailable")
        return 0.1, 0.02, 5, "2026-02-01"

    def reflect(**kwargs):
        raise RuntimeError("reflector timed out")

    def settle(self, ticker):
        self.settled.append(ticker)
        return settlement.settle_pending(
            ticker, self.memory_log, SimpleNamespace(reflect_on_final_decision=reflect), self.config,
        )

    monkeypatch.setattr(settlement, "fetch_returns", returns)
    monkeypatch.setattr(_FakeGraph, "settle_pending", settle)
    result = run_backtest(
        ["NVDA", "AAPL"], ["2026-01-05", "2026-01-12"], _config(tmp_path),
    )

    reason = ("prices unavailable: vendor unavailable" if failure == "prices"
              else "reflection failed: reflector timed out")
    assert result.settlement_failures == [
        ("NVDA", f"2026-01-05: {reason}"),
        ("NVDA", f"2026-01-12: {reason}"),
    ]
    assert _FakeGraph.instances[-1].settled == ["NVDA", "AAPL"]
    assert result.cells_run == 4 and not result.failures
    assert len(_FakeGraph.instances[-1].memory_log.get_pending_entries()) == 4


@pytest.mark.unit
def test_pending_note_appears_only_when_something_is_pending(tmp_path):
    settled = [("NVDA", "2026-01-05", DECISION, (0.1, 0.05))]
    assert "Pending" not in summarize(_log_with(tmp_path, settled)).render()
    assert "Pending" in summarize(_log_with(tmp_path, settled + [("AAPL", "2026-01-05", DECISION, None)])).render()


# --- scoring reads the direction the rating claimed ---------------------------

def _scored(tmp_path, rows):
    log = _log_with(tmp_path, rows)
    return summarize(log).by_rating


@pytest.mark.unit
def test_a_bearish_call_that_fell_counts_as_right(tmp_path):
    """Alpha below the benchmark is the outcome a Sell predicted; scoring it as
    a miss reported the system as wrong exactly when it was right."""
    scores = _scored(tmp_path, [
        ("NVDA", "2026-01-05", "**Rating**: Sell\n\nx", (-0.08, -0.05)),
        ("AAPL", "2026-01-05", "**Rating**: Underweight\n\nx", (-0.03, -0.02)),
    ])
    assert scores["Sell"].hit_rate == 1.0
    assert scores["Underweight"].hit_rate == 1.0


@pytest.mark.unit
def test_a_bearish_call_that_rose_counts_as_wrong(tmp_path):
    scores = _scored(tmp_path, [("NVDA", "2026-01-05", "**Rating**: Sell\n\nx", (0.08, 0.05))])
    assert scores["Sell"].hit_rate == 0.0


@pytest.mark.unit
def test_a_bullish_call_is_scored_the_same_way_as_before(tmp_path):
    scores = _scored(tmp_path, [
        ("NVDA", "2026-01-05", "**Rating**: Buy\n\nx", (0.10, 0.04)),
        ("AAPL", "2026-01-05", "**Rating**: Buy\n\nx", (-0.02, -0.02)),
    ])
    assert scores["Buy"].hit_rate == 0.5


@pytest.mark.unit
def test_hold_claims_no_direction_so_it_gets_no_hit_rate(tmp_path):
    scores = _scored(tmp_path, [("NVDA", "2026-01-05", "**Rating**: Hold\n\nx", (0.01, 0.005))])
    assert scores["Hold"].hit_rate is None
    assert scores["Hold"].mean_alpha == 0.005


@pytest.mark.unit
def test_the_report_names_the_window_the_scores_cover(tmp_path):
    text = summarize(_log_with(tmp_path, [
        ("NVDA", "2026-01-05", "**Rating**: Buy\n\nx", (0.1, 0.05))])).render()
    assert "5" in text and "day" in text.lower()
    assert "Hold" not in text or "no direction" in text.lower()


@pytest.mark.unit
def test_the_window_reported_is_the_one_the_outcomes_used(tmp_path):
    """The log records the window each outcome was measured over; the summary
    must not claim a different one."""
    log = TradingMemoryLog({"memory_log_path": str(tmp_path / "m.md")})
    log.store_decision("NVDA", "2026-01-05", "**Rating**: Buy\n\nx")
    log.update_with_outcome("NVDA", "2026-01-05", 0.1, 0.04, 21, "note", "2026-02-01")

    assert "21 trading days" in summarize(tmp_path / "m.md").render()


@pytest.mark.unit
def test_a_backtest_result_is_summarized_directly(tmp_path):
    """The result names its own log, so a caller never builds the log to score it."""
    from tradingagents.backtest import BacktestResult

    path = _log_with(tmp_path, [("NVDA", "2026-01-05", "Rating: Buy\n\nx", (0.10, 0.04))])

    assert summarize(BacktestResult(run_id="r", log_path=path)).resolved == 1


@pytest.mark.unit
def test_a_log_path_that_does_not_exist_is_an_error_not_an_empty_summary(tmp_path):
    missing = tmp_path / "no-such-dir" / "m.md"

    with pytest.raises(FileNotFoundError):
        summarize(missing)
    assert not missing.parent.exists()


@pytest.mark.unit
def test_a_result_whose_cells_all_failed_summarizes_as_empty(tmp_path):
    from tradingagents.backtest import BacktestResult

    result = BacktestResult(run_id="r", log_path=tmp_path / "never-written.md")

    assert summarize(result).resolved == 0


@pytest.mark.unit
def test_progress_is_reported_before_each_cell(tmp_path):
    seen = []

    run_backtest(["NVDA", "AAPL"], ["2026-01-05", "2026-01-12"], _config(tmp_path),
                 progress=lambda done, total, ticker, date: seen.append((done, total, ticker, date)))

    assert seen == [(1, 4, "NVDA", "2026-01-05"), (2, 4, "NVDA", "2026-01-12"),
                    (3, 4, "AAPL", "2026-01-05"), (4, 4, "AAPL", "2026-01-12")]


@pytest.mark.unit
def test_a_resumed_sweep_reports_only_the_cells_it_runs(tmp_path):
    first = run_backtest(["NVDA"], ["2026-01-05"], _config(tmp_path))
    seen = []

    run_backtest(["NVDA"], ["2026-01-05", "2026-01-12"], _config(tmp_path), run_id=first.run_id,
                 progress=lambda done, total, ticker, date: seen.append((done, total, date)))

    assert seen == [(1, 1, "2026-01-12")]


@pytest.mark.unit
def test_a_ticker_or_date_given_twice_runs_and_settles_once(tmp_path):
    run_backtest(["NVDA", "NVDA"], ["2026-01-05", "2026-01-05"], _config(tmp_path))
    graph = _FakeGraph.instances[-1]
    assert graph.calls == [("NVDA", "2026-01-05")]
    assert graph.settled == ["NVDA"]


# --- pairing settled entries with the agent ratings of their report (#223) ----

def _report(results_dir, report_id, trade_date, agent_files):
    """``results_dir/reports/<report_id>/`` 에 분석일 헤더와 에이전트 섹션 파일을 만든다."""
    base = results_dir / "reports" / report_id
    base.mkdir(parents=True)
    header = ["# 분석 보고서", "- 등급: 매수"] + ([f"- 분석일: {trade_date}"] if trade_date else [])
    (base / "complete_report.md").write_text("\n".join(header) + "\n", encoding="utf-8")
    for relative, text in agent_files.items():
        (base / relative).parent.mkdir(parents=True, exist_ok=True)
        (base / relative).write_text(text, encoding="utf-8")


def _settled(tmp_path, rows):
    log = _log_with(tmp_path, [(t, d, DECISION, (0.05, 0.01)) for t, d in rows])
    return TradingMemoryLog({"memory_log_path": str(log)}).load_entries()


@pytest.mark.unit
def test_a_settled_entry_gets_the_agent_ratings_of_its_report(tmp_path):
    entries = _settled(tmp_path, [("005930", "2026-11-03")])
    _report(tmp_path, "005930_20261103_150000", "2026-11-03", {
        "1_analysts/market.md": "## 시장\n- 등급: 매수\n",
        "1_analysts/news.md": "## 뉴스\n- 등급: 비중 축소\n",
    })

    pairs = pair_agent_ratings(entries, tmp_path)

    assert [(e["ticker"], e["date"], r) for e, r in pairs.paired] == [
        ("005930", "2026-11-03", {"market": "Buy", "news": "Underweight"}),
    ]
    assert pairs.unmatched == 0


@pytest.mark.unit
def test_the_newest_report_of_the_same_ticker_and_date_is_used(tmp_path):
    entries = _settled(tmp_path, [("005930", "2026-11-03")])
    _report(tmp_path, "005930_20261103_150000", "2026-11-03", {"1_analysts/market.md": "- 등급: 매도\n"})
    _report(tmp_path, "005930_20261104_090000", "2026-11-03", {"1_analysts/market.md": "- 등급: 매수\n"})

    [(_, ratings)] = pair_agent_ratings(entries, tmp_path).paired

    assert ratings == {"market": "Buy"}


@pytest.mark.unit
def test_an_entry_without_a_report_is_counted_as_unmatched(tmp_path):
    entries = _settled(tmp_path, [("005930", "2026-11-03"), ("000660", "2026-11-03")])
    _report(tmp_path, "005930_20261103_150000", "2026-11-03", {})
    # 분석일 헤더가 없는 리포트는 어느 항목의 것인지 알 수 없어 짝이 되지 않는다.
    _report(tmp_path, "000660_20261103_150000", None, {"1_analysts/market.md": "- 등급: 매수\n"})

    pairs = pair_agent_ratings(entries, tmp_path)

    assert [e["ticker"] for e, _ in pairs.paired] == ["005930"]
    assert pairs.unmatched == 1


@pytest.mark.unit
def test_an_agent_whose_rating_cannot_be_read_is_left_out(tmp_path):
    entries = _settled(tmp_path, [("005930", "2026-11-03")])
    _report(tmp_path, "005930_20261103_150000", "2026-11-03", {
        "1_analysts/market.md": "- 등급: 매수\n",
        "1_analysts/news.md": "등급을 적지 않은 글\n",
    })

    [(_, ratings)] = pair_agent_ratings(entries, tmp_path).paired

    assert ratings == {"market": "Buy"}


@pytest.mark.unit
def test_pending_entries_are_not_paired_or_counted(tmp_path):
    log = _log_with(tmp_path, [("005930", "2026-11-03", DECISION, None)])
    entries = TradingMemoryLog({"memory_log_path": str(log)}).load_entries()
    _report(tmp_path, "005930_20261103_150000", "2026-11-03", {"1_analysts/market.md": "- 등급: 매수\n"})

    pairs = pair_agent_ratings(entries, tmp_path)

    assert pairs.paired == [] and pairs.unmatched == 0


@pytest.mark.unit
def test_no_reports_directory_means_every_settled_entry_is_unmatched(tmp_path):
    entries = _settled(tmp_path, [("005930", "2026-11-03")])

    pairs = pair_agent_ratings(entries, tmp_path / "nowhere")

    assert pairs.paired == [] and pairs.unmatched == 1


# --- scoring each agent's ratings (#224) --------------------------------------

def _pairs(rows):
    """(alpha, {에이전트: 등급}) 목록 → 정산된 항목과 짝지어진 결과."""
    return AgentRatingPairs(
        paired=[({"pending": False, "alpha": f"{alpha:+.1%}"}, ratings) for alpha, ratings in rows],
        unmatched=0,
    )


@pytest.mark.unit
def test_each_agent_is_scored_on_its_own_rating(tmp_path):
    scores = score_agent_ratings(_pairs([
        (0.04, {"market": "Buy", "news": "Sell"}),
        (-0.02, {"market": "Buy", "news": "Sell"}),
    ]))

    assert scores["market"]["Buy"].count == 2
    assert scores["market"]["Buy"].hit_rate == pytest.approx(0.5)
    assert scores["market"]["Buy"].mean_alpha == pytest.approx(0.01)
    assert scores["news"]["Sell"].hit_rate == pytest.approx(0.5)


@pytest.mark.unit
def test_agent_scoring_uses_the_same_direction_rule_as_the_final_rating(tmp_path):
    scores = score_agent_ratings(_pairs([
        (-0.03, {"bear": "Underweight", "bull": "Overweight", "neutral": "Hold"}),
    ]))

    assert scores["bear"]["Underweight"].hit_rate == 1.0   # 내려간 것을 맞힘
    assert scores["bull"]["Overweight"].hit_rate == 0.0
    assert scores["neutral"]["Hold"].hit_rate is None       # 방향을 주장하지 않음
    assert scores["neutral"]["Hold"].mean_alpha == pytest.approx(-0.03)


@pytest.mark.unit
def test_an_agent_left_out_of_an_entry_is_not_scored_for_it(tmp_path):
    scores = score_agent_ratings(_pairs([
        (0.04, {"market": "Buy"}),
        (0.02, {"market": "Buy", "news": "Buy"}),
    ]))

    assert scores["market"]["Buy"].count == 2
    assert scores["news"]["Buy"].count == 1


@pytest.mark.unit
def test_agents_and_ratings_come_in_a_fixed_order(tmp_path):
    scores = score_agent_ratings(_pairs([
        (0.01, {"portfolio_manager": "Sell", "market": "Hold"}),
        (0.01, {"portfolio_manager": "Buy", "market": "Buy"}),
    ]))

    # 에이전트는 리포트 순서(AGENT_REPORT_FILES), 등급은 매수 → 매도 순서.
    assert list(scores) == ["market", "portfolio_manager"]
    assert list(scores["portfolio_manager"]) == ["Buy", "Sell"]


@pytest.mark.unit
def test_no_pairs_means_no_scores(tmp_path):
    assert score_agent_ratings(AgentRatingPairs(paired=[], unmatched=3)) == {}


# --- the agent table in the backtest summary (#225) ---------------------------

def _summary_with_agents(by_agent, paired=0, unmatched=0):
    from tradingagents.backtest import BacktestSummary

    return BacktestSummary(resolved=paired, pending=0, by_rating={}, holding="5 trading days",
                           by_agent=by_agent, agent_paired=paired, agent_unmatched=unmatched)


def _score_of(count, hit_rate, mean_alpha):
    from tradingagents.backtest import RatingScore

    return RatingScore(count=count, hit_rate=hit_rate, mean_alpha=mean_alpha)


@pytest.mark.unit
def test_the_agent_table_names_agents_and_ratings_in_korean(tmp_path):
    text = _summary_with_agents({
        "market": {"Underweight": _score_of(43, 0.44, -0.003)},
        "research_manager": {"Hold": _score_of(12, None, 0.001)},
    }, paired=55, unmatched=1).render()

    assert "리포트와 짝지은 정산 항목 55건 · 짝 없음 1건" in text
    assert "- 시장 분석가\n  - 비중 축소: n=43, 적중 44%, 평균 알파 -0.30%" in text
    assert "- 리서치 매니저\n  - 보유: n=12, 방향 없음, 평균 알파 +0.10%" in text


@pytest.mark.unit
def test_a_cell_below_the_sample_floor_shows_too_few_instead_of_figures(tmp_path):
    from tradingagents.backtest import MIN_AGENT_SAMPLES

    text = _summary_with_agents({
        "bull": {"Buy": _score_of(MIN_AGENT_SAMPLES - 1, 1.0, 0.05),
                 "Sell": _score_of(MIN_AGENT_SAMPLES, 0.5, 0.0)},
    }, paired=MIN_AGENT_SAMPLES * 2).render()

    assert f"  - 매수: n={MIN_AGENT_SAMPLES - 1}, 표본 부족" in text
    assert f"  - 매도: n={MIN_AGENT_SAMPLES}, 적중 50%" in text
    assert "+5.00%" not in text   # 표본 부족 칸의 숫자는 내지 않는다


@pytest.mark.unit
def test_unmatched_entries_are_shown_even_with_nothing_to_score(tmp_path):
    text = _summary_with_agents({}, paired=0, unmatched=4).render()

    assert "짝 없음 4건" in text
    assert "채점할 분석가 등급이 없습니다" in text


@pytest.mark.unit
def test_no_settled_entries_means_no_agent_table(tmp_path):
    assert "분석가별" not in _summary_with_agents({}).render()


@pytest.mark.unit
def test_a_sweep_is_summarized_with_the_agent_ratings_of_its_own_reports(tmp_path):
    """A sweep keeps its log and reports in one directory, so summarize finds both."""
    from tradingagents.backtest import BacktestResult

    path = _log_with(tmp_path, [
        ("005930", "2026-11-03", DECISION, (0.05, 0.01)),
        ("000660", "2026-11-03", DECISION, (0.05, 0.01)),
    ])
    _report(tmp_path, "005930_20261103_150000", "2026-11-03",
            {"1_analysts/market.md": "- 등급: 매수\n"})

    summary = summarize(BacktestResult(run_id="r", log_path=path))

    assert summary.by_agent["market"]["Buy"].count == 1
    assert (summary.agent_paired, summary.agent_unmatched) == (1, 1)


@pytest.mark.unit
def test_a_log_can_be_scored_against_reports_kept_elsewhere(tmp_path):
    path = _log_with(tmp_path, [("005930", "2026-11-03", DECISION, (0.05, 0.01))])
    _report(tmp_path / "results", "005930_20261103_150000", "2026-11-03",
            {"1_analysts/market.md": "- 등급: 매수\n"})

    assert summarize(path).agent_unmatched == 1
    assert summarize(path, results_dir=tmp_path / "results").agent_paired == 1


@pytest.mark.unit
def test_every_scored_agent_has_a_korean_name(tmp_path):
    from tradingagents.agent_ratings import AGENT_REPORT_FILES
    from tradingagents.backtest import _AGENT_NAMES

    assert set(_AGENT_NAMES) == set(AGENT_REPORT_FILES)


# --- the scores split by market regime (#232) ---------------------------------

def _regimes(mapping, calls=None):
    def regimes(dates):
        if calls is not None:
            calls.append(dates)
        return {date: mapping.get(date) for date in dates}
    return regimes


@pytest.mark.unit
def test_final_ratings_are_scored_within_each_regime(tmp_path):
    log = _log_with(tmp_path, [
        ("005930", "2026-01-05", "Rating: Buy\n\nx", (0.10, 0.04)),
        ("005930", "2026-01-12", "Rating: Buy\n\nx", (-0.02, -0.02)),
        ("005930", "2026-03-02", "Rating: Buy\n\nx", (-0.05, -0.03)),
        ("005930", "2026-04-06", "Rating: Buy\n\nx", (0.01, 0.01)),
    ])

    summary = summarize(log, regimes=_regimes({
        "2026-01-05": "above", "2026-01-12": "above", "2026-03-02": "below"}))

    above, below = summary.by_regime["above"], summary.by_regime["below"]
    assert above.count == 2 and above.by_rating["Buy"].hit_rate == 0.5
    assert below.count == 1 and below.by_rating["Buy"].hit_rate == 0.0
    assert summary.regime_unknown == 1          # 2026-04-06: 국면을 판정하지 못함
    assert summary.by_rating["Buy"].count == 4  # 전체 채점은 그대로


@pytest.mark.unit
def test_agent_ratings_are_scored_within_each_regime(tmp_path):
    log = _log_with(tmp_path, [
        ("005930", "2026-11-03", DECISION, (0.05, 0.01)),
        ("005930", "2026-11-10", DECISION, (0.05, -0.01)),
    ])
    _report(tmp_path, "005930_20261103_150000", "2026-11-03", {"1_analysts/market.md": "- 등급: 매수\n"})
    _report(tmp_path, "005930_20261110_150000", "2026-11-10", {"1_analysts/market.md": "- 등급: 매도\n"})

    summary = summarize(log, regimes=_regimes({"2026-11-03": "above", "2026-11-10": "below"}))

    assert list(summary.by_regime["above"].by_agent["market"]) == ["Buy"]
    assert summary.by_regime["below"].by_agent["market"]["Sell"].hit_rate == 1.0


@pytest.mark.unit
def test_only_settled_dates_are_looked_up(tmp_path):
    log = _log_with(tmp_path, [
        ("005930", "2026-01-05", DECISION, (0.10, 0.04)),
        ("005930", "2026-01-12", DECISION, None),
    ])
    calls = []

    summarize(log, regimes=_regimes({}, calls))

    assert calls == [["2026-01-05"]]


@pytest.mark.unit
def test_a_failed_regime_lookup_is_shown_and_the_rest_of_the_summary_stays(tmp_path):
    log = _log_with(tmp_path, [("005930", "2026-01-05", DECISION, (0.10, 0.04))])

    def regimes(dates):
        raise RuntimeError("KRX 로그인 실패")

    summary = summarize(log, regimes=regimes)
    text = summary.render()

    assert summary.by_rating["Buy"].count == 1
    assert "KOSPI 지수를 조회하지 못해 국면별로 나누지 못했습니다: KRX 로그인 실패" in text


@pytest.mark.unit
def test_the_regime_table_reads_in_korean_with_the_same_sample_floor(tmp_path):
    from tradingagents.backtest import MIN_AGENT_SAMPLES, BacktestSummary, RegimeScores

    summary = BacktestSummary(resolved=0, pending=0, by_rating={}, holding="5 trading days", by_regime={
        "above": RegimeScores(count=MIN_AGENT_SAMPLES, by_rating={"Buy": _score_of(MIN_AGENT_SAMPLES, 0.6, 0.012)},
                              by_agent={"market": {"Sell": _score_of(3, 1.0, -0.05)}}),
        "below": RegimeScores(count=2, by_rating={"Buy": _score_of(2, 0.0, -0.03)}, by_agent={}),
    }, regime_unknown=1)

    text = summary.render()

    assert "시장 국면별 적중률 — 분석일 KOSPI 종가가 200일선 위·아래" in text
    assert (f"- 200일선 위: 정산 {MIN_AGENT_SAMPLES}건\n  - 최종 등급\n"
            f"    - 매수: n={MIN_AGENT_SAMPLES}, 적중 60%, 평균 알파 +1.20%\n"
            "  - 시장 분석가\n    - 매도: n=3, 표본 부족") in text
    assert "- 200일선 아래: 정산 2건\n  - 최종 등급\n    - 매수: n=2, 표본 부족" in text
    assert "- 판정 불가 (지수 데이터 부족): 정산 1건" in text


@pytest.mark.unit
def test_without_a_regime_lookup_there_is_no_regime_table(tmp_path):
    text = summarize(_log_with(tmp_path, [("005930", "2026-01-05", DECISION, (0.1, 0.05))])).render()
    assert "시장 국면" not in text
