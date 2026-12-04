# Catcher rework status (2026-09-14; tip source updated 2026-09-22)

## Fixed
- Overnight / `run_league.sh` no longer pass `--skip-catchers`.
- Bounded `parts_gear` pass: `catcher_boxes.enrich_track_boxes` + `track_clip(..., write_cmitt=True)` on catcher PoC (**legacy / command overlay**).
- **Catcher tip discovery now uses OpenCommand glove targets (`oc_target_*`)**, not `cmitt_*`. See `docs/catcher_opencommand_tips.md`.
- Catcher sanity gate accepts OpenCommand coverage (`n_oc_measured`) or legacy cmitt coverage; volume floor 24.
- `merge_demo` publishes catcher tips from gated `catcher_*_poc` runs (OpenCommand `tipsSource` when present).
- Dedicated runner: `python -m preflight.run_nlwest_catchers --force --source opencommand`.
- Clip purge after each catcher **cmitt** run; undecodable mp4s rejected via `is_decodable`.

## Remaining blockers
1. **MLB/Savant network** from this agent host often fails (DNS / proxy 403). OpenCommand path only needs StatsAPI for catalogs (or cached `pitch_catalog.json`).
2. **Stale catalogs** (games outside OC season window) yield 0 OC joins — use `--refresh-catalog`.
3. Legacy mitt detector coverage on ARI CF clips remains a cmitt-only concern; tip discovery no longer depends on it.

## Keep catchers on overnight
`scripts/overnight.sh` and `cv/run_league.sh` already omit `--skip-catchers`. Do not re-add it.
For a catcher-only OpenCommand pass:  
`python3 -u -m preflight.run_nlwest_catchers --force --source opencommand --refresh-catalog`
