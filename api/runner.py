"""Task 14e (#110): 분석 실행을 백그라운드 스레드에서 돌리는 러너.

``TradingAgentsGraph.run()`` 은 동기 함수이므로 ``asyncio.run_in_executor``
로 별도 스레드에 던지고, 그 안에서 ``progress_callback`` 으로 받은 이벤트를
``asyncio.run_coroutine_threadsafe`` 로 메인 루프의 큐에 push 한다.

로컬 전용 구현이라 동시 실행 수 제한, 작업 큐, 재시도 등은 두지 않는다.
"""

from __future__ import annotations

import asyncio
import logging
import traceback
from dataclasses import dataclass
from typing import Any

from api.run_store import RunStore

logger = logging.getLogger(__name__)


class RunCancelled(BaseException):  # noqa: N818 — 오류가 아니라 제어 흐름 신호
    """분석을 멈추라는 신호 (#173).

    진행 콜백에서 던진다. 그래프의 ``_emit_progress`` 는 ``Exception`` 만 삼키므로
    ``BaseException`` 으로 두어야 ``propagate`` 밖으로 나간다
    (``test_graph_lets_run_cancelled_through_progress_callback``).
    """


@dataclass
class RunRequest:
    ticker: str
    trade_date: str
    analysts: tuple[str, ...]
    deep_think_llm: str
    quick_think_llm: str
    effort: str


def build_config(request: RunRequest) -> dict[str, Any]:
    """CLI 가 쓰는 DEFAULT_CONFIG 에 사용자 선택을 덮어씌워 반환."""
    from tradingagents.default_config import DEFAULT_CONFIG

    config = DEFAULT_CONFIG.copy()
    config["deep_think_llm"] = request.deep_think_llm
    config["quick_think_llm"] = request.quick_think_llm
    config["effort"] = request.effort
    config["quick_effort"] = request.effort
    return config


async def launch_run(request: RunRequest, store: RunStore) -> str:
    """새 run 을 등록하고 백그라운드 태스크를 시작, ``run_id`` 반환."""
    state = store.create(request.ticker, request.trade_date)
    asyncio.create_task(_run_in_background(state.run_id, request, store))
    return state.run_id


async def _run_in_background(run_id: str, request: RunRequest, store: RunStore) -> None:
    loop = asyncio.get_running_loop()

    def emit(event: dict[str, Any]) -> None:
        # 분석 스레드 → 이벤트 루프로 안전 전달.
        loop.call_soon_threadsafe(store.record, run_id, event)

    def graph_progress(event: dict[str, Any]) -> None:
        # graph.run 은 리포트를 저장한 뒤 report_saved → done 을 낸다 (#266). 분석이 이미
        # 끝난 뒤라 이 둘은 취소로 막지 않는다.
        if event.get("type") in ("report_saved", "done"):
            emit(event)
            return
        # #173: 노드 사이에서만 멈출 수 있다 — 이미 도는 노드(모델 호출)는 끝까지 돈다.
        # 취소를 알아챈 뒤에는 이벤트를 기록하지 않고 곧장 멈춘다.
        state = store.get(run_id)
        if state is not None and state.cancel_requested:
            raise RunCancelled
        emit(event)

    def work() -> None:
        try:
            from tradingagents.graph.trading_graph import TradingAgentsGraph

            graph = TradingAgentsGraph(
                selected_analysts=request.analysts,
                config=build_config(request),
                progress_callback=graph_progress,
            )
            # #266: 실행·기록·리포트 저장(#130)과 report_saved → done 이벤트는 실행 입구가 맡는다.
            # 저장이 실패하면 예외 → 아래 error (done 없음).
            graph.run(request.ticker, request.trade_date)
        except RunCancelled:
            logger.info("run %s cancelled", run_id)
            emit({"type": "cancelled"})
        except Exception as exc:  # noqa: BLE001 — 예외 유형 상관없이 UI 에 알림
            logger.exception("run %s failed", run_id)
            emit({
                "type": "error",
                "message": str(exc),
                "traceback": traceback.format_exc(),
            })

    await loop.run_in_executor(None, work)
