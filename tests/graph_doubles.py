"""API 러너 테스트의 그래프 대역 공용 부품 (#266)."""

from pathlib import Path


class RunMixin:
    """러너는 ``graph.run`` 을 부른다. 대역의 ``propagate``/``save_reports`` 로 실제
    ``run`` 과 같은 순서(실행 → 저장 → ``report_saved`` → ``done``)를 흉내 낸다.
    ``propagate`` 가 내는 ``done`` 은 실제 ``run`` 처럼 저장 뒤로 미룬다."""

    def run(self, ticker: str, trade_date: str, *, save: bool = True, **_):
        cb = self._cb
        self._cb = lambda event: None if event.get("type") == "done" else cb(event)
        try:
            final_state, rating = self.propagate(ticker, trade_date)
        finally:
            self._cb = cb
        report_path = None
        if save:
            report_path = Path(self.save_reports(final_state, ticker))
            cb({"type": "report_saved", "report_id": report_path.parent.name})
        cb({"type": "done", "decision": rating})
        return final_state, rating, report_path


class CliRunMixin:
    """CLI 테스트 대역 (#267). CLI 는 ``graph.run(save=False, on_step=…)`` 을 부른다.

    대역의 생애 메서드(``create_run_state`` · ``begin_checkpoint`` · ``stream_run`` ·
    ``record_decision`` · ``clear_checkpoint_on_success`` · ``end_checkpoint``)로 실제 ``run`` 과
    같은 순서를 흉내 낸다. 생성자 인자의 ``progress_callback`` 은 ``built(**kwargs)`` 로 받는다.
    """

    _cb = None

    def built(self, **kwargs):
        self._cb = kwargs.get("progress_callback")
        return self

    def _emit(self, event):
        if self._cb is not None:
            self._cb(event)

    def run(self, ticker, trade_date, *, save=True, asset_type="stock", portfolio=None,
            on_step=None, **_):
        from tradingagents.graph.trading_graph import RunResult

        self.run_kwargs = {"save": save, "asset_type": asset_type, "portfolio": portfolio}
        state = self.create_run_state(ticker, trade_date, asset_type, portfolio)
        thread = self.begin_checkpoint(ticker, trade_date, asset_type, portfolio)
        start = {"type": "run_start", "ticker": ticker, "trade_date": trade_date}
        if thread is not None:
            start["resumed"] = bool(getattr(self, "_resuming", False))
        self._emit(start)
        final_state = {}
        try:
            for messages, chunk in self.stream_run(self.checkpoint_input(state), **self.get_graph_args()):
                if on_step is not None:
                    on_step(messages, chunk)
                if chunk is not None:
                    final_state.update(chunk)
            self.record_decision(ticker, trade_date, final_state)
            self.clear_checkpoint_on_success(ticker, trade_date, asset_type, portfolio)
        finally:
            self.end_checkpoint()
        rating = final_state.get("final_rating", "")
        self._emit({"type": "done", "decision": rating})
        return RunResult(final_state, rating, None)
