"""The CLI runs an analysis through ``graph.run`` (#267).

``run`` builds the initial state, records the decision in the memory log and
clears the checkpoint like ``propagate`` does; that order is the graph's and is
tested on a real graph (``test_graph_end_to_end``). These tests cover what the
CLI itself shows and asks around the run.
"""

from __future__ import annotations

import pytest

import cli.run as cli_run
from tests.graph_doubles import CliRunMixin

# --- the CLI path ----------------------------------------------------------------

class _FakeGraph(CliRunMixin):
    """A graph whose ``run`` streams two steps, the second with a decision."""

    steps = (
        ([], {"messages": [], "market_report": "M"}),
        ([], {"messages": [], "final_trade_decision": "Rating: Buy\n\nBuy NVDA.", "final_rating": "Buy"}),
    )

    def __init__(self, resuming=None):
        self.resuming = resuming      # None: checkpointing off


class _NullLive:
    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _FakeBuffer:
    def __init__(self):
        self.messages = []
        self.tool_calls = []
        self.report_sections = {}
        self.agent_status = {}
        self.selected_analysts = []
        self._processed_message_ids = set()

    def init_for_analysis(self, selected_analysts):
        self.selected_analysts = [a.lower() for a in selected_analysts]

    def add_message(self, kind, content):
        self.messages.append((0.0, kind, content))

    def add_tool_call(self, name, args):
        self.tool_calls.append((0.0, name, args))

    def update_report_section(self, *a):
        pass

    def update_agent_status(self, agent, status):
        self.agent_status[agent] = status


def _run_cli(monkeypatch, tmp_path, fake):
    """Drive run_analysis against ``fake``; returns the message buffer."""
    import cli.main as m
    from cli.models import AnalystType

    buffer = _FakeBuffer()
    monkeypatch.setattr(cli_run, "TradingAgentsGraph", lambda *a, **k: fake.built(**k))
    monkeypatch.setattr(cli_run, "message_buffer", buffer)
    monkeypatch.setattr(cli_run, "create_layout", lambda: None)
    monkeypatch.setattr(cli_run, "update_display", lambda *a, **k: None)
    monkeypatch.setattr(cli_run, "Live", _NullLive)
    monkeypatch.setattr(cli_run, "get_user_selections", lambda flags=None: {
        "ticker": "NVDA", "analysis_date": "2026-01-10",
        "analysts": [AnalystType.MARKET], "asset_type": "stock",
    })
    monkeypatch.setattr(cli_run, "_build_run_config", lambda selections, checkpoint: {
        "data_cache_dir": str(tmp_path / "cache"), "results_dir": str(tmp_path / "results"),
    })
    monkeypatch.setattr(m.typer, "prompt", lambda *a, **k: "N")
    cli_run.run_analysis()
    return buffer


@pytest.mark.unit
# Task 9f (#85): CLI UI 한국어화. 하위 호환으로 영어/한국어 모두 수용.
@pytest.mark.parametrize("resuming, phrases", [
    (True, ("resuming", "저장된 run 을 이어서")),
    (False, ("starting fresh", "분석을 새로 시작")),
])
def test_the_cli_run_says_whether_it_resumed(tmp_path, monkeypatch, resuming, phrases):
    """The README promises the run view tells a resumed run from a fresh one."""
    buffer = _run_cli(monkeypatch, tmp_path, _FakeGraph(resuming=resuming))

    assert any(any(p in text.lower() if p.isascii() else p in text for p in phrases)
               for _, kind, text in buffer.messages if kind == "System")


@pytest.mark.unit
def test_a_run_without_checkpointing_says_nothing_about_resuming(tmp_path, monkeypatch):
    buffer = _run_cli(monkeypatch, tmp_path, _FakeGraph())

    assert not any(
        "resum" in text.lower() or "fresh" in text.lower()
        or "이어서" in text or "새로 시작" in text
        for _, _, text in buffer.messages
    )


@pytest.mark.unit
def test_the_cli_runs_without_saving_so_it_can_ask_first(tmp_path, monkeypatch):
    """#267: 저장은 분석 뒤 "보고서를 저장할까요?" 질문에서 한다 — 실행 입구는 저장하지 않는다."""
    fake = _FakeGraph()
    _run_cli(monkeypatch, tmp_path, fake)
    assert fake.run_kwargs["save"] is False
