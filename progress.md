# Progress

Newest entry on top. Keep entries short.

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
