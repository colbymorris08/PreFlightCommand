#!/usr/bin/env python3
"""Run one Oregon pitcher: synergy + primitives + spot_diff."""
from __future__ import annotations
import os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CV = ROOT / "cv"
sys.path.insert(0, str(CV))
os.environ["PYTHONPATH"] = str(CV)
os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl")
os.environ["PYTHONUNBUFFERED"] = "1"

from preflight.run_college_synergy import run_college_synergy  # noqa: E402

def main() -> int:
    name = sys.argv[1]
    slug = sys.argv[2]
    max_clips = int(sys.argv[3] if len(sys.argv) > 3 else 48)
    work = ROOT / "runs" / f"{slug}_poc"
    print(f"START {name} max={max_clips} → {work}", flush=True)
    r = run_college_synergy(
        "Oregon Ducks", name, work, max_clips=max_clips, season_years=[2025, 2026]
    )
    print(
        "RESULT",
        {k: r.get(k) for k in ("ok", "n_clips", "n_tracked", "n_typed", "pitch_mix", "n_tips", "error", "message")},
        flush=True,
    )
    if not (work / "features.csv").is_file():
        return 1
    subprocess.call(
        [sys.executable, "-u", "-m", "preflight.primitives", "--run-dir", str(work)],
        cwd=str(CV),
    )
    subprocess.call(
        [
            sys.executable,
            "-u",
            "-m",
            "preflight.spot_diff",
            "--allow-unready",
            "--run-dir",
            str(work),
        ],
        cwd=str(CV),
    )
    print(f"DONE {name}", flush=True)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
