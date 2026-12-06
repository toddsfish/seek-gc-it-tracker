"""
Snapshot history: per-date totals and newly posted ads, read from data/.

    data/2026-12-04.json ─┐
    data/2026-12-05.json ─┼─▶ _load() ─┬─▶ snapshot_totals() ─▶ quality.recent_totals (volume baseline)
    data/latest.json     ─┘            └─▶ snapshot_series() ─▶ scrape.write_manifest (page charts)
"""

import json
import re
from pathlib import Path

LATEST = "latest.json"
_DATED = re.compile(r"\d{4}-\d{2}-\d{2}")


def snapshot_totals(data_dir: Path) -> dict:
    """Map snapshot date → total_jobs. Unreadable or malformed files are skipped."""
    return {date: total for date, (total, _ids) in _load(data_dir).items()}


def snapshot_series(data_dir: Path) -> list:
    """Oldest-first [{date, total_jobs, new_jobs}].

    new_jobs = ids absent from the previous non-empty snapshot. It is None for the
    first snapshot and for 0-job snapshots (failed scrapes, e.g. 2026-07-12), which
    are also skipped as a baseline so the next day is not counted as all-new.
    """
    series, prev_ids = [], None
    for date, (total, ids) in sorted(_load(data_dir).items()):
        new_jobs = None
        if total and prev_ids is not None:
            new_jobs = len(ids - prev_ids)
        if total:
            prev_ids = ids
        series.append({"date": date, "total_jobs": total, "new_jobs": new_jobs})
    return series


def _load(data_dir: Path) -> dict:
    # date → (total_jobs, set of job ids); malformed files are skipped.
    by_date = {}
    for path in data_dir.glob("*.json"):
        if path.name != LATEST and not _DATED.fullmatch(path.stem):
            continue
        try:
            snap = json.loads(path.read_text(encoding="utf-8"))
            ids = {str(j["job_id"]) for j in snap.get("jobs", [])}
            by_date[snap["date"]] = (int(snap["total_jobs"]), ids)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return by_date
