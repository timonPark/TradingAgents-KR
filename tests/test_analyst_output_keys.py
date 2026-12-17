"""분석가 출력 키는 spec 한 곳에서 선언하고, AgentState·분석가 반환값과 어긋나면 실패한다 (#255).

#151: 분석가가 차트 데이터를 돌려줘도 spec 에 등록하지 않으면 서브그래프 output_schema 에
빠져 최종 상태에서 사라졌다. 아래 테스트가 그런 누락을 실행 전에 잡는다.
"""

from collections import defaultdict
from unittest.mock import patch

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from tradingagents.agents import (
    create_fundamentals_analyst,
    create_market_analyst,
    create_news_analyst,
    create_sentiment_analyst,
)
from tradingagents.agents.analysts import sentiment_analyst
from tradingagents.agents.state import AgentState
from tradingagents.graph.analyst_execution import ANALYST_NODE_SPECS
from tradingagents.graph.setup import _analyst_graph


def _run_analyst(key):
    """가짜 LLM·가짜 사전조회로 분석가 노드를 한 번 돌려 반환값을 얻는다."""
    llm = FakeListChatModel(responses=["리포트"])
    state = {"company_of_interest": "005930", "trade_date": "2026-11-05", "messages": []}
    prefetch = lambda ticker, trade_date: defaultdict(str)  # noqa: E731
    factories = {
        "market": lambda: create_market_analyst(llm, prefetch=prefetch),
        "news": lambda: create_news_analyst(llm, prefetch=prefetch),
        "fundamentals": lambda: create_fundamentals_analyst(llm, prefetch=prefetch),
        "social": lambda: create_sentiment_analyst(llm),
    }
    with patch.object(sentiment_analyst.get_news, "func", lambda *a, **k: "news"):
        return factories[key]()(state)


@pytest.mark.unit
@pytest.mark.parametrize("key", list(ANALYST_NODE_SPECS))
def test_spec_output_keys_are_agent_state_fields(key):
    missing = set(ANALYST_NODE_SPECS[key].output_keys) - set(AgentState.__annotations__)
    assert not missing, f"{key}: AgentState 에 없는 출력 키 {missing}"


@pytest.mark.unit
@pytest.mark.parametrize("key", list(ANALYST_NODE_SPECS))
def test_analyst_returns_exactly_its_spec_output_keys(key):
    returned = set(_run_analyst(key)) - {"messages"}
    declared = set(ANALYST_NODE_SPECS[key].output_keys)
    assert returned == declared, f"{key}: spec 에 없는 반환 키 {returned - declared}, 반환하지 않는 spec 키 {declared - returned}"


@pytest.mark.unit
def test_subgraph_fails_to_build_for_a_key_missing_from_agent_state():
    spec = ANALYST_NODE_SPECS["market"]
    with patch.object(type(spec), "output_keys", property(lambda self: ("not_in_state",))), \
            pytest.raises(KeyError, match="not_in_state"):
        _analyst_graph(spec, lambda state: {})
