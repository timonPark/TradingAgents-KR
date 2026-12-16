"""사전조회 분석가 공통 틀 (#253, ADR-0002).

market·news·fundamentals 분석가가 같은 순서로 쓰는 부분을 모았다:

- 사전조회 도구 호출이 실패하면 예외 대신 실패 문구를 돌려준다 (분석가 중단 방지).
- 사전조회 블록을 주입하는 공통 system 머리말로 프롬프트를 만든다.

실패 문구의 표지 ``PREFETCH_FAILED`` 는 만드는 쪽(분석가)과 읽는 쪽(``charts``)이
같이 쓴다. 모델 프롬프트도 이 문구를 읽으므로 형식을 바꾸지 않는다.
"""

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

# 사전조회 실패 문구의 시작. 전체 형식: ``[prefetch failed: <예외 타입>: <메시지>]``
PREFETCH_FAILED = "[prefetch failed"


def prefetch_failed(exc: Exception) -> str:
    """사전조회 실패를 프롬프트에 넣을 문구로."""
    return f"{PREFETCH_FAILED}: {type(exc).__name__}: {exc}]"


def safe_invoke(tool, payload: dict) -> str:
    """``@tool`` 함수를 호출하고, 실패하면 실패 문구를 돌려준다."""
    try:
        return tool.invoke(payload)
    except Exception as exc:  # noqa: BLE001 — 분석가 중단 방지
        return prefetch_failed(exc)


def build_prefetched_prompt(
    system_message: str, current_date: str, instrument_context: str, prefetched_block: str,
) -> ChatPromptTemplate:
    """공통 system 머리말 + 분석가별 지시 + 사전조회 블록으로 프롬프트를 만든다."""
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "당신은 다른 분석가들과 협업하는 AI 어시스턴트입니다."
                " 필요한 데이터는 이미 아래에 사전 조회되어 있으므로 툴을 호출하지 마세요."
                " 사전 조회된 데이터가 뒷받침하는 내용만 보고하고 — 거래 결정은 다른 에이전트의 몫입니다."
                " 오늘 날짜는 {current_date} 입니다; 모든 분석에서 이 날짜를 '현재' 로 간주하세요. {instrument_context}\n"
                "{system_message}\n\n"
                "{prefetched}",
            ),
            MessagesPlaceholder(variable_name="messages"),
        ]
    )
    return prompt.partial(
        system_message=system_message,
        current_date=current_date,
        instrument_context=instrument_context,
        prefetched=prefetched_block,
    )
