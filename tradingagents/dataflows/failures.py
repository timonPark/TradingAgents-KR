"""수집 실패 문구 판정 (#265).

데이터 수집이 실패하면 분석가 입력에는 예외 대신 실패 문구가 들어간다. 만드는 쪽은 여럿이다:

- 분석가 사전조회: ``[prefetch failed: <예외>]`` (``agents/analysts/prefetch.py``)
- 라우터: ``DATA_UNAVAILABLE: …`` (vendor 가 응답 못 함), ``NO_DATA_AVAILABLE: …`` (쓸 데이터 없음)
- 투자자 수급: ``[KRX 수급 조회 실패: …]`` (KRX·네이버 둘 다 실패, ``vendors/pykrx.py``)

읽는 쪽(차트, 캐시)은 앞머리를 각자 알지 않고 ``failure_reason`` 하나로 판정한다.
정상적으로 비어 있는 결과("…없습니다")는 실패가 아니다.
"""

from __future__ import annotations

# 사전조회 실패 문구의 시작. 전체 형식: ``[prefetch failed: <예외 타입>: <메시지>]``
PREFETCH_FAILED = "[prefetch failed"

_FAILURE_MARKS = (PREFETCH_FAILED, "DATA_UNAVAILABLE", "NO_DATA_AVAILABLE", "[KRX 수급 조회 실패")

# 화면에 보일 사유의 최대 길이 (첫 줄만).
_REASON_MAX = 160


def failure_reason(text: str | None) -> str | None:
    """수집 실패 문구면 사유(첫 줄, 최대 160자), 아니면 ``None``."""
    stripped = (text or "").strip()
    if not stripped.startswith(_FAILURE_MARKS):
        return None
    return stripped.splitlines()[0][:_REASON_MAX]
