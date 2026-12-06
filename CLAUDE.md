# CLAUDE.md

Git-scraper: daily GitHub Action scrapes Seek Gold Coast IT jobs → `data/*.json`; static page (`index.html` + `app.js`) renders it via GitHub Pages. See README.md for data contract.

## Startup Workflow

Before writing code:

1. `./init.sh` — baseline must pass before new work.
2. Read `feature_list.json` (source of truth) and `progress.md`.
3. `git log --oneline -10 -- ':!data'` — recent non-data commits.

## Layout

```
.github/workflows/scrape.yml  daily 20:00 UTC → scrape.py → commit data/
scrape.py                     Seek search + GraphQL → data/latest.json, rotates prior day, writes manifest.json
quality.py                    snapshot quality gate; scrape.main exits 1 before writing on failure
history.py                    per-date total_jobs + new_jobs → quality baseline + manifest history
data/                         bot-owned snapshots (latest.json, <date>.json, manifest.json)
index.html                    page shell, strict CSP, loads purify.min.js, lib.js, app.js
lib.js                        pure page logic (filter, sort, diff, escape, chart geometry, new-ads rolling mean), unit tested
app.js                        DOM + fetch only; calls TrackerLib from lib.js
```

## Invariants

- **Never hand-edit `data/`.** The Action commits it daily; conflicts break the time-series. Use `scrape.py --out <tmp>` for local test output.
- **Bump `?v=N` in `index.html`** whenever `app.js`, `lib.js` or `purify.min.js` changes (stale-asset bug, commit 05e784b).
- **CSP**: no inline `<script>`, no external origins. Keep `script-src 'self'`.
- **Untrusted HTML**: `job_description` must pass through DOMPurify before insertion.
- **Scraper deps**: `requests` only. Adding a dependency needs user approval. Dev/test deps go in `requirements-dev.txt`.
- **Tests**: unit tests must pass with 100% coverage: `scrape.py`, `quality.py`, `history.py`, `tools/` via pytest (`fail_under` in `pyproject.toml`); `lib.js` via `node --test` (thresholds in `init.sh`). New page logic goes in `lib.js`, not `app.js`. New behavior ships with tests; never lower the floor or add `# pragma: no cover` without user approval. No network in tests: use `FakeSession`.
- **Data contract** (`latest.json` shape) changes → update README in the same commit; `app.js` must still read older dated snapshots.
- Don't run a full scrape casually: it hits Seek. Use `--limit 10 --no-descriptions --out "$CLAUDE_JOB_DIR/tmp"` or similar.

## Working Rules

- One feature at a time from `feature_list.json`; stay in its `scope.in`, never touch `scope.out`.

## Feature Lifecycle

Each feature in `feature_list.json` carries: `description` (what), `why` (context), `scope` (`in`/`out`), `acceptance` (testable criteria), `plan` (steps), `evidence` (one entry per acceptance criterion). `tools/check_features.py` (run by `./init.sh`) enforces:

```
not-started ─▶ planned ─▶ in-progress ─▶ done
what, why,     + plan      deps done      + evidence per
scope,                                      acceptance criterion
acceptance
```

- **Adding**: write what, why, scope and acceptance; status `not-started`.
- **Before code**: write the plan, set `planned`, commit. Plan changes mid-feature → update the plan first.
- **Starting**: set `in-progress`. **Finishing**: evidence for each criterion, set `done`.
- UI changes: verify in browser (`python -m http.server`, open http://localhost:8000), check console for CSP errors.

## Definition of Done

A feature is done only when every applicable box holds.

**Always**
- [ ] Every `acceptance` criterion met; no files outside `scope.in` changed.
- [ ] `./init.sh` passes.
- [ ] `git diff --quiet HEAD -- data/` (no hand edits to bot-owned data).
- [ ] README updated in the same commit if inputs, outputs, commands or the data contract changed.
- [ ] Committed (Conventional Commits, via the commit-message skill).
- [ ] `feature_list.json`: `status: "done"`, one `evidence` entry per `acceptance` criterion (check + result).
- [ ] `progress.md`: entry added (done, evidence, next, risks).

**`app.js` / `lib.js` / `index.html` / `purify.min.js` changed**
- [ ] `?v=N` bumped for each changed asset.
- [ ] Loaded at http://localhost:8000: renders, console has no errors or CSP violations.
- [ ] An older dated snapshot (date selector) still renders.

**`scrape.py` changed**
- [ ] Tests added/updated in `tests/test_scrape.py`; coverage stays 100%.
- [ ] `uv run python scrape.py --limit 10 --out "$CLAUDE_JOB_DIR/tmp"` exits 0.
- [ ] Output `latest.json` keeps the README contract keys (`date`, `region`, `total_jobs`, `keywords`, `jobs`).

**`.github/workflows/` changed**
- [ ] User approved the change before commit.

Evidence example: `["node --test: 24 passed, lib.js 100% lines/branches/functions", "browser: latest + 2026-11-15 render, console clean"]`.

## End of Session

Update `progress.md` and `feature_list.json`, commit. Leave a clean tree that passes `./init.sh`.

## Verification

`./init.sh` runs:
- `python3 -m py_compile scrape.py`
- `node --check app.js`
- JSON validity of `data/latest.json`, `data/manifest.json`
- `?v=` cache-bust present on `app.js` and `purify.min.js` script tags
- `pytest` + coverage floor (ephemeral `uv` env, no setup)

Enforced by a `pre-commit` hook (`.pre-commit-config.yaml`) and CI (`.github/workflows/test.yml`), both calling `./init.sh`.

## Escalation

Ask the user on: new dependencies, data contract changes, workflow/permissions changes, anything touching `data/`.
