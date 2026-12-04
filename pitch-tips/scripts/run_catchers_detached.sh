#!/bin/bash
# Launch NL West catcher mitt-target queue (detached).
# From anywhere:
#   /Users/colbymorris/apexstats/pitch-tips/scripts/run_catchers_detached.sh
set -euo pipefail
ROOT="/Users/colbymorris/apexstats/pitch-tips"
cd "$ROOT"
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
export MPLCONFIGDIR=/tmp/mpl
export PYTHONPATH="$ROOT/cv"
export PYTHONUNBUFFERED=1
unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy
unset GIT_HTTP_PROXY GIT_HTTPS_PROXY SOCKS_PROXY SOCKS5_PROXY socks_proxy socks5_proxy

# Prefer Python for the connectivity check — curl DNS can fail while requests works.
echo "Checking MLB API (python)…"
if ! /opt/homebrew/bin/python3 - <<'PY'
import sys, requests
try:
    r = requests.get(
        "https://statsapi.mlb.com/api/v1/people/672515",
        headers={"User-Agent": "PreflightCV/0.6"},
        timeout=25,
    )
    ok = r.ok and "people" in r.text
except Exception as e:
    print("network error:", e)
    ok = False
sys.exit(0 if ok else 2)
PY
then
  echo "WARNING: statsapi check failed — launching anyway (queue may still work)."
else
  echo "NETWORK OK"
fi

exec /opt/homebrew/bin/python3 scripts/launch_detached.py --log catcher_queue.log \
  /opt/homebrew/bin/python3 -u -m preflight.run_nlwest_catchers --force "$@"
