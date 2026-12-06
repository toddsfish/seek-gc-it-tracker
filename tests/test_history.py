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
