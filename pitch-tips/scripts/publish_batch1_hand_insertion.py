#!/usr/bin/env python3
"""Batch 1: deep-in-glove + grip-showing tips for Straily and Oregon arms.

Integrates hand_gap_at_lift and hand_vis_at_lift into the top-5 tip slots
(replacing weak/duplicate non-hand cards). Sources: runs/straily_scolari_full_pool.json
and Oregon spot_diff / screen pools where holdout rescoring is unavailable.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
BOARDS = [ROOT / "demo.json", ROOT / "data" / "demo.json"]
POOL = RUNS / "straily_scolari_full_pool.json"
PUBLISH_REPORT = RUNS / "visual_qa_publish_report.json"

NOTE = (
    "Hand-insertion pair 2026-10-05: CF deep-in-glove (hand_gap_at_lift) + "
    "grip-showing (hand_vis_at_lift) from stretch pool / spot_diff; FDR not "
    "publish gate; tipsProtected."
)

PITCH_LABEL = {
    "FF": "4-Seam Fastball (FF)",
    "CH": "Changeup (CH)",
    "SL": "Slider (SL)",
    "CU": "Curveball (CU)",
    "SI": "Sinker (SI)",
}


def pitch_label(code: str) -> str:
    return PITCH_LABEL.get(code, code)


def split_contrast(contrast: str) -> tuple[str, str]:
    if " vs " not in contrast:
        raise ValueError(contrast)
    a, b = contrast.split(" vs ", 1)
    if b == "REST":
        return a, "REST"
    return a, b


def sep_display(mult: float) -> str:
    return f"{mult:.2f}× floor"


def hand_gap_copy(contrast: str, predicts: str, delta: float) -> tuple[str, str, str]:
    pa, pb = split_contrast(contrast)
    la, lb = pitch_label(pa), pitch_label(pb)
    if pb == "REST":
        buried = predicts
        out = "everything else"
        what = (
            f"At peak leg lift, {pitch_label(buried)} deliveries bury the throwing hand "
            f"deeper in the glove pocket; other pitches ride with the hand further out "
            f"of the leather (wrist more exposed)."
        )
        direction = f"Hand buried deeper in glove → {pitch_label(buried)}; hand further out → other pitches."
    else:
        # delta > 0 => pitch_a has higher hand_gap (hand further out)
        if delta >= 0:
            out_pt, buried_pt = pa, pb
        else:
            out_pt, buried_pt = pb, pa
        what = (
            f"In the stretch at peak leg lift: on {pitch_label(out_pt)} the throwing hand "
            f"sits further out of the glove (more wrist separation); on {pitch_label(buried_pt)} "
            f"the hand is buried deeper in the pocket."
        )
        direction = (
            f"Hand further out of glove → {pitch_label(out_pt)}; "
            f"hand buried deeper → {pitch_label(buried_pt)}."
        )
    title = f"Hand Depth in Glove at Lift · {la} vs {lb if pb != 'REST' else 'Other'}"
    return title, what, direction


def hand_vis_copy(contrast: str, predicts: str, delta: float) -> tuple[str, str, str]:
    pa, pb = split_contrast(contrast)
    la, lb = pitch_label(pa), pitch_label(pb)
    if pb == "REST":
        show = predicts
        what = (
            f"At peak leg lift, {pitch_label(show)} shows more of the throwing hand / grip "
            f"outside the glove; other pitches keep the grip tucked and hidden in the leather."
        )
        direction = f"More grip showing → {pitch_label(show)}; grip hidden in glove → other pitches."
    else:
        if delta >= 0:
            show_pt, hide_pt = pa, pb
        else:
            show_pt, hide_pt = pb, pa
        what = (
            f"In the stretch at peak leg lift: on {pitch_label(show_pt)} more of the throwing "
            f"hand and grip is visible outside the glove; on {pitch_label(hide_pt)} the grip "
            f"stays hidden deeper in the pocket."
        )
        direction = (
            f"More grip / hand showing → {pitch_label(show_pt)}; "
            f"grip hidden in glove → {pitch_label(hide_pt)}."
        )
    title = f"Grip Showing at Lift · {la} vs {lb if pb != 'REST' else 'Other'}"
    return title, what, direction


def tip_from_pool(
    *,
    pid: str,
    pool_row: dict[str, Any],
    rank: int,
    video_a: str,
    video_b: str,
    visual_qa: str = "film_pending",
) -> dict[str, Any]:
    feat = pool_row["feature"]
    contrast = pool_row["contrast"]
    pa, pb = split_contrast(contrast)
    predicts = pool_row["predicts"]
    sep = float(pool_row["sep_floor_multiples"])
    prec = float(pool_row["holdout_precision"])
    base = float(pool_row["base_rate"])
    delta = float(pool_row.get("delta") or 0)
    unit = pool_row.get("unit") or "torso lengths"
    if feat == "hand_vis_at_lift":
        unit = "visibility 0-1"

    if feat == "hand_gap_at_lift":
        title, what, direction = hand_gap_copy(contrast, predicts, delta)
        cue = "how deep the hand is in the glove at lift"
        phase = "Peak leg lift (stretch)"
        target = "throwing-hand depth inside the glove at lift"
    else:
        title, what, direction = hand_vis_copy(contrast, predicts, delta)
        cue = "how much of the throwing hand shows at lift"
        phase = "Peak leg lift (stretch)"
        target = "throwing-hand / grip visibility at lift"

    tip_id = f"lead_{pid}_{feat}_{pa.lower()}_{pb.lower()}_stretch_{rank}"

    return {
        "id": tip_id,
        "title": title,
        "cue": cue,
        "col": feat,
        "feature": feat,
        "contrast": contrast,
        "contrast_label": contrast,
        "predicts": predicts,
        "confidence": round(prec, 3),
        "precision": round(prec, 3),
        "separation_floor_multiples": round(sep, 2),
        "separation_raw": round(abs(delta), 5),
        "separation_display": sep_display(sep),
        "unit": unit,
        "delivery_phase": phase,
        "target_body_part": target,
        "what_to_spot": what,
        "direction": direction,
        "lookFor": f"{direction} ({sep_display(sep)}).",
        "what_to_look_at": cue,
        "fires_vs_random": (
            f"When this cue fires: {prec * 100:.1f}% {predicts} (vs {base * 100:.1f}% base)."
        ),
        "youden_j": pool_row.get("youden_j"),
        "lr_pos": pool_row.get("lr_pos"),
        "context": ["stretch"],
        "situation": "stretch",
        "situationLabel": "Delivery: Stretch",
        "angle": "CF",
        "video_spec": "Broadcast CF",
        "scouting_note": NOTE,
        "rank": rank,
        "n": int(pool_row.get("cell_n") or 0),
        "nType": int(pool_row.get("nType") or 0),
        "baseline": round(base, 3),
        "lift": round(prec - base, 3),
        "status": "active",
        "validation": "out_of_sample_holdout",
        "modelScope": "per_pitcher",
        "gates": {
            "tip_floor": 0.75,
            "clears_75": prec >= 0.75,
            "visual_qa": visual_qa,
        },
        "pitchType": predicts,
        "situationId": "stretch|all",
        "videoA": video_a,
        "videoB": video_b,
        "pitch_a_label": pitch_label(pa),
        "pitch_b_label": pitch_label(pb) if pb != "REST" else "Other pitches",
        "visual_qa": visual_qa,
        "publish_bar": "roupp_visual_not_fdr",
        "pinned": False,
        "hand_insertion_slot": feat,
    }


def pick_pool(name: str, feature: str, contrast: str) -> dict[str, Any]:
    pool = json.loads(POOL.read_text())
    for row in pool[name]:
        if row.get("feature") == feature and row.get("contrast") == contrast:
            if row.get("stratum") == "stretch":
                return row
    raise SystemExit(f"pool miss: {name} {feature} {contrast}")


def merge_tips(
    existing: list[dict],
    *,
    drop_ids: set[str],
    hand_tips: list[dict],
    keep_ids: list[str] | None = None,
) -> list[dict]:
    by_id = {t["id"]: dict(t) for t in existing}
    kept: list[dict] = []
    if keep_ids:
        for kid in keep_ids:
            if kid in by_id and kid not in drop_ids:
                kept.append(by_id[kid])
    for t in existing:
        if t["id"] in drop_ids or t["id"] in {x["id"] for x in kept}:
            continue
        if keep_ids is None:
            kept.append(dict(t))
    # Append hand tips (dedupe by feature)
    have_feat = {t.get("feature") for t in kept}
    for ht in hand_tips:
        if ht["feature"] in have_feat:
            continue
        kept.append(ht)
        have_feat.add(ht["feature"])
    # Trim to 5: drop lowest-rank non-hand duplicates first (never pinned)
    while len(kept) > 5:
        droppable = [
            t
            for t in kept
            if t.get("feature") not in ("hand_gap_at_lift", "hand_vis_at_lift")
            and not t.get("pinned")
        ]
        if not droppable:
            break
        droppable.sort(
            key=lambda t: (
                t.get("separation_floor_multiples") or 0,
                t.get("precision") or 0,
            )
        )
        victim = droppable[0]
        kept = [t for t in kept if t["id"] != victim["id"]]
    for i, t in enumerate(kept, 1):
        t["rank"] = i
    return kept


STRAILY_DROP = {
    "lead_dan_straily_glove_height_lift_ch_sl_stretch_none",
    "lead_dan_straily_glove_height_lift_ch_sl_stretch_no_1b_steal",
}
STRAILY_KEEP_ORDER = [
    "lead_dan_straily_glove_height_lift_ch_sl_stretch_1b_or_13",
    "lead_dan_straily_knee_flex_at_set_ch_sl_4",
    "lead_dan_straily_knee_flex_at_set_ff_ch_5",
]

SCOLARI_DROP = {
    "lead_cal_scolari_posture_upright_lift_ff_ch_4",
    "lead_cal_scolari_stance_width_set_sl_cu_5",
}
SCOLARI_KEEP_ORDER = [
    "lead_cal_scolari_glove_rise_sl_ch_2",
    "lead_cal_scolari_glove_flare_ff_sl_2",
    "lead_cal_scolari_knee_flex_at_set_ff_cu_3",
]

ARM_POC = {
    "dan_straily": "dan_straily_poc",
    "cal_scolari": "cal_scolari_poc",
}


def write_boards(updates: dict[str, list[dict]]) -> None:
    for board in BOARDS:
        doc = json.loads(board.read_text())
        players = doc["players"]
        for pid, tips in updates.items():
            card = players[pid]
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
                "batch": 1,
                "features": ["hand_gap_at_lift", "hand_vis_at_lift"],
            }
        meta = doc.setdefault("meta", {})
        meta["note"] = (
            "Batch 1 hand-insertion: Straily + Cal Scolari ship deep-in-glove and "
            "grip-showing CF tips (2 of 5 slots). Gosztola withheld pending "
            "pitcher-locked re-track; Sanford/Clarke/Featherston skipped (no scored "
            "hand primitives). tipsProtected on published arms."
        )
        board.write_text(json.dumps(doc, indent=2) + "\n")
        print(f"  wrote {board.relative_to(ROOT)}")


def write_poc(pid: str, tips: list[dict]) -> None:
    run = ARM_POC.get(pid)
    if not run:
        return
    path = RUNS / run / "report.json"
    if not path.is_file():
        return
    rep = json.loads(path.read_text())
    rep["tips"] = [dict(t) for t in tips]
    rep["n_tips"] = len(tips)
    rep["hand_insertion_publish"] = {"batch": 1, "date": "2026-10-05"}
    path.write_text(json.dumps(rep, indent=2) + "\n")
    print(f"  wrote runs/{run}/report.json")


def main() -> int:
    straily_gap = pick_pool("Dan Straily", "hand_gap_at_lift", "FF vs SL")
    straily_vis = pick_pool("Dan Straily", "hand_vis_at_lift", "FF vs CH")
    scolari_gap = pick_pool("Cal Scolari", "hand_gap_at_lift", "SL vs CH")
    scolari_vis = pick_pool("Cal Scolari", "hand_vis_at_lift", "FF vs CU")

    hand_straily = [
        tip_from_pool(
            pid="dan_straily",
            pool_row=straily_gap,
            rank=0,
            video_a="media/video/dan_straily_ff.mp4",
            video_b="media/video/dan_straily_sl.mp4",
            visual_qa="film_pending",
        ),
        tip_from_pool(
            pid="dan_straily",
            pool_row=straily_vis,
            rank=0,
            video_a="media/video/dan_straily_ff.mp4",
            video_b="media/video/dan_straily_ch.mp4",
            visual_qa="film_pending",
        ),
    ]
    hand_scolari = [
        tip_from_pool(
            pid="cal_scolari",
            pool_row=scolari_gap,
            rank=0,
            video_a="media/video/cal_scolari_sl.mp4",
            video_b="media/video/cal_scolari_ch.mp4",
            visual_qa="film_pending",
        ),
        tip_from_pool(
            pid="cal_scolari",
            pool_row=scolari_vis,
            rank=0,
            video_a="media/video/cal_scolari_ff.mp4",
            video_b="media/video/cal_scolari_cu.mp4",
            visual_qa="film_pending",
        ),
    ]

    updates: dict[str, list[dict]] = {}
    for board in BOARDS:
        doc = json.loads(board.read_text())
        players = doc["players"]
        if not updates:
            updates["dan_straily"] = merge_tips(
                players["dan_straily"]["tips"],
                drop_ids=STRAILY_DROP,
                hand_tips=hand_straily,
                keep_ids=STRAILY_KEEP_ORDER,
            )
            updates["cal_scolari"] = merge_tips(
                players["cal_scolari"]["tips"],
                drop_ids=SCOLARI_DROP,
                hand_tips=hand_scolari,
                keep_ids=SCOLARI_KEEP_ORDER,
            )
        break

    for pid, tips in updates.items():
        print(f"\n{pid}: {len(tips)} tips")
        for t in tips:
            print(
                f"  {t['rank']}. {t['feature']} | {t['contrast']} | "
                f"{t['separation_display']} | prec={t['precision']} base={t['baseline']}"
            )

    write_boards(updates)
    for pid, tips in updates.items():
        write_poc(pid, tips)

    if PUBLISH_REPORT.is_file():
        rep = json.loads(PUBLISH_REPORT.read_text())
        pub = rep.setdefault("published", {})
        pub["Dan Straily"] = [dict(t) for t in updates["dan_straily"]]
        pub["Cal Scolari"] = [dict(t) for t in updates["cal_scolari"]]
        rep["hand_insertion_batch1"] = {
            "date": "2026-10-05",
            "published": ["dan_straily", "cal_scolari"],
            "skipped": {
                "miles_gosztola": "pose tracks follow hitter; hand primitives not pitcher-verified",
                "will_sanford": "primitives.csv n=4; no hand_gap/hand_vis spot_diff distribution",
                "collin_clarke": "no player card in demo.json",
                "ryan_featherston": "no player card in demo.json",
            },
        }
        PUBLISH_REPORT.write_text(json.dumps(rep, indent=2) + "\n")
        print("  wrote runs/visual_qa_publish_report.json")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
