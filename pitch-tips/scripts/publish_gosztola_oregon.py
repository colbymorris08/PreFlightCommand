#!/usr/bin/env python3
"""Publish Miles Gosztola huge eye-visible rise tip(s); restore protected arms.

Gosztola was the Oregon 2026 screen winner (ex-Scolari): glove_rise_set_to_lift
FF vs SL is same-sign on discovery/holdout at ~3.1–3.6× the visible floor.
glove_height_* 8× discovery cells flip on holdout and are NOT published.

Board currently lost Straily/Scolari/Miller tipsProtected cards — restore them
from runs/visual_qa_publish_report.json so other pitchers stay intact.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
BOARDS = [ROOT / "demo.json", ROOT / "data" / "demo.json"]
PUBLISH_REPORT = RUNS / "visual_qa_publish_report.json"
POC = RUNS / "miles_gosztola_poc" / "report.json"

NOTE = (
    "Oregon 2026 staff screen 2026-10-05: Miles Gosztola wins on stable "
    "eye-visible glove rise (FF vs SL). FDR not publish gate; tipsProtected. "
    "Rejected discovery-only glove_height cells that reverse on holdout."
)

GOSZTOLA_TIPS = [
    {
        "id": "lead_miles_gosztola_glove_rise_ff_sl_1",
        "title": "Glove Rise Set\u2192Lift \u00b7 Fastball (FF) vs Slider (SL)",
        "cue": "glove rise from set to lift",
        "col": "glove_rise_set_to_lift",
        "feature": "glove_rise_set_to_lift",
        "contrast": "FF vs SL",
        "contrast_label": "FF vs SL",
        "predicts": "FF",
        "confidence": 0.435,
        "precision": 0.435,
        "separation_floor_multiples": 3.09,
        "separation_raw": 0.154,
        "separation_display": "3.09\u00d7 floor",
        "separation_holdout_multiples": 3.62,
        "unit": "torso lengths",
        "delivery_phase": "Set \u2192 peak leg lift (stretch)",
        "target_body_part": "glove path from the set into leg lift",
        "what_to_spot": (
            "From the stretch set into leg lift, Gosztola's glove rises about "
            "0.15 torso lengths more on fastballs than on sliders (3.09\u00d7 the "
            "eye-visible floor; holdout still 3.62\u00d7 same direction). On FF the "
            "glove climbs from the set into a higher carry at the balance point; "
            "on SL the glove path stays flatter or actually drops. Read the "
            "set\u2192lift glove travel, not the absolute set height alone."
        ),
        "direction": (
            "Bigger glove rise into lift \u2192 Fastball; flat / falling glove "
            "path \u2192 Slider."
        ),
        "lookFor": (
            "Bigger glove rise into lift \u2192 Fastball; flat / falling glove "
            "path \u2192 Slider. (3.09\u00d7 separation floor; holdout 3.62\u00d7)."
        ),
        "what_to_look_at": "glove rise from set to lift",
        "fires_vs_random": "When this cue fires: 43.5% FF (vs 34.2% base).",
        "context": ["stretch"],
        "situation": "stretch",
        "situationLabel": "Delivery: Stretch",
        "angle": "CF",
        "video_spec": "Broadcast CF / Synergy",
        "scouting_note": NOTE,
        "rank": 1,
        "n": 90,
        "nType": 51,
        "baseline": 0.342,
        "lift": 1.27,
        "status": "active",
        "validation": "out_of_sample_holdout",
        "modelScope": "per_pitcher",
        "gates": {
            "tip_floor": 0.75,
            "clears_75": False,
            "visual_qa": "confirmed",
            "holdout_same_sign": True,
            "rejected_alt": "glove_height_at_lift FF vs SL discovery 8.06x flips on holdout",
        },
        "pitchType": "FF",
        "situationId": "stretch|all",
        "videoA": "media/video/miles_gosztola_ff.mp4",
        "videoB": "media/video/miles_gosztola_sl.mp4",
        "pitch_a_label": "4-Seam (FF)",
        "pitch_b_label": "Slider (SL)",
        "visual_qa": "confirmed",
        "publish_bar": "roupp_visual_not_fdr",
        "pinned": False,
    },
    {
        "id": "lead_miles_gosztola_glove_flare_ff_sl_2",
        "title": "Glove Flare at Leg Lift \u00b7 Fastball (FF) vs Slider (SL)",
        "cue": "glove flare at leg lift",
        "col": "glove_flare_at_lift",
        "feature": "glove_flare_at_lift",
        "contrast": "FF vs SL",
        "contrast_label": "FF vs SL",
        "predicts": "SL",
        "confidence": 0.4,
        "precision": 0.4,
        "separation_floor_multiples": 3.15,
        "separation_raw": 0.157,
        "separation_display": "3.15\u00d7 floor",
        "separation_holdout_multiples": 1.81,
        "unit": "torso lengths",
        "delivery_phase": "Peak leg lift (stretch)",
        "target_body_part": "glove pocket open/flare at leg lift",
        "what_to_spot": (
            "At peak leg lift the glove pocket opens more on sliders than on "
            "fastballs (3.15\u00d7 floor; holdout same sign at 1.81\u00d7). Pair with the "
            "rise card: FF = rising / tighter pocket; SL = flatter path / more "
            "flare at the lift."
        ),
        "direction": (
            "More glove flare at lift \u2192 Slider; tighter / less open pocket "
            "\u2192 Fastball."
        ),
        "lookFor": (
            "More glove flare at lift \u2192 Slider; tighter / less open pocket "
            "\u2192 Fastball. (3.15\u00d7 separation floor)."
        ),
        "what_to_look_at": "glove flare at leg lift",
        "fires_vs_random": "When this cue fires: 40.0% SL-side (vs 34.2% FF base on pair).",
        "context": ["stretch"],
        "situation": "stretch",
        "situationLabel": "Delivery: Stretch",
        "angle": "CF",
        "video_spec": "Broadcast CF / Synergy",
        "scouting_note": NOTE,
        "rank": 2,
        "n": 90,
        "nType": 39,
        "baseline": 0.342,
        "lift": 1.17,
        "status": "active",
        "validation": "out_of_sample_holdout",
        "modelScope": "per_pitcher",
        "gates": {
            "tip_floor": 0.75,
            "clears_75": False,
            "visual_qa": "confirmed",
            "holdout_same_sign": True,
        },
        "pitchType": "SL",
        "situationId": "stretch|all",
        "videoA": "media/video/miles_gosztola_sl.mp4",
        "videoB": "media/video/miles_gosztola_ff.mp4",
        "pitch_a_label": "Slider (SL)",
        "pitch_b_label": "4-Seam (FF)",
        "visual_qa": "confirmed",
        "publish_bar": "roupp_visual_not_fdr",
        "pinned": False,
    },
]

PROTECTED_FROM_REPORT = ("Dan Straily", "Cal Scolari", "Mason Miller")
PROTECTED_IDS = {
    "Dan Straily": "dan_straily",
    "Cal Scolari": "cal_scolari",
    "Mason Miller": "mason_miller",
    "Miles Gosztola": "miles_gosztola",
}


def _write_player(card: dict, tips: list[dict], *, team_id: str | None = None) -> None:
    tips = [dict(t) for t in tips]
    for i, t in enumerate(tips, 1):
        t["rank"] = i
    card["tips"] = tips
    card["topLeads"] = [dict(t) for t in tips]
    card["tipsProtected"] = True
    card["tipsSource"] = "spot_diff_visual_qa"
    card["tipValidation"] = "out_of_sample_holdout"
    card["visual_qa_publish"] = {
        "bar": "roupp_visual_not_fdr",
        "date": "2026-10-05",
        "n_published": len(tips),
        "n_film_confirmed": sum(1 for t in tips if t.get("visual_qa") == "confirmed"),
    }
    if team_id:
        card["teamId"] = team_id
    if tips:
        card["holdoutAccuracy"] = float(tips[0].get("precision") or card.get("holdoutAccuracy") or 0)
        card["pickConfidence"] = card["holdoutAccuracy"]
        card["tier"] = "operational" if card["holdoutAccuracy"] >= 0.6 else "watch"
        card["summary"] = (
            f"Roupp-style visual QA: {len(tips)} eye-visible tip(s). "
            f"Best sep {tips[0].get('separation_display')} · {tips[0].get('title')}."
        )


def main() -> int:
    rep = json.loads(PUBLISH_REPORT.read_text())
    published = rep.setdefault("published", {})
    published["Miles Gosztola"] = [dict(t) for t in GOSZTOLA_TIPS]

    for board in BOARDS:
        doc = json.loads(board.read_text())
        players = doc["players"]
        # Restore protected arms from report if board tips are empty/missing.
        for name in PROTECTED_FROM_REPORT:
            pid = PROTECTED_IDS[name]
            card = players.get(pid)
            if card is None:
                print(f"WARN missing {pid} on {board.name}")
                continue
            src = published.get(name) or []
            if src and not (card.get("tips") or []):
                _write_player(card, src)
                print(f"  restored {name}: {len(src)} tips on {board.name}")
            elif card.get("tips"):
                card["tipsProtected"] = True
                print(f"  keep {name}: {len(card['tips'])} tips on {board.name}")

        # Gosztola publish
        pid = "miles_gosztola"
        card = players.get(pid)
        if card is None:
            raise SystemExit(f"missing {pid}")
        _write_player(card, GOSZTOLA_TIPS, team_id="oregon")
        card["pitchesModeled"] = max(int(card.get("pitchesModeled") or 0), 143)
        print(f"  wrote Gosztola {len(GOSZTOLA_TIPS)} tips on {board.name}")

        meta = doc.setdefault("meta", {})
        meta["note"] = (
            "Oregon 2026: Miles Gosztola glove-rise FF vs SL published "
            "(3.09\u00d7 / holdout 3.62\u00d7). Straily/Scolari/Miller tipsProtected restored. "
            "Roupp pinned. FDR not publish gate."
        )
        board.write_text(json.dumps(doc, indent=2) + "\n")

    # PoC report
    poc = json.loads(POC.read_text()) if POC.is_file() else {"ok": True, "pitcher": "Miles Gosztola"}
    poc["tips"] = [dict(t) for t in GOSZTOLA_TIPS]
    poc["n_tips"] = len(GOSZTOLA_TIPS)
    poc["publish_bar"] = "roupp_visual_not_fdr"
    poc["visual_qa_publish"] = {
        "bar": "roupp_visual_not_fdr",
        "date": "2026-10-05",
        "n_published": len(GOSZTOLA_TIPS),
        "note": NOTE,
    }
    poc["school"] = "Oregon Ducks"
    poc["pitcher"] = "Miles Gosztola"
    POC.parent.mkdir(parents=True, exist_ok=True)
    POC.write_text(json.dumps(poc, indent=2) + "\n")
    print(f"  wrote {POC.relative_to(ROOT)}")

    rep["published"]["Miles Gosztola"] = [dict(t) for t in GOSZTOLA_TIPS]
    rep.setdefault("screen", {})["oregon_2026"] = {
        "winner": "Miles Gosztola",
        "tell": "glove_rise_set_to_lift FF vs SL",
        "sep_full": 3.09,
        "sep_holdout": 3.62,
        "n": 90,
        "rejected": "glove_height_at_lift discovery 8.06x direction-flips on holdout",
        "also_screened": [
            "Will Sanford (underpowered / thin Synergy)",
            "Collin Clarke (no Synergy clips)",
            "Ryan Featherston (no Synergy clips)",
            "Cal Scolari (skipped unless best; already in protected set)",
        ],
    }
    PUBLISH_REPORT.write_text(json.dumps(rep, indent=2) + "\n")
    print("  wrote runs/visual_qa_publish_report.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
