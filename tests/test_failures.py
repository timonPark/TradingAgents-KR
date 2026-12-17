"""수집 실패 문구 판정 (#265)."""

import pytest

from tradingagents.dataflows.failures import failure_reason


@pytest.mark.unit
@pytest.mark.parametrize("text", [
    "[prefetch failed: ConnectionError: boom]",
    "DATA_UNAVAILABLE: no configured vendor could serve get_macro_indicators right now (x)",
    "NO_DATA_AVAILABLE: No usable market data for '005930' from any configured vendor.",
    "[KRX 수급 조회 실패: KRX: KeyError; 네이버 증권: HTTP 500 — 수급 데이터 없음]",
    "  \nDATA_UNAVAILABLE: 앞 공백도 실패",
])
def test_failure_texts_are_recognised(text):
    assert failure_reason(text) == text.strip().splitlines()[0][:160]


@pytest.mark.unit
@pytest.mark.parametrize("text", [
    None, "", "최근 30일간 공시가 없습니다.", "최근 수급 데이터가 없습니다.",
    "## 기준금리\n| 기간 | 값 |", "[2026-11-04] 제목이 대괄호로 시작하는 정상 글",
])
def test_normal_or_empty_text_is_not_a_failure(text):
    assert failure_reason(text) is None


@pytest.mark.unit
def test_reason_is_the_first_line_cut_to_160():
    text = "DATA_UNAVAILABLE: " + "가" * 300 + "\n둘째 줄"
    reason = failure_reason(text)
    assert len(reason) == 160 and "둘째 줄" not in reason
