"""사전조회 분석가 공통 틀 (#253)."""

import pytest

from tradingagents.agents.analysts.prefetch import (
    PREFETCH_FAILED,
    build_prefetched_prompt,
    prefetch_failed,
    safe_invoke,
)


class _Tool:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.payload = result, error, None

    def invoke(self, payload):
        self.payload = payload
        if self.error:
            raise self.error
        return self.result


@pytest.mark.unit
def test_failure_text_format_is_unchanged():
    # 모델 프롬프트와 charts 가 이 형식을 읽는다.
    assert prefetch_failed(KeyError("x")) == "[prefetch failed: KeyError: 'x']"
    assert prefetch_failed(KeyError("x")).startswith(PREFETCH_FAILED)


@pytest.mark.unit
def test_safe_invoke_returns_the_tool_result():
    tool = _Tool(result="표")
    assert safe_invoke(tool, {"ticker": "005930"}) == "표"
    assert tool.payload == {"ticker": "005930"}


@pytest.mark.unit
def test_safe_invoke_turns_a_failure_into_text():
    assert safe_invoke(_Tool(error=ConnectionError("boom")), {}) == "[prefetch failed: ConnectionError: boom]"


@pytest.mark.unit
def test_prompt_injects_date_context_instructions_and_block():
    prompt = build_prefetched_prompt("지시", "2026-11-05", "종목 005930", "## 블록")
    system = prompt.format_messages(messages=[])[0].content
    assert "오늘 날짜는 2026-11-05 입니다" in system
    assert system.index("종목 005930") < system.index("지시") < system.index("## 블록")
    assert "툴을 호출하지 마세요" in system


_HEADER = (
    "당신은 다른 분석가들과 협업하는 AI 어시스턴트입니다."
    " 필요한 데이터는 이미 아래에 사전 조회되어 있으므로 툴을 호출하지 마세요."
    " 사전 조회된 데이터가 뒷받침하는 내용만 보고하고 — 거래 결정은 다른 에이전트의 몫입니다."
    " 오늘 날짜는 D 입니다; 모든 분석에서 이 날짜를 '현재' 로 간주하세요. C\n"
    "S\n\n"
    "B"
)


@pytest.mark.unit
def test_shared_header_is_pinned():
    # 세 분석가가 모델에 보내는 머리말. 글자 하나라도 바뀌면 프롬프트가 바뀐 것이다 (#253).
    assert build_prefetched_prompt("S", "D", "C", "B").format_messages(messages=[])[0].content == _HEADER


@pytest.mark.unit
@pytest.mark.parametrize(("module", "factory", "default"), [
    ("market_analyst", "create_market_analyst", "_prefetch_market_data"),
    ("news_analyst", "create_news_analyst", "_prefetch_news_data"),
    ("fundamentals_analyst", "create_fundamentals_analyst", "_prefetch_fundamentals_data"),
])
def test_analyst_uses_its_own_prefetch_by_default(module, factory, default):
    # prefetch 인자를 주지 않으면 분석가 자신의 사전조회를 쓴다.
    import importlib
    from unittest.mock import MagicMock, patch

    mod = importlib.import_module(f"tradingagents.agents.analysts.{module}")
    with patch.object(mod, default, side_effect=RuntimeError("default prefetch")) as fetched, \
            pytest.raises(RuntimeError, match="default prefetch"):
        getattr(mod, factory)(MagicMock())(
            {"company_of_interest": "005930", "trade_date": "2026-11-05", "messages": []})
    assert fetched.call_args.args == ("005930", "2026-11-05")
