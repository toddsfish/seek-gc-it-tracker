"""
Snapshot quality gate: reject a bad scrape before it is written or committed.

    build_snapshot ─▶ check_snapshot ─┬─ [] ─────▶ rotate + write + commit
                                      └─ failures ─▶ exit 1 (nothing written)

Why: 0-job snapshots were committed on 2026-07-12, 07-25 and 07-29 when Seek
requests failed silently. Thresholds were calibrated on 158 snapshots
(2026-07-01..12-06): they flag exactly those three days.
"""

import json
import re
from enum import Enum
from pathlib import Path
from statistics import median

MIN_JOBS = 10                 # absolute floor; smallest real day so far is 42
MIN_SHARE_OF_MEDIAN = 0.5     # today vs median of recent days
HISTORY_DAYS = 7
MIN_FILL_RATE = 0.95          # per required job field
MIN_DESC_RATE = 0.8           # share of jobs with a fetched description

REQUIRED_KEYS = ("date", "region", "total_jobs", "keywords", "jobs")
REQUIRED_JOB_FIELDS = ("job_title", "posted_date", "url")
_DATED = re.compile(r"\d{4}-\d{2}-\d{2}")


class Descriptions(Enum):
    """Whether this run fetched job descriptions (gates the description check)."""

    FETCHED = "fetched"
    SKIPPED = "skipped"


def recent_totals(data_dir: Path, today: str, days: int = HISTORY_DAYS) -> list:
    """total_jobs of the newest `days` snapshots dated before `today`.

    Reads dated archives plus latest.json (not yet rotated at check time).
    Unreadable files are skipped: history only tunes the relative check.
    """
    by_date = {}
    for path in data_dir.glob("*.json"):
        if path.name != "latest.json" and not _DATED.fullmatch(path.stem):
            continue
        try:
            snap = json.loads(path.read_text(encoding="utf-8"))
            by_date[snap["date"]] = int(snap["total_jobs"])
        except (OSError, ValueError, KeyError, TypeError):
            continue

    prior = sorted((d for d in by_date if d < today), reverse=True)[:days]
    return [by_date[d] for d in prior]


def check_snapshot(snap: dict, history: list, descriptions: Descriptions, limit=None) -> list:
    """Return human-readable failures; empty list means the snapshot is fit to write.

    `limit` (the --limit test cap) disables volume checks: a capped run is small by design.
    """
    missing = [k for k in REQUIRED_KEYS if k not in snap]
    if missing:
        return [f"missing keys {missing}"]

    failures = []
    if limit is None:
        failures += _volume(snap["total_jobs"], history)

    jobs = snap["jobs"]
    if not jobs:
        return failures

    failures += _uniqueness(jobs)
    failures += _completeness(jobs)
    if descriptions is Descriptions.FETCHED:
        failures += _descriptions(jobs)
    return failures


def _volume(total: int, history: list) -> list:
    # Absolute floor catches total outages; relative floor catches partial ones.
    if total < MIN_JOBS:
        return [f"total_jobs {total} < {MIN_JOBS}"]
    if not history:
        return []

    floor = median(history) * MIN_SHARE_OF_MEDIAN
    if total < floor:
        return [f"total_jobs {total} < {floor:g} ({MIN_SHARE_OF_MEDIAN:.0%} of {HISTORY_DAYS}-day median)"]
    return []


def _uniqueness(jobs: list) -> list:
    ids = [j.get("job_id") for j in jobs]
    dupes = len(ids) - len(set(ids))
    return [f"{dupes} duplicate job_id"] if dupes else []


def _completeness(jobs: list) -> list:
    # Blank fields signal Seek renamed something in its API response.
    failures = []
    for field in REQUIRED_JOB_FIELDS:
        rate = _fill_rate(jobs, field)
        if rate < MIN_FILL_RATE:
            failures.append(f"{field} filled {rate:.0%} < {MIN_FILL_RATE:.0%}")
    return failures


def _descriptions(jobs: list) -> list:
    rate = _fill_rate(jobs, "job_description")
    if rate < MIN_DESC_RATE:
        return [f"job_description filled {rate:.0%} < {MIN_DESC_RATE:.0%}"]
    return []


def _fill_rate(jobs: list, field: str) -> float:
    return sum(1 for j in jobs if j.get(field)) / len(jobs)
