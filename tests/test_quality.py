"""Unit tests for quality.py (snapshot quality gate)."""

import json

import pytest

import quality
from quality import Descriptions

TODAY = "2026-12-06"


def job(i, **overrides):
    base = {
        "job_id": str(i),
        "job_title": "Cloud Engineer",
        "posted_date": "2026-12-01",
        "url": f"https://www.seek.com.au/job/{i}",
        "job_description": "<p>x</p>",
    }
    return {**base, **overrides}


def snap(jobs, **overrides):
    base = {"date": TODAY, "region": "Gold Coast", "total_jobs": len(jobs), "keywords": [], "jobs": jobs}
    return {**base, **overrides}


def jobs_n(n, **overrides):
    return [job(i, **overrides) for i in range(n)]


def write(path, date, total):
    path.write_text(json.dumps({"date": date, "total_jobs": total}))


# --- check_snapshot ---------------------------------------------------------
def test_healthy_snapshot_passes():
    assert quality.check_snapshot(snap(jobs_n(50)), [50] * 7, Descriptions.FETCHED) == []


def test_missing_keys_short_circuits():
    failures = quality.check_snapshot({"date": TODAY}, [], Descriptions.SKIPPED)
    assert failures == ["missing keys ['region', 'total_jobs', 'keywords', 'jobs']"]


def test_zero_jobs_fails_volume():
    # Shape of the committed 2026-07-12 snapshot.
    failures = quality.check_snapshot(snap([]), [67, 62, 61], Descriptions.FETCHED)
    assert failures == ["total_jobs 0 < 10"]


def test_partial_scrape_fails_relative_volume():
    failures = quality.check_snapshot(snap(jobs_n(20)), [50] * 7, Descriptions.SKIPPED)
    assert failures == ["total_jobs 20 < 25 (50% of 7-day median)"]


def test_no_history_skips_relative_volume():
    assert quality.check_snapshot(snap(jobs_n(12)), [], Descriptions.SKIPPED) == []


def test_limit_skips_volume():
    assert quality.check_snapshot(snap(jobs_n(3)), [50] * 7, Descriptions.SKIPPED, limit=3) == []


def test_empty_capped_run_passes():
    assert quality.check_snapshot(snap([]), [], Descriptions.FETCHED, limit=5) == []


def test_duplicate_ids_fail():
    jobs = jobs_n(20) + [job(0)]
    assert "1 duplicate job_id" in quality.check_snapshot(snap(jobs), [], Descriptions.SKIPPED)


def test_blank_field_fails_completeness():
    # Seek renaming listingDate would blank posted_date on every job.
    failures = quality.check_snapshot(snap(jobs_n(20, posted_date="")), [], Descriptions.SKIPPED)
    assert failures == ["posted_date filled 0% < 95%"]


def test_fill_rate_at_threshold_passes():
    jobs = jobs_n(19) + [job(19, url="")]
    assert quality.check_snapshot(snap(jobs), [], Descriptions.SKIPPED) == []


def test_descriptions_checked_only_when_fetched():
    jobs = jobs_n(20, job_description="")
    assert quality.check_snapshot(snap(jobs), [], Descriptions.SKIPPED) == []
    assert quality.check_snapshot(snap(jobs), [], Descriptions.FETCHED) == ["job_description filled 0% < 80%"]


# --- recent_totals ----------------------------------------------------------
def test_recent_totals_newest_first_excludes_today(tmp_path):
    for day, total in [("01", 41), ("02", 42), ("03", 43), ("04", 44), ("05", 45)]:
        write(tmp_path / f"2026-12-{day}.json", f"2026-12-{day}", total)
    write(tmp_path / "latest.json", TODAY, 99)
    assert quality.recent_totals(tmp_path, TODAY, days=3) == [45, 44, 43]


def test_recent_totals_includes_unrotated_latest(tmp_path):
    write(tmp_path / "latest.json", "2026-12-05", 50)
    assert quality.recent_totals(tmp_path, TODAY) == [50]


@pytest.mark.parametrize("content", ["{not json", '{"date": "2026-12-05"}', '{"date": "x", "total_jobs": null}'])
def test_recent_totals_skips_bad_files(tmp_path, content):
    (tmp_path / "2026-12-05.json").write_text(content)
    assert quality.recent_totals(tmp_path, TODAY) == []


def test_recent_totals_ignores_non_snapshot_files(tmp_path):
    write(tmp_path / "manifest.json", "2026-12-05", 50)
    write(tmp_path / "notes.json", "2026-12-05", 50)
    assert quality.recent_totals(tmp_path, TODAY) == []
