#!/usr/bin/env python3
"""
Equal-strength sample expand for Ray / Straily / Scolari (Roupp bar).

Runs multi-season Savant expands + Synergy max clips, purges tracked clips
between phases, then rebuilds primitives + spot_diff. Does NOT publish tips —
call equal_strength_remine.py / merge only after the Roupp bar clears.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CV = ROOT / "cv"
PYTHON = sys.executable
ENV = {
    **os.environ,
    "PYTHONPATH": str(CV),
    "MPLCONFIGDIR": "/tmp/mpl",
    "PYTHONUNBUFFERED": "1",
}

# Target: Roupp-scale+ multi-game samples across available video seasons.
RAY_JOBS = [
    ("Robbie Ray", 592662, 2026, 35),
    ("Robbie Ray", 592662, 2025, 36),
    ("Robbie Ray", 592662, 2024, 7),
]
STRAILY_JOBS = [
    ("Dan Straily", 573185, 2019, 18),
    ("Dan Straily", 573185, 2016, 20),  # CU-rich
    ("Dan Straily", 573185, 2017, 18),
    ("Dan Straily", 573185, 2018, 16),
    ("Dan Straily", 573185, 2022, 4),
]
WORK = {
    "Robbie Ray": ROOT / "runs" / "robbie_ray_poc",
    "Dan Straily": ROOT / "runs" / "dan_straily_poc",
    "Cal Scolari": ROOT / "runs" / "cal_scolari_poc",
}


def _log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def _purge(work: Path) -> None:
    sys.path.insert(0, str(CV))
    from preflight.clip_release import archive_then_purge_tracked_clips
    from preflight.disk_guard import free_gb

    arch = archive_then_purge_tracked_clips(work, keep_per_arm=0, require_upload=True)
    _log(
        f"archive {work.name}: ok={arch.get('ok')} purged={arch.get('purged', 0)} "
        f"url={arch.get('url') or arch.get('error')} free_gb={free_gb():.1f}"
    )


def _run_poc(pitcher: str, mlbam: int, season: int, games: int, work: Path) -> int:
    _log(f"Savant expand: {pitcher} season={season} games={games} → {work.name}")
    cmd = [
        PYTHON, "-u", "-m", "preflight.run_poc",
        "--pitcher", pitcher,
        "--mlbam", str(mlbam),
        "--season", str(season),
        "--games", str(games),
        "--work", str(work),
    ]
    return subprocess.call(cmd, cwd=str(CV), env=ENV)


def _run_scolari(max_clips: int = 500) -> int:
    work = WORK["Cal Scolari"]
    _log(f"Synergy expand: Cal Scolari max_clips={max_clips} seasons=2025,2026")
    cmd = [
        PYTHON, "-u", "-m", "preflight.run_college_synergy",
        "--school", "Oregon Ducks",
        "--pitcher", "Cal Scolari",
        "--work", str(work),
        "--max-clips", str(max_clips),
        "--season-years", "2025", "2026",
    ]
    return subprocess.call(cmd, cwd=str(CV), env=ENV)


def _rebuild_primitives_spot(arms: list[Path]) -> None:
    dirs = [str(p) for p in arms if p.is_dir()]
    if not dirs:
        return
    _log(f"Rebuild primitives: {dirs}")
    subprocess.call(
        [PYTHON, "-u", "-m", "preflight.primitives", "--run-dir", *dirs],
        cwd=str(CV),
        env=ENV,
    )
    _log(f"Rebuild spot_diff: {dirs}")
    subprocess.call(
        [
            PYTHON, "-u", "-m", "preflight.spot_diff",
            "--allow-unready",
            "--run-dir", *dirs,
            "--out", str(ROOT / "runs" / "spot_diff_equal_strength.json"),
        ],
        cwd=str(CV),
        env=ENV,
    )


def _n_tracked(work: Path) -> int:
    feat = work / "features.csv"
    if not feat.is_file():
        return 0
    return max(0, sum(1 for _ in feat.open()) - 1)


def main() -> int:
    log_path = ROOT / "runs" / "equal_strength_expand.log"
    _log(f"Equal-strength expand starting → {log_path}")

    # 1) Scolari first (Synergy, smaller absolute pool, unblocks college holdout)
    rc = _run_scolari(max_clips=500)
    _log(f"Scolari expand exit={rc} n_tracked≈{_n_tracked(WORK['Cal Scolari'])}")
    _purge(WORK["Cal Scolari"])

    # 2) Ray seasons
    for pitcher, mlbam, season, games in RAY_JOBS:
        work = WORK[pitcher]
        before = _n_tracked(work)
        rc = _run_poc(pitcher, mlbam, season, games, work)
        after = _n_tracked(work)
        _log(f"{pitcher} {season}: exit={rc} tracked {before} → {after}")
        _purge(work)

    # 3) Straily seasons
    for pitcher, mlbam, season, games in STRAILY_JOBS:
        work = WORK[pitcher]
        before = _n_tracked(work)
        rc = _run_poc(pitcher, mlbam, season, games, work)
        after = _n_tracked(work)
        _log(f"{pitcher} {season}: exit={rc} tracked {before} → {after}")
        _purge(work)

    arms = [WORK["Robbie Ray"], WORK["Dan Straily"], WORK["Cal Scolari"]]
    _rebuild_primitives_spot(arms)

    summary = {
        "finished_at": time.time(),
        "n_tracked": {name: _n_tracked(path) for name, path in WORK.items()},
    }
    (ROOT / "runs" / "equal_strength_expand_summary.json").write_text(
        json.dumps(summary, indent=2)
    )
    _log(f"DONE {json.dumps(summary)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
