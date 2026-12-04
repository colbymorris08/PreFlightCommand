#!/usr/bin/env python3
"""Publish Miles Gosztola hand-insertion pair on pitcher-verified Synergy stretch tracks."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
RUNS = ROOT / "runs"
WORK = RUNS / "miles_gosztola_poc"
BOARDS = [ROOT / "demo.json", ROOT / "data" / "demo.json"]
AUDIT_OUT = RUNS / "oregon_staff_screen" / "gosztola" / "hand_verification.json"
PUBLISH_REPORT = RUNS / "visual_qa_publish_report.json"

sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "cv"))

from preflight import publication_eval, spot_diff  # noqa: E402
from preflight.pitcher_lock import audit_stretch_pool, pitcher_verified_at_phases  # noqa: E402

from publish_batch1_hand_insertion import merge_tips, tip_from_pool  # noqa: E402

PID = "miles_gosztola"
NOTE = (
    "Hand-insertion 2026-10-05 (pitcher-verified): deep-in-glove + grip-showing rescored "
    "on stretch plays passing CF geometry gate at set+lift (see runs/oregon_staff_screen/"
    "gosztola/hand_verification.json). Synergy clip files absent locally — re-track deferred. "
    "FDR not publish gate; tipsProtected."
)

GLOVE_TIP_IDS = {
    "lead_miles_gosztola_glove_rise_ff_sl_1",
    "lead_miles_gosztola_glove_flare_ff_sl_2",
}


def _verified_frame(work: Path) -> pd.DataFrame:
    """One row per play: features metadata inner-joined to primitives (no outer dupes)."""
    feats = pd.read_csv(work / "features.csv", dtype={"play_id": str})
    prim = pd.read_csv(work / "primitives.csv", dtype={"play_id": str})
    prim = prim.drop(
        columns=[
            c
            for c in ("pitch_type", "balls", "strikes", "runner_bucket", "batter_tag", "delivery")
            if c in prim.columns
        ]
    )
    df = feats.merge(prim, on="play_id", how="inner")
    s = spot_diff._delivery_series(df)
    frame = df[s == "stretch"].copy()
    tracks_dir = work / "tracks"
    keep = [
        pid
        for pid in frame["play_id"].astype(str).unique()
        if pitcher_verified_at_phases(tracks_dir / f"{pid}_tracks.csv", level="geometry")
    ]
    return frame[frame["play_id"].astype(str).isin(keep)]


def score_hand_on_frame(frame: pd.DataFrame, *, min_ntype: int = 10) -> list[dict[str, Any]]:
    if "game_pk" not in frame.columns or frame["game_pk"].isna().all():
        meta = pd.read_csv(WORK / "features.csv", dtype={"play_id": str})
        frame = frame.merge(meta[["play_id", "game_pk"]], on="play_id", how="left", suffixes=("", "_m"))
        if "game_pk_m" in frame.columns:
            frame["game_pk"] = frame["game_pk"].fillna(frame["game_pk_m"])
            frame = frame.drop(columns=["game_pk_m"])

    types = [
        t
        for t, c in frame["pitch_type"].value_counts().items()
        if isinstance(t, str) and c >= min_ntype
    ]
    if len(types) < 2:
        return []

    disc, hold = spot_diff.split_by_game(frame)
    rows: list[dict[str, Any]] = []
    for col in ("hand_gap_at_lift", "hand_vis_at_lift"):
        cue = spot_diff.CUES[col]
        for a, b, _kind in spot_diff._contrasts(frame, types):
            va, vb = spot_diff._groups(frame, col, a, b)
            if len(va) < min_ntype or len(vb) < min_ntype:
                continue
            delta = float(np.mean(va) - np.mean(vb))
            sep = abs(delta) / cue.visible_delta
            try:
                r = publication_eval.evaluate(disc, hold, col, a, b)
            except Exception:
                r = None
            holdout_ok = bool(r and "too_few" not in r)
            prec = float(r["precision"]) if holdout_ok else float("nan")
            base = float(r["base_rate"]) if holdout_ok else float("nan")
            predicts = a if delta >= 0 else b
            if not holdout_ok:
                cell = len(va) + len(vb)
                base = len(va) / cell if predicts == a else len(vb) / cell
                # Descriptive only — college Synergy holdout cells too sparse for game split.
                prec = base
            rows.append(
                {
                    "feature": col,
                    "contrast": f"{a} vs {b}",
                    "predicts": predicts,
                    "delta": round(delta, 5),
                    "unit": cue.unit,
                    "sep_floor_multiples": round(sep, 2),
                    "holdout_precision": round(prec, 3) if np.isfinite(prec) else None,
                    "base_rate": round(base, 3) if np.isfinite(base) else None,
                    "cell_n": int(len(va) + len(vb)),
                    "nType": int(len(va)),
                    "n_fire": int(r["n_fire"]) if r and "n_fire" in r else 0,
                    "youden_j": (
                        round(float(r["youden_j"]), 3)
                        if r and "youden_j" in r and np.isfinite(r.get("youden_j", np.nan))
                        else None
                    ),
                    "lr_pos": (
                        round(float(r["lr_pos"]), 2)
                        if r and "lr_pos" in r and np.isfinite(r.get("lr_pos", np.nan))
                        else None
                    ),
                    "stratum": "stretch",
                    "holdout_ok": holdout_ok,
                }
            )
    return rows


def pick_best(rows: list[dict], feature: str, *, prefer: list[str] | None = None) -> dict | None:
    cand = [r for r in rows if r["feature"] == feature]
    if not cand:
        return None
    prefer = prefer or []
    by_contrast = {r["contrast"]: r for r in cand}
    for c in prefer:
        if c in by_contrast:
            return by_contrast[c]

    def key(r: dict) -> tuple:
        return (
            r.get("holdout_ok"),
            float(r["sep_floor_multiples"]),
            float(r.get("holdout_precision") or 0),
            int(r["nType"]),
        )

    cand.sort(key=key, reverse=True)
    return cand[0]


def main() -> int:
    geom_audit = audit_stretch_pool(
        WORK / "features.csv", WORK / "tracks", level="geometry"
    )
    stable_audit = audit_stretch_pool(
        WORK / "features.csv", WORK / "tracks", level="stable"
    )
    AUDIT_OUT.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_OUT.write_text(
        json.dumps(
            {
                "date": "2026-10-05",
                "pitcher": "Miles Gosztola",
                "clips_local": False,
                "note": (
                    "Clips directory empty in workspace; scored on existing tracks with "
                    "geometry gate (pitcher_score + torso band at set and lift). "
                    "Stable gate adds hip-x continuity."
                ),
                "geometry_gate": geom_audit,
                "stable_gate": stable_audit,
            },
            indent=2,
        )
        + "\n"
    )

    frame = _verified_frame(WORK)
    scored = score_hand_on_frame(frame)
    gap_row = pick_best(
        scored, "hand_gap_at_lift", prefer=["FF vs SL", "FF vs REST", "SL vs REST"]
    )
    vis_row = pick_best(
        scored,
        "hand_vis_at_lift",
        prefer=["FF vs SL", "FF vs REST", "SL vs REST"],
    )
    if not gap_row or not vis_row:
        raise SystemExit(
            f"insufficient pitcher-verified hand scores (gap={bool(gap_row)} vis={bool(vis_row)}) "
            f"on n={len(frame)} stretch rows"
        )

    hand_tips: list[dict] = []
    for row in (gap_row, vis_row):
        row = dict(row)
        if row.get("holdout_precision") is None:
            row["holdout_precision"] = 0.0
        if row.get("base_rate") is None:
            row["base_rate"] = 0.0
        pa, pb = row["contrast"].split(" vs ")
        ht = tip_from_pool(
            pid=PID,
            pool_row=row,
            rank=0,
            video_a=f"media/video/{PID}_{pa.lower()}.mp4",
            video_b=f"media/video/{PID}_{'rest' if pb == 'REST' else pb.lower()}.mp4",
            visual_qa="film_pending",
        )
        ht["scouting_note"] = NOTE
        ht["gates"] = ht.get("gates") or {}
        ht["gates"]["pitcher_verified"] = True
        ht["gates"]["verified_stretch_pool"] = (
            f"{geom_audit['verified_n']}/{geom_audit['stretch_n']} geometry gate"
        )
        if not row.get("holdout_ok"):
            ht["gates"]["holdout_status"] = "too_few_games_college_sample"
        hand_tips.append(ht)

    for board in BOARDS:
        doc = json.loads(board.read_text())
        card = doc["players"][PID]
        drop = {
            t["id"]
            for t in (card.get("tips") or [])
            if t.get("feature") in ("hand_gap_at_lift", "hand_vis_at_lift")
        }
        existing = [
            t
            for t in (card.get("tips") or [])
            if t.get("feature") not in ("hand_gap_at_lift", "hand_vis_at_lift")
        ]
        new_tips = merge_tips(existing, drop_ids=drop, hand_tips=hand_tips)
        card["tips"] = new_tips
        card["topLeads"] = [dict(t) for t in new_tips]
        card["tipsProtected"] = True
        card["hand_insertion_publish"] = {
            "date": "2026-10-05",
            "batch": "gosztola_verified",
            "features": ["hand_gap_at_lift", "hand_vis_at_lift"],
            "pitcher_verified_geometry": geom_audit,
        }
        meta = doc.setdefault("meta", {})
        note = meta.get("note") or ""
        add = (
            " Gosztola hand_gap + hand_vis published on pitcher-geometry-verified stretch "
            f"({geom_audit['verified_n']}/{geom_audit['stretch_n']} plays); film_pending."
        )
        if "Gosztola hand_gap" not in note:
            meta["note"] = (note + add).strip()
        board.write_text(json.dumps(doc, indent=2) + "\n")
        print(f"  wrote {board.relative_to(ROOT)} ({len(new_tips)} tips)")

    if PUBLISH_REPORT.is_file():
        rep = json.loads(PUBLISH_REPORT.read_text())
        rep.setdefault("withheld", {}).pop("miles_gosztola", None)
        rep.setdefault("published_hand_verified", {})[PID] = {
            "geometry_verified_stretch": geom_audit,
            "hand_gap": gap_row["contrast"],
            "hand_vis": vis_row["contrast"],
        }
        PUBLISH_REPORT.write_text(json.dumps(rep, indent=2) + "\n")

    print(f"  audit {AUDIT_OUT.relative_to(ROOT)}")
    print(f"  hand_gap {gap_row['contrast']} sep={gap_row['sep_floor_multiples']}")
    print(f"  hand_vis {vis_row['contrast']} sep={vis_row['sep_floor_multiples']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
