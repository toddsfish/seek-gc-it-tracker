#!/usr/bin/env bash
# Baseline verification. Must pass before starting and before claiming done.
set -euo pipefail
cd "$(dirname "$0")"

# Run one named check; stop on first failure.
check() {
  local name="$1"
  shift
  echo "=== ${name}"
  "$@"
}

check "scrape.py compiles"   python3 -m py_compile scrape.py
check "app.js syntax"        node --check app.js
check "lib.js syntax"        node --check lib.js
check "latest.json valid"    python3 -m json.tool data/latest.json /dev/null
check "manifest.json valid"  python3 -m json.tool data/manifest.json /dev/null
check "feature lifecycle"    python3 tools/check_features.py

# Stale-asset guard: script tags must carry a ?v= cache-bust (see commit 05e784b).
check "app.js cache-bust"    grep -qE 'src="app\.js\?v=[^"]+"' index.html
check "purify cache-bust"    grep -qE 'src="purify\.min\.js\?v=[^"]+"' index.html
check "lib.js cache-bust"    grep -qE 'src="lib\.js\?v=[^"]+"' index.html

# JS unit tests: node built-in runner + coverage, 100% floor on lib.js (Node >= 22.8).
check "js tests + coverage"  node --test --experimental-test-coverage \
  --test-coverage-include=lib.js \
  --test-coverage-lines=100 --test-coverage-branches=100 --test-coverage-functions=100 \
  'tests/*.test.js'

# Unit tests; coverage floor (100%) set in pyproject.toml. Ephemeral env, no setup needed.
check "unit tests + coverage" uv run --quiet --no-project --with-requirements requirements-dev.txt pytest -q

echo "=== OK"
