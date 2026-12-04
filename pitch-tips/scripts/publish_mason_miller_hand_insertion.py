#!/usr/bin/env python3
"""Add Mason Miller hand-insertion pair (hand_gap + hand_vis) to protected top-5."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "cv"))

from preflight import publication_eval, spot_diff  # noqa: E402

from publish_batch1_hand_insertion import (  # noqa: E402
    BOARDS,
    merge_tips,
    tip_from_pool,
)

WORK = ROOT / "runs" / "mason_miller_poc"
POC_REPORT = WORK / "report.json"

MILLER_KEEP = [
    "lead_mason_miller_glove_flare_at_lift_sl_ff_1",
    "lead_mason_miller_knee_flex_at_set_sl_ff_2",
    "lead_mason_miller_stance_width_at_set_ff_sl_4",
]

MILLER_DROP = {
    "lead_mason_miller_forearm_exposure_at_lift_sl_ff_3",
    "lead_mason_miller_hand_gap_at_lift_ff_sl_5",
}


def score_hand_row(feature: str, contrast: str) -> dict[str, Any]:
    df = spot_diff.load_pitcher(WORK)
    s = spot_diff._delivery_series(df)
    frame = df[s == "stretch"].copy()
    disc, hold = spot_diff.split_by_game(frame)
    a, b = contrast.split(" vs ")
    cue = spot_diff.CUES[feature]
    va, vb = spot_diff._groups(frame, feature, a, b)
    delta = float(np.mean(va) - np.mean(vb))
    sep = abs(delta) / cue.visible_delta
    r = publication_eval.evaluate(disc, hold, feature, a, b)
    if not r or "too_few" in r:
        raise SystemExit(f"holdout score failed: {feature} {contrast}")
    prec = float(r["precision"])
    base = float(r["base_rate"])
    predicts = a if delta >= 0 else b
    return {
        "feature": feature,
        "contrast": contrast,
        "predicts": predicts,
        "delta": round(delta, 5),
        "unit": cue.unit,
        "sep_floor_multiples": round(sep, 2),
        "holdout_precision": round(prec, 3),
        "base_rate": round(base, 3),
        "cell_n": int(len(va) + len(vb)),
        "nType": int(len(va)),
        "n_fire": int(r["n_fire"]),
        "n_holdout": int(r["n_hold"]),
        "youden_j": round(float(r["youden_j"]), 3),
        "lr_pos": (
            round(float(r["lr_pos"]), 2)
            if np.isfinite(r.get("lr_pos", np.nan))
            else None
        ),
        "stratum": "stretch",
    }


def write_poc(tips: list[dict]) -> None:
    if not POC_REPORT.is_file():
        return
    rep = json.loads(POC_REPORT.read_text())
    rep["tips"] = [dict(t) for t in tips]
    rep["n_tips"] = len(tips)
    rep["hand_insertion_publish"] = {"batch": "miller", "date": "2026-10-05"}
    POC_REPORT.write_text(json.dumps(rep, indent=2) + "\n")
    print(f"  wrote {POC_REPORT.relative_to(ROOT)}")


def main() -> int:
    gap = score_hand_row("hand_gap_at_lift", "FF vs SL")
    vis = score_hand_row("hand_vis_at_lift", "FF vs SL")

    hand_tips = [
        tip_from_pool(
            pid="mason_miller",
            pool_row=gap,
            rank=0,
            video_a="media/video/mason_miller_ff.mp4",
            video_b="media/video/mason_miller_sl.mp4",
            visual_qa="film_pending",
        ),
        tip_from_pool(
            pid="mason_miller",
            pool_row=vis,
            rank=0,
            video_a="media/video/mason_miller_ff.mp4",
            video_b="media/video/mason_miller_sl.mp4",
            visual_qa="film_pending",
        ),
    ]
    for ht in hand_tips:
        ht["scouting_note"] = (
            "Hand-insertion pair 2026-10-05: CF deep-in-glove + grip-showing on "
            "stretch FF vs SL from mason_miller_poc spot_diff / holdout rescore; "
            "FDR not publish gate; tipsProtected."
        )

    doc = json.loads(BOARDS[0].read_text())
    existing = doc["players"]["mason_miller"]["tips"]
    tips = merge_tips(
        existing,
        drop_ids=MILLER_DROP,
        hand_tips=hand_tips,
        keep_ids=MILLER_KEEP,
    )

    print(f"\nmason_miller: {len(tips)} tips")
    for t in tips:
        print(
            f"  {t['rank']}. {t['feature']} | {t['contrast']} | "
            f"{t['separation_display']} | prec={t['precision']} base={t['baseline']}"
        )

    updates = {"mason_miller": tips}
    for board in BOARDS:
        doc = json.loads(board.read_text())
        card = doc["players"]["mason_miller"]
        card["tips"] = [dict(t) for t in tips]
        card["topLeads"] = [dict(t) for t in tips]
        card["tipsProtected"] = True
        src = card.get("tipsSource") or ""
        if "hand_insertion_pair" not in src:
            card["tipsSource"] = (
                f"{src}+hand_insertion_pair".strip("+")
                if src
                else "hand_insertion_pair"
            )
        card["hand_insertion_publish"] = {
            "date": "2026-10-05",
            "batch": "miller",
            "features": ["hand_gap_at_lift", "hand_vis_at_lift"],
        }
        meta = doc.setdefault("meta", {})
        note = meta.get("note") or ""
        add = (
            " Mason Miller: hand_gap + hand_vis stretch pair in protected top-5."
        )
        if add.strip() not in note:
            meta["note"] = (note + add).strip()
        board.write_text(json.dumps(doc, indent=2) + "\n")
        print(f"  wrote {board.relative_to(ROOT)}")

    write_poc(tips)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
