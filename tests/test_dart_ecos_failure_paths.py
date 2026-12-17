"""DART·ECOS 수집 실패가 분석가 사전조회까지 어떤 문구로 오는지 (#264).

vendor 는 실패를 예외로 올리고, 라우터가 문구로 바꾸며, 분석가 사전조회(``safe_invoke``)는
멈추지 않는다. 경로: 사전조회 → 툴 → ``route_to_vendor`` → vendor.
"""

from unittest.mock import MagicMock, patch

import pytest

from tradingagents.agents.analysts.prefetch import PREFETCH_FAILED, safe_invoke
from tradingagents.agents.tools import (
    get_balance_sheet,
    get_macro_indicators,
    get_recent_disclosures,
)
from tradingagents.dataflows.vendors import dart

_MACRO = {"indicator": "base_rate", "curr_date": "2026-11-04", "trade_date": "2026-11-04"}


@pytest.fixture(autouse=True)
def _fresh_dart():
    dart._reset_for_tests()
    yield
    dart._reset_for_tests()


@pytest.mark.unit
def test_ecos_without_key_reaches_the_analyst_as_data_unavailable(monkeypatch):
    monkeypatch.delenv("ECOS_API_KEY", raising=False)
    text = safe_invoke(get_macro_indicators, _MACRO)
    assert text.startswith("DATA_UNAVAILABLE"), text
    assert "ECOS_API_KEY" in text


@pytest.mark.unit
def test_ecos_call_failure_reaches_the_analyst_as_data_unavailable(monkeypatch):
    monkeypatch.setenv("ECOS_API_KEY", "test-key")
    with patch("tradingagents.dataflows.vendors.ecos.get_scrubbed", side_effect=ConnectionError("boom")):
        text = safe_invoke(get_macro_indicators, _MACRO)
    assert text.startswith("DATA_UNAVAILABLE"), text
    assert "ECOS 조회 실패" in text and "boom" in text


@pytest.mark.unit
def test_dart_without_key_reaches_the_analyst_as_prefetch_failed(monkeypatch):
    # 재무(필수 카테고리)는 라우터가 키 없음을 그대로 올리고, 사전조회가 실패 문구로 바꾼다.
    monkeypatch.delenv("DART_API_KEY", raising=False)
    text = safe_invoke(get_balance_sheet, {"ticker": "005930", "curr_date": "2026-11-04",
                                           "trade_date": "2026-11-04"})
    assert text.startswith(PREFETCH_FAILED), text
    assert "VendorNotConfiguredError" in text and "DART_API_KEY" in text


@pytest.mark.unit
def test_dart_call_failure_reaches_the_analyst_as_data_unavailable(monkeypatch):
    monkeypatch.setenv("DART_API_KEY", "test-key")
    broken = MagicMock()
    broken.list.side_effect = OSError("boom")
    with patch.object(dart, "_resolve_opendartreader_class", return_value=lambda _k: broken):
        text = safe_invoke(get_recent_disclosures, {"ticker": "005930", "trade_date": "2026-11-04"})
    assert text.startswith("DATA_UNAVAILABLE"), text
    assert "공시 목록 조회 실패" in text and "boom" in text


@pytest.mark.unit
def test_dart_empty_result_is_still_normal_text(monkeypatch):
    # 정상적으로 비어 있는 결과는 실패가 아니다.
    monkeypatch.setenv("DART_API_KEY", "test-key")
    empty = MagicMock()
    empty.list.return_value = None
    with patch.object(dart, "_resolve_opendartreader_class", return_value=lambda _k: empty):
        text = safe_invoke(get_recent_disclosures, {"ticker": "005930", "trade_date": "2026-11-04"})
    assert text == "최근 30일간 공시가 없습니다."
