# Catcher tips now use OpenCommand glove targets

**Change (2026-09):** Catcher pitch-tip discovery no longer uses Preflight
`cmitt_*` parts_gear mitt boxes. Tips gate on **OpenCommand** inferred mitt
targets (`oc_target_*`), joined to each catcher’s pitch catalog on `play_id`.

## Why
OpenCommand already solves broadcast glove CV → camera pose → glove XYZ →
empirical-Bayes target (inches at the plate). That is the same mitt-target
signal the command-tracking UI uses, and it covers ~season volume without a
second Savant clip + YOLO pass per pitch.

Legacy `cmitt_*` code stays for the command-tracking Preflight overlay and
`--source cmitt` A/B runs — it is **not** the tip-discern feature set.

## Features (`oc_target_*`)
Derived from `targets.csv.gz` (+ pbp descriptions for pitchouts):

| Column | Meaning |
|--------|---------|
| `oc_target_x_in` / `oc_target_z_in` | Inferred mitt target (inches) |
| `oc_target_naive_*` | Pre-shrink glove target |
| `oc_target_abs_x_in` | Absolute lateral offset |
| `oc_target_radial_in` | Distance from mid-zone reference |
| `oc_target_vs_plate_*` | Target − Statcast plate location |
| `oc_target_shrink_*` | Inferred − naive (EB pull) |

## Filters (unchanged product intent)
- **Pitch type** (pooled one-vs-rest)
- **Count buckets** (`early` / `hitter` / `neutral` / `pitcher` / `two_strike`)
- No runner / batter-side situation grid
- **Pitchouts**: flagged via `PO` or description text; summarized in `report.json → pitchouts`

## How to run

```bash
cd pitch-tips/cv
# Data already under command-tracking/data/opencommand/ (or):
# hf download tomdoyo/open-command --repo-type dataset \
#   --local-dir ../command-tracking/data/opencommand

# Full NL West cohort (OpenCommand; refresh stale catalogs)
python3 -m preflight.run_nlwest_catchers --force --source opencommand --refresh-catalog --sample 120

# Single catcher
python3 -m preflight.run_catcher_poc --name "Will Smith" --mlbam 669257 --team LAD \
  --source opencommand --sample 120 --refresh-catalog

# Legacy cmitt path (clips + parts_gear)
python3 -m preflight.run_nlwest_catchers --source cmitt --force
```

Artifacts per catcher: `runs/catcher_<slug>_poc/{features.csv,report.json}`  
Cohort summary: `runs/nlwest_catchers_opencommand_summary.json`  
Board merge: `python3 -m preflight.merge_demo` → `demo.json`

## Re-run results (2026-09-22, NL West, sample=120)

| Catcher | OC n | Validated ≥75% | Top leads | Pitchouts | Notes |
|---------|------|----------------|-----------|-----------|-------|
| Gabriel Moreno | 120 | 3 (FF height/count) | 5 | 0 | Strong FF via `oc_target_z_in` |
| James McCann | 120 | 1 (FF early) | 5 | 0 | |
| Will Smith | 120 | 0 | 5 near-miss | 0 | FS/KC radial/shrink leads |
| Elias Díaz | 120 | 0 | 5 | 0 | |
| Luis Campusano | 120 | 0 | 5 | 0 | |
| Patrick Bailey | 120 | 2 (SI radial) | 5 | 0 | |
| Drew Romo | 120 | 0 | 5 | 0 | |
| Austin Barnes | 0 | — | — | — | No 2026 game log / OC overlap |
| Curt Casali | 0 | — | — | — | No 2026 game log / OC overlap |
| Jacob Stallings | 0 | — | — | — | No 2026 game log / OC overlap |

Season OC pbp has ~29 description-flagged pitchouts; none overlapped these catcher catalogs.
Artifacts: `runs/catcher_*_poc/report.json`, `runs/nlwest_catchers_opencommand_summary.json`, board `demo.json`.
