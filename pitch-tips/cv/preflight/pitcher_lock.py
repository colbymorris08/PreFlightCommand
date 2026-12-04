"""Pitcher subject verification on existing track CSVs (set + leg lift)."""
from __future__ import annotations

from pathlib import Path
from typing import Literal

import pandas as pd

from preflight.track_pitcher import PITCHER_HIP_Y_MAX, PITCHER_HIP_Y_MIN, PITCHER_TORSO_MAX, PITCHER_TORSO_MIN
from preflight.window import actionable_window

VerifyLevel = Literal["geometry", "stable"]


def _frame_pitcher_geometry(row: pd.Series) -> bool:
    try:
        ps = float(row["pitcher_score"])
    except (TypeError, ValueError):
        return False
    if ps <= 0:
        return False
    lh, rh = float(row["lhip_y"]), float(row["rhip_y"])
    ls, rs = float(row["lsho_y"]), float(row["rsho_y"])
    hip_y = (lh + rh) / 2
    torso = abs(hip_y - (ls + rs) / 2)
    if not (PITCHER_TORSO_MIN <= torso <= PITCHER_TORSO_MAX):
        return False
    if not (PITCHER_HIP_Y_MIN <= hip_y <= PITCHER_HIP_Y_MAX):
        return False
    return True


def _median_hip_x(tdf: pd.DataFrame, frame: int) -> float | None:
    row = tdf[tdf.frame == frame]
    if row.empty:
        return None
    r = row.iloc[0]
    return (float(r["lhip_x"]) + float(r["rhip_x"])) / 2


def pitcher_verified_at_phases(
    tracks_csv: Path,
    *,
    level: VerifyLevel = "stable",
    hip_jump_max: float = 0.15,
) -> bool:
    """
    True when the tracked subject at set and lift passes CF pitcher geometry gates.

    ``stable`` also rejects within-play identity switches (hip-x jump set→lift).
    """
    if not tracks_csv.is_file():
        return False
    tdf = pd.read_csv(tracks_csv)
    win = actionable_window(tdf)
    if not win.valid or win.set_frame is None or win.lift_frame is None:
        return False
    sf, lf = int(win.set_frame), int(win.lift_frame)

    def phase_ok(center: int) -> bool:
        return any(
            _frame_pitcher_geometry(tdf[tdf.frame == f].iloc[0])
            for f in range(center - 2, center + 3)
            if not tdf[tdf.frame == f].empty
        )

    if not (phase_ok(sf) and phase_ok(lf)):
        return False
    if level == "geometry":
        return True

    hx = [_median_hip_x(tdf, f) for f in range(sf - 2, sf + 3)]
    hy = [_median_hip_x(tdf, f) for f in range(lf - 2, lf + 3)]
    hx = [x for x in hx if x is not None]
    hy = [x for x in hy if x is not None]
    if not hx or not hy:
        return False
    import numpy as np

    return abs(float(np.median(hy)) - float(np.median(hx))) <= hip_jump_max


def audit_stretch_pool(
    features_csv: Path,
    tracks_dir: Path,
    *,
    level: VerifyLevel = "stable",
) -> dict:
    """Summarize verification on stretch rows in features.csv."""
    feat = pd.read_csv(features_csv, dtype={"play_id": str})
    stretch = feat[feat["delivery"] == "stretch"]
    counts: dict[str, int] = {}
    verified_ids: list[str] = []
    for pid in stretch["play_id"].astype(str):
        tf = tracks_dir / f"{pid}_tracks.csv"
        ok = pitcher_verified_at_phases(tf, level=level)
        key = "verified" if ok else "failed"
        counts[key] = counts.get(key, 0) + 1
        if ok:
            verified_ids.append(pid)
    return {
        "level": level,
        "stretch_n": int(len(stretch)),
        "verified_n": len(verified_ids),
        "failed_n": int(len(stretch) - len(verified_ids)),
        "verified_play_ids": verified_ids,
        "pitch_mix_verified": (
            stretch[stretch["play_id"].astype(str).isin(verified_ids)]["pitch_type"]
            .value_counts()
            .astype(int)
            .to_dict()
        ),
    }
