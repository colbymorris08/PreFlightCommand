#!/usr/bin/env bash
# Safe laptop cleanup for Preflight / apexstats work (does NOT touch demo.json,
# board JSON, primitives, or GitHub Pages showcase paths under media/video on remote).
#
# Usage:
#   ./scripts/free_local_disk.sh              # dry-run (print only)
#   ./scripts/free_local_disk.sh --apply      # delete listed paths
#
# PoC clips: run archive first — ./scripts/archive_poc_clips.py --all

set -euo pipefail

APPLY=0
[[ "${1:-}" == "--apply" ]] && APPLY=1

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

declare -a TARGETS=(
  "/tmp/PreFlightPitchTips_ghpages"
  "/tmp/PreFlightPitchTips_batch1"
  "$ROOT/runs/league_run_retrack.log"
  "$ROOT/runs/_visual_qa"
  "$ROOT/runs/college_jobs"
)

# Optional user caches (large, reproducible)
declare -a CACHE_TARGETS=(
  "$HOME/Library/Caches/ms-playwright"
  "$HOME/Library/Caches/com.todesktop.230313mzl4w4u92.ShipIt"
  "$HOME/Library/Caches/Google"
  "$HOME/Library/Caches/synergy.baseball"
)

freed=0
delete_path() {
  local p="$1"
  if [[ ! -e "$p" ]]; then
    return
  fi
  local sz
  sz=$(du -sk "$p" 2>/dev/null | cut -f1 || echo 0)
  echo "  $(( sz / 1024 ))M  $p"
  if [[ "$APPLY" -eq 1 ]]; then
    rm -rf "$p"
    freed=$((freed + sz))
  fi
}

echo "=== Before ==="
df -h /

echo ""
echo "=== PoC clip archive (upload → verify → purge) ==="
echo "  cd $ROOT && python3 scripts/archive_poc_clips.py --all"

echo ""
echo "=== Reclaimable paths (Preflight / tmp) ==="
for p in "${TARGETS[@]}"; do delete_path "$p"; done

echo ""
echo "=== Optional caches (set FREE_DISK_CACHES=1 to include) ==="
if [[ "${FREE_DISK_CACHES:-0}" == "1" ]]; then
  for p in "${CACHE_TARGETS[@]}"; do delete_path "$p"; done
else
  echo "  (skipped — export FREE_DISK_CACHES=1 to purge playwright / Cursor ShipIt caches)"
fi

if [[ "${LOCAL_MEDIA_PURGE:-0}" == "1" ]]; then
  echo ""
  echo "=== Local showcase media/video (still on GitHub Pages + git) ==="
  if [[ "$APPLY" -eq 1 ]]; then
    find "$ROOT/media/video" -maxdepth 1 -name '*.mp4' -delete 2>/dev/null || true
    echo "  cleared pitch-tips/media/video/*.mp4 (restore: git checkout HEAD -- pitch-tips/media/video/<file>)"
  else
    echo "  would delete: $(find "$ROOT/media/video" -maxdepth 1 -name '*.mp4' 2>/dev/null | wc -l | tr -d ' ') mp4s under media/video/"
  fi
fi

if [[ "$APPLY" -eq 1 ]]; then
  echo ""
  echo "=== After (freed ~$(( freed / 1024 / 1024 )) GB from listed paths) ==="
  df -h /
fi
