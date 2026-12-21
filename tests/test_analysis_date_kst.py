"""The analysis date's "today" is the KST day in the CLI, the graph and the backtest,
whatever the system time zone (#292)."""

import datetime
import time

import pytest

import tradingagents.dataflows.date_window as dw
from cli import prompts, selections
from tradingagents.backtest import iter_grid
from tradingagents.graph.trading_graph import TradingAgentsGraph

# UTC 15:30 on 2026-12-20 is 00:30 on 2026-12-21 in KST.
_NOW_UTC = datetime.datetime(2026, 12, 20, 15, 30, tzinfo=datetime.UTC)
KST_TODAY, KST_TOMORROW = "2026-12-21", "2026-12-22"


class _FrozenDatetime(datetime.datetime):
    @classmethod
    def now(cls, tz=None):
        moment = _NOW_UTC if tz is None else _NOW_UTC.astimezone(tz)
        return moment.replace(tzinfo=None) if tz is None else moment


class _FrozenDate(datetime.date):
    @classmethod
    def today(cls):
        return _NOW_UTC.date()


@pytest.fixture
def utc_system_after_kst_midnight(monkeypatch):
    """System TZ is UTC and every clock read answers UTC 15:30 (KST 00:30 next day)."""
    monkeypatch.setenv("TZ", "UTC")
    time.tzset()
    monkeypatch.setattr(datetime, "datetime", _FrozenDatetime)
    monkeypatch.setattr(datetime, "date", _FrozenDate)
    monkeypatch.setattr(dw, "datetime", _FrozenDatetime)
    yield
    monkeypatch.undo()
    time.tzset()


@pytest.mark.unit
def test_the_cli_takes_kst_today_and_refuses_kst_tomorrow(utc_system_after_kst_midnight):
    assert prompts.parse_analysis_date(KST_TODAY) == KST_TODAY
    with pytest.raises(ValueError, match="future"):
        prompts.parse_analysis_date(KST_TOMORROW)


@pytest.mark.unit
def test_the_cli_date_question_defaults_to_kst_today(utc_system_after_kst_midnight, monkeypatch):
    defaults = []

    def answer_default(text, default=None, **kwargs):
        defaults.append(default)
        return default

    monkeypatch.setattr(selections.typer, "prompt", answer_default)
    assert selections.get_analysis_date() == KST_TODAY
    assert defaults == [KST_TODAY]


@pytest.mark.unit
def test_the_graph_and_the_cli_agree_on_kst_today(utc_system_after_kst_midnight):
    assert dw.validate_analysis_date(KST_TODAY) == KST_TODAY
    with pytest.raises(ValueError, match="future"):
        object.__new__(TradingAgentsGraph).propagate("005930", KST_TOMORROW)


@pytest.mark.unit
def test_the_cli_reads_loose_input_but_the_graph_only_the_canonical_form():
    assert prompts.parse_analysis_date("2026-9-3") == "2026-09-03"
    assert prompts.parse_analysis_date(" 2026-09-03 ") == "2026-09-03"
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        object.__new__(TradingAgentsGraph).propagate("005930", "2026-9-3")


@pytest.mark.unit
def test_a_backtest_grid_shares_the_format_rule_but_not_the_future_refusal(monkeypatch):
    import tradingagents.backtest as bt

    monkeypatch.setattr(bt, "get_current_date", lambda: "2026-01-12")
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        iter_grid("2026-01-05", "2026-1-20")
    # A future end date is clamped to today, not refused.
    assert iter_grid("2026-01-05", "2099-01-01", every_n_days=7) == ["2026-01-05", "2026-01-12"]
