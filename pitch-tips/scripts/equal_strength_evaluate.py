#!/usr/bin/env python3
"""
Evaluate Ray / Straily / Scolari candidates against the Roupp elite bar.

Does not publish. Writes runs/equal_strength_bar_report.json with per-arm
gate status and any tip candidates that clear every quantitative gate.
Visual A/B confirmation remains a human step before merge/Pages.
"""
from __future__ import annotations

import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CV = ROOT / "cv"
sys.path.insert(0, str(CV))

from preflight.spot_diff import hedges_g  # noqa: E402

# Roupp bar (docs/TIP_METHODOLOGY_ROUPP_VS_OTHERS.md)
MIN_TRACKED_MLB = 150
MIN_TRACKED_COLLEGE = 120
MIN_GAMES_COLLEGE = 4
MIN_NTYPE = 25
MIN_CELL_N = 60
MIN_SEP_FLOOR = 3.0
MIN_HOLDOUT_ACC = 0.75
VIS_FLOOR = {
    "glove_height_at_lift": 0.05,
    "glove_height_at_set": 0.05,
    "glove_rise_set_to_lift": 0.05,
    "glove_off_body_at_lift": 0.05,
    "glove_off_body_at_set": 0.05,
    "glove_flare_at_lift": 0.05,
    "glove_drift_dx": 0.05,
    "hand_gap_at_lift": 0.04,
    "hand_vis_at_lift": 0.08,
    "posture_upright_at_lift": 0.05,
}

ARMS = {
    "Robbie Ray": ROOT / "runs" / "robbie_ray_poc",
    "Dan Straily": ROOT / "runs" / "dan_straily_poc",
    "Cal Scolari": ROOT / "runs" / "cal_scolari_poc",
    "Landen Roupp": ROOT / "runs" / "landen_roupp_poc",
}


def _load_frame(work: Path) -> pd.DataFrame:
    prim = work / "primitives.csv"
    feat = work / "features.csv"
    if not prim.is_file() or not feat.is_file():
        return pd.DataFrame()
    p = pd.read_csv(prim)
    f = pd.read_csv(feat)
    keep = [c for c in ("play_id", "pitch_type", "game_pk", "delivery", "runner_bucket") if c in f.columns]
    # Prefer primitive pitch_type when present after merge
    df = p.merge(f[keep], on="play_id", how="inner", suffixes=("", "_feat"))
    if "pitch_type_feat" in df.columns:
        df["pitch_type"] = df["pitch_type"].fillna(df["pitch_type_feat"])
    return df


def _game_holdout_acc(df: pd.DataFrame, col: str, a: str, b: str) -> float | None:
    """Directional holdout accuracy: classify by median threshold fit on train games."""
    if "game_pk" not in df.columns:
        return None
    games = sorted(df["game_pk"].dropna().unique().tolist())
    if len(games) < 2:
        return None
    # Most recent ~40% holdout (matches spot_diff spirit)
    n_hold = max(1, int(round(len(games) * 0.4)))
    hold_games = set(games[:n_hold])  # games sorted ascending → earliest hold? use newest
    # Prefer newest as holdout (correction risk)
    games_desc = sorted(games, reverse=True)
    hold_games = set(games_desc[:n_hold])
    train = df[~df["game_pk"].isin(hold_games)]
    test = df[df["game_pk"].isin(hold_games)]
    ta = train.loc[train["pitch_type"] == a, col].dropna().astype(float)
    tb = train.loc[train["pitch_type"] == b, col].dropna().astype(float)
    if len(ta) < 8 or len(tb) < 8:
        return None
    thr = 0.5 * (float(ta.median()) + float(tb.median()))
    a_higher = float(ta.mean()) >= float(tb.mean())
    labels = []
    preds = []
    for _, row in test.iterrows():
        if row["pitch_type"] not in (a, b):
            continue
        v = row.get(col)
        if pd.isna(v):
            continue
        labels.append(row["pitch_type"])
        pred_a = (float(v) >= thr) if a_higher else (float(v) < thr)
        preds.append(a if pred_a else b)
    if len(labels) < 10:
        return None
    return float(np.mean([p == y for p, y in zip(preds, labels)]))


def evaluate_arm(name: str, work: Path) -> dict:
    feat = work / "features.csv"
    spot = work / "spot_diff.json"
    n_tracked = max(0, sum(1 for _ in feat.open()) - 1) if feat.is_file() else 0
    df = _load_frame(work)
    n_games = int(df["game_pk"].nunique()) if not df.empty and "game_pk" in df.columns else 0
    college = name == "Cal Scolari"
    vol_ok = (
        (n_tracked >= MIN_TRACKED_COLLEGE and n_games >= MIN_GAMES_COLLEGE)
        if college
        else (n_tracked >= MIN_TRACKED_MLB)
    )

    spot_surv = []
    if spot.is_file():
        spot_surv = (json.loads(spot.read_text()).get("differences") or [])

    candidates = []
    if df.empty:
        strata = {}
    else:
        deliv = df["delivery_type"] if "delivery_type" in df.columns else df.get("delivery")
        strata = {"all": df}
        if deliv is not None:
            for label in ("stretch", "windup"):
                sub = df[deliv == label]
                if len(sub) >= MIN_CELL_N:
                    strata[label] = sub
    for stratum, frame in strata.items():
        cues = [c for c in VIS_FLOOR if c in frame.columns]
        types = sorted(frame["pitch_type"].dropna().unique())
        for col in cues:
            floor = VIS_FLOOR[col]
            for a, b in combinations(types, 2):
                ha = frame.loc[frame["pitch_type"] == a, col].dropna().astype(float).to_numpy()
                hb = frame.loc[frame["pitch_type"] == b, col].dropna().astype(float).to_numpy()
                if len(ha) < MIN_NTYPE or len(hb) < MIN_NTYPE:
                    continue
                cell_n = len(ha) + len(hb)
                if cell_n < MIN_CELL_N:
                    continue
                g = hedges_g(ha, hb)
                delta = float(np.mean(ha) - np.mean(hb))
                sep = abs(delta) / floor if floor else 0.0
                if sep < MIN_SEP_FLOOR:
                    continue
                hold = _game_holdout_acc(frame, col, a, b)
                clears_hold = hold is not None and hold >= MIN_HOLDOUT_ACC
                candidates.append(
                    {
                        "feature": col,
                        "stratum": stratum,
                        "contrast": f"{a} vs {b}",
                        "n_a": int(len(ha)),
                        "n_b": int(len(hb)),
                        "cell_n": int(cell_n),
                        "delta": round(delta, 5),
                        "sep_floor_multiples": round(sep, 2),
                        "g": round(float(g), 3) if np.isfinite(g) else None,
                        "holdout_acc": None if hold is None else round(hold, 3),
                        "clears_quantitative_bar": bool(
                            len(ha) >= MIN_NTYPE
                            and len(hb) >= MIN_NTYPE
                            and cell_n >= MIN_CELL_N
                            and sep >= MIN_SEP_FLOOR
                            and clears_hold
                        ),
                        "visual_qa": "pending",
                    }
                )

    clears = [c for c in candidates if c["clears_quantitative_bar"]]
    return {
        "pitcher": name,
        "work": str(work),
        "n_tracked": n_tracked,
        "n_games": n_games,
        "volume_ok": vol_ok,
        "spot_diff_surviving": len(spot_surv),
        "n_candidates_sep_ge_3": len(candidates),
        "n_clear_quantitative_bar": len(clears),
        "candidates": sorted(
            candidates,
            key=lambda c: (c["clears_quantitative_bar"], c["sep_floor_multiples"], c.get("holdout_acc") or 0),
            reverse=True,
        )[:20],
        "publishable": False,  # never auto-publish; needs visual QA
        "note": (
            "Quantitative gates only. Showcase publish still requires visual A/B "
            "confirm, polarity check, and showcase schema wiring."
        ),
    }


def main() -> int:
    report = {
        "bar": {
            "min_tracked_mlb": MIN_TRACKED_MLB,
            "min_tracked_college": MIN_TRACKED_COLLEGE,
            "min_games_college": MIN_GAMES_COLLEGE,
            "min_nType": MIN_NTYPE,
            "min_cell_n": MIN_CELL_N,
            "min_sep_floor": MIN_SEP_FLOOR,
            "min_holdout_acc": MIN_HOLDOUT_ACC,
        },
        "arms": {},
    }
    for name, work in ARMS.items():
        report["arms"][name] = evaluate_arm(name, work)
        a = report["arms"][name]
        print(
            f"{name}: tracked={a['n_tracked']} games={a['n_games']} vol_ok={a['volume_ok']} "
            f"sep≥3={a['n_candidates_sep_ge_3']} clear_bar={a['n_clear_quantitative_bar']} "
            f"spot_surv={a['spot_diff_surviving']}",
            flush=True,
        )
        for c in a["candidates"][:5]:
            print(
                f"  {'✓' if c['clears_quantitative_bar'] else '·'} [{c.get('stratum','?')}] "
                f"{c['feature']} {c['contrast']} "
                f"n={c['n_a']}/{c['n_b']} sep={c['sep_floor_multiples']}× hold={c['holdout_acc']}",
                flush=True,
            )

    out = ROOT / "runs" / "equal_strength_bar_report.json"
    out.write_text(json.dumps(report, indent=2))
    print(f"\nWrote {out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
