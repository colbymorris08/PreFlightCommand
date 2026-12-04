#!/bin/bash
# Parallel CF hand-depth unlock (portable macOS bash 3.2).
# Usage: CLIP_LIMIT=80 PARALLEL=2 WAVE=16 ./scripts/batch_unlock_parallel.sh
set -u
ROOT="/Users/colbymorris/apexstats/pitch-tips"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export PYTHONPATH="$ROOT/cv"
export MPLCONFIGDIR=/tmp/mpl
LOG="$ROOT/runs/batch_unlock_hand_depth.log"
QUEUE="$ROOT/runs/batch_unlock_queue_deduped.txt"
CLIP_LIMIT="${CLIP_LIMIT:-80}"
PARALLEL="${PARALLEL:-2}"
WAVE="${WAVE:-16}"
PY=/opt/homebrew/bin/python3

log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" | tee -a "$LOG"; }

unlock_one() {
  local pid="$1" work="$2" aliases="$3"
  local alog="$ROOT/runs/batch_unlock_${pid}.log"
  log "ARM_START $pid work=$work aliases=$aliases"
  "$PY" -u "$ROOT/scripts/retrack_from_features.py" \
    --run-dir "$work" --limit "$CLIP_LIMIT" --build-primitives --archive-clips \
    >>"$alog" 2>&1
  local rc=$?
  log "ARM_TRACK_DONE $pid rc=$rc"
  local old_ifs="$IFS"
  IFS=,
  set -- $aliases
  IFS="$old_ifs"
  local a
  for a in "$@"; do
    "$PY" -u "$ROOT/scripts/publish_hand_insertion_all.py" \
      --build-primitives --allow-thin-holdout --only "$a" \
      >>"$alog" 2>&1 || true
  done
  find "$work/clips" -name '*.mp4' -delete 2>/dev/null || true
  log "ARM_DONE $pid"
}

count_both() {
  "$PY" - <<'PY'
import json, sys
from pathlib import Path
sys.path.insert(0, "/Users/colbymorris/apexstats/pitch-tips/scripts")
from publish_hand_insertion_all import catcher_ids, has_hand_feature, is_pitcher
doc = json.loads(Path("/Users/colbymorris/apexstats/pitch-tips/demo.json").read_text())
c = catcher_ids(doc)
both = 0
for pid, card in doc["players"].items():
    if not is_pitcher(card, pid, c):
        continue
    tips = card.get("tips") or []
    if has_hand_feature(tips, "hand_gap_at_lift") and has_hand_feature(tips, "hand_vis_at_lift"):
        both += 1
print(both)
PY
}

log "=== parallel batch unlock PARALLEL=$PARALLEL CLIP_LIMIT=$CLIP_LIMIT WAVE=$WAVE ==="
# Load first WAVE lines
n=0
pids=""
works=""
aliases_list=""
while IFS= read -r line || [ -n "$line" ]; do
  [ -z "$line" ] && continue
  n=$((n + 1))
  [ "$n" -gt "$WAVE" ] && break
  pid=$(printf '%s' "$line" | cut -f1)
  work=$(printf '%s' "$line" | cut -f2)
  aliases=$(printf '%s' "$line" | cut -f3)
  pids="$pids|$pid"
  works="$works|$work"
  aliases_list="$aliases_list|$aliases"
done < "$QUEUE"

# Strip leading |
pids=${pids#|}
works=${works#|}
aliases_list=${aliases_list#|}

# Convert to arrays via IFS
old_ifs="$IFS"
IFS='|'
set -- $pids
pid_arr=("$@")
set -- $works
work_arr=("$@")
set -- $aliases_list
alias_arr=("$@")
IFS="$old_ifs"

total=${#pid_arr[@]}
log "loaded $total arms from queue"
i=0
while [ "$i" -lt "$total" ]; do
  bg_pids=""
  j=0
  while [ "$j" -lt "$PARALLEL" ] && [ "$i" -lt "$total" ]; do
    unlock_one "${pid_arr[$i]}" "${work_arr[$i]}" "${alias_arr[$i]}" &
    bg_pids="$bg_pids $!"
    i=$((i + 1))
    j=$((j + 1))
  done
  for bp in $bg_pids; do
    wait "$bp" || true
  done
  both=$(count_both)
  log "PROGRESS both_hand=$both after_wave_arms=$i/$total"
  df -h /System/Volumes/Data | tail -1 | tee -a "$LOG"
  avail=$(df -g /System/Volumes/Data | awk 'NR==2{print $4}')
  if [ "${avail:-0}" -lt 8 ]; then
    log "DISK_LOW avail=${avail}G — pausing batch"
    break
  fi
done
log "=== parallel batch wave complete both=$(count_both) ==="
