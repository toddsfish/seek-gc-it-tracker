# Seek Gold Coast IT — daily keyword tracker

A tiny [git-scraper](https://simonwillison.net/2020/Oct/9/git-scraping/): a GitHub
Action scrapes every IT job on [Seek](https://www.seek.com.au/) for the **Gold Coast**
once a day, derives a keyword list from each job title, and commits a snapshot to
`data/latest.json`. Git history + the dated archive files are the time-series; a static
page (`index.html`, served via GitHub Pages) renders it.

No database, no server. The scraper depends only on `requests`.

## What it produces

`data/latest.json` — today's snapshot:

```json
{
  "date": "2026-07-01",
  "region": "Gold Coast",
  "total_jobs": 74,
  "keywords": [{"term": "engineer", "count": 12, "share": 0.16}, ...],
  "jobs": [
    {"job_id": "...", "posted_date": "...", "job_title": "...",
     "business_name": "...", "work_type": "...", "area": "...",
     "url": "https://www.seek.com.au/job/...",
     "job_description": "<html>", "keywords": ["cloud", "engineer"]}
  ]
}
```

Each day the previous `latest.json` is rotated to `data/<date>.json`, and
`data/manifest.json` lists the available snapshot dates and per-day counts for the
page's history graph (inline SVG, no chart library):

```json
{"latest_date": "2026-12-06", "region": "Gold Coast",
 "dates": ["2026-12-06", ...],
 "history": [{"date": "2026-07-01", "total_jobs": 74, "new_jobs": null},
             {"date": "2026-07-02", "total_jobs": 75, "new_jobs": 5}, ...]}
```

`history` is oldest first. `new_jobs` = job ids absent from the previous non-empty
snapshot; `null` for the first snapshot and for 0-job (failed) scrapes, which are also
skipped as the comparison baseline. The page charts open jobs and a 7-day average of
`new_jobs`. The open jobs chart hides isolated 0-job days (a 0 with no 0 neighbour =
failed scrape); runs of 2+ zeros are shown. `manifest.json` keeps every day as recorded.
Until a scrape writes `history`, it shows "History appears after the next scrape."

### Quality gate

Before anything is written, `quality.py` checks the new snapshot. Any failure → the
scraper prints `! quality: ...`, exits `1`, writes nothing; the Action fails (GitHub
emails the owner) and nothing is committed.

| Check | Threshold | Skipped when |
|---|---|---|
| Volume, absolute | `total_jobs >= 10` | `--limit` |
| Volume, relative | `>= 50%` of median of the last 7 snapshots | `--limit`, no history |
| Uniqueness | no duplicate `job_id` | |
| Completeness | `job_title`, `posted_date`, `url` filled on `>= 95%` of jobs | |
| Descriptions | `job_description` filled on `>= 80%` of jobs | `--no-descriptions` |

Keywords are the raw tokens of each job **title** (stopwords and seniority noise
removed) — no curated tech list, no aliasing.

## Run locally

```bash
uv venv --python 3.11
uv pip install -r requirements.txt

uv run python scrape.py --limit 10        # quick test
uv run python scrape.py                    # full Gold Coast IT scrape

python -m http.server                      # then open http://localhost:8000
```

Flags: `--limit N`, `--no-descriptions`, `--out DIR`, `--delay SECONDS`.

## Test

```bash
./init.sh                                  # syntax, JSON, feature lifecycle, cache-bust, pytest + node --test (100% coverage floors)
uv run --no-project --with-requirements requirements-dev.txt pre-commit install   # once per clone
```

Dev deps (`requirements-dev.txt`): `pytest>=8,<9`, `pytest-cov>=5,<7`, `pre-commit>=3,<5`. JS tests: Node `>=22.8`, no npm deps.
CI (`.github/workflows/test.yml`) runs `./init.sh` on PRs and non-data pushes to `main`.
Agent workflow: `CLAUDE.md`.

## Automation

`.github/workflows/scrape.yml` runs daily at 06:00 AEST (and on manual dispatch),
installs deps with [uv](https://docs.astral.sh/uv/), runs the scraper, and commits
`data/` if anything changed.

Repo settings required once:
- **Actions → Workflow permissions → Read and write** (so the Action can commit).
- **Pages** enabled (source: `main` / root) to serve `index.html`.
