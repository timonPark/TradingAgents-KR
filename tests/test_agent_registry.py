"""에이전트 레지스트리 (#254)."""

import pytest

from tradingagents.agent_registry import AGENTS, AGENTS_BY_NODE, TEAMS, report_file


@pytest.mark.unit
def test_keys_and_nodes_are_unique():
    agents = [a for team in TEAMS for a in team.agents]
    assert len({a.key for a in agents}) == len(agents) == len(AGENTS)
    assert len({a.node for a in agents}) == len(agents) == len(AGENTS_BY_NODE)


@pytest.mark.unit
def test_report_file_joins_team_folder_and_agent_file():
    assert report_file("market") == "1_analysts/market.md"
    assert report_file("portfolio_manager") == "5_portfolio/decision.md"
    with pytest.raises(KeyError):
        report_file("nobody")


@pytest.mark.unit
def test_progress_labels_match_report_and_cli_names():
    # 진행 라벨·CLI·리포트가 같은 표시명을 쓴다 (이전엔 진행 라벨만 "공격적 리스크").
    import cli.display as display
    from tradingagents.graph.trading_graph import _NODE_LABELS
    from tradingagents.reporting import _SECTIONS

    report_names = {name for _h, _f, agents in _SECTIONS for name, _file, _path in agents}
    assert set(_NODE_LABELS.values()) == report_names
    assert _NODE_LABELS == display._AGENT_DISPLAY_NAMES
    assert _NODE_LABELS["Aggressive Analyst"] == "공격적 분석가"


@pytest.mark.unit
def test_every_graph_agent_node_is_registered():
    # 그래프가 만드는 에이전트 노드는 모두 레지스트리에 있어야 진행 화면에 보인다.
    from tradingagents.graph.analyst_execution import ANALYST_NODE_SPECS

    for spec in ANALYST_NODE_SPECS.values():
        assert AGENTS_BY_NODE[spec.agent_node].report_path == (spec.report_key,)


@pytest.mark.unit
def test_graph_nodes_added_in_setup_are_registered():
    # setup.py 가 add_node 하는 에이전트 노드 이름에 오타가 나면 진행 라벨·본문이 조용히 빠진다.
    import re
    from pathlib import Path

    import tradingagents.graph.setup as setup

    literal = set(re.findall(r'workflow\.add_node\("([^"]+)"', Path(setup.__file__).read_text(encoding="utf-8")))
    literal.discard("Memory Log")  # 사용자에게 보이지 않는 내부 노드
    assert literal and literal <= set(AGENTS_BY_NODE)


@pytest.mark.unit
def test_complete_report_prints_sections_and_agents_in_report_order():
    import io

    from rich.console import Console

    import cli.display as display

    state = {
        "market_report": "M", "news_report": "N",
        "investment_debate_state": {"bull_history": "BU", "bear_history": "BE"},
        "investment_plan": "IP", "trader_investment_plan": "TP",
        "risk_debate_state": {"aggressive_history": "AG", "conservative_history": "CO", "neutral_history": "NE"},
        "final_trade_decision": "FD",
    }
    buf = io.StringIO()
    original, display.console = display.console, Console(file=buf, width=100, color_system=None)
    try:
        display.display_complete_report(state)
    finally:
        display.console = original
    out = buf.getvalue()
    order = ["I. 분석가 팀 보고서", "시장 분석가", "뉴스 분석가", "II. 리서치 팀 결정", "강세 리서처", "약세 리서처",
             "리서치 매니저", "III. 트레이딩 팀 계획", "트레이더", "IV. 리스크 관리 팀 결정", "공격적 분석가",
             "보수적 분석가", "중립적 분석가", "V. 포트폴리오 매니저 결정", "포트폴리오 매니저"]
    positions = [out.index(text) for text in order]
    assert positions == sorted(positions)
    assert "감성 분석가" not in out and "재무 분석가" not in out   # 빈 섹션은 건너뛴다
