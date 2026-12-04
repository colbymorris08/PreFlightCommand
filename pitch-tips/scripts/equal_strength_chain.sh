#!/bin/bash
set -u
ROOT=/Users/colbymorris/apexstats/pitch-tips
CV=$ROOT/cv
export PYTHONPATH=$CV MPLCONFIGDIR=/tmp/mpl PYTHONUNBUFFERED=1
LOG=$ROOT/runs/equal_strength_ray_straily.log
cd "$CV"

purge() {
  python3 - <<PY
from pathlib import Path
import sys
sys.path.insert(0,".")
from preflight.clip_release import archive_then_purge_tracked_clips
from preflight.disk_guard import free_gb
arch=archive_then_purge_tracked_clips(Path("$1"), keep_per_arm=0, require_upload=True)
print(f"archive $1 ok={arch.get('ok')} purged={arch.get('purged',0)} url={arch.get('url') or arch.get('error')} free_gb={free_gb():.1f}", flush=True)
PY
}

run_one() {
  local name="$1" mlbam="$2" season="$3" games="$4" work="$5"
  echo "[$(date +%H:%M:%S)] === $name $season games=$games ===" | tee -a "$LOG"
  python3 -u -m preflight.run_poc --pitcher "$name" --mlbam "$mlbam" --season "$season" --games "$games" --work "$ROOT/runs/$work" 2>&1 | tee -a "$LOG"
  purge "$ROOT/runs/$work"
}

# Wait for current Ray 2026 job if running
while pgrep -f "preflight.run_poc.*Robbie Ray.*2026" >/dev/null 2>&1; do
  echo "[$(date +%H:%M:%S)] waiting for Ray 2026..." | tee -a "$LOG"
  sleep 120
done
purge "$ROOT/runs/robbie_ray_poc"

run_one "Robbie Ray" 592662 2025 36 robbie_ray_poc
run_one "Robbie Ray" 592662 2024 7 robbie_ray_poc
run_one "Dan Straily" 573185 2019 18 dan_straily_poc
run_one "Dan Straily" 573185 2016 20 dan_straily_poc
run_one "Dan Straily" 573185 2017 18 dan_straily_poc
run_one "Dan Straily" 573185 2018 16 dan_straily_poc
run_one "Dan Straily" 573185 2022 4 dan_straily_poc

echo "[$(date +%H:%M:%S)] remine primitives+spot_diff+evaluate" | tee -a "$LOG"
cd "$ROOT"
python3 -u -m preflight.primitives --run-dir runs/robbie_ray_poc runs/dan_straily_poc runs/cal_scolari_poc 2>&1 | tee -a "$LOG"
python3 -u -m preflight.spot_diff --allow-unready --run-dir runs/robbie_ray_poc runs/dan_straily_poc runs/cal_scolari_poc --out runs/spot_diff_equal_strength.json 2>&1 | tee -a "$LOG"
python3 scripts/equal_strength_evaluate.py 2>&1 | tee -a "$LOG"
# clear auto tips if any; keep unpublished unless bar clears
python3 - <<'PY'
import json
from pathlib import Path
rep=json.loads(Path('runs/equal_strength_bar_report.json').read_text())
for name, slug in [('Robbie Ray','robbie_ray_poc'),('Dan Straily','dan_straily_poc'),('Cal Scolari','cal_scolari_poc')]:
  arm=rep['arms'][name]
  p=Path('runs')/slug/'report.json'
  r=json.loads(p.read_text())
  clears=arm.get('n_clear_quantitative_bar') or 0
  if clears==0:
    former=r.get('tips') or []
    r['tips']=[]
    r['n_tips']=0
    r['unpublished_audit']={
      'reason': f'Equal-strength 2026-10-03: after multi-season expand, 0 tips clear Roupp quantitative bar (holdout≥0.75 + nType≥25 + cell n≥60 + sep≥3×). n_tracked={arm.get("n_tracked")} games={arm.get("n_games")}.',
      'former_tips': former[:8],
      'candidates_sep_ge_3': arm.get('n_candidates_sep_ge_3'),
    }
    p.write_text(json.dumps(r, indent=2, default=str))
    print(name, 'kept unpublished')
  else:
    print(name, 'HAS', clears, 'quantitative clears — needs visual QA before publish')
print('chain complete')
PY
echo "[$(date +%H:%M:%S)] CHAIN DONE" | tee -a "$LOG"
