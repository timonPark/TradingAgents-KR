"""저장된 리포트 트리 찾기·열기 (#262)."""

from pathlib import Path

import pytest

from tradingagents.report_tree import iter_reports, open_report, section_files


def _report(results_dir: Path, report_id: str) -> Path:
    path = results_dir / "reports" / report_id
    path.mkdir(parents=True)
    return path


@pytest.mark.unit
def test_iter_reports_lists_report_dirs_in_name_order_and_skips_the_rest(tmp_path):
    _report(tmp_path, "005930_20261104_083000")
    _report(tmp_path, "000660_20261101_120000")
    _report(tmp_path, "not_a_report")
    (tmp_path / "reports" / "035720_20261103_150000").write_text("파일이지 폴더가 아님")

    reports = list(iter_reports(tmp_path))
    assert [r.report_id for r in reports] == ["000660_20261101_120000", "005930_20261104_083000"]
    assert reports[0].ticker == "000660"
    assert reports[0].stamp == "2026-11-01T12:00:00"


@pytest.mark.unit
def test_iter_reports_is_empty_without_a_reports_dir(tmp_path):
    assert list(iter_reports(tmp_path)) == []


@pytest.mark.unit
def test_open_report_tells_invalid_id_from_missing_report(tmp_path):
    path = _report(tmp_path, "005930_20261104_083000")
    assert open_report(tmp_path, "005930_20261104_083000").path == path.resolve()
    for bad in ("nope", "005930_20261104", "../005930_20261104_083000"):
        with pytest.raises(ValueError):
            open_report(tmp_path, bad)
    with pytest.raises(FileNotFoundError):
        open_report(tmp_path, "005930_20261105_083000")


@pytest.mark.unit
def test_open_report_rejects_a_report_link_that_points_outside_the_results(tmp_path):
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / "005930_20261104_083000").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="escapes results root"):
        open_report(tmp_path, "005930_20261104_083000")


@pytest.mark.unit
def test_section_files_follow_registry_folders_and_file_pattern(tmp_path):
    path = _report(tmp_path, "005930_20261104_083000")
    for relative in ("2_research/bull.md", "1_analysts/news.md", "1_analysts/market.md",
                     "analysts/old.md", "1_analysts/Bad.txt"):
        (path / relative).parent.mkdir(exist_ok=True)
        (path / relative).write_text("x")

    assert [relative for relative, _ in section_files(path)] == [
        "1_analysts/market.md", "1_analysts/news.md", "2_research/bull.md",
    ]
