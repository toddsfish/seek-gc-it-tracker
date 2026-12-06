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
data/                         bot-owned snapshots (latest.json, <date>.json, manifest.json)
index.html                    page shell, strict CSP, loads purify.min.js + app.js
app.js                        fetch manifest/latest, diff vs previous, render tables
```

## Invariants

- **Never hand-edit `data/`.** The Action commits it daily; conflicts break the time-series. Use `scrape.py --out <tmp>` for local test output.
- **Bump `?v=N` in `index.html`** whenever `app.js` or `purify.min.js` changes (stale-asset bug, commit 05e784b).
- **CSP**: no inline `<script>`, no external origins. Keep `script-src 'self'`.
- **Untrusted HTML**: `job_description` must pass through DOMPurify before insertion.
- **Scraper deps**: `requests` only. Adding a dependency needs user approval.
- **Data contract** (`latest.json` shape) changes → update README in the same commit; `app.js` must still read older dated snapshots.
- Don't run a full scrape casually: it hits Seek. Use `--limit 10 --no-descriptions --out "$CLAUDE_JOB_DIR/tmp"` or similar.

## Working Rules

- One feature at a time from `feature_list.json`; stay in its scope.
- UI changes: verify in browser (`python -m http.server`, open http://localhost:8000), check console for CSP errors.

## Definition of Done

A feature is done only when:
- Behavior implemented, nothing outside its scope touched.
- `./init.sh` passes.
- UI changes verified in browser; scraper changes verified with a `--limit` run.
- Evidence recorded in `feature_list.json`.

## End of Session

Update `progress.md` and `feature_list.json`, commit. Leave a clean tree that passes `./init.sh`.

## Verification

`./init.sh` runs:
- `python3 -m py_compile scrape.py`
- `node --check app.js`
- JSON validity of `data/latest.json`, `data/manifest.json`
- `?v=` cache-bust present on `app.js` and `purify.min.js` script tags

## Escalation

Ask the user on: new dependencies, data contract changes, workflow/permissions changes, anything touching `data/`.
