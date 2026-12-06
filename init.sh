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
check "latest.json valid"    python3 -m json.tool data/latest.json /dev/null
check "manifest.json valid"  python3 -m json.tool data/manifest.json /dev/null
check "feature lifecycle"    python3 tools/check_features.py

# Stale-asset guard: script tags must carry a ?v= cache-bust (see commit 05e784b).
check "app.js cache-bust"    grep -qE 'src="app\.js\?v=[^"]+"' index.html
check "purify cache-bust"    grep -qE 'src="purify\.min\.js\?v=[^"]+"' index.html

# Unit tests; coverage floor (100%) set in pyproject.toml. Ephemeral env, no setup needed.
check "unit tests + coverage" uv run --quiet --no-project --with-requirements requirements-dev.txt pytest -q

echo "=== OK"
