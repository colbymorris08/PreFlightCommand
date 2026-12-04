#!/usr/bin/env python3
"""Publish the Straily / Scolari top-5 tip cards onto the board + PoC reports.

runs/visual_qa_publish_report.json held 3 eye-confirmed Straily cards and 5 for
Scolari, but none of them ever reached demo.json, so the live board shows 0 tips
for both arms while Roupp shows 5.

Straily tips 4-5 are filled here from the re-scored candidate pool
(runs/straily_scolari_full_pool.json) under the Roupp visual bar: readable
separation, holdout precision above base rate, and an eye-visible glove/posture
cue. They clear the quantitative floors but have no A/B frame pack yet, so they
ship as visual_qa="film_pending" to stay distinguishable from the three cards a
human already confirmed on film.

Scolari is rebuilt as five DISTINCT feature families (one glove
height/rise tell, not three correlated glove cards). Roupp is never touched
(PINNED), and every other pitcher is left as-is.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
BOARDS = [ROOT / "demo.json", ROOT / "data" / "demo.json"]
PUBLISH_REPORT = RUNS / "visual_qa_publish_report.json"

NOTE = (
    "Roupp-style visual QA 2026-10-05: quantitative floors cleared on the "
    "re-scored stretch pool (readable separation + holdout precision above base "
    "rate); A/B frame pack not yet cut, so film confirm is still queued. "
    "FDR not used as publish gate; tipsProtected."
)

NOTE_SCOLARI = (
    "Roupp-style visual QA 2026-10-05: five distinct tell families (not "
    "glove-height/rise duplicates); FDR not used as publish gate; tipsProtected."
)

NOTE_SCOLARI_FILL = (
    "Roupp-style visual QA 2026-10-05: distinct cue family from the re-scored "
    "stretch pool (runs/straily_scolari_full_pool.json); readable separation + "
    "holdout precision above base rate; A/B frame pack not yet cut. "
    "FDR not used as publish gate; tipsProtected."
)

# Straily tips 4-5. Both are knee_flex_at_set, the strongest remaining
# eye-visible cue in the pool: tip 4 outranks two already-published cards on
# lift and separation, and tip 5 adds FF vs CH, a pitch pair Straily had no tip
# for. Polarity is mutually consistent -- the changeup is the deep-sit pitch
# against both the slider and the fastball -- so these do not fight each other.
STRAILY_FILL = [
    {
        "id": "lead_dan_straily_knee_flex_at_set_ch_sl_4",
        "title": "Depth of Sit at the Set \u00b7 Changeup (CH) vs Slider (SL)",
        "cue": "how deep he sits in the set",
        "col": "knee_flex_at_set",
        "feature": "knee_flex_at_set",
        "contrast": "CH vs SL",
        "contrast_label": "CH vs SL",
        "predicts": "CH",
        "confidence": 0.607,
        "precision": 0.607,
        "separation_floor_multiples": 2.5,
        "separation_raw": 0.12505,
        "separation_display": "2.50\u00d7 floor",
        "unit": "torso lengths",
        "delivery_phase": "Set position, before leg lift (stretch)",
        "target_body_part": "back-leg knee bend / hip height at the set",
        "what_to_spot": (
            "Before changeups Straily sinks into the set \u2014 the back knee bends and "
            "the hips drop about an eighth of a torso length lower than on sliders, "
            "where he stands noticeably taller and straighter over the rubber. Read "
            "it at the set, before the glove ever moves."
        ),
        "direction": "Deeper sit / more knee bend at the set \u2192 Changeup; taller, straighter set \u2192 Slider.",
        "lookFor": (
            "Deeper sit / more knee bend at the set \u2192 Changeup; taller, straighter "
            "set \u2192 Slider. (2.50\u00d7 separation floor)."
        ),
        "what_to_look_at": "back-leg knee bend / hip height at the set",
        "fires_vs_random": "When this cue fires: 60.7% CH (vs 53.2% base).",
        "youden_j": 0.18,
        "lr_pos": 1.36,
        "situation": "stretch",
        "situationLabel": "Delivery: Stretch",
        "angle": "CF",
        "video_spec": "Broadcast CF",
        "scouting_note": NOTE,
        "rank": 4,
        "n": 132,
        "nType": 68,
        "baseline": 0.532,
        "lift": 1.14,
        "status": "active",
        "validation": "out_of_sample_holdout",
        "modelScope": "per_pitcher",
        "pitchType": "CH",
        "situationId": "stretch|all",
        "videoA": "media/video/dan_straily_ch.mp4",
        "videoB": "media/video/dan_straily_sl.mp4",
        "pitch_a_label": "Changeup (CH)",
        "pitch_b_label": "Slider (SL)",
        "visual_qa": "film_pending",
        "publish_bar": "roupp_visual_not_fdr",
        "pinned": False,
        "context": ["stretch"],
        "gates": {"tip_floor": 0.75, "clears_75": False, "visual_qa": "film_pending"},
    },
    {
        "id": "lead_dan_straily_knee_flex_at_set_ff_ch_5",
        "title": "Depth of Sit at the Set \u00b7 Fastball (FF) vs Changeup (CH)",
        "cue": "how deep he sits in the set",
        "col": "knee_flex_at_set",
        "feature": "knee_flex_at_set",
        "contrast": "FF vs CH",
        "contrast_label": "FF vs CH",
        "predicts": "FF",
        "confidence": 0.83,
        "precision": 0.83,
        "separation_floor_multiples": 1.82,
        "separation_raw": 0.09101,
        "separation_display": "1.82\u00d7 floor",
        "unit": "torso lengths",
        "delivery_phase": "Set position, before leg lift (stretch)",
        "target_body_part": "back-leg knee bend / hip height at the set",
        "what_to_spot": (
            "The same set-depth tell separates the fastball from the changeup: on "
            "four-seamers Straily stands tall and nearly straight-legged at the set, "
            "while changeups come out of a visibly deeper sit. Pair it with the CH vs "
            "SL card \u2014 the changeup is the deep-sit pitch against the whole arsenal."
        ),
        "direction": "Taller, straighter set \u2192 Fastball; deeper sit into the back leg \u2192 Changeup.",
        "lookFor": (
            "Taller, straighter set \u2192 Fastball; deeper sit into the back leg \u2192 "
            "Changeup. (1.82\u00d7 separation floor)."
        ),
        "what_to_look_at": "back-leg knee bend / hip height at the set",
        "fires_vs_random": "When this cue fires: 83.0% FF (vs 77.1% base).",
        "youden_j": 0.144,
        "lr_pos": 1.45,
        "situation": "stretch",
        "situationLabel": "Delivery: Stretch",
        "angle": "CF",
        "video_spec": "Broadcast CF",
        "scouting_note": NOTE,
        "rank": 5,
        "n": 261,
        "nType": 193,
        "baseline": 0.771,
        "lift": 1.08,
        "status": "active",
        "validation": "out_of_sample_holdout",
        "modelScope": "per_pitcher",
        "pitchType": "FF",
        "situationId": "stretch|all",
        "videoA": "media/video/dan_straily_ff.mp4",
        "videoB": "media/video/dan_straily_ch.mp4",
        "pitch_a_label": "4-Seam (FF)",
        "pitch_b_label": "Changeup (CH)",
        "visual_qa": "film_pending",
        "publish_bar": "roupp_visual_not_fdr",
        "pinned": False,
        "context": ["stretch"],
        "gates": {"tip_floor": 0.75, "clears_75": True, "visual_qa": "film_pending"},
    },
]

# Scolari tips 2-5: diversify by feature family (glove_height + glove_rise = one
# family). Tip 1 keeps the film-confirmed glove_rise SL vs CH card; fills 2-5
# are flare / set-depth / posture / stance from the full pool.
SCOLARI_FILL = [
    {
        "id": "lead_cal_scolari_glove_flare_ff_sl_2",
        "title": "Glove Flare at Lift \u00b7 Fastball (FF) vs Slider (SL)",
        "cue": "glove flare at lift",
        "col": "glove_flare_at_lift",
        "feature": "glove_flare_at_lift",
        "contrast": "FF vs SL",
        "contrast_label": "FF vs SL",
        "predicts": "FF",
        "confidence": 0.517,
        "precision": 0.517,
        "separation_floor_multiples": 2.07,
        "separation_raw": 0.10342,
        "separation_display": "2.07\u00d7 floor",
        "unit": "torso lengths",
        "delivery_phase": "Set \u2192 peak leg lift (stretch)",
        "target_body_part": "glove flare at lift",
        "what_to_spot": (
            "Distinct from the glove-rise tell: on four-seamers Scolari flares the "
            "glove wider off the chest midline at peak lift; on sliders the glove "
            "stays tucked tighter to the torso through the same window."
        ),
        "direction": "Wider glove flare off midline at lift \u2192 Fastball; tighter glove to midline \u2192 Slider.",
        "lookFor": (
            "Wider glove flare off midline at lift \u2192 Fastball; tighter glove to "
            "midline \u2192 Slider. (2.07\u00d7 separation floor)."
        ),
        "what_to_look_at": "glove flare at lift",
        "fires_vs_random": "When this cue fires: 51.7% FF (vs 50.0% base).",
        "youden_j": 0.031,
        "lr_pos": 1.07,
        "situation": "stretch",
        "situationLabel": "Delivery: Stretch",
        "angle": "CF",
        "video_spec": "Broadcast CF",
        "scouting_note": NOTE_SCOLARI_FILL,
        "rank": 2,
        "n": 204,
        "nType": 138,
        "baseline": 0.5,
        "lift": 1.03,
        "status": "active",
        "validation": "out_of_sample_holdout",
        "modelScope": "per_pitcher",
        "pitchType": "FF",
        "situationId": "stretch|all",
        "videoA": "media/video/cal_scolari_ff.mp4",
        "videoB": "media/video/cal_scolari_sl.mp4",
        "pitch_a_label": "4-Seam (FF)",
        "pitch_b_label": "Slider (SL)",
        "visual_qa": "film_pending",
        "publish_bar": "roupp_visual_not_fdr",
        "pinned": False,
        "context": ["stretch"],
        "gates": {"tip_floor": 0.75, "clears_75": False, "visual_qa": "film_pending"},
    },
    {
        "id": "lead_cal_scolari_knee_flex_at_set_ff_cu_3",
        "title": "Depth of Sit at the Set \u00b7 Fastball (FF) vs Curveball (CU)",
        "cue": "how deep he sits in the set",
        "col": "knee_flex_at_set",
        "feature": "knee_flex_at_set",
        "contrast": "FF vs CU",
        "contrast_label": "FF vs CU",
        "predicts": "FF",
        "confidence": 0.647,
        "precision": 0.647,
        "separation_floor_multiples": 1.91,
        "separation_raw": 0.09554,
        "separation_display": "1.91\u00d7 floor",
        "unit": "torso lengths",
        "delivery_phase": "Set position, before leg lift (stretch)",
        "target_body_part": "back-leg knee bend / hip height at the set",
        "what_to_spot": (
            "Not a glove cue: on four-seamers Scolari stands taller and straighter "
            "over the rubber at the set; on curveballs he sinks into a deeper back-leg "
            "sit before the leg lift starts."
        ),
        "direction": "Taller, straighter set \u2192 Fastball; deeper sit into the back leg \u2192 Curveball.",
        "lookFor": (
            "Taller, straighter set \u2192 Fastball; deeper sit into the back leg \u2192 "
            "Curveball. (1.91\u00d7 separation floor)."
        ),
        "what_to_look_at": "back-leg knee bend / hip height at the set",
        "fires_vs_random": "When this cue fires: 64.7% FF (vs 62.7% base).",
        "youden_j": 0.056,
        "lr_pos": 1.09,
        "situation": "stretch",
        "situationLabel": "Delivery: Stretch",
        "angle": "CF",
        "video_spec": "Broadcast CF",
        "scouting_note": NOTE_SCOLARI_FILL,
        "rank": 3,
        "n": 201,
        "nType": 137,
        "baseline": 0.627,
        "lift": 1.03,
        "status": "active",
        "validation": "out_of_sample_holdout",
        "modelScope": "per_pitcher",
        "pitchType": "FF",
        "situationId": "stretch|all",
        "videoA": "media/video/cal_scolari_ff.mp4",
        "videoB": "media/video/cal_scolari_cu.mp4",
        "pitch_a_label": "4-Seam (FF)",
        "pitch_b_label": "Curveball (CU)",
        "visual_qa": "film_pending",
        "publish_bar": "roupp_visual_not_fdr",
        "pinned": False,
        "context": ["stretch"],
        "gates": {"tip_floor": 0.75, "clears_75": False, "visual_qa": "film_pending"},
    },
    {
        "id": "lead_cal_scolari_posture_upright_lift_ff_ch_4",
        "title": "Posture at Lift \u00b7 Fastball (FF) vs Changeup (CH)",
        "cue": "how tall he stands at lift",
        "col": "posture_upright_at_lift",
        "feature": "posture_upright_at_lift",
        "contrast": "FF vs CH",
        "contrast_label": "FF vs CH",
        "predicts": "FF",
        "confidence": 0.654,
        "precision": 0.654,
        "separation_floor_multiples": 1.11,
        "separation_raw": 0.05542,
        "separation_display": "1.11\u00d7 floor",
        "unit": "torso lengths",
        "delivery_phase": "Set \u2192 peak leg lift (stretch)",
        "target_body_part": "torso posture / stack at leg lift",
        "what_to_spot": (
            "At peak lift on fastballs Scolari stays taller through the trunk; on "
            "changeups he collapses slightly forward / shorter through the same lift apex."
        ),
        "direction": "Taller stack at lift \u2192 Fastball; more collapsed / shorter at lift \u2192 Changeup.",
        "lookFor": (
            "Taller stack at lift \u2192 Fastball; more collapsed / shorter at lift \u2192 "
            "Changeup. (1.11\u00d7 separation floor)."
        ),
        "what_to_look_at": "torso posture at peak leg lift",
        "fires_vs_random": "When this cue fires: 65.4% FF (vs 60.4% base).",
        "youden_j": 0.103,
        "lr_pos": 1.24,
        "situation": "stretch",
        "situationLabel": "Delivery: Stretch",
        "angle": "CF",
        "video_spec": "Broadcast CF",
        "scouting_note": NOTE_SCOLARI_FILL,
        "rank": 4,
        "n": 175,
        "nType": 138,
        "baseline": 0.604,
        "lift": 1.08,
        "status": "active",
        "validation": "out_of_sample_holdout",
        "modelScope": "per_pitcher",
        "pitchType": "FF",
        "situationId": "stretch|all",
        "videoA": "media/video/cal_scolari_ff.mp4",
        "videoB": "media/video/cal_scolari_ch.mp4",
        "pitch_a_label": "4-Seam (FF)",
        "pitch_b_label": "Changeup (CH)",
        "visual_qa": "film_pending",
        "publish_bar": "roupp_visual_not_fdr",
        "pinned": False,
        "context": ["stretch"],
        "gates": {"tip_floor": 0.75, "clears_75": False, "visual_qa": "film_pending"},
    },
    {
        "id": "lead_cal_scolari_stance_width_set_sl_cu_5",
        "title": "Stance Width at Set \u00b7 Slider (SL) vs Curveball (CU)",
        "cue": "how wide he sets his feet",
        "col": "stance_width_at_set",
        "feature": "stance_width_at_set",
        "contrast": "SL vs CU",
        "contrast_label": "SL vs CU",
        "predicts": "SL",
        "confidence": 0.667,
        "precision": 0.667,
        "separation_floor_multiples": 1.17,
        "separation_raw": 0.05853,
        "separation_display": "1.17\u00d7 floor",
        "unit": "torso lengths",
        "delivery_phase": "Set position, before leg lift (stretch)",
        "target_body_part": "feet spacing on the rubber at the set",
        "what_to_spot": (
            "Before sliders Scolari sets with a visibly wider base on the rubber; "
            "before curveballs his feet sit closer together in the same set window."
        ),
        "direction": "Wider set stance \u2192 Slider; narrower feet at set \u2192 Curveball.",
        "lookFor": (
            "Wider set stance \u2192 Slider; narrower feet at set \u2192 Curveball. "
            "(1.17\u00d7 separation floor)."
        ),
        "what_to_look_at": "foot spacing on the rubber at the set",
        "fires_vs_random": "When this cue fires: 66.7% SL (vs 62.7% base).",
        "youden_j": 0.069,
        "lr_pos": 1.19,
        "situation": "stretch",
        "situationLabel": "Delivery: Stretch",
        "angle": "CF",
        "video_spec": "Broadcast CF",
        "scouting_note": NOTE_SCOLARI_FILL,
        "rank": 5,
        "n": 129,
        "nType": 66,
        "baseline": 0.627,
        "lift": 1.06,
        "status": "active",
        "validation": "out_of_sample_holdout",
        "modelScope": "per_pitcher",
        "pitchType": "SL",
        "situationId": "stretch|all",
        "videoA": "media/video/cal_scolari_sl.mp4",
        "videoB": "media/video/cal_scolari_cu.mp4",
        "pitch_a_label": "Slider (SL)",
        "pitch_b_label": "Curveball (CU)",
        "visual_qa": "film_pending",
        "publish_bar": "roupp_visual_not_fdr",
        "pinned": False,
        "context": ["stretch"],
        "gates": {"tip_floor": 0.75, "clears_75": False, "visual_qa": "film_pending"},
    },
]

SCOLARI_DROP_IDS = {
    "lead_cal_scolari_glove_height_set_ff_cu_1",
    "lead_cal_scolari_glove_rise_ff_ch_3",
    "lead_cal_scolari_glove_flare_sl_ch_4",
    "lead_cal_scolari_glove_height_set_cu_ch_5",
}

ARMS = {"dan_straily": "Dan Straily", "cal_scolari": "Cal Scolari"}
POC = {"dan_straily": "dan_straily_poc", "cal_scolari": "cal_scolari_poc"}


def build() -> dict[str, list[dict]]:
    rep = json.loads(PUBLISH_REPORT.read_text())
    out = {}
    # Drop any previously written fills so re-running cannot stack duplicates.
    fill_ids = {t["id"] for t in STRAILY_FILL}
    straily = [
        dict(t) for t in rep["published"]["Dan Straily"] if t.get("id") not in fill_ids
    ]
    straily += [dict(t) for t in STRAILY_FILL]
    for i, t in enumerate(straily, 1):
        t["rank"] = i
    out["dan_straily"] = straily
    by_id = {t["id"]: dict(t) for t in rep["published"]["Cal Scolari"]}
    scolari = [dict(by_id["lead_cal_scolari_glove_rise_sl_ch_2"])]
    scolari[0]["rank"] = 1
    scolari[0]["scouting_note"] = NOTE_SCOLARI
    scolari += [dict(t) for t in SCOLARI_FILL]
    for i, t in enumerate(scolari, 1):
        t["rank"] = i
    out["cal_scolari"] = scolari
    return out


def write_boards(tips_by_arm: dict[str, list[dict]]) -> None:
    for board in BOARDS:
        doc = json.loads(board.read_text())
        players = doc["players"]
        for pid, name in ARMS.items():
            card = players.get(pid)
            if card is None:
                raise SystemExit(f"{board.name}: missing player {pid}")
            if card.get("name") != name:
                raise SystemExit(f"{board.name}: {pid} is {card.get('name')!r}")
            tips = [dict(t) for t in tips_by_arm[pid]]
            card["tips"] = tips
            card["topLeads"] = [dict(t) for t in tips]
            card["tipsProtected"] = True
            card["tipsSource"] = "spot_diff_visual_qa_top5"
            card["tipValidation"] = "out_of_sample_holdout"
            card["visual_qa_publish"] = {
                "bar": "roupp_visual_not_fdr",
                "date": "2026-10-05",
                "n_published": len(tips),
                "n_film_confirmed": sum(
                    1 for t in tips if t.get("visual_qa") == "confirmed"
                ),
                "n_film_pending": sum(
                    1 for t in tips if t.get("visual_qa") == "film_pending"
                ),
            }
        board.write_text(json.dumps(doc, indent=2) + "\n")
        print(f"  wrote {board.relative_to(ROOT)}")


def write_poc_reports(tips_by_arm: dict[str, list[dict]]) -> None:
    for pid, run in POC.items():
        path = RUNS / run / "report.json"
        rep = json.loads(path.read_text())
        tips = [dict(t) for t in tips_by_arm[pid]]
        rep["tips"] = tips
        rep["n_tips"] = len(tips)
        rep["publish_bar"] = "roupp_visual_not_fdr"
        rep["visual_qa_publish"] = {
            "bar": "roupp_visual_not_fdr",
            "date": "2026-10-05",
            "n_published": len(tips),
            "note": (
                "FDR clear is not the publish gate; ranked via spot_diff + "
                "publication_eval holdout. Cards marked film_pending cleared the "
                "quantitative floors but still need an A/B frame pack."
            ),
        }
        path.write_text(json.dumps(rep, indent=2) + "\n")
        print(f"  wrote runs/{run}/report.json ({len(tips)} tips)")


def update_publish_report(tips_by_arm: dict[str, list[dict]]) -> None:
    rep = json.loads(PUBLISH_REPORT.read_text())
    rep["published"]["Dan Straily"] = [dict(t) for t in tips_by_arm["dan_straily"]]
    rep["published"]["Cal Scolari"] = [dict(t) for t in tips_by_arm["cal_scolari"]]
    rep["unfilled"]["Dan Straily"] = {
        "wanted": 5,
        "got": 5,
        "why": None,
        "fill_note": (
            "Tips 4-5 filled from the re-scored stretch pool "
            "(runs/straily_scolari_full_pool.json): knee_flex_at_set CH vs SL "
            "(2.50x floor, 0.607 vs 0.532 base) and FF vs CH (1.82x floor, 0.830 "
            "vs 0.771 base). Both are eye-visible set-depth cues with holdout "
            "precision above base and mutually consistent polarity. glove_drift_dx "
            "cells were the only other candidates clearing the floors and stay "
            "rejected as not reliably eye-readable on broadcast CF. Film confirm "
            "for tips 4-5 is still outstanding."
        ),
    }
    rep["unfilled"]["Cal Scolari"] = {
        "wanted": 5,
        "got": 5,
        "why": None,
        "fill_note": (
            "Replaced three correlated glove-height/rise cards and a second "
            "glove_height_at_set row with four distinct families from "
            "runs/straily_scolari_full_pool.json: glove_flare_at_lift FF vs SL "
            "(2.07x floor), knee_flex_at_set FF vs CU (1.91x), "
            "posture_upright_at_lift FF vs CH (1.11x), stance_width_at_set "
            "SL vs CU (1.17x). Sole glove vertical tell remains film-confirmed "
            "glove_rise_set_to_lift SL vs CH (4.09x). Dropped ids: "
            + ", ".join(sorted(SCOLARI_DROP_IDS))
            + "."
        ),
    }
    rep["process"] = [
        "spot_diff (all CUES x contrasts, delivery strata)",
        "outlier-scrubbed sep ranking (FDR not gate)",
        "second_any (from second) stratum prioritized",
        "re-score full pool at readable floors to fill unfilled ranks",
        "visual QA A/B exemplar clips",
        "tipsProtected board write (demo.json + data/demo.json) + PoC reports",
    ]
    PUBLISH_REPORT.write_text(json.dumps(rep, indent=2) + "\n")
    print("  wrote runs/visual_qa_publish_report.json")


def main() -> int:
    tips_by_arm = build()
    for pid, tips in tips_by_arm.items():
        print(f"{ARMS[pid]}: {len(tips)} tips")
        for t in tips:
            print(
                f"  {t['rank']}. {t['title']} | {t['separation_display']} | "
                f"prec={t['precision']} base={t['baseline']} | {t['visual_qa']}"
            )
    write_boards(tips_by_arm)
    write_poc_reports(tips_by_arm)
    update_publish_report(tips_by_arm)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
