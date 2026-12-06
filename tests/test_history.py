"""Unit tests for history.py (total_jobs per snapshot date)."""

import json

import pytest

import history


def write(path, date, total):
    path.write_text(json.dumps({"date": date, "total_jobs": total}))


def test_reads_dated_files_and_latest(tmp_path):
    write(tmp_path / "2026-12-04.json", "2026-12-04", 48)
    write(tmp_path / "latest.json", "2026-12-05", 50)
    assert history.snapshot_totals(tmp_path) == {"2026-12-04": 48, "2026-12-05": 50}


def test_ignores_manifest_and_other_files(tmp_path):
    write(tmp_path / "manifest.json", "2026-12-05", 50)
    write(tmp_path / "notes.json", "2026-12-05", 50)
    assert history.snapshot_totals(tmp_path) == {}


@pytest.mark.parametrize("content", ["{not json", '{"date": "2026-12-05"}', '{"date": "x", "total_jobs": null}'])
def test_skips_malformed(tmp_path, content):
    (tmp_path / "2026-12-05.json").write_text(content)
    assert history.snapshot_totals(tmp_path) == {}


def test_empty_dir(tmp_path):
    assert history.snapshot_totals(tmp_path) == {}
    assert history.snapshot_series(tmp_path) == []


def snap_with(path, date, ids):
    path.write_text(json.dumps({"date": date, "total_jobs": len(ids), "jobs": [{"job_id": i} for i in ids]}))


def test_series_counts_new_ids_vs_previous(tmp_path):
    snap_with(tmp_path / "2026-12-04.json", "2026-12-04", [1, 2, 3])
    snap_with(tmp_path / "2026-12-05.json", "2026-12-05", [2, 3, 4, 5])
    snap_with(tmp_path / "latest.json", "2026-12-06", [4, 5])
    assert history.snapshot_series(tmp_path) == [
        {"date": "2026-12-04", "total_jobs": 3, "new_jobs": None},
        {"date": "2026-12-05", "total_jobs": 4, "new_jobs": 2},
        {"date": "2026-12-06", "total_jobs": 2, "new_jobs": 0},
    ]


def test_series_skips_failed_scrape_as_baseline(tmp_path):
    # 0-job day (failed scrape) gets None and is not the baseline for the next day.
    snap_with(tmp_path / "2026-07-11.json", "2026-07-11", [1, 2])
    snap_with(tmp_path / "2026-07-12.json", "2026-07-12", [])
    snap_with(tmp_path / "2026-07-13.json", "2026-07-13", [1, 2, 3])
    assert [h["new_jobs"] for h in history.snapshot_series(tmp_path)] == [None, None, 1]


def test_series_skips_non_dict_snapshot(tmp_path):
    (tmp_path / "2026-12-05.json").write_text("[1, 2]")
    assert history.snapshot_series(tmp_path) == []
