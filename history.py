"""
Snapshot history: total_jobs per snapshot date, read from data/.

    data/2026-12-04.json ─┐
    data/2026-12-05.json ─┼─▶ snapshot_totals() ─▶ {"2026-12-04": 50, ...}
    data/latest.json     ─┘        │
                                   ├─▶ quality.recent_totals (volume baseline)
                                   └─▶ scrape.write_manifest (manifest history → page graph)
"""

import json
import re
from pathlib import Path

LATEST = "latest.json"
_DATED = re.compile(r"\d{4}-\d{2}-\d{2}")


def snapshot_totals(data_dir: Path) -> dict:
    """Map snapshot date → total_jobs. Unreadable or malformed files are skipped."""
    by_date = {}
    for path in data_dir.glob("*.json"):
        if path.name != LATEST and not _DATED.fullmatch(path.stem):
            continue
        try:
            snap = json.loads(path.read_text(encoding="utf-8"))
            by_date[snap["date"]] = int(snap["total_jobs"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return by_date
