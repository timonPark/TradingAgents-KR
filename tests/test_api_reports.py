"""Task 14f (#111): `/api/reports` 라우트 테스트.

임시 디렉터리에 가짜 리포트 트리를 만들고 라우트가 올바로 파싱/직렬화하는지,
경로 traversal 공격을 거부하는지 검증한다.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from api.main import create_app  # noqa: E402


def _seed(results_dir: Path, report_id: str, decision: str | None, extras: dict[str, str] | None = None) -> None:
    """``results_dir/reports/<report_id>/`` 아래에 모의 리포트 생성."""
    base = results_dir / "reports" / report_id
    base.mkdir(parents=True, exist_ok=True)
    header_lines = [f"# 분석 보고서: {report_id.split('_')[0]}"]
    if decision is not None:
        header_lines.append(f"- 등급: {decision}")
    (base / "complete_report.md").write_text("\n".join(header_lines) + "\n", encoding="utf-8")

    (base / "1_analysts").mkdir(exist_ok=True)
    (base / "1_analysts" / "market.md").write_text("## 시장\n내용", encoding="utf-8")

    for rel, text in (extras or {}).items():
        target = base / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


@pytest.fixture
def results_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """DEFAULT_CONFIG['results_dir'] 를 tmp 로 교체."""
    from tradingagents.default_config import DEFAULT_CONFIG

    monkeypatch.setitem(DEFAULT_CONFIG, "results_dir", str(tmp_path))
    return tmp_path


def test_list_returns_recent_reports_newest_first(results_root: Path) -> None:
    _seed(results_root, "005930_20261101_120000", "Buy")
    _seed(results_root, "005930_20261104_083000", "Hold")
    _seed(results_root, "035720_20261103_150000", "Sell")

    client = TestClient(create_app())
    response = client.get("/api/reports")
    assert response.status_code == 200
    items = response.json()
    assert [i["report_id"] for i in items] == [
        "005930_20261104_083000",
        "035720_20261103_150000",
        "005930_20261101_120000",
    ]
    decisions = {i["report_id"]: i["decision"] for i in items}
    assert decisions["005930_20261104_083000"] == "Hold"


def test_list_skips_non_matching_dirs(results_root: Path) -> None:
    (results_root / "reports").mkdir(parents=True, exist_ok=True)
    (results_root / "reports" / "not_a_report").mkdir()
    (results_root / "reports" / "005930_bad_stamp").mkdir()
    _seed(results_root, "005930_20261104_083000", "Hold")

    client = TestClient(create_app())
    items = client.get("/api/reports").json()
    assert len(items) == 1
    assert items[0]["report_id"] == "005930_20261104_083000"


def test_list_empty_when_no_reports(results_root: Path) -> None:
    client = TestClient(create_app())
    assert client.get("/api/reports").json() == []


def test_get_single_returns_all_md_files(results_root: Path) -> None:
    _seed(
        results_root,
        "005930_20261104_083000",
        "Buy",
        extras={"2_research/bull.md": "불", "3_trading/trader.md": "트레이더"},
    )

    client = TestClient(create_app())
    response = client.get("/api/reports/005930_20261104_083000")
    assert response.status_code == 200
    body = response.json()
    assert body["report_id"] == "005930_20261104_083000"
    assert body["ticker"] == "005930"
    assert body["decision"] == "Buy"
    paths = sorted(f["path"] for f in body["files"])
    assert paths == [
        "1_analysts/market.md",
        "2_research/bull.md",
        "3_trading/trader.md",
        "complete_report.md",
    ]


def test_get_single_404_for_missing(results_root: Path) -> None:
    client = TestClient(create_app())
    assert client.get("/api/reports/005930_20261104_083000").status_code == 404


def test_get_single_400_for_invalid_pattern(results_root: Path) -> None:
    client = TestClient(create_app())
    assert client.get("/api/reports/nope").status_code == 400
    assert client.get("/api/reports/005930_20261104").status_code == 400
    assert client.get("/api/reports/abcdef_20261104_083000").status_code == 400


def test_get_single_rejects_path_traversal(results_root: Path) -> None:
    """패턴 regex 만으로는 안 통해도, 혹시 모를 ../ 를 추가로 막는지."""
    client = TestClient(create_app())
    # FastAPI 가 URL 파싱 단계에서 거부 — 400 또는 404 나올 수 있음.
    # 어느 쪽이든 200/파일 내용은 안 됨.
    resp = client.get("/api/reports/..%2Fsomething_20261104_083000")
    assert resp.status_code in {400, 404}


def test_get_single_skips_non_whitelisted_folder(results_root: Path) -> None:
    """``secrets/`` 같은 폴더는 트리에 보이지 않아야 한다."""
    _seed(results_root, "005930_20261104_083000", "Buy", extras={"secrets/token.md": "비밀"})
    client = TestClient(create_app())
    files = client.get("/api/reports/005930_20261104_083000").json()["files"]
    paths = {f["path"] for f in files}
    assert "secrets/token.md" not in paths


def test_get_single_returns_the_section_files_save_writes(results_root: Path) -> None:
    """#261: 실제 리포트 저장 함수가 쓴 섹션 파일을 API 가 돌려준다 (폴더 이름이 어긋나면 실패)."""
    from tradingagents.reporting import write_report_tree

    report_id = "005930_20261104_083000"
    final_state = {
        "market_report": "시장 본문",
        "investment_plan": "리서치 매니저 본문",
        "trader_investment_plan": "트레이더 본문",
        "risk_debate_state": {"aggressive_history": "공격적 본문"},
        "final_trade_decision": "포트폴리오 본문",
    }
    write_report_tree(final_state, "005930", results_root / "reports" / report_id, html=False)

    files = TestClient(create_app()).get(f"/api/reports/{report_id}").json()["files"]
    assert {f["path"]: f["content"] for f in files if f["path"] != "complete_report.md"} == {
        "1_analysts/market.md": "시장 본문",
        "2_research/manager.md": "리서치 매니저 본문",
        "3_trading/trader.md": "트레이더 본문",
        "4_risk/aggressive.md": "공격적 본문",
        "5_portfolio/decision.md": "포트폴리오 본문",
    }


def test_get_single_skips_old_unnumbered_folders_and_odd_file_names(results_root: Path) -> None:
    """레지스트리에 없는 폴더(예전 이름 ``analysts`` 등)와 패턴에 맞지 않는 파일명은 돌려주지 않는다."""
    _seed(results_root, "005930_20261104_083000", "Buy", extras={
        "analysts/market.md": "옛 폴더",
        "1_analysts/Bad.txt": "패턴 밖",
    })
    files = TestClient(create_app()).get("/api/reports/005930_20261104_083000").json()["files"]
    paths = {f["path"] for f in files}
    assert "analysts/market.md" not in paths
    assert "1_analysts/Bad.txt" not in paths


# ---------------------------------------------------------------------------
# #128: 다운로드 엔드포인트
# ---------------------------------------------------------------------------


def test_download_md_returns_complete_report_as_attachment(results_root: Path) -> None:
    _seed(results_root, "005930_20261104_083000", "Buy")
    client = TestClient(create_app())
    resp = client.get("/api/reports/005930_20261104_083000/download?format=md")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/markdown")
    assert "attachment" in resp.headers["content-disposition"]
    assert "trading_report_005930_20261104_083000.md" in resp.headers["content-disposition"]
    assert "# 분석 보고서" in resp.content.decode("utf-8")


def test_download_html_returns_complete_report_html(results_root: Path) -> None:
    _seed(
        results_root,
        "005930_20261104_083000",
        "Buy",
        extras={"complete_report.html": "<html><body>HI</body></html>"},
    )
    client = TestClient(create_app())
    resp = client.get("/api/reports/005930_20261104_083000/download?format=html")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/html")
    assert "attachment" in resp.headers["content-disposition"]
    assert "HI" in resp.content.decode("utf-8")


def test_download_pdf_converts_html(results_root: Path) -> None:
    pytest.importorskip("weasyprint")

    _seed(
        results_root,
        "005930_20261104_083000",
        "Buy",
        extras={
            "complete_report.html": (
                "<html><head><meta charset='utf-8'></head>"
                "<body><h1>삼성전자 분석 보고서</h1>"
                "<p>등급: Buy</p></body></html>"
            ),
        },
    )
    client = TestClient(create_app())
    resp = client.get("/api/reports/005930_20261104_083000/download?format=pdf")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert (
        "trading_report_005930_20261104_083000.pdf"
        in resp.headers["content-disposition"]
    )
    # PDF magic number
    assert resp.content[:4] == b"%PDF"
    assert len(resp.content) > 1000  # 실제 변환된 PDF 는 수 KB 이상


def test_download_pdf_404_when_html_missing(results_root: Path) -> None:
    pytest.importorskip("weasyprint")
    _seed(results_root, "005930_20261104_083000", "Buy")
    # _seed 는 complete_report.md 만 만듦 — HTML 없음
    client = TestClient(create_app())
    resp = client.get("/api/reports/005930_20261104_083000/download?format=pdf")
    assert resp.status_code == 404


def test_download_rejects_invalid_report_id(results_root: Path) -> None:
    client = TestClient(create_app())
    assert client.get("/api/reports/not-a-report/download?format=md").status_code == 400
    assert client.get("/api/reports/abcdef_20261104_083000/download?format=md").status_code == 400


def test_download_404_when_report_missing(results_root: Path) -> None:
    client = TestClient(create_app())
    resp = client.get("/api/reports/005930_20261104_083000/download?format=md")
    assert resp.status_code == 404


def test_download_rejects_unknown_format(results_root: Path) -> None:
    _seed(results_root, "005930_20261104_083000", "Buy")
    client = TestClient(create_app())
    assert client.get(
        "/api/reports/005930_20261104_083000/download?format=zip"
    ).status_code == 422
    assert client.get(
        "/api/reports/005930_20261104_083000/download?format=xlsx"
    ).status_code == 422


def test_download_md_404_when_complete_missing(results_root: Path) -> None:
    # 섹션 파일만 있고 complete_report.md 가 없는 상황
    (results_root / "reports" / "005930_20261104_083000" / "1_analysts").mkdir(parents=True)
    (results_root / "reports" / "005930_20261104_083000" / "1_analysts" / "market.md").write_text("x", encoding="utf-8")
    client = TestClient(create_app())
    assert client.get(
        "/api/reports/005930_20261104_083000/download?format=md"
    ).status_code == 404


@pytest.mark.unit
def test_korean_header_rating_is_reported_as_internal_value(results_root: Path) -> None:
    """#145: 헤더는 한국어 표기로 쓰지만 API 의 decision 은 내부 값(영어)이다.
    이전에 저장된 영어 헤더도 그대로 읽는다."""
    _seed(results_root, "005930_20261104_083000", "비중 축소")
    _seed(results_root, "000660_20261104_090000", "Overweight")
    client = TestClient(create_app())
    by_id = {i["report_id"]: i["decision"] for i in client.get("/api/reports").json()}
    assert by_id["005930_20261104_083000"] == "Underweight"
    assert by_id["000660_20261104_090000"] == "Overweight"
    assert client.get("/api/reports/005930_20261104_083000").json()["decision"] == "Underweight"


# ---------------------------------------------------------------------------
# #174: 기준일(trade_date)과 에이전트별 등급(agent_ratings), 종목·기준일 필터
# ---------------------------------------------------------------------------


def _seed_tree(
    results_dir: Path,
    report_id: str,
    trade_date: str | None,
    ratings: dict[str, str | None],
) -> None:
    """실제 리포트 트리 모양(``1_analysts/…``)으로 만든다. ``None`` 이면 등급 없는 글."""
    from tradingagents.agent_ratings import AGENT_REPORT_FILES
    from tradingagents.agents.rating import display_rating

    base = results_dir / "reports" / report_id
    base.mkdir(parents=True, exist_ok=True)
    header = [f"# 트레이딩 분석 보고서: {report_id.split('_')[0]}", ""]
    if trade_date is not None:
        header.append(f"- 분석일: {trade_date}")
    header.append("- 등급: 보유")
    (base / "complete_report.md").write_text("\n".join(header) + "\n", encoding="utf-8")
    for agent, rating in ratings.items():
        path = base / AGENT_REPORT_FILES[agent]
        path.parent.mkdir(parents=True, exist_ok=True)
        text = "등급 없이 끝나는 글" if rating is None else f"본문\n\n**등급**: {display_rating(rating)}\n"
        path.write_text(text, encoding="utf-8")


_ALL_BUY = {
    "market": "Buy", "news": "Overweight", "fundamentals": "Hold", "bull": "Overweight",
    "bear": "Underweight", "research_manager": "Hold", "aggressive": "Buy",
    "conservative": "Sell", "neutral": "Hold", "portfolio_manager": "Underweight",
}


def test_list_and_single_expose_trade_date_and_agent_ratings(results_root: Path) -> None:
    _seed_tree(results_root, "005930_20261108_071143", "2026-11-05", _ALL_BUY)
    client = TestClient(create_app())

    [item] = client.get("/api/reports").json()
    single = client.get("/api/reports/005930_20261108_071143").json()

    for body in (item, single):
        # 기준일은 분석을 돌린 시각(stamp)과 다르다.
        assert body["trade_date"] == "2026-11-05"
        assert body["stamp"].startswith("2026-11-08")
        assert body["agent_ratings"] == _ALL_BUY
        assert body["decision"] == "Hold"  # 기존 필드는 그대로


def test_agent_without_a_readable_rating_is_left_out(results_root: Path) -> None:
    ratings = {**_ALL_BUY, "news": None}  # 글은 있지만 등급이 없다
    del ratings["bear"]  # 파일 자체가 없다 (분석가를 일부만 돌린 경우 등)
    _seed_tree(results_root, "005930_20261108_071143", "2026-11-05", ratings)
    client = TestClient(create_app())

    got = client.get("/api/reports/005930_20261108_071143").json()["agent_ratings"]

    assert "news" not in got and "bear" not in got
    assert got["market"] == "Buy" and len(got) == 8


def test_report_without_header_date_or_sections_still_lists(results_root: Path) -> None:
    """이 기능 이전에 저장됐거나 분석일 줄이 없는 리포트도 그대로 나온다."""
    _seed(results_root, "005930_20261101_120000", "Buy")  # 분석일 줄·에이전트 섹션 없음
    client = TestClient(create_app())

    [item] = client.get("/api/reports").json()

    assert item["trade_date"] is None
    assert item["agent_ratings"] == {}
    assert item["decision"] == "Buy"


def test_list_filters_by_ticker_and_trade_date(results_root: Path) -> None:
    _seed_tree(results_root, "005930_20261108_090000", "2026-11-05", {"market": "Buy"})
    _seed_tree(results_root, "005930_20261108_080000", "2026-11-04", {"market": "Hold"})
    _seed_tree(results_root, "000660_20261108_070000", "2026-11-05", {"market": "Sell"})
    client = TestClient(create_app())

    def ids(query: str) -> list[str]:
        response = client.get(f"/api/reports{query}")
        assert response.status_code == 200
        return [i["report_id"] for i in response.json()]

    assert ids("?ticker=005930") == ["005930_20261108_090000", "005930_20261108_080000"]
    assert ids("?trade_date=2026-11-05") == ["005930_20261108_090000", "000660_20261108_070000"]
    assert ids("?ticker=005930&trade_date=2026-11-05") == ["005930_20261108_090000"]
    assert ids("?ticker=999999") == []
    assert len(ids("")) == 3  # 조건이 없으면 지금과 같다


def test_list_applies_limit_after_filtering(results_root: Path) -> None:
    """기준일이 같은 오래된 리포트도 최근 limit 개 밖이어도 찾을 수 있어야 한다."""
    _seed_tree(results_root, "005930_20261101_080000", "2026-10-30", {"market": "Buy"})
    _seed_tree(results_root, "000660_20261108_080000", "2026-11-05", {"market": "Hold"})
    _seed_tree(results_root, "000660_20261108_090000", "2026-11-05", {"market": "Hold"})
    client = TestClient(create_app())

    items = client.get("/api/reports?trade_date=2026-10-30&limit=1").json()

    assert [i["report_id"] for i in items] == ["005930_20261101_080000"]


def test_same_ticker_and_date_reanalyzed_lists_newest_first(results_root: Path) -> None:
    """같은 종목·기준일을 다시 분석해도 리포트는 덮어쓰이지 않고 둘 다 남는다."""
    _seed_tree(results_root, "005930_20261108_080000", "2026-11-05", {"market": "Hold"})
    _seed_tree(results_root, "005930_20261108_090000", "2026-11-05", {"market": "Buy"})
    client = TestClient(create_app())

    items = client.get("/api/reports?ticker=005930&trade_date=2026-11-05").json()

    assert [i["agent_ratings"]["market"] for i in items] == ["Buy", "Hold"]
