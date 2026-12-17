import hashlib
import json
import logging
import os
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import tradingagents
from tradingagents.agent_registry import AGENTS_BY_NODE
from tradingagents.agents.context import build_instrument_context, resolve_instrument_identity
from tradingagents.agents.rating import run_rating
from tradingagents.dataflows.config import run_config, run_config_context, set_config
from tradingagents.dataflows.date_window import get_current_date, is_historical
from tradingagents.dataflows.symbols import safe_ticker_component
from tradingagents.default_config import DEFAULT_CONFIG
from tradingagents.llm_clients import create_tier_client
from tradingagents.memory import TradingMemoryLog, settlement
from tradingagents.memory.reflection import Reflector
from tradingagents.reporting import write_report_tree

from .checkpointer import checkpoint_step, clear_checkpoint, get_checkpointer, thread_id
from .conditional_logic import ConditionalLogic
from .propagation import Propagator
from .setup import GraphSetup

logger = logging.getLogger(__name__)

# A run's Memory Log step settles its own ticker in full but asks at most this many
# reflections (one model call each) for other tickers, so a backlog that comes due
# at once is spread over later runs instead of holding one run for hours (#209).
_OTHER_TICKER_REFLECTIONS_PER_RUN = 3


def _validate_trade_date(trade_date) -> str:
    """The run date as a canonical ``YYYY-MM-DD`` string no later than today."""
    value = str(trade_date)
    try:
        canonical = datetime.strptime(value, "%Y-%m-%d").strftime("%Y-%m-%d") == value
    except ValueError:
        canonical = False
    if not canonical:
        raise ValueError(f"trade_date must be a date in YYYY-MM-DD format, got {trade_date!r}")
    if value > get_current_date():
        raise ValueError(f"trade_date cannot be in the future: {value}")
    return value


# Config keys that do not change what a run writes: where it keeps its files
# and whether it checkpoints. Task 2 (#21): llm_max_retries 는 제거됨 (어댑터가
# 자체 재시도 정책을 갖고 config 에 더 이상 노출되지 않음).
_NOT_IN_SIGNATURE = frozenset({
    "results_dir", "data_cache_dir", "memory_log_path", "checkpoint_enabled",
})

# #126: LangGraph 의 node name → 사용자 라벨. 테이블에 없는 노드는 UI 에 노출
# 하지 않는다 (``_resolve_node_label`` 이 ``None`` 반환 → ``_run_graph`` 가
# emit skip). 내부 "agent", "Memory Log" 같은 노이즈 노드 제외.
_NODE_LABELS: dict[str, str] = {node: agent.name for node, agent in AGENTS_BY_NODE.items()}


def _resolve_node_label(name: str | None) -> str | None:
    """노드 이름 → 사용자 라벨. 테이블에 없으면 ``None`` → UI 노출 안 함."""
    if not name:
        return None
    return _NODE_LABELS.get(name)


# Select only this invocation's output, never the accumulated debate history.
_NODE_CONTENT_PATHS = {node: agent.live_path for node, agent in AGENTS_BY_NODE.items()}


def _render_report_content(value, node: str) -> str:
    for key in _NODE_CONTENT_PATHS.get(node, ()):
        value = value.get(key) if isinstance(value, dict) else None
    return value if isinstance(value, str) else ""


# Task 14e (#110) / #126: 진행 상황 콜백의 이벤트 dict 타입. 가능한 ``type`` 값:
#   - ``"run_start"``   : run 시작. ``ticker``, ``trade_date``. 체크포인트를 쓰면
#                          ``resumed`` (이어서 실행하는지, #267).
#   - ``"report_saved"``: ``run(save=True)`` 이 리포트를 저장함. ``report_id`` (#266).
#   - ``"node_start"``   : 노드 (subgraph 내부 agent 포함) 실행 시작. ``node``,
#                          ``label``, ``started_at``.
#   - ``"node_complete"``: 노드/분석가 완료. ``node``, ``label``,
#                          옵션 ``elapsed_ms``.
#   - ``"done"``        : run 완료. ``decision``.
#   - ``"error"``       : 예외. ``message``, ``traceback``.
ProgressEvent = dict[str, Any]
ProgressCallback = Callable[[ProgressEvent], None]


@dataclass(frozen=True)
class RunResult:
    """분석 한 번의 결과 (#266). ``report_path`` 는 저장하지 않았으면 None."""

    final_state: dict
    rating: str
    report_path: Path | None


class TradingAgentsGraph:
    """Main class that orchestrates the trading agents framework."""

    def __init__(
        self,
        selected_analysts=("market", "social", "news", "fundamentals"),
        debug=False,
        config: dict[str, Any] = None,
        callbacks: list | None = None,
        progress_callback: ProgressCallback | None = None,
        llms: tuple[Any, Any] | None = None,
    ):
        """Initialize the trading agents graph and components.

        Args:
            selected_analysts: List of analyst types to include
            debug: Whether to run in debug mode
            config: Configuration dictionary. If None, uses default config
            callbacks: Optional list of callback handlers (e.g., for tracking LLM/tool stats)
            progress_callback: Task 14e (#110) 로컬 웹 UI 가 노드 전환을 라이브로
                받기 위한 훅. 각 분석가/토론/결정 단계가 끝날 때마다 한 번씩,
                추가로 ``run_start`` / ``done`` / ``error`` 이벤트가 호출된다.
                예외는 삼키고 ``logger.warning`` 로만 노출 (분석 실행이
                UI 사정으로 중단되지 않도록). 콜백이 있으면 ``debug`` 와 무관하게
                노드 시작·완료 이벤트가 나온다 (#266).
            llms: ``(deep, quick)`` 모델을 직접 넘긴다 (#266, 테스트용 seam).
                없으면 설정대로 Claude Code 어댑터를 만든다. 넘기면 ``callbacks`` 는
                모델에 붙이지 않는다 (그래프 실행 인자로만 쓰인다).
        """
        self.debug = debug
        self.config = config or DEFAULT_CONFIG
        self.callbacks = callbacks or []
        self.progress_callback = progress_callback

        set_config(self.config)

        os.makedirs(self.config["data_cache_dir"], exist_ok=True)
        os.makedirs(self.config["results_dir"], exist_ok=True)

        if llms is not None:
            self.deep_thinking_llm, self.quick_thinking_llm = llms
        else:
            extra = {"callbacks": self.callbacks} if self.callbacks else {}
            self.deep_thinking_llm = create_tier_client(self.config, "deep", **extra).get_llm()
            self.quick_thinking_llm = create_tier_client(self.config, "quick", **extra).get_llm()

        self.memory_log = TradingMemoryLog(self.config)

        self.conditional_logic = ConditionalLogic(
            max_debate_rounds=self.config["max_debate_rounds"],
            max_risk_discuss_rounds=self.config["max_risk_discuss_rounds"],
        )
        # Task 3 (#32): 모든 분석가가 사전조회 패턴으로 전환되어 ToolNode / tool
        # 루프 / `max_tool_rounds` 전부 제거됨 (ADR-0002). 분석가는 한 번의 LLM
        # 호출로 완결.
        max_recur_limit = self.config["max_recur_limit"]
        self.graph_setup = GraphSetup(
            self.quick_thinking_llm,
            self.deep_thinking_llm,
            self.conditional_logic,
        )

        self.propagator = Propagator(
            max_recur_limit=max_recur_limit,
        )
        self.reflector = Reflector(self.quick_thinking_llm)

        # Graph-shape-affecting run choices, kept for the checkpoint signature.
        self.selected_analysts = tuple(selected_analysts)

        # Set up the graph: keep the workflow for recompilation with a checkpointer.
        self.workflow = self.graph_setup.setup_graph(selected_analysts, memory_node=self._memory_step)
        self.graph = self.workflow.compile()
        self._checkpointer_ctx = None
        self._resuming = False

    def resolve_instrument_context(self, ticker: str, asset_type: str = "stock",
                                   trade_date: str | None = None) -> str:
        """Resolve ticker identity once and return the full instrument context.

        Deterministic yfinance lookup (cached, fail-open) injected into a
        context string so every agent anchors to the real company instead of
        hallucinating one from the price chart (#814). Both the propagate()
        path and the CLI call this so the resolved identity reaches the whole
        graph regardless of entry point.
        """
        identity = resolve_instrument_identity(ticker)
        return build_instrument_context(ticker, asset_type, identity, trade_date)

    def _memory_as_of(self, trade_date) -> str | None:
        """Point-in-time cutoff for past-context lessons (#1251).

        A historical/backtest run (trade date before today) filters lessons to
        those already resolved by the trade date. A current-date run returns
        None, disabling the filter so live behavior and pre-migration entries
        (which have no stored resolution date) are unaffected.
        """
        return str(trade_date) if is_historical(trade_date) else None

    def _run_signature(self, asset_type: str, portfolio=None) -> str:
        """Run inputs that must invalidate a checkpoint if changed.

        Keyed into the checkpoint thread ID so a resume under a different analyst
        selection, debate/risk depth, or asset mode starts fresh instead of
        silently continuing the previous graph (#1089). The rest of the config
        counts too (provider, models, endpoint, language, vendors, limits): a
        resume must not carry reports that other settings produced. Only where
        the run keeps its files and how it retries are left out.
        """
        settings = {k: v for k, v in self.config.items() if k not in _NOT_IN_SIGNATURE}
        digest = hashlib.sha256(json.dumps(settings, sort_keys=True, default=str).encode()).hexdigest()[:12]
        return "|".join([
            "analysts=" + ",".join(self.selected_analysts),
            f"debate={self.config['max_debate_rounds']}",
            f"risk={self.config['max_risk_discuss_rounds']}",
            f"asset={asset_type}",
            # None, an empty book and a changed book are three different runs.
            f"portfolio={portfolio.fingerprint() if portfolio is not None else 'none'}",
            # The layout itself: a checkpoint saved when analysts ran one after
            # another has pending nodes this graph no longer has, and one saved
            # before the Memory Log step would resume without the lessons.
            "analysts=parallel",
            "memory=parallel",
            f"settings={digest}",
        ])

    def propagate(self, company_name, trade_date, asset_type: str = "stock", portfolio=None):
        """Run the trading agents graph for a company on a specific date.

        ``asset_type`` selects between the stock pipeline (default) and the
        crypto pipeline (``"crypto"``) shipped in #567 — the CLI auto-detects
        from the ticker; programmatic callers pass it explicitly. When
        ``checkpoint_enabled`` is set in config, the graph is recompiled with
        a per-ticker SqliteSaver so a crashed run can resume from the last
        successful node on a subsequent invocation with the same ticker+date.

        Returns ``(final_state, signal)`` where ``signal`` is one of the 5-tier
        ratings (Buy / Overweight / Hold / Underweight / Sell) or ``"REVIEW"``
        when the decision had no parseable rating (#1170); guard with
        ``tradingagents.agents.rating.is_review`` before mapping it to the
        PortfolioRating enum.
        """
        trade_date = _validate_trade_date(trade_date)

        with run_config(self.config), \
                self.checkpoint_scope(company_name, trade_date, asset_type, portfolio) as thread_id_value:
            return self._run_graph(
                company_name, trade_date, asset_type=asset_type,
                checkpoint_thread_id=thread_id_value, portfolio=portfolio,
            )

    def run(self, company_name, trade_date, *, save: bool = True, html: bool = True,
            asset_type: str = "stock", portfolio=None, on_step=None) -> RunResult:
        """분석 한 번의 입구 (#266): 실행 → 기록 → (``save`` 면) 리포트 저장.

        ``propagate`` 와 같은 순서로 돌고, ``save`` 면 리포트 트리까지 쓴 뒤
        ``report_saved`` → ``done`` 진행 이벤트를 낸다. 저장이 실패하면 예외가 올라가고
        ``done`` 은 나오지 않는다. 저장 규칙이 따로 있는 호출처는 ``save=False`` 로
        실행하고 ``save_reports`` 를 직접 부를 수 있다 (CLI 는 저장 질문 뒤에, 백테스트는 ``propagate``).

        ``on_step(messages, state)`` 를 주면 ``stream_run`` 의 한 걸음마다 부른다 (CLI 라이브 화면,
        #267). 이때 최종 상태는 걸음들의 상태를 합친 것이다. 체크포인트를 쓰면 ``run_start``
        이벤트에 ``resumed`` (이어서 실행하는지)가 붙는다.
        """
        trade_date = _validate_trade_date(trade_date)
        with run_config(self.config), \
                self.checkpoint_scope(company_name, trade_date, asset_type, portfolio) as thread_id_value:
            # 진행 콜백이 있으면 debug 가 아니어도 노드 이벤트를 낸다. done 은 저장 뒤에.
            final_state, rating = self._run_graph(
                company_name, trade_date, asset_type=asset_type,
                checkpoint_thread_id=thread_id_value, portfolio=portfolio,
                stream=self.debug or self.progress_callback is not None, finish=False,
                on_step=on_step, tool_callbacks=self.callbacks or None,
            )
        report_path = None
        if save:
            report_path = Path(self.save_reports(final_state, company_name, html=html))
            self._emit_progress({"type": "report_saved", "report_id": report_path.parent.name})
        self._emit_progress({"type": "done", "decision": rating})
        return RunResult(final_state, rating, report_path)

    def begin_checkpoint(self, company_name, trade_date, asset_type: str = "stock", portfolio=None) -> str | None:
        """Recompile the graph with a per-ticker checkpointer and return the
        ``thread_id`` to inject into the stream/invoke ``config`` (or ``None``
        when checkpointing is disabled).

        Pair every call with :meth:`end_checkpoint` in a ``finally``. Both
        ``propagate`` (via :meth:`checkpoint_scope`) and the CLI stream path use
        this so ``--checkpoint`` actually resumes (#1249); previously the setup
        lived only inside ``propagate`` and the CLI streamed the checkpointer-less
        graph, making the flag a no-op.
        """
        self._resuming = False
        if not self.config.get("checkpoint_enabled"):
            return None
        signature = self._run_signature(asset_type, portfolio)
        self._checkpointer_ctx = get_checkpointer(self.config["data_cache_dir"], company_name)
        saver = self._checkpointer_ctx.__enter__()
        self.graph = self.workflow.compile(checkpointer=saver)

        step = checkpoint_step(
            self.config["data_cache_dir"], company_name, str(trade_date), signature
        )
        self._resuming = step is not None
        if step is not None:
            logger.info("Resuming from step %d for %s on %s", step, company_name, trade_date)
        else:
            logger.info("Starting fresh for %s on %s", company_name, trade_date)
        return thread_id(company_name, str(trade_date), signature)

    def checkpoint_input(self, init_state):
        """The value to stream/invoke: ``None`` to resume an existing checkpoint,
        else the initial state for a fresh run.

        LangGraph resumes an interrupted thread when invoked with ``None``;
        re-passing the initial state instead appends it through the message
        reducer, duplicating messages in the resumed state (#1249).
        """
        return None if self._resuming else init_state

    def end_checkpoint(self):
        """Restore the plain uncheckpointed graph after a checkpointed run."""
        if self._checkpointer_ctx is not None:
            self._checkpointer_ctx.__exit__(None, None, None)
            self._checkpointer_ctx = None
            self.graph = self.workflow.compile()
        self._resuming = False

    @contextmanager
    def checkpoint_scope(self, company_name, trade_date, asset_type: str = "stock", portfolio=None):
        """Context-manager form of begin/end_checkpoint for the propagate path."""
        try:
            yield self.begin_checkpoint(company_name, trade_date, asset_type, portfolio)
        finally:
            self.end_checkpoint()

    def clear_checkpoint_on_success(self, company_name, trade_date, asset_type: str = "stock", portfolio=None):
        """Drop a completed run's checkpoint so a later run starts fresh (#1249)."""
        if self.config.get("checkpoint_enabled"):
            clear_checkpoint(
                self.config["data_cache_dir"], company_name, str(trade_date),
                self._run_signature(asset_type, portfolio),
            )

    def run_settings(self) -> dict:
        """What produces this graph's runs, for the saved report and state log.

        An allowlist: keys and local paths are never recorded. Task 2 (#21) 로
        provider-specific 설정(backend_url, deep_think_provider, quick_think_
        provider 등) 은 제거되었습니다 — provider 가 claude-code 로 고정이므로.
        """
        cfg = self.config
        return {
            "version": tradingagents.__version__,
            "llm_provider": cfg.get("llm_provider"),
            "deep_think_llm": cfg.get("deep_think_llm"),
            "quick_think_llm": cfg.get("quick_think_llm"),
            "effort": cfg.get("effort"),
            "quick_effort": cfg.get("quick_effort"),
            "analysts": list(self.selected_analysts),
            "max_debate_rounds": cfg.get("max_debate_rounds"),
            "max_risk_discuss_rounds": cfg.get("max_risk_discuss_rounds"),
            "output_language": cfg.get("output_language"),
            "data_vendors": dict(cfg.get("data_vendors") or {}),
            "tool_vendors": dict(cfg.get("tool_vendors") or {}),
        }

    def save_reports(self, final_state, ticker, save_path=None, html=True) -> Path:
        """Write the report tree for a completed run, like the CLI does.

        Programmatic callers get the same on-disk reports the CLI produces. Pass
        an explicit ``save_path`` or let it default under ``results_dir``; the
        report is also written as one HTML page unless ``html`` is False.
        """
        if save_path is None:
            save_path = self.default_report_path(ticker)
        return write_report_tree(final_state, ticker, save_path, settings=self.run_settings(), html=html)

    def default_report_path(self, ticker) -> Path:
        """Where a run's reports go unless told otherwise: under results_dir, stamped now."""
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return Path(self.config["results_dir"]) / "reports" / f"{safe_ticker_component(ticker)}_{stamp}"

    def create_run_state(self, company_name, trade_date, asset_type: str = "stock", portfolio=None):
        """Build a run's initial state; propagate() and the CLI both start here.

        Injects the resolved instrument identity for every agent (#814). The
        memory log's lessons are not here: the graph's Memory Log step settles
        and loads them alongside the analysts (see ``_memory_step``).
        """
        trade_date = _validate_trade_date(trade_date)
        return self.propagator.create_initial_state(
            company_name,
            trade_date,
            asset_type=asset_type,
            instrument_context=self.resolve_instrument_context(company_name, asset_type, trade_date),
            portfolio_context=portfolio.render(company_name) if portfolio is not None else "",
        )

    def _memory_step(self, state):
        """The graph's Memory Log step, alongside the analysts (#1428): settle every
        ticker's due decisions (#1445), then return the lessons known by the
        trade date for the Portfolio Manager (#1251).

        Settling fetches prices and asks the model for a reflection per decision,
        so it runs beside the analysts instead of before them. A failure here
        does not end the run: the analysts' work is kept, the lessons already in
        the log are used, and the report says what could not be settled.
        """
        note = ""
        try:
            # Another run settling the same log does the work; this one goes on.
            # Other tickers get a few reflections per run, not all at once (#209).
            done = self.settle_all_pending(wait=False, ticker=state["company_of_interest"],
                                           other_limit=_OTHER_TICKER_REFLECTIONS_PER_RUN)
            if done.failed:
                note = (f"{len(done.failed)} past decision(s) could not be settled this run "
                        "and stay pending.")
        except Exception as exc:
            logger.warning("Settling past decisions failed: %s", exc)
            note = f"Past decisions could not be settled this run ({type(exc).__name__}); they stay pending."
        try:
            past_context = self.memory_log.get_past_context(
                state["company_of_interest"], as_of=self._memory_as_of(state["trade_date"]))
        except Exception as exc:
            logger.warning("Reading the memory log failed: %s", exc)
            past_context = ""
            note = note or f"The memory log could not be read this run ({type(exc).__name__})."
        return {"past_context": past_context, "memory_note": note}

    def settle_pending(self, company_name) -> settlement.Settlement:
        """Settle this ticker's decisions whose holding window has now traded.

        A run settles every due decision alongside its analysts, so its own
        decision stays pending until a later run. A caller that is done
        analyzing a ticker (a backtest sweep, a scheduled job) calls this to
        settle it now. Returns what was settled and what failed.
        """
        with run_config(self.config):
            return settlement.settle_pending(company_name, self.memory_log, self.reflector, self.config)

    def settle_all_pending(self, wait: bool = True, ticker: str | None = None,
                           other_limit: int | None = None) -> settlement.Settlement:
        """Settle every ticker's decisions whose holding window has now traded (#1445).

        For a scheduler whose tickers rotate: a ticker it stops analysing would
        otherwise keep its decisions pending, and their lessons out of later runs.
        With ``wait=False`` a pass already running on the same log is not waited for.
        ``ticker`` / ``other_limit``: see ``settlement.settle_all_pending`` (#209).
        """
        with run_config(self.config):
            return settlement.settle_all_pending(self.memory_log, self.reflector, self.config, wait=wait,
                                                 ticker=ticker, other_limit=other_limit)

    def record_decision(self, company_name, trade_date, final_state):
        """Record a finished run: its state log, and its decision in the memory log
        for reflection on the next same-ticker run. propagate() and the CLI both end here."""
        self._log_state(trade_date, final_state)
        decision = final_state.get("final_trade_decision")
        if not decision:
            logger.warning("No final decision for %s on %s; nothing added to the memory log",
                           company_name, trade_date)
            return
        self.memory_log.store_decision(
            ticker=company_name, trade_date=trade_date, final_trade_decision=decision,
            rating=run_rating(final_state),
        )

    def _run_graph(self, company_name, trade_date, asset_type: str = "stock",
                   checkpoint_thread_id: str | None = None, portfolio=None,
                   stream: bool | None = None, finish: bool = True,
                   on_step=None, tool_callbacks: list | None = None):
        """Execute the graph and write the resulting state to disk and memory log.

        ``stream`` (default: ``debug``) streams node events; ``finish`` emits ``done`` here
        (``run`` emits it itself after saving the report, #266).
        """
        if stream is None:
            stream = self.debug
        init_agent_state = self.create_run_state(company_name, trade_date, asset_type, portfolio)
        # 도구 실행 통계 등 그래프 실행 콜백 (CLI, #267). 없으면 지금과 같은 인자.
        args = (self.propagator.get_graph_args(callbacks=tool_callbacks) if tool_callbacks
                else self.propagator.get_graph_args())

        # Inject the checkpoint thread_id (from checkpoint_scope) so the same
        # ticker+date+graph-shape resumes; a different one starts fresh (#1089).
        if checkpoint_thread_id is not None:
            args.setdefault("config", {}).setdefault("configurable", {})["thread_id"] = checkpoint_thread_id

        # None resumes an existing checkpoint; init_agent_state starts fresh (#1249).
        graph_input = self.checkpoint_input(init_agent_state)
        start = {"type": "run_start", "ticker": company_name, "trade_date": str(trade_date)}
        if checkpoint_thread_id is not None:   # 체크포인트를 쓸 때만: 이어서 실행하는지 (#267)
            start["resumed"] = self._resuming
        self._emit_progress(start)
        # Stream task completions in execution order. State updates only build
        # final_state; they must not synthesize additional completion events.
        if on_step is not None:
            # CLI 라이브 화면 (#267): stream_run 의 걸음마다 넘기고, 상태 걸음을 합쳐 최종 상태로.
            final_state = {}
            for messages, chunk in self.stream_run(graph_input, **args):
                on_step(messages, chunk)
                if chunk is not None:
                    final_state.update(chunk)
        # ``run`` streams for a progress callback without debug's console output (#266).
        elif stream:
            # A state repeats the messages before it, so each prints once (#1027).
            final_state, printed = {}, set()
            for event in self._iter_graph_events(graph_input, **args):
                kind = event["kind"]
                if kind == "message":
                    if not self.debug:
                        continue
                    for msg in event["messages"]:
                        key = (
                            getattr(msg, "id", None)
                            or (type(msg).__name__, getattr(msg, "content", None))
                        )
                        if key not in printed:
                            printed.add(key)
                            msg.pretty_print()
                elif kind == "task_start":
                    if _resolve_node_label(event["name"]) is None:
                        continue
                    self._emit_progress({
                        "type": "node_start",
                        "node": event["name"],
                        "label": _resolve_node_label(event["name"]),
                        "started_at": event["started_at"],
                    })
                elif kind == "task_complete":
                    if _resolve_node_label(event["name"]) is None:
                        continue
                    self._emit_progress({
                        "type": "node_complete",
                        "node": event["name"],
                        "label": _resolve_node_label(event["name"]),
                        "elapsed_ms": event.get("elapsed_ms"),
                        "content": _render_report_content(event.get("result"), event["name"]),
                    })
                elif kind == "state_update":
                    state = event["state"]
                    final_state.update(state)
        else:
            final_state = self.graph.invoke(graph_input, **args)

        self.record_decision(company_name, trade_date, final_state)

        # Clear checkpoint on successful completion to avoid stale state.
        self.clear_checkpoint_on_success(company_name, trade_date, asset_type, portfolio)

        rating = run_rating(final_state)
        if finish:
            self._emit_progress({"type": "done", "decision": rating})
        return final_state, rating

    def _emit_progress(self, event: ProgressEvent) -> None:
        """Task 14e (#110): 진행 콜백을 안전하게 호출.

        - ``__init__`` 을 우회해 생성된 테스트 더블 (``object.__new__``) 도
          허용 — ``getattr`` 로 기본값 ``None``.
        - 콜백 예외는 삼키고 ``logger.warning`` 으로만 노출 — UI 사정으로
          분석 파이프라인이 중단되지 않도록 한다.
        """
        cb = getattr(self, "progress_callback", None)
        if cb is None or not callable(cb):
            return
        try:
            cb(event)
        except Exception as exc:  # noqa: BLE001 — 콜백 격리가 요점
            logger.warning("progress_callback raised: %s", exc)

    def _iter_graph_events(self, graph_input, **args):
        """#126: LangGraph stream 을 **task 시작 / 완료 / state / messages** 로
        정규화해 yield 한다.

        ``stream_mode=["values","tasks"]`` + ``subgraphs=True`` 로 돌면 subgraph
        안의 bull/bear/trader/aggressive/conservative/neutral 각 호출이 "tasks"
        모드 chunk 로 들어온다. 시작에는 result 키가 없고, 완료에는 result
        키가 있으므로 키 존재 여부로 구분한다.

        yield shape:
        - ``{"kind": "task_start", "name": str, "started_at": ISO8601}``
        - ``{"kind": "task_complete", "name": str, "elapsed_ms": int | None, "result": dict}``
        - ``{"kind": "state_update", "state": dict}``   — top-level values
        - ``{"kind": "message", "messages": list}``     — top-level messages
        """
        args = {**args, "stream_mode": ["values", "tasks"]}
        context = run_config_context(self.config)
        stream = context.run(self.graph.stream, graph_input, subgraphs=True, **args)

        # 같은 task 가 두 번 보이므로 처음 등장 시각을 기록.
        task_started: dict[str, datetime] = {}

        try:
            while (step := context.run(next, stream, None)) is not None:
                namespace, mode, chunk = step

                if mode == "tasks" and isinstance(chunk, dict):
                    name = chunk.get("name")
                    if not name:
                        continue
                    result = chunk.get("result")
                    # 같은 task 이름이 여러 번 호출될 수 있음 (라운드 반복). task
                    # ID 가 있으면 그걸 우선, 없으면 name 기반.
                    task_id = str(chunk.get("id") or name)
                    if "result" not in chunk:
                        # task 시작
                        now = datetime.now(UTC)
                        task_started[task_id] = now
                        yield {
                            "kind": "task_start",
                            "name": name,
                            "started_at": now.isoformat(),
                        }
                    else:
                        started = task_started.pop(task_id, None)
                        elapsed_ms = None
                        if started is not None:
                            elapsed_ms = int(
                                (datetime.now(UTC) - started).total_seconds() * 1000
                            )
                        if chunk.get("error") or chunk.get("interrupts"):
                            continue
                        yield {
                            "kind": "task_complete",
                            "name": name,
                            "elapsed_ms": elapsed_ms,
                            "result": result,
                        }
                        # tasks 모드의 result 도 하위 state/message 참고용으로
                        # 반환 — 기존 stream_run 과 호환 위해.
                        if isinstance(result, dict):
                            report = {
                                k: v for k, v in result.items()
                                if k != "messages" and v
                            }
                            if result.get("messages"):
                                yield {
                                    "kind": "message",
                                    "messages": result.get("messages", []),
                                }
                            if report:
                                yield {"kind": "state_update", "state": report}

                elif mode == "values" and not namespace:
                    # top-level graph state. messages 와 state 각각 분리 emit.
                    if chunk.get("messages"):
                        yield {
                            "kind": "message",
                            "messages": chunk.get("messages", []),
                        }
                    yield {"kind": "state_update", "state": chunk}
        finally:
            context.run(stream.close)

    def stream_run(self, graph_input, **args):
        """Stream a run as ``(messages, state)`` pairs.

        ``messages`` are the agents' messages, the analysts' included. ``state``
        is the run's state after a top-level step; for a step inside an analyst's
        graph it is that analyst's report once filed, else None.

        Each analyst works in a graph of its own, and the run's state takes the
        analysts' reports only when the slowest has finished, so their messages
        and reports come from their own finished steps ("tasks") as they happen.
        """
        args = {**args, "stream_mode": ["values", "tasks"]}
        # The graph's own config serves every tool call, as in propagate(), even
        # when the process-wide config has changed since. Each step runs in the
        # run's context, so the caller keeps its own between steps.
        context = run_config_context(self.config)
        stream = context.run(self.graph.stream, graph_input, subgraphs=True, **args)
        try:
            while (step := context.run(next, stream, None)) is not None:
                namespace, mode, chunk = step
                if namespace:
                    result = chunk.get("result") if mode == "tasks" else None
                    if isinstance(result, dict):
                        report = {k: v for k, v in result.items() if k != "messages" and v}
                        if result.get("messages") or report:
                            yield result.get("messages", []), report or None
                elif mode == "values":
                    yield chunk.get("messages", []), chunk
        finally:
            context.run(stream.close)

    def _log_state(self, trade_date, final_state):
        """Write a run's final state to JSON under the run's own ticker."""
        entry = {
            "company_of_interest": final_state["company_of_interest"],
            "trade_date": final_state["trade_date"],
            "market_report": final_state["market_report"],
            "sentiment_report": final_state["sentiment_report"],
            "news_report": final_state["news_report"],
            "fundamentals_report": final_state["fundamentals_report"],
            "investment_debate_state": {
                "bull_history": final_state["investment_debate_state"]["bull_history"],
                "bear_history": final_state["investment_debate_state"]["bear_history"],
                "history": final_state["investment_debate_state"]["history"],
                "current_response": final_state["investment_debate_state"][
                    "current_response"
                ],
            },
            "trader_investment_plan": final_state["trader_investment_plan"],
            "risk_debate_state": {
                "aggressive_history": final_state["risk_debate_state"]["aggressive_history"],
                "conservative_history": final_state["risk_debate_state"]["conservative_history"],
                "neutral_history": final_state["risk_debate_state"]["neutral_history"],
                "history": final_state["risk_debate_state"]["history"],
            },
            "investment_plan": final_state["investment_plan"],
            "final_trade_decision": final_state["final_trade_decision"],
            "final_rating": run_rating(final_state),
            "run_settings": self.run_settings(),
        }

        # A ticker that would escape the results directory is rejected.
        safe_ticker = safe_ticker_component(final_state["company_of_interest"])
        directory = Path(self.config["results_dir"]) / safe_ticker / "TradingAgentsStrategy_logs"
        directory.mkdir(parents=True, exist_ok=True)

        log_path = directory / f"full_states_log_{trade_date}.json"
        with open(log_path, "w", encoding="utf-8") as f:
            # Reports can be in any language and this file is read by a person.
            json.dump(entry, f, indent=4, ensure_ascii=False)
