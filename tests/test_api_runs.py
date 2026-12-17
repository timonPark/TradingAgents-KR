"""Task 14e (#110): `/api/runs` 라우트 테스트.

`TradingAgentsGraph` 를 교체해 실제 Claude Code 를 부르지 않는다. 이 테스트는
요청 스키마, 런 상태 전이, SSE 스트림의 start/완료 흐름만 검증한다.
"""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from api.main import create_app  # noqa: E402
from api.run_store import store  # noqa: E402
from tests.graph_doubles import RunMixin  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_store() -> None:
    store.reset()
    yield
    store.reset()


class _FakeGraph(RunMixin):
    """TradingAgentsGraph 대체. 짧은 진행 시퀀스를 progress_callback 으로 보낸다."""

    def __init__(self, *, progress_callback, **kwargs) -> None:
        self._cb = progress_callback

    def propagate(self, ticker: str, trade_date: str) -> tuple[dict, str]:
        self._cb({"type": "run_start", "ticker": ticker, "trade_date": trade_date})
        self._cb({"type": "node_complete", "node": "market_report", "label": "시장 분석가"})
        self._cb({"type": "node_complete", "node": "news_report", "label": "뉴스 분석가"})
        self._cb({"type": "done", "decision": "Buy"})
        return {"final_trade_decision": "Rating: Buy"}, "Buy"

    def save_reports(self, final_state, ticker):  # #130
        return "/tmp/reports/005930_20240105_120000/complete_report.md"


class _FailingGraph(RunMixin):
    def __init__(self, *, progress_callback, **kwargs) -> None:
        self._cb = progress_callback

    def propagate(self, ticker: str, trade_date: str):
        self._cb({"type": "run_start", "ticker": ticker, "trade_date": trade_date})
        raise RuntimeError("boom")

    def save_reports(self, final_state, ticker):  # #130
        return "/tmp/reports/005930_20240105_120000/complete_report.md"


def _wait_for(predicate, *, timeout: float = 2.0, interval: float = 0.02) -> None:
    import time

    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return
        time.sleep(interval)
    raise AssertionError("predicate did not become true within timeout")


def test_post_run_returns_run_id_and_transitions_to_done(monkeypatch) -> None:
    import api.runner as runner_module

    monkeypatch.setattr(runner_module, "build_config", lambda req: {})
    monkeypatch.setattr(
        "tradingagents.graph.trading_graph.TradingAgentsGraph",
        _FakeGraph,
        raising=True,
    )

    client = TestClient(create_app())

    response = client.post(
        "/api/runs",
        json={
            "ticker": "005930",
            "trade_date": "2024-01-05",
            "analysts": ["market", "news"],
        },
    )
    assert response.status_code == 201, response.text
    run_id = response.json()["run_id"]

    _wait_for(lambda: (store.get(run_id).status if store.get(run_id) else None) == "done")

    snapshot = client.get(f"/api/runs/{run_id}").json()
    assert snapshot["status"] == "done"
    assert snapshot["decision"] == "Buy"


def test_post_run_rejects_invalid_ticker() -> None:
    client = TestClient(create_app())
    response = client.post(
        "/api/runs",
        json={"ticker": "abcdef", "trade_date": "2024-01-05"},
    )
    assert response.status_code == 422


def test_post_run_rejects_bad_date() -> None:
    client = TestClient(create_app())
    response = client.post(
        "/api/runs",
        json={"ticker": "005930", "trade_date": "20240105"},
    )
    assert response.status_code == 422


def test_get_unknown_run_returns_404() -> None:
    client = TestClient(create_app())
    assert client.get("/api/runs/does-not-exist").status_code == 404


def test_sse_stream_replays_history_and_closes_on_done(monkeypatch) -> None:
    import api.runner as runner_module

    monkeypatch.setattr(runner_module, "build_config", lambda req: {})
    monkeypatch.setattr(
        "tradingagents.graph.trading_graph.TradingAgentsGraph",
        _FakeGraph,
        raising=True,
    )

    client = TestClient(create_app())
    post = client.post(
        "/api/runs",
        json={"ticker": "005930", "trade_date": "2024-01-05"},
    )
    run_id = post.json()["run_id"]

    _wait_for(lambda: (store.get(run_id).status if store.get(run_id) else None) == "done")

    # done 이후 접속 — replay 로 전체 이벤트를 받고 스트림이 닫혀야 한다.
    with client.stream("GET", f"/api/runs/{run_id}/events") as resp:
        assert resp.status_code == 200
        body = b"".join(resp.iter_bytes())

    text = body.decode("utf-8")
    # SSE 포맷: "event: run_start\ndata: {...}\n\n"
    assert "event: run_start" in text
    assert "event: node_complete" in text
    assert text.index("event: report_saved") < text.index("event: done")
    assert text.count("event: run_start") == 1
    assert '"report_id": "005930_20240105_120000"' in text
    assert "event: done" in text
    # 완료된 run 의 큐는 더 이상 열려있지 않아야 한다 — SENTINEL 로 종료.
    assert text.count("event: done") == 1


def test_snapshot_exposes_active_node_during_run(monkeypatch) -> None:
    """#126: node_start → snapshot.active_node 세팅, node_complete → 해제."""
    import threading
    release = threading.Event()
    import api.runner as runner_module

    class _GraphWithActive(RunMixin):
        def __init__(self, *, progress_callback, **kwargs) -> None:
            self._cb = progress_callback

        def propagate(self, ticker: str, trade_date: str):
            self._cb({"type": "run_start", "ticker": ticker, "trade_date": trade_date})
            self._cb({
                "type": "node_start",
                "node": "Bear Researcher",
                "label": "약세 리서처",
                "started_at": "2024-01-05T00:00:00+00:00",
            })
            release.wait(timeout=5)
            return {"final_trade_decision": "Rating: Hold"}, "Hold"

        def save_reports(self, final_state, ticker):  # #130
            return "/tmp/reports/005930_20240105_120000/complete_report.md"

    monkeypatch.setattr(runner_module, "build_config", lambda req: {})
    monkeypatch.setattr(
        "tradingagents.graph.trading_graph.TradingAgentsGraph",
        _GraphWithActive,
        raising=True,
    )

    with TestClient(create_app()) as client:
        run_id = client.post(
            "/api/runs",
            json={"ticker": "005930", "trade_date": "2024-01-05"},
        ).json()["run_id"]

        _wait_for(
            lambda: (store.get(run_id).active_node if store.get(run_id) else None)
            == "약세 리서처"
        )
        snap = client.get(f"/api/runs/{run_id}").json()
        assert snap["active_node"] == "약세 리서처"
        assert snap["active_node_started_at"] is not None
        release.set()
        _wait_for(lambda: store.get(run_id).status == "done")


def test_runner_calls_save_reports_on_success(monkeypatch, tmp_path) -> None:
    """#130: 완료된 run 은 디스크에 리포트 트리가 쌓여야 한다.

    CLI 는 ``save_reports`` 를 직접 호출하지만 API 러너가 누락하고 있어
    웹에서 실행된 run 의 리포트가 사라졌던 버그의 리그레션 가드.
    """
    import api.runner as runner_module

    saved: dict[str, object] = {}

    class _CapturingGraph(RunMixin):
        def __init__(self, *, progress_callback, **kwargs) -> None:
            self._cb = progress_callback

        def propagate(self, ticker: str, trade_date: str):
            self._cb({"type": "run_start", "ticker": ticker, "trade_date": trade_date})
            self._cb({"type": "done", "decision": "Buy"})
            return {"final_trade_decision": "Rating: Buy"}, "Buy"

        def save_reports(self, final_state, ticker):
            saved["final_state"] = final_state
            saved["ticker"] = ticker
            path = tmp_path / f"{ticker}.md"
            path.write_text("stub", encoding="utf-8")
            return path

    monkeypatch.setattr(runner_module, "build_config", lambda req: {})
    monkeypatch.setattr(
        "tradingagents.graph.trading_graph.TradingAgentsGraph",
        _CapturingGraph,
        raising=True,
    )

    client = TestClient(create_app())
    run_id = client.post(
        "/api/runs",
        json={"ticker": "005930", "trade_date": "2024-01-05"},
    ).json()["run_id"]

    _wait_for(
        lambda: (store.get(run_id).status if store.get(run_id) else None) == "done"
    )

    assert saved.get("ticker") == "005930"
    assert isinstance(saved.get("final_state"), dict)


def test_error_run_records_status(monkeypatch) -> None:
    import api.runner as runner_module

    monkeypatch.setattr(runner_module, "build_config", lambda req: {})
    monkeypatch.setattr(
        "tradingagents.graph.trading_graph.TradingAgentsGraph",
        _FailingGraph,
        raising=True,
    )

    client = TestClient(create_app())
    run_id = client.post(
        "/api/runs",
        json={"ticker": "005930", "trade_date": "2024-01-05"},
    ).json()["run_id"]

    _wait_for(lambda: (store.get(run_id).status if store.get(run_id) else None) == "error")
    snap = client.get(f"/api/runs/{run_id}").json()
    assert snap["status"] == "error"
    assert "boom" in (snap["error"] or "")


def test_save_failure_is_error_not_done(monkeypatch):
    class SaveFailure(_FakeGraph):
        def save_reports(self, final_state, ticker):
            raise OSError("저장 실패")
    monkeypatch.setattr("tradingagents.graph.trading_graph.TradingAgentsGraph", SaveFailure)
    with TestClient(create_app()) as client:
        run_id = client.post("/api/runs", json={"ticker": "005930", "trade_date": "2024-01-05"}).json()["run_id"]
        _wait_for(lambda: store.get(run_id).status == "error")
        events = store.get(run_id).events
        assert not any(e["type"] == "done" for e in events)
        assert events[-1]["message"] == "저장 실패"


def test_live_sse_subscribers_receive_each_event_once():
    import asyncio
    import json

    from api.routes.runs import stream_events

    async def check():
        run = store.create("005930", "2024-01-05")
        first = {"type": "run_start"}
        second = {"type": "node_complete", "node": "Market Analyst", "content": "본문"}
        store.record(run.run_id, first)
        stream1 = (await stream_events(run.run_id)).body_iterator
        assert json.loads((await anext(stream1))["data"]) == first
        store.record(run.run_id, second)
        assert json.loads((await anext(stream1))["data"]) == second
        stream2 = (await stream_events(run.run_id)).body_iterator
        assert json.loads((await anext(stream2))["data"]) == first
        assert json.loads((await anext(stream2))["data"]) == second
        store.record(run.run_id, {"type": "done"})
        for stream in (stream1, stream2):
            assert json.loads((await anext(stream))["data"])["type"] == "done"
            with pytest.raises(StopAsyncIteration):
                await anext(stream)
    asyncio.run(check())


def test_runner_publishes_real_report_directory_id(monkeypatch, tmp_path):
    from tradingagents.reporting import write_report_tree
    class RealReportGraph(_FakeGraph):
        def save_reports(self, final_state, ticker):
            return write_report_tree(final_state, ticker, tmp_path / "005930_20240105_120000")
    monkeypatch.setattr("tradingagents.graph.trading_graph.TradingAgentsGraph", RealReportGraph)
    with TestClient(create_app()) as client:
        run_id = client.post("/api/runs", json={"ticker": "005930", "trade_date": "2024-01-05"}).json()["run_id"]
        _wait_for(lambda: store.get(run_id).status == "done")
        events = store.get(run_id).events
        assert events[-2] == {"type": "report_saved", "report_id": "005930_20240105_120000"}
        assert (tmp_path / events[-2]["report_id"] / "complete_report.md").is_file()


# --- #172: 같은 종목·기준일 분석이 돌고 있으면 새로 시작하지 않는다 ---------


def _install_blocking_graph(monkeypatch, release, started):
    """propagate 가 release 될 때까지 멈춰 있는 그래프. 시작 횟수를 ``started`` 에 쌓는다."""
    import api.runner as runner_module

    class _BlockingGraph(RunMixin):
        def __init__(self, *, progress_callback, **kwargs) -> None:
            self._cb = progress_callback

        def propagate(self, ticker: str, trade_date: str):
            started.append((ticker, trade_date))
            self._cb({"type": "run_start", "ticker": ticker, "trade_date": trade_date})
            release.wait(timeout=5)
            self._cb({"type": "done", "decision": "Buy"})
            return {"final_trade_decision": "Rating: Buy"}, "Buy"

        def save_reports(self, final_state, ticker):
            return "/tmp/reports/005930_20240105_120000/complete_report.md"

    monkeypatch.setattr(runner_module, "build_config", lambda req: {})
    monkeypatch.setattr(
        "tradingagents.graph.trading_graph.TradingAgentsGraph",
        _BlockingGraph,
        raising=True,
    )


def test_duplicate_post_returns_existing_run_without_starting_another(monkeypatch) -> None:
    import threading

    release = threading.Event()
    started: list[tuple[str, str]] = []
    _install_blocking_graph(monkeypatch, release, started)
    body = {"ticker": "005930", "trade_date": "2024-01-05"}

    with TestClient(create_app()) as client:
        first = client.post("/api/runs", json=body)
        assert first.status_code == 201, first.text
        assert first.json()["already_running"] is False
        run_id = first.json()["run_id"]
        _wait_for(lambda: store.get(run_id).status == "running")

        second = client.post("/api/runs", json=body)
        assert second.status_code == 200, second.text
        assert second.json() == {"run_id": run_id, "already_running": True}

        release.set()
        _wait_for(lambda: store.get(run_id).status == "done")

    assert started == [("005930", "2024-01-05")]
    assert len(store.list_recent(limit=10)) == 1


def test_duplicate_post_while_pending_returns_existing_run(monkeypatch) -> None:
    """아직 시작 전(pending)이어도 중복으로 본다 — 태스크가 막 만들어진 직후."""
    import threading

    release = threading.Event()
    _install_blocking_graph(monkeypatch, release, [])
    state = store.create("005930", "2024-01-05")
    assert state.status == "pending"

    with TestClient(create_app()) as client:
        response = client.post(
            "/api/runs", json={"ticker": "005930", "trade_date": "2024-01-05"}
        )

    release.set()
    assert response.status_code == 200
    assert response.json() == {"run_id": state.run_id, "already_running": True}


def test_duplicate_ignores_analysis_settings(monkeypatch) -> None:
    """분석 설정(effort/analysts)이 달라도 같은 종목·기준일이면 중복이다.

    상태 로그(full_states_log_{기준일}.json)가 종목·기준일 단위 경로라서 설정이
    달라도 동시에 돌리면 서로 덮어쓴다.
    """
    import threading

    release = threading.Event()
    started: list[tuple[str, str]] = []
    _install_blocking_graph(monkeypatch, release, started)

    with TestClient(create_app()) as client:
        first = client.post(
            "/api/runs",
            json={"ticker": "005930", "trade_date": "2024-01-05", "effort": "low"},
        ).json()["run_id"]
        _wait_for(lambda: store.get(first).status == "running")

        second = client.post(
            "/api/runs",
            json={
                "ticker": "005930",
                "trade_date": "2024-01-05",
                "effort": "high",
                "analysts": ["news"],
            },
        )
        release.set()
        _wait_for(lambda: store.get(first).status == "done")

    assert second.status_code == 200
    assert second.json()["run_id"] == first
    assert len(started) == 1


@pytest.mark.parametrize(
    "other",
    [
        {"ticker": "000660", "trade_date": "2024-01-05"},  # 다른 종목
        {"ticker": "005930", "trade_date": "2024-01-04"},  # 다른 기준일
    ],
)
def test_different_ticker_or_date_starts_new_run(monkeypatch, other) -> None:
    import threading

    release = threading.Event()
    started: list[tuple[str, str]] = []
    _install_blocking_graph(monkeypatch, release, started)

    with TestClient(create_app()) as client:
        first = client.post(
            "/api/runs", json={"ticker": "005930", "trade_date": "2024-01-05"}
        ).json()["run_id"]
        _wait_for(lambda: store.get(first).status == "running")

        second = client.post("/api/runs", json=other)
        assert second.status_code == 201
        assert second.json()["already_running"] is False
        assert second.json()["run_id"] != first
        release.set()
        _wait_for(lambda: store.get(second.json()["run_id"]).status == "done")


@pytest.mark.parametrize("final_status", ["done", "error"])
def test_finished_run_does_not_block_new_run(final_status) -> None:
    """끝난(done/error) 분석은 중복이 아니다 — 같은 종목·기준일 재분석을 막지 않는다."""
    state = store.create("005930", "2024-01-05")
    state.status = final_status

    assert store.find_active("005930", "2024-01-05") is None


# --- #171: GET /api/runs 필터와 reports 제외 옵션 ---------------------------


def _seed_runs() -> dict[str, str]:
    """상태·종목·기준일이 다른 run 을 만든다. 생성 순서대로 a → e."""
    specs = {
        "a": ("005930", "2024-01-05", "done"),
        "b": ("005930", "2024-01-05", "error"),
        "c": ("005930", "2024-01-04", "running"),
        "d": ("000660", "2024-01-05", "running"),
        "e": ("000660", "2024-01-05", "pending"),
    }
    from datetime import UTC, datetime, timedelta

    base = datetime(2024, 1, 5, tzinfo=UTC)
    ids: dict[str, str] = {}
    for i, (key, (ticker, trade_date, status_)) in enumerate(specs.items()):
        state = store.create(ticker, trade_date)
        state.created_at = base + timedelta(seconds=i)  # 시계 해상도와 무관하게 순서 고정
        state.status = status_
        state.reports = {"market_report": f"본문-{key}"}
        ids[key] = state.run_id
    return ids


def _listed_ids(client: TestClient, query: str = "") -> set[str]:
    response = client.get(f"/api/runs{query}")
    assert response.status_code == 200, response.text
    return {item["run_id"] for item in response.json()}


def test_list_runs_without_filters_is_unchanged() -> None:
    ids = _seed_runs()
    client = TestClient(create_app())

    response = client.get("/api/runs")

    assert {item["run_id"] for item in response.json()} == set(ids.values())
    assert all(item["reports"] for item in response.json())  # 기본은 본문 포함


def test_list_runs_filters_by_ticker_date_and_status() -> None:
    ids = _seed_runs()
    client = TestClient(create_app())

    assert _listed_ids(client, "?ticker=005930") == {ids["a"], ids["b"], ids["c"]}
    assert _listed_ids(client, "?trade_date=2024-01-05") == {
        ids["a"], ids["b"], ids["d"], ids["e"],
    }
    assert _listed_ids(client, "?status=running") == {ids["c"], ids["d"]}
    # 조건은 AND 로 합쳐진다.
    assert _listed_ids(
        client, "?ticker=005930&trade_date=2024-01-05&status=done"
    ) == {ids["a"]}
    assert _listed_ids(client, "?ticker=999999") == set()


def test_list_runs_rejects_unknown_status() -> None:
    client = TestClient(create_app())

    assert client.get("/api/runs?status=bogus").status_code == 422


def test_list_runs_applies_limit_after_filtering() -> None:
    """최근 limit 개 밖의 오래된 분석도 조건으로 찾을 수 있어야 한다."""
    ids = _seed_runs()
    client = TestClient(create_app())

    # a 는 가장 오래됐다. limit=1 이어도 조건에 맞으면 a 가 나와야 한다.
    assert _listed_ids(client, "?ticker=005930&status=done&limit=1") == {ids["a"]}
    # 조건에 맞는 것이 여러 개면 최신순 limit 개.
    assert _listed_ids(client, "?ticker=005930&limit=2") == {ids["b"], ids["c"]}


def test_list_runs_can_exclude_reports() -> None:
    ids = _seed_runs()
    client = TestClient(create_app())

    items = client.get("/api/runs?include_reports=false").json()

    assert {item["run_id"] for item in items} == set(ids.values())
    assert all(item["reports"] == {} for item in items)
    # 본문 외 필드는 그대로다.
    assert {item["status"] for item in items} == {"done", "error", "running", "pending"}
    # 같은 run 의 단건 조회에는 본문이 남아 있다 (목록에서만 뺀다).
    assert client.get(f"/api/runs/{ids['a']}").json()["reports"] == {"market_report": "본문-a"}


# --- #173: 분석 취소 API ------------------------------------------------------


def _install_cancellable_graph(monkeypatch, *, build_gate=None, release=None, saved=None):
    """노드 사이에서만 콜백을 부르는 그래프.

    실제 그래프처럼 ``propagate`` 가 ``run_start`` → 노드 이벤트 → ``done`` 순으로
    콜백을 직접 부른다 (취소는 그 콜백에서 던져진 예외로 전달된다).
    ``build_gate`` 는 생성(``__init__``) 단계를 붙잡아 ``pending`` 상태를 만든다.
    """
    import api.runner as runner_module

    saved = saved if saved is not None else []

    class _Graph(RunMixin):
        def __init__(self, *, progress_callback, **kwargs) -> None:
            self._cb = progress_callback
            if build_gate is not None:
                build_gate.wait(timeout=5)

        def propagate(self, ticker: str, trade_date: str):
            self._cb({"type": "run_start", "ticker": ticker, "trade_date": trade_date})
            if release is not None:
                release.wait(timeout=5)
            self._cb({
                "type": "node_complete", "node": "market_report",
                "label": "시장 분석가", "content": "시장 본문",
            })
            self._cb({"type": "node_complete", "node": "news_report", "label": "뉴스 분석가"})
            self._cb({"type": "done", "decision": "Buy"})
            return {"final_trade_decision": "Rating: Buy"}, "Buy"

        def save_reports(self, final_state, ticker):
            saved.append(ticker)
            return "/tmp/reports/005930_20240105_120000/complete_report.md"

    monkeypatch.setattr(runner_module, "build_config", lambda req: {})
    monkeypatch.setattr(
        "tradingagents.graph.trading_graph.TradingAgentsGraph", _Graph, raising=True
    )
    return saved


_BODY = {"ticker": "005930", "trade_date": "2024-01-05"}


def test_cancel_running_run_stops_at_next_node_and_ends_cancelled(monkeypatch) -> None:
    import threading

    release = threading.Event()
    saved = _install_cancellable_graph(monkeypatch, release=release)

    with TestClient(create_app()) as client:
        run_id = client.post("/api/runs", json=_BODY).json()["run_id"]
        _wait_for(lambda: store.get(run_id).status == "running")

        response = client.post(f"/api/runs/{run_id}/cancel")
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "cancelling"  # 멈추는 중 — 아직 끝나지 않음

        release.set()
        _wait_for(lambda: store.get(run_id).status == "cancelled")

        snap = client.get(f"/api/runs/{run_id}").json()
        assert snap["status"] == "cancelled"
        assert snap["decision"] is None
        assert snap["active_node"] is None
        # 취소를 알아챈 뒤의 노드 결과는 기록되지 않고, 보고서도 저장하지 않는다.
        assert snap["reports"] == {}
        assert saved == []

        with client.stream("GET", f"/api/runs/{run_id}/events") as resp:
            body = "".join(resp.iter_text())
        assert "event: cancelled" in body
        assert "event: done" not in body


def test_cancel_during_construction_cancels_before_any_node(monkeypatch) -> None:
    """시작 전(pending, 그래프 생성 중)에 취소해도 노드를 하나도 돌리지 않는다."""
    import threading

    build_gate = threading.Event()
    saved = _install_cancellable_graph(monkeypatch, build_gate=build_gate)

    with TestClient(create_app()) as client:
        run_id = client.post("/api/runs", json=_BODY).json()["run_id"]
        assert store.get(run_id).status == "pending"

        response = client.post(f"/api/runs/{run_id}/cancel")
        assert response.json()["status"] == "cancelling"

        build_gate.set()
        _wait_for(lambda: store.get(run_id).status == "cancelled")

    assert store.get(run_id).reports == {}
    assert saved == []


def test_cancel_that_arrives_after_last_node_still_ends_done(monkeypatch) -> None:
    """마지막 노드가 끝난 뒤 도착한 취소는 이미 끝난 분석이므로 결과를 버리지 않는다."""
    import threading

    import api.runner as runner_module

    release = threading.Event()

    class _LastNodeGraph(RunMixin):
        def __init__(self, *, progress_callback, **kwargs) -> None:
            self._cb = progress_callback

        def propagate(self, ticker: str, trade_date: str):
            self._cb({"type": "run_start", "ticker": ticker, "trade_date": trade_date})
            release.wait(timeout=5)  # 이 사이에 취소가 요청된다. 이후엔 노드 이벤트가 없다.
            self._cb({"type": "done", "decision": "Buy"})
            return {"final_trade_decision": "Rating: Buy"}, "Buy"

        def save_reports(self, final_state, ticker):
            return "/tmp/reports/005930_20240105_120000/complete_report.md"

    monkeypatch.setattr(runner_module, "build_config", lambda req: {})
    monkeypatch.setattr(
        "tradingagents.graph.trading_graph.TradingAgentsGraph",
        _LastNodeGraph,
        raising=True,
    )

    with TestClient(create_app()) as client:
        run_id = client.post("/api/runs", json=_BODY).json()["run_id"]
        _wait_for(lambda: store.get(run_id).status == "running")
        assert client.post(f"/api/runs/{run_id}/cancel").json()["status"] == "cancelling"

        release.set()
        _wait_for(lambda: store.get(run_id).status in {"done", "cancelled"})

    assert store.get(run_id).status == "done"
    assert store.get(run_id).decision == "Buy"


def test_cancel_is_idempotent_and_leaves_finished_runs_alone() -> None:
    client = TestClient(create_app())
    states = {}
    for name in ("done", "error", "cancelled", "cancelling"):
        state = store.create("005930", f"2024-01-0{len(states) + 1}")
        state.status = name
        states[name] = state.run_id

    for name, run_id in states.items():
        response = client.post(f"/api/runs/{run_id}/cancel")
        assert response.status_code == 200, (name, response.text)
        assert response.json()["status"] == name  # 그대로, 되돌리거나 덮어쓰지 않는다


def test_cancel_unknown_run_returns_404() -> None:
    client = TestClient(create_app())

    assert client.post("/api/runs/does-not-exist/cancel").status_code == 404


def test_cancelling_run_still_counts_as_active_but_cancelled_does_not() -> None:
    """멈추는 중에는 아직 도는 중이다(#172 중복 방지 대상). 멈춘 뒤에는 아니다."""
    state = store.create("005930", "2024-01-05")
    state.status = "cancelling"
    assert store.find_active("005930", "2024-01-05") is state

    state.status = "cancelled"
    assert store.find_active("005930", "2024-01-05") is None


def test_list_runs_accepts_cancel_statuses() -> None:
    client = TestClient(create_app())
    state = store.create("005930", "2024-01-05")
    state.status = "cancelled"

    for status_ in ("cancelling", "cancelled"):
        assert client.get(f"/api/runs?status={status_}").status_code == 200
    items = client.get("/api/runs?status=cancelled").json()
    assert [item["run_id"] for item in items] == [state.run_id]


def test_graph_lets_run_cancelled_through_progress_callback() -> None:
    """실제 그래프의 ``_emit_progress`` 는 ``Exception`` 만 삼킨다.

    취소 신호가 삼켜지지 않고 ``propagate`` 밖으로 나가야 러너가 멈출 수 있다.
    이 결합이 깨지면(예: ``except BaseException`` 으로 바뀌면) 취소가 조용히 무시된다.
    """
    from api.runner import RunCancelled
    from tradingagents.graph.trading_graph import TradingAgentsGraph

    def callback(event):
        raise RunCancelled

    graph = object.__new__(TradingAgentsGraph)
    graph.progress_callback = callback

    with pytest.raises(RunCancelled):
        graph._emit_progress({"type": "node_start"})


def test_runner_builds_the_graph_without_debug(monkeypatch) -> None:
    """#266: 진행 이벤트는 debug 를 켜지 않아도 실행 입구가 보낸다."""
    import api.runner as runner_module

    built: list[dict] = []

    class _Recording(_FakeGraph):
        def __init__(self, **kwargs) -> None:
            built.append(kwargs)
            super().__init__(**kwargs)

    monkeypatch.setattr(runner_module, "build_config", lambda req: {})
    monkeypatch.setattr("tradingagents.graph.trading_graph.TradingAgentsGraph", _Recording)
    with TestClient(create_app()) as client:
        run_id = client.post("/api/runs", json={"ticker": "005930", "trade_date": "2024-01-05"}).json()["run_id"]
        _wait_for(lambda: store.get(run_id).status == "done")
    assert built and not built[0].get("debug")


def test_runner_saves_the_report_exactly_once(monkeypatch) -> None:
    """#266: 저장은 실행 입구(graph.run)가 한 번 한다. 러너가 따로 저장하지도, 저장을 끄지도 않는다."""
    import api.runner as runner_module

    saves: list[str] = []

    class _Counting(_FakeGraph):
        def save_reports(self, final_state, ticker):
            saves.append(ticker)
            return super().save_reports(final_state, ticker)

    monkeypatch.setattr(runner_module, "build_config", lambda req: {})
    monkeypatch.setattr("tradingagents.graph.trading_graph.TradingAgentsGraph", _Counting)
    with TestClient(create_app()) as client:
        run_id = client.post("/api/runs", json={"ticker": "005930", "trade_date": "2024-01-05"}).json()["run_id"]
        _wait_for(lambda: store.get(run_id).status == "done")
    assert saves == ["005930"]
