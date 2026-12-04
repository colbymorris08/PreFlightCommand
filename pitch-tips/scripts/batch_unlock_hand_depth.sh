#!/bin/bash
# Batch unlock CF hand-depth (hand_gap_at_lift + hand_vis_at_lift) for MLB arms
# that currently only have Savant tip features.csv — no pose wrist landmarks yet.
#
# Why ~286 looked "impossible": their PoC dirs never ran track → primitives.
# Wrist landmarks ARE measurable on CF (see Straily/Miller/Roupp/Webb/Gausman/Pfaadt).
#
# Usage:
#   ./scripts/batch_unlock_hand_depth.sh              # next 8 arms (default)
#   ./scripts/batch_unlock_hand_depth.sh 20           # next 20
#   ONLY=logan_webb,kevin_gausman ./scripts/batch_unlock_hand_depth.sh
#
# Per arm (default --limit 80 CF clips): ~15–25 min track + archive, ~100–250 MB
# peak disk (clips purged after Release upload). ~265 arms left ≈ 65–110
# CPU-hours serialized (~3–5 overnight nights); disk stays <1 GB if one-at-a-time.
set -u
ROOT="/Users/colbymorris/apexstats/pitch-tips"
CV="$ROOT/cv"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export PYTHONPATH="$CV"
export MPLCONFIGDIR=/tmp/mpl
LOG="$ROOT/runs/batch_unlock_hand_depth.log"
LIMIT="${1:-8}"
CLIP_LIMIT="${CLIP_LIMIT:-80}"

log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" | tee -a "$LOG"; }

log "=== batch unlock hand depth (arms=$LIMIT clip_limit=$CLIP_LIMIT) ==="

python3 -u <<PY 2>&1 | tee -a "$LOG"
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path("$ROOT")
sys.path.insert(0, str(ROOT / "scripts"))
from publish_hand_insertion_all import (
    catcher_ids,
    has_hand_feature,
    has_landmark_tracks,
    is_pitcher,
    resolve_work,
)

LIMIT = int("$LIMIT")
CLIP_LIMIT = int("$CLIP_LIMIT")
ONLY = {x.strip() for x in os.environ.get("ONLY", "").split(",") if x.strip()}

doc = json.loads((ROOT / "demo.json").read_text())
catchers = catcher_ids(doc)
cands = []
for pid, card in doc["players"].items():
    if ONLY and pid not in ONLY:
        continue
    if not is_pitcher(card, pid, catchers):
        continue
    tips = card.get("tips") or []
    if has_hand_feature(tips, "hand_gap_at_lift") and has_hand_feature(tips, "hand_vis_at_lift"):
        continue
    work = resolve_work(pid, card)
    if work is None or not (work / "features.csv").is_file():
        continue
    # Skip if already has landmark tracks (publish-only path)
    already = has_landmark_tracks(work)
    n = len(pd.read_csv(work / "features.csv", usecols=["play_id"]))
    tier = (card.get("tier") or "").lower()
    pri = 0 if card.get("picked") else 1
    tr = {"elite": 0, "operational": 1}.get(tier, 2)
    cands.append((0 if already else 1, pri, tr, -n, pid, str(work), already))

cands.sort()
print(f"candidates={len(cands)} taking={min(LIMIT, len(cands))}", flush=True)
for _, _, _, _, pid, work, already in cands[:LIMIT]:
    print(f"ARM_START {pid} already_tracks={already} {work}", flush=True)
    if not already:
        subprocess.run(
            [
                sys.executable, "-u", str(ROOT / "scripts" / "retrack_from_features.py"),
                "--run-dir", work, "--limit", str(CLIP_LIMIT),
                "--build-primitives", "--archive-clips",
            ],
            check=False,
        )
    else:
        subprocess.run(
            [sys.executable, "-u", "-m", "preflight.primitives", "--run-dir", work],
            cwd=str(ROOT / "cv"),
            check=False,
        )
    subprocess.run(
        [
            sys.executable, "-u", str(ROOT / "scripts" / "publish_hand_insertion_all.py"),
            "--build-primitives", "--allow-thin-holdout", "--only", pid,
        ],
        cwd=str(ROOT / "cv"),
        check=False,
    )
    print(f"ARM_DONE {pid}", flush=True)
PY

log "=== batch pass complete — commit demo.json and subtree-push PreFlightPitchTips when ready ==="
log "Next: ONLY=... $0   or   $0 20"
