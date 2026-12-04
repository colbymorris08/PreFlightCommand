#!/bin/bash
# Showcase re-track: Webb → Gausman → phase-3 batch; publish + preflight push after each arm.
set -u
ROOT="/Users/colbymorris/apexstats/pitch-tips"
CV="$ROOT/cv"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export PYTHONPATH="$CV"
export MPLCONFIGDIR=/tmp/mpl
WS="/Users/colbymorris/apexstats"
LOG="$ROOT/runs/retrack_showcase_chain.log"

log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" | tee -a "$LOG"; }

push_live() {
  local msg="$1"
  cd "$WS" || return 1
  git add pitch-tips/data/demo.json pitch-tips/demo.json || true
  git commit -m "$msg" 2>/dev/null || true
  log "committed locally: $msg (run preflight subtree push separately)"
}

publish_hand() {
  local pid="$1"
  cd "$CV" || return 1
  python3 -u ../scripts/publish_hand_insertion_all.py \
    --build-primitives --allow-thin-holdout --only "$pid" 2>&1 | tee -a "$LOG"
}

retrack_arm() {
  local run_dir="$1"
  local name
  name=$(basename "$run_dir")
  log "=== retrack $name ==="
  python3 -u "$ROOT/scripts/retrack_from_features.py" \
    --run-dir "$run_dir" --build-primitives --archive-clips 2>&1 | tee -a "$LOG"
}

# Phase 2 showcase
retrack_arm "$ROOT/runs/logan_webb_poc"
publish_hand logan_webb
publish_hand webb
push_live "feat(preflight): hand insertion for Logan Webb after CF re-track"

retrack_arm "$ROOT/runs/kevin_gausman_poc"
publish_hand kevin_gausman
push_live "feat(preflight): hand insertion for Kevin Gausman after CF re-track"

# Phase 3: picked / elite / operational (cap 8 arms this pass)
python3 - <<'PY' >> "$LOG" 2>&1
import json
import subprocess
from pathlib import Path
import pandas as pd
import sys
ROOT = Path("/Users/colbymorris/apexstats/pitch-tips")
sys.path.insert(0, str(ROOT / "scripts"))
from publish_hand_insertion_all import (
    catcher_ids, is_pitcher, resolve_work, has_hand_feature, has_landmark_tracks,
)

doc = json.loads((ROOT / "demo.json").read_text())
catchers = catcher_ids(doc)
cands = []
for pid, card in doc["players"].items():
    if not is_pitcher(card, pid, catchers):
        continue
    tips = card.get("tips") or []
    if has_hand_feature(tips, "hand_gap_at_lift") and has_hand_feature(tips, "hand_vis_at_lift"):
        continue
    work = resolve_work(pid, card)
    if work is None or has_landmark_tracks(work):
        continue
    if not (work / "features.csv").is_file():
        continue
    tier = (card.get("tier") or "").lower()
    if tier not in ("elite", "operational") and not card.get("picked"):
        continue
    n = len(pd.read_csv(work / "features.csv", usecols=["play_id"]))
    pri = 0 if card.get("picked") else 1
    tr = {"elite": 0, "operational": 1}.get(tier, 2)
    cands.append((pri, tr, -n, pid, str(work)))

cands.sort()
for _, _, _, pid, work in cands[:8]:
    print(f"PHASE3_START {pid} {work}", flush=True)
    subprocess.run(
        ["/opt/homebrew/bin/python3", "-u", str(ROOT / "scripts/retrack_from_features.py"),
         "--run-dir", work, "--build-primitives", "--archive-clips"],
        check=False,
    )
    subprocess.run(
        ["/opt/homebrew/bin/python3", "-u", str(ROOT / "scripts/publish_hand_insertion_all.py"),
         "--build-primitives", "--allow-thin-holdout", "--only", pid],
        cwd=str(ROOT / "cv"),
        check=False,
    )
PY

push_live "feat(preflight): phase-3 batch hand insertion after CF re-tracks"
log "=== showcase chain complete ==="
