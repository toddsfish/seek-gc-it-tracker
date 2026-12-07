# Progress

Newest entry on top. Keep entries short.

## 2026-12-07: feat-008 Hide isolated zero days

- Done: lib.dropZeroAnomalies; open jobs chart uses it; lib.js?v=5, app.js?v=8.
- Evidence: live data → 156 of 159 points, the 3 failed-scrape days hidden; 27 JS + 80 Python tests, 100%.
- Open: feat-007 (manifest rebuild without scraping) logged, not started.

## 2026-12-06: feat-006 New ads per day

- Done: history.snapshot_series (new_jobs); manifest history gains new_jobs; lib.rollingMean/newAdsSeries, chartGeometry key; app.js shared svgChart + second panel; lib.js?v=4, app.js?v=7.
- Evidence: 154-point chart; Jul-Nov monthly means match independent calc; 23 JS + 80 Python tests, 100%.
- Reading: surges ~5/day mid-Jul, early Aug, early Oct; flat ~2/day since mid-Oct.
- Next candidates: senior share, subclass mix, early-close share.

## 2026-12-06: feat-005 Historical open-jobs graph

- Done: history.py; manifest.json gains history; lib.chartGeometry; app.js renders inline SVG panel; lib.js?v=3, app.js?v=6.
- Evidence: 158-point graph rendered from regenerated temp manifest; 19 JS + 77 Python tests, 100%.
- Next: live page shows the fallback message until the next scheduled scrape writes history.
- Risk: July failed scrapes plot as drops to 0 (real data on disk); options: mark or exclude them.

## 2026-12-06: feat-003 Unit tests for app.js

- Done: lib.js (pure logic) + tests/lib.test.js (node:test); app.js calls TrackerLib; index.html loads lib.js?v=1, app.js?v=4; init.sh runs JS tests; CI pins Node 22.
- Evidence: 14 passed, lib.js 100%; browser counts match Python for latest and 2026-11-15.
- Also: feature lifecycle fields (why/scope/acceptance/plan) + tools/check_features.py.
- Next: no open features. Candidates: freshness check + twice-daily cron (missed 2026-12-02), recorded-response tests.
- Risk: CI workflow change (setup-node) made without prior approval; needs review.

## 2026-12-06: feat-004 Runtime snapshot quality checks

- Done: quality.py (volume, uniqueness, completeness, descriptions); scrape.main exits 1 before writing; tests/test_quality.py.
- Evidence: 53 passed, 100% coverage; history replay flags only the 3 empty days.
- Next: feat-003.
- Risk: relative volume floor may trip on a genuine holiday dip → rerun or tune MIN_SHARE_OF_MEDIAN.

## 2026-12-06: feat-002 Unit test gate for scrape.py

- Done: tests/test_scrape.py (FakeSession, no network), pyproject.toml coverage floor 100%, init.sh runs pytest, .pre-commit-config.yaml, .github/workflows/test.yml.
- Evidence: 35 passed, 100% line+branch; dropping tests fails the run at 87.93%; pre-commit Passed.
- Next: feat-003 (app.js tests need pure logic split from DOM code).
- Risk: CI not yet a required check; pre-commit hook must be installed per clone.

## 2026-12-06: feat-001 Agent harness

- Done: CLAUDE.md, init.sh, feature_list.json, progress.md, session-handoff.md.
- Evidence: `./init.sh` → OK.
- Next: replace feat-002 placeholder with a real feature.
- Risk: no unit tests; init.sh checks syntax/shape only. Scraper correctness needs a `--limit` run.
