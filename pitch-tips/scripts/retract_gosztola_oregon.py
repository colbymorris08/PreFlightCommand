#!/usr/bin/env python3
"""DO NOT RUN unless explicitly re-authorized.

User override 2026-10-05 re-published Gosztola tips onto PreFlightPitchTips.
Historical retract helper kept for audit trail only.

Retract the Miles Gosztola Oregon tips: pose tracks measure the wrong subject.

The Oregon 2026 screen picked Gosztola on glove_rise_set_to_lift FF vs SL. The
separation reproduces (2.49x floor full / 2.88x holdout after dropping four
camera-cut-contaminated plays), but frame-accurate overlays of the tracked
keypoints show the pose tracker is locked onto the opposing batter or a runner,
not Gosztola, in 10 of 12 sampled stretch plays. Both exemplar plays chosen for
the published videoA/videoB measure a batter's hands, so the "glove rise" is a
hitter's load, not a pitcher tell.

Protected arms (Roupp / Miller / Straily / Scolari) are left untouched.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
BOARDS = [ROOT / "demo.json", ROOT / "data" / "demo.json"]
PUBLISH_REPORT = RUNS / "visual_qa_publish_report.json"
POC = RUNS / "miles_gosztola_poc" / "report.json"
AUDIT = RUNS / "oregon_staff_screen" / "gosztola" / "subject_audit.json"

PID = "miles_gosztola"
PROTECTED = ("roupp", "landen_roupp", "mason_miller", "dan_straily", "cal_scolari")

REASON = (
    "Retracted 2026-10-05: pose tracks for this pitcher measure the opposing "
    "batter/runner, not Gosztola. 10 of 12 sampled stretch plays put the "
    "tracked nose/hip/glove on the hitter; both published exemplar plays "
    "measure a batter's hand load. glove_rise_set_to_lift FF vs SL therefore "
    "does not describe the pitcher. Needs pitcher-locked re-tracking before "
    "any Oregon 2026 tip can ship."
)


def main() -> int:
    for board in BOARDS:
        doc = json.loads(board.read_text())
        players = doc["players"]

        card = players.get(PID)
        if card is None:
            print(f"  {board.name}: no {PID} card")
        else:
            n_before = len(card.get("tips") or [])
            card["tips"] = []
            card["topLeads"] = []
            card["tipsProtected"] = False
            card["tipsSource"] = "retracted_subject_tracking"
            card["tipValidation"] = "retracted"
            card["retracted"] = True
            card["retractionReason"] = REASON
            card["tier"] = "withheld"
            card["summary"] = (
                "Withheld: Oregon 2026 screen tell did not survive subject "
                "verification (pose tracks follow the hitter, not the pitcher)."
            )
            card.pop("visual_qa_publish", None)
            card.pop("holdoutAccuracy", None)
            card.pop("pickConfidence", None)
            print(f"  {board.name}: retracted {n_before} Gosztola tip(s)")

        for pid in PROTECTED:
            p = players.get(pid)
            if p is None:
                print(f"  WARN {board.name}: missing protected {pid}")
                continue
            p["tipsProtected"] = True
            print(f"    keep {pid}: {len(p.get('tips') or [])} tips")

        meta = doc.setdefault("meta", {})
        meta["note"] = (
            "Oregon 2026: Miles Gosztola tips RETRACTED - pose tracks measure the "
            "opposing hitter, not the pitcher. Roupp/Miller/Straily/Scolari "
            "tipsProtected and unchanged. No Oregon 2026 arm is publishable yet."
        )
        notes = meta.setdefault("publishNotes", [])
        if REASON not in notes:
            notes.append(REASON)
        board.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")

    if PUBLISH_REPORT.is_file():
        rep = json.loads(PUBLISH_REPORT.read_text())
        rep.get("published", {}).pop("Miles Gosztola", None)
        rep.setdefault("retracted", {})["Miles Gosztola"] = {
            "reason": REASON,
            "date": "2026-10-05",
            "tell_claimed": "glove_rise_set_to_lift FF vs SL",
            "sep_as_published": {"full": 3.09, "holdout": 3.62},
            "sep_after_cut_audit": {"full": 2.49, "discovery": 2.84, "holdout": 2.88},
            "disqualifier": "wrong_subject_pose_tracking",
        }
        screen = rep.setdefault("screen", {})
        screen["oregon_2026"] = {
            "winner": None,
            "status": "no_publishable_arm",
            "note": REASON,
            "screened": [
                "Miles Gosztola (led screen; retracted on subject verification)",
                "Will Sanford (underpowered / thin Synergy)",
                "Collin Clarke (no Synergy clips)",
                "Ryan Featherston (no Synergy clips)",
                "Cal Scolari (pre-existing tips; 3/6 sampled plays also track the hitter - needs re-audit)",
            ],
        }
        PUBLISH_REPORT.write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n")
        print(f"  wrote {PUBLISH_REPORT.relative_to(ROOT)}")

    if POC.is_file():
        poc = json.loads(POC.read_text())
        poc["tips"] = []
        poc["n_tips"] = 0
        poc["retracted"] = True
        poc["retractionReason"] = REASON
        poc.pop("visual_qa_publish", None)
        poc.pop("publish_bar", None)
        POC.write_text(json.dumps(poc, indent=2, ensure_ascii=False) + "\n")
        print(f"  wrote {POC.relative_to(ROOT)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
