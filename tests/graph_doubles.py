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
