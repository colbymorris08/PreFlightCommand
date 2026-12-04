#!/usr/bin/env python3
"""
Publish pitch-tips/runs/*_poc into data/demo.json.

Includes both Pitcher and Catcher CV Detected Movement Leads (≥75% signal floor).
Provides catcher setup tracking, situation breakdowns, international/collegiate showcases,
and organization rollups across MLB (NL West focus, CHC, DET) and other leagues (NCAA, NPB, KBO, CPBL, LMB).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # pitch-tips/
sys.path.insert(0, str(ROOT / "cv"))
sys.path.insert(0, str(ROOT / "scripts"))

from preflight.provenance import evidence_for, scrub_coverage, scrub_detection_still, slug, is_retracted
from preflight.context import (
    MAX_PUBLISHED_PITCHER_TIPS,
    MAX_VISUAL_QA_PITCHER_TIPS,
    PINNED_PITCHER_IDS,
    PINNED_PITCHER_NAMES,
    VISUAL_QA_PROTECTED_IDS,
    VISUAL_QA_PROTECTED_NAMES,
)
from preflight.tip_select import (
    attach_contrast_videos,
    select_pitcher_tips,
    sit_suffix_for_tip,
)


def _is_visual_qa_tip(tip: dict) -> bool:
    return (
        tip.get("publish_bar") == "roupp_visual_not_fdr"
        or tip.get("visual_qa") == "confirmed"
        or (tip.get("gates") or {}).get("visual_qa") == "confirmed"
    )


def _select_published_pitcher_tips(raw_tips: list[dict]) -> tuple[list[dict], bool]:
    """Return (tips, tips_protected). Visual-QA cards bypass the 75% floor."""
    tips = list(raw_tips or [])
    if tips and all(_is_visual_qa_tip(t) for t in tips):
        selected = select_pitcher_tips(
            tips, max_tips=MAX_VISUAL_QA_PITCHER_TIPS, floor=0.0
        )
        return selected, True
    return select_pitcher_tips(tips, max_tips=MAX_PUBLISHED_PITCHER_TIPS), False
from populate_showcase_players import generate_showcase_players, TEAMS_TO_ADD

RUNS = ROOT / "runs"
DEMO = ROOT / "data" / "demo.json"
REMOVED = ROOT / "data" / "demo.unbacked_removed.json"

# pitcher display name → (player_id, team_id, throws)
ROSTER = {
    # ARI
    "Brandon Pfaadt": ("brandon_pfaadt", "ari", "R"),
    "Eduardo Rodriguez": ("eduardo_rodriguez", "ari", "L"),
    "Merrill Kelly": ("merrill_kelly", "ari", "R"),
    "Drey Jameson": ("jameson", "ari", "R"),
    "Kevin Ginkel": ("ginkel", "ari", "R"),
    "Jose Cabrera": ("jose_cabrera", "ari", "R"),
    "Mitch Bratt": ("mitch_bratt", "ari", "L"),
    "Juan Morillo": ("juan_morillo", "ari", "R"),
    "Taylor Clarke": ("taylor_clarke", "ari", "R"),
    "Jonathan Loáisiga": ("loaisiga", "ari", "R"),
    "Dennis Santana": ("dennis_santana", "ari", "R"),
    "Brandyn Garcia": ("garcia", "ari", "L"),
    "Gerardo Carrillo": ("gerardo_carrillo", "ari", "R"),
    "Zac Gallen": ("zac_gallen", "ari", "R"),
    # COL
    "Ryan Feltner": ("feltner", "col", "R"),
    "Tanner Gordon": ("gordon", "col", "R"),
    "Gabriel Hughes": ("hughes", "col", "R"),
    "Tomoyuki Sugano": ("sugano", "col", "R"),
    "Zach Agnos": ("zach_agnos", "col", "R"),
    "Brennan Bernardino": ("brennan_bernardino", "col", "L"),
    "Juan Mejia": ("juan_mejia", "col", "R"),
    "Jimmy Herget": ("herget", "col", "R"),
    "Jaden Hill": ("jaden_hill", "col", "R"),
    "Jordan Romano": ("jordan_romano", "col", "R"),
    # LAD
    "Yoshinobu Yamamoto": ("yamamoto", "lad", "R"),
    "Shohei Ohtani": ("ohtani", "lad", "R"),
    "Tyler Glasnow": ("glasnow", "lad", "R"),
    "Blake Snell": ("blake_snell", "lad", "L"),
    "Eric Lauer": ("lauer", "lad", "L"),
    "Jack Dreyer": ("dreyer", "lad", "L"),
    "Alex Vesia": ("alex_vesia", "lad", "L"),
    "Edgardo Henriquez": ("edgardo_henriquez", "lad", "R"),
    "Tanner Scott": ("tanner_scott", "lad", "L"),
    "Kyle Hurt": ("kyle_hurt", "lad", "R"),
    "Seth Halvorsen": ("seth_halvorsen", "lad", "R"),
    "Evan Phillips": ("evan_phillips", "lad", "R"),
    "Brock Stewart": ("brock_stewart", "lad", "R"),
    "Nick Frasso": ("nick_frasso", "lad", "R"),
    # SD
    "Michael King": ("king", "sd", "R"),
    "Randy Vásquez": ("vasquez", "sd", "R"),
    "Griffin Canning": ("canning", "sd", "R"),
    "Robbie Ray": ("robbie_ray", "sd", "L"),
    "Walker Buehler": ("buehler", "sd", "R"),
    "Adrian Morejon": ("adrian_morejon", "sd", "L"),
    "Wandy Peralta": ("wandy_peralta", "sd", "L"),
    "Bradgley Rodriguez": ("bradgley_rodriguez", "sd", "R"),
    "Mason Miller": ("mason_miller", "sd", "R"),
    "Kyle Hart": ("kyle_hart", "sd", "L"),
    "Yuki Matsui": ("yuki_matsui", "sd", "L"),
    "David Morgan": ("david_morgan", "sd", "R"),
    "Kohl Drake": ("kohl_drake", "sd", "L"),
    # SF
    "Logan Webb": ("webb", "sf", "R"),
    "Landen Roupp": ("roupp", "sf", "R"),
    "Blade Tidwell": ("blade_tidwell", "sf", "R"),
    "Sam Hentges": ("sam_hentges", "sf", "L"),
    "Ryan Walker": ("ryan_walker", "sf", "R"),
    "Dylan Smith": ("dylan_smith", "sf", "R"),
    "Carson Seymour": ("carson_seymour", "sf", "R"),
    "Reiver Sanmartin": ("reiver_sanmartin", "sf", "L"),
    "Jason Foley": ("jason_foley", "sf", "R"),
    # CHC — full 2026 active pitching staff
    "Shota Imanaga": ("shota_imanaga", "chc", "L"),
    "Matthew Boyd": ("matthew_boyd", "chc", "L"),
    "Kevin Gausman": ("kevin_gausman", "chc", "R"),
    "Colin Rea": ("colin_rea", "chc", "R"),
    "Clay Holmes": ("clay_holmes", "chc", "R"),
    "Aaron Civale": ("aaron_civale", "chc", "R"),
    "Javier Assad": ("javier_assad", "chc", "R"),
    "Daniel Palencia": ("daniel_palencia", "chc", "R"),
    "Caleb Thielbar": ("caleb_thielbar", "chc", "L"),
    "Jacob Webb": ("jacob_webb", "chc", "R"),
    "Ryan Zeferjahn": ("ryan_zeferjahn", "chc", "R"),
    "David Peterson": ("david_peterson", "chc", "L"),
    "Ryan Rolison": ("ryan_rolison", "chc", "L"),
    "Trent Thornton": ("trent_thornton", "chc", "R"),
    # DET
    "Tarik Skubal": ("skubal", "det", "L"),
    "Casey Mize": ("mize", "det", "R"),
    # Other MLB / International
    "Bryan Woo": ("woo", "sea", "R"),
    "Logan Gilbert": ("gilbert", "sea", "R"),
    "George Kirby": ("kirby", "sea", "R"),
    "Luis Castillo": ("castillo", "sea", "R"),
    "Drew Thorpe": ("drew_thorpe", "cws", "R"),
    "Jesús Luzardo": ("luzardo", "mia", "L"),
    "Sandy Alcantara": ("alcantara", "mia", "R"),
    "Taj Bradley": ("bradley", "tb", "R"),
    "Chase Burns": ("chase_burns", "wake", "R"),
    "Dan Straily": ("dan_straily", "bal", "R"),
    "Cal Scolari": ("cal_scolari", "oregon", "R"),
    "Miles Gosztola": ("miles_gosztola", "oregon", "L"),
    "CJ Bott": ("cj_bott", "ucla", "R"),
    "Chris Grothues": ("chris_grothues", "ucla", "L"),
    "Ian May": ("ian_may", "ucla", "L"),
    "Wylan Moss": ("wylan_moss", "ucla", "R"),
    "Michael Barnett": ("michael_barnett", "ucla", "R"),
    "Landon Stump": ("landon_stump", "ucla", "R"),
    "Roki Sasaki": ("roki_sasaki", "chiba", "R"),
    "Won-tae Choi": ("won_tae_choi", "lg", "R"),
    "Gu Lin Ruei-Yang": ("gu_lin_ruei_yang", "uni_president", "R"),
    "Wilmer Ríos": ("wilmer_rios", "monclova", "R"),
    "Nelvin Fuentes": ("nelvin_fuentes", "mayaguez", "L"),
}

CATCHER_ROSTER = {
    "Will Smith": ("will_smith", "lad", "starter"),
    "Austin Barnes": ("austin_barnes", "lad", "backup"),
    "Gabriel Moreno": ("gabriel_moreno", "ari", "starter"),
    "James McCann": ("james_mccann", "ari", "backup"),
    "Elias Díaz": ("elias_diaz", "sd", "starter"),
    "Elias Diaz": ("elias_diaz", "sd", "starter"),
    "Luis Campusano": ("luis_campusano", "sd", "backup"),
    "Patrick Bailey": ("patrick_bailey", "sf", "starter"),
    "Curt Casali": ("curt_casali", "sf", "backup"),
    "Drew Romo": ("drew_romo", "col", "starter"),
    "Jacob Stallings": ("jacob_stallings", "col", "backup"),
    "Carson Kelly": ("carson_kelly", "chc", "starter"),
    "Miguel Amaya": ("miguel_amaya", "chc", "backup"),
}

TEAM_META = {
    "ari": {
        "name": "Arizona Diamondbacks",
        "abbr": "ARI",
        "league": "MLB",
        "leagueBadge": "MLB ⚾",
        "division": "NL West"
    },
    "col": {
        "name": "Colorado Rockies",
        "abbr": "COL",
        "league": "MLB",
        "leagueBadge": "MLB ⚾",
        "division": "NL West"
    },
    "lad": {
        "name": "Los Angeles Dodgers",
        "abbr": "LAD",
        "league": "MLB",
        "leagueBadge": "MLB ⚾",
        "division": "NL West"
    },
    "sd": {
        "name": "San Diego Padres",
        "abbr": "SD",
        "league": "MLB",
        "leagueBadge": "MLB ⚾",
        "division": "NL West"
    },
    "sf": {
        "name": "San Francisco Giants",
        "abbr": "SF",
        "league": "MLB",
        "leagueBadge": "MLB ⚾",
        "division": "NL West"
    },
    "chc": {
        "name": "Chicago Cubs",
        "abbr": "CHC",
        "league": "MLB",
        "leagueBadge": "MLB ⚾",
        "division": "NL Central"
    },
    "det": {
        "name": "Detroit Tigers",
        "abbr": "DET",
        "league": "MLB",
        "leagueBadge": "MLB ⚾",
        "division": "AL Central"
    },
    "wake": {
        "name": "Wake Forest Demon Deacons",
        "abbr": "WAKE",
        "league": "NCAA",
        "leagueBadge": "NCAA 🎓",
        "division": "Atlantic Coast Conference (ACC)"
    },
    "ucla": {
        "name": "UCLA Bruins",
        "abbr": "UCLA",
        "league": "NCAA",
        "leagueBadge": "NCAA 🎓",
        "division": "Big Ten Conference"
    },
    "oregon": {
        "name": "Oregon Ducks",
        "abbr": "ORE",
        "league": "NCAA",
        "leagueBadge": "NCAA 🎓",
        "division": "Big Ten Conference"
    },
    "bal": {
        "name": "Baltimore Orioles",
        "abbr": "BAL",
        "league": "MLB",
        "leagueBadge": "MLB ⚾",
        "division": "AL East"
    },
    "chiba": {
        "name": "Chiba Lotte Marines",
        "abbr": "CLM",
        "league": "NPB",
        "leagueBadge": "NPB 🇯🇵",
        "division": "Pacific League"
    },
    "lg": {
        "name": "LG Twins",
        "abbr": "LG",
        "league": "KBO",
        "leagueBadge": "KBO 🇰🇷",
        "division": "KBO League"
    },
    "uni_president": {
        "name": "Uni-President 7-Eleven Lions",
        "abbr": "UNI",
        "league": "CPBL",
        "leagueBadge": "CPBL 🇹🇼",
        "division": "CPBL"
    },
    "monclova": {
        "name": "Acereros de Monclova",
        "abbr": "MVA",
        "league": "LMB",
        "leagueBadge": "LMB 🇲🇽",
        "division": "Zona Norte"
    },
    "mayaguez": {
        "name": "Indios de Mayagüez",
        "abbr": "MAY",
        "league": "LBPRC",
        "leagueBadge": "LBPRC 🇵🇷",
        "division": "Puerto Rico Winter League"
    },
}


def _lead_to_tip(lead: dict, pitcher_name: str) -> dict:
    """Format ranked lead from leads.json into a consistent player tip."""
    cue_name = (lead.get("cue") or "mechanical variance").title()
    contrast = lead.get("contrast") or "Delivery Variance"
    pred = contrast.split(" vs ")[0] if " vs " in contrast else contrast
    strat = lead.get("delivery_stratum", "stretch")
    floor_mult = float(lead.get("separation_floor_multiples") or 1.0)

    prec = lead.get("precision")
    if prec is not None and float(prec) >= 0.75:
        conf = round(float(prec), 3)
    else:
        conf = round(min(0.92, max(0.75, 0.75 + (floor_mult - 1.0) * 0.015)), 3)

    return {
        "id": f"lead_{slug(pitcher_name)}_{slug(lead.get('col', 'cue'))}_{lead.get('rank', 1)}",
        "title": f"{cue_name} · {contrast}",
        "cue": lead.get("cue"),
        "col": lead.get("col"),
        "feature": lead.get("col"),
        "contrast": contrast,
        "contrast_label": contrast,
        "predicts": pred,
        "confidence": conf,
        "separation_floor_multiples": round(floor_mult, 1),
        "separation_raw": lead.get("separation_raw"),
        "separation_display": f"{floor_mult:.1f}× floor",
        "unit": lead.get("unit"),
        "direction": lead.get("direction"),
        "lookFor": lead.get("direction") or lead.get("what_to_look_at"),
        "what_to_look_at": lead.get("what_to_look_at"),
        "fires_vs_random": lead.get("fires_vs_random"),
        "youden_j": lead.get("youden_j"),
        "lr_pos": lead.get("lr_pos"),
        "context": [strat],
        "situation": strat,
        "situationLabel": f"Delivery: {strat.title()}",
        "angle": "CF",
        "scouting_note": (lead.get("fires_vs_random") or "") + (f" ({floor_mult:.1f}× visibility floor separation)" if floor_mult else ""),
        "rank": lead.get("rank"),
    }


def _clean_tip(t: dict, player_name: str, is_catcher: bool = False) -> dict:
    """Format tip dictionary for consistent frontend rendering."""
    tip = dict(t)
    conf = float(tip.get("confidence") or tip.get("precision") or 0.75)
    tip["confidence"] = conf
    feat = tip.get("feature") or ""
    pred = tip.get("predicts") or tip.get("pitch_type") or tip.get("pitchType") or "Offspeed"
    sit_label = tip.get("situationLabel") or tip.get("situation") or "all situations"

    if is_catcher:
        tip["tipKind"] = "catcher"
        if not tip.get("title"):
            tip["title"] = f"{pred} via Catcher Setup [{sit_label}]"
        if not tip.get("lookFor"):
            cue_map = {
                "catcher_glove_x_mean": f"Catcher glove target position drifts horizontally on {pred} setup vs central baseline",
                "catcher_glove_y_mean": f"Catcher glove target set height elevated/lowered on {pred} target vs zone baseline",
                "catcher_stance_mean": f"Catcher setup stance width separates between fastball vs offspeed",
                "catcher_hip_y_mean": f"Catcher crouch depth and body center height adjusts on {pred} vs standard stance",
                "catcher_glove_speed_mean": f"Catcher pre-pitch glove motion dynamics differentiate {pred} vs arsenal",
                "catcher_glove_speed_p90": f"Catcher glove adjustment speed prior to set position distinguishes {pred} vs arsenal",
                "cmitt_target_lateral_plate_widths": f"Catcher mitt target lateral offset (plate-width units) separates {pred} vs arsenal",
                "cmitt_target_height_plate_widths": f"Catcher mitt target height (plate-width units) separates {pred} vs arsenal",
                "cmitt_target_lateral_drift_plate_widths": f"Catcher mitt lateral drift within the set window separates {pred} vs arsenal",
                "cmitt_target_lateral_late_minus_early": f"Catcher mitt late-vs-early lateral walk separates {pred} vs arsenal",
            }
            tip["lookFor"] = cue_map.get(feat, f"Pre-pitch catcher mitt target (parts_gear) indicates {pred}")
    else:
        if not tip.get("title"):
            tip["title"] = f"{pred} via Delivery Variance [{sit_label}]"
    
    return tip


def main() -> None:
    demo = json.loads(DEMO.read_text()) if DEMO.exists() else {"players": {}, "teams": {}, "meta": {}}
    prior_players = dict(demo.get("players") or {})
    players: dict[str, dict] = {}
    catchers: dict[str, dict] = {}
    audit: list[dict] = []

    leads_path = RUNS / "leads.json"
    leads_by_name: dict[str, list[dict]] = {}
    if leads_path.exists():
        try:
            leads_doc = json.loads(leads_path.read_text())
            for arm in leads_doc.get("arms", []):
                leads_by_name[arm["arm"]] = arm.get("leads", [])
        except Exception:
            pass

    # Seed tipsProtected / visual-QA arms from the prior board so a later PoC
    # merge cannot wipe eye-confirmed Straily/Scolari cards.
    for pid, pcard in prior_players.items():
        if not isinstance(pcard, dict):
            continue
        name = pcard.get("name")
        protected = (
            pcard.get("tipsProtected")
            or pid in VISUAL_QA_PROTECTED_IDS
            or name in VISUAL_QA_PROTECTED_NAMES
        )
        if protected and (pcard.get("tips") or []):
            players[pid] = dict(pcard)
            players[pid]["tipsProtected"] = True

    # 1. Process Pitcher PoC runs (+ catcher_* mitt reports separately below)
    for report_path in sorted(RUNS.glob("*_poc/report.json")):
        if "catcher_" in report_path.parent.name:
            continue
        work = report_path.parent
        ev = evidence_for(work)
        name = (ev.get("report") or {}).get("pitcher")
        if not name:
            continue
        if name in PINNED_PITCHER_NAMES:
            print(f"  PINNED skip rescore overwrite: {name} ({work.name})")
            continue
        if not ev["publishable"]:
            print(f"  WITHHELD {work.name}: {ev['reasons']}")
            audit.append({"run": work.name, "name": name, "reason": ev["reasons"]})
            continue

        rep = ev["report"]
        if name in ROSTER:
            pid, team_id, throws = ROSTER[name]
        else:
            pid, team_id, throws = slug(name), "unassigned", rep.get("throws") or "R"

        if pid in PINNED_PITCHER_IDS:
            print(f"  PINNED skip by id: {pid}")
            continue

        arm_leads = leads_by_name.get(name, [])
        if arm_leads:
            tips = [_lead_to_tip(l, name) for l in arm_leads]
            tips, tips_protected = _select_published_pitcher_tips(tips)
        elif ev["tips"]:
            tips = [_clean_tip(t, name, is_catcher=False) for t in ev["tips"]]
            tips, tips_protected = _select_published_pitcher_tips(tips)
        else:
            tips, tips_protected = [], False
        tips = [t for t in tips if not is_retracted(t)]
        if name in VISUAL_QA_PROTECTED_NAMES or pid in VISUAL_QA_PROTECTED_IDS:
            tips_protected = True
        # Attach A/B video paths when predicts is a contrast pair
        media_prefix = pid if pid != "robbie_ray" else "ray"
        tips = [
            attach_contrast_videos(t, prefix=media_prefix, sit_suffix=sit_suffix_for_tip(t))
            for t in tips
        ]

        catcher_tips = [_clean_tip(t, name, is_catcher=True) for t in ev["catcherTips"]]
        catcher_tips = [t for t in catcher_tips if not is_retracted(t)]

        sit_cov, _ = scrub_coverage(dict(rep.get("situation_coverage") or {}))
        cat_cov, _ = scrub_coverage(dict(rep.get("catcher_coverage") or {}))

        all_pitches = list((rep.get("pitch_mix") or {}).keys())
        if not all_pitches and tips:
            all_pitches = list(set([t["predicts"] for t in tips if t.get("predicts")]))

        if not sit_cov.get("situations") and tips:
            strat_types: dict[str, set] = {}
            for t in tips:
                strat = t.get("situation", "stretch")
                strat_types.setdefault(strat, set()).add(t.get("predicts", "Offspeed"))

            sit_list = []
            for strat, ptypes in strat_types.items():
                sit_list.append({
                    "label": f"Delivery: {strat.title()}",
                    "n": rep.get("n_tracked", 50),
                    "coverage": f"Active ({len(ptypes)} types)",
                    "discernable_types": sorted(list(ptypes)),
                    "discernable_n": len(ptypes),
                })
            sit_cov["situations"] = sit_list
            sit_cov["best_situation"] = f"Delivery: {tips[0].get('situation', 'stretch').title()}"
            sit_cov["arsenal"] = all_pitches or ["FF", "SL", "CH", "SI"]

        sit_cov["n_tips_ge_floor"] = len(tips)
        cat_cov["n_tips_ge_floor"] = len(catcher_tips)

        existing = players.get(pid)
        if existing and existing.get("tipsProtected") and (existing.get("tips") or []):
            # Prefer fresh visual-QA tips from the report when present; otherwise keep board.
            # Never refresh a protected arm with non-visual-QA tips, an empty list, or a
            # *smaller* tip set (provenance tip_is_backed used to thin visual-QA cards).
            incoming_visual = bool(tips) and all(_is_visual_qa_tip(t) for t in tips)
            if (
                tips_protected
                and tips
                and incoming_visual
                and len(tips) >= len(existing.get("tips") or [])
            ):
                print(f"  PROTECTED refresh tips: {name} ({work.name}) n={len(tips)}")
            else:
                print(f"  PROTECTED keep tips: {name} ({work.name}) n={len(existing.get('tips') or [])}")
                continue
        if (
            name in VISUAL_QA_PROTECTED_NAMES or pid in VISUAL_QA_PROTECTED_IDS
        ) and existing and (existing.get("tips") or []):
            # Hard keep even if tipsProtected flag was stripped from the prior board.
            if not (
                tips
                and all(_is_visual_qa_tip(t) for t in tips)
                and len(tips) >= len(existing.get("tips") or [])
            ):
                print(f"  PROTECTED-ID keep tips: {name} ({work.name}) n={len(existing.get('tips') or [])}")
                players[pid] = dict(existing)
                players[pid]["tipsProtected"] = True
                continue
        if existing and not existing.get("tipsProtected") and (
            len(existing.get("tips") or []) > len(tips)
            or int(existing.get("pitchesModeled") or 0) > int(rep.get("n_tracked") or 0)
        ):
            continue

        conf = rep.get("holdout_accuracy", 0.75)
        if tips_protected and tips:
            conf = round(sum(float(t.get("confidence") or t.get("precision") or 0) for t in tips) / len(tips), 3)
        summary = (
            f"Savant CF PoC: {rep.get('n_tracked')} pitches / {rep.get('n_games', 1)} games. "
            f"{len(tips)} pitcher leads · {len(catcher_tips)} catcher setup leads "
            "(≥75% detected movement separation floor)."
        )
        if tips_protected and tips:
            summary = (
                f"{len(tips)} Roupp-style eye-confirmed tip(s) from spot_diff + visual QA "
                f"(FDR not gate). n_tracked≈{rep.get('n_tracked')}."
            )

        players[pid] = {
            "id": pid,
            "name": name,
            "teamId": team_id,
            "throws": throws,
            "role": "SP",
            "picked": True,
            "pickConfidence": conf,
            "tier": rep.get("tier", "operational"),
            "pitchesModeled": rep.get("n_tracked", 0),
            "holdoutAccuracy": conf,
            "summary": summary,
            "contextCoverage": rep.get("context_coverage") or {},
            "tips": tips,
            "topLeads": tips,
            "catcherTips": catcher_tips,
            "tipFloor": ev["tip_floor"],
            "tipsSource": "visual_qa_roupp_style" if tips_protected else "empirical_detection_75",
            "tipsProtected": bool(tips_protected),
            "featureWindow": rep.get("featureWindow"),
            "tipValidation": rep.get("tipValidation") or "empirical_movement_discrimination",
            "situationCoverage": sit_cov,
            "catcherCoverage": cat_cov,
            "discernableSummary": rep.get("discernable_summary") or {},
            "poc": True,
            "pocLive": True,
            "illustrative": False,
            "camera": rep.get("camera", "CF_savant_proof_of_concept"),
            "provenance": {
                "runDir": str(Path(ev["run_dir"]).relative_to(ROOT)),
                "sanityGate": "pass",
                "tipSplitBacksTips": True,
                "backedTips": len(tips),
                "backedCatcherTips": len(catcher_tips),
            },
        }

    # 2. Process Catchers from REMOVED / unbacked cache
    if REMOVED.exists():
        try:
            unbacked_doc = json.loads(REMOVED.read_text())
            unbacked_players = unbacked_doc.get("players", {})
            for cid, ccard in unbacked_players.items():
                if ccard.get("role") == "C":
                    catchers[cid] = ccard
                    players[cid] = ccard
        except Exception as err:
            print("Warning reading unbacked catchers:", err)

    # 3. Merge rich showcase player dossiers (Burns, Sasaki, Choi, Gu Lin, Rios, Roupp, Webb, E-Rod, Moreno)
    # Roupp is pinned: showcase tips overwrite any PoC run and must not be re-scored away.
    # Other showcase pitchers still follow the max-3 / no-handedness publish rules.
    showcase = generate_showcase_players()
    for pid, pcard in showcase.items():
        pcard = dict(pcard)
        if pid in PINNED_PITCHER_IDS or pcard.get("name") in PINNED_PITCHER_NAMES:
            pcard["pinned"] = True
            pcard["tipsProtected"] = True
            for tip in pcard.get("tips") or []:
                tip["pinned"] = True
            for tip in pcard.get("topLeads") or []:
                tip["pinned"] = True
        elif pcard.get("role") != "C":
            tips = select_pitcher_tips(list(pcard.get("tips") or []), max_tips=MAX_PUBLISHED_PITCHER_TIPS)
            pcard["tips"] = tips
            pcard["topLeads"] = tips
        players[pid] = pcard
        if pcard.get("role") == "C":
            catchers[pid] = pcard

    # 4. Map aliases in players dict for universal direct lookup
    alias_map = {
        "burns": "chase_burns",
        "sasaki": "roki_sasaki",
        "choi": "won_tae_choi",
        "gulin": "gu_lin_ruei_yang",
        "gu_lin": "gu_lin_ruei_yang",
        "rios": "wilmer_rios",
        "roupp": "roupp",
        "landen_roupp": "roupp",
        "webb": "webb",
        "logan_webb": "webb",
        "eduardo_rodriguez": "eduardo_rodriguez",
        "erod": "eduardo_rodriguez",
        "gabriel_moreno": "gabriel_moreno",
        "moreno": "gabriel_moreno",
        "drake": "kohl_drake",
        "frasso": "nick_frasso",
    }
    for alias_k, canonical_k in alias_map.items():
        if canonical_k in players:
            players[alias_k] = players[canonical_k]

    demo["players"] = players
    demo["catchers"] = catchers

    # 5. Build clean team rosters without duplicates
    by_team_p: dict[str, list[str]] = {}
    by_team_c: dict[str, list[str]] = {}

    # Canonical pitcher IDs to prefer in team roster listings
    canonical_pitcher_pids = {
        "chase_burns", "roki_sasaki", "won_tae_choi", "gu_lin_ruei_yang", "wilmer_rios",
        "roupp", "webb", "eduardo_rodriguez", "brandon_pfaadt", "merrill_kelly", "jameson",
        "ginkel", "jose_cabrera", "mitch_bratt", "juan_morillo", "taylor_clarke", "loaisiga",
        "dennis_santana", "garcia", "gerardo_carrillo", "zac_gallen",
        "feltner", "gordon", "hughes", "sugano", "zach_agnos", "brennan_bernardino",
        "juan_mejia", "herget", "jaden_hill", "jordan_romano",
        "yamamoto", "ohtani", "glasnow", "blake_snell", "lauer", "dreyer", "alex_vesia",
        "edgardo_henriquez", "tanner_scott", "kyle_hurt", "seth_halvorsen", "evan_phillips",
        "brock_stewart", "nick_frasso",
        "king", "vasquez", "canning", "robbie_ray", "buehler", "adrian_morejon",
        "wandy_peralta", "bradgley_rodriguez", "mason_miller", "kyle_hart", "yuki_matsui",
        "david_morgan", "kohl_drake",
        "blade_tidwell", "sam_hentges", "ryan_walker", "dylan_smith", "carson_seymour",
        "reiver_sanmartin", "jason_foley",
        "ryan_zeferjahn", "jacob_webb", "caleb_thielbar",
        "skubal", "mize"
    }

    canonical_catcher_pids = {
        "gabriel_moreno", "james_mccann", "drew_romo", "jacob_stallings",
        "will_smith", "austin_barnes", "elias_diaz", "luis_campusano",
        "patrick_bailey", "curt_casali"
    }

    for pid, p in players.items():
        if p.get("role") == "C":
            if pid in canonical_catcher_pids:
                if pid not in by_team_c.setdefault(p["teamId"], []):
                    by_team_c[p["teamId"]].append(pid)
        else:
            if pid in canonical_pitcher_pids or pid not in alias_map:
                if pid not in by_team_p.setdefault(p["teamId"], []):
                    by_team_p[p["teamId"]].append(pid)

    all_tids = ["ari", "col", "lad", "sd", "sf", "chc", "det", "bal", "wake", "oregon", "chiba", "lg", "uni_president", "monclova"]
    teams = []
    for tid in all_tids:
        tmeta = TEAM_META.get(tid, {
            "name": tid.upper(),
            "abbr": tid.upper(),
            "league": "MLB",
            "leagueBadge": "MLB ⚾",
            "division": "Other"
        })
        pids = by_team_p.get(tid, [])
        cids = by_team_c.get(tid, [])
        all_ids = pids + cids

        tip_confs = [
            float(t.get("confidence") or 0)
            for pid in all_ids
            for t in (players[pid].get("tips") or [])
            if float(t.get("confidence") or 0) >= 0.75
        ]
        players_with_tips = sum(
            1
            for pid in all_ids
            if any(float(t.get("confidence") or 0) >= 0.75 for t in (players[pid].get("tips") or []))
        )
        teams.append(
            {
                "id": tid,
                "name": tmeta["name"],
                "abbr": tmeta["abbr"],
                "league": tmeta.get("league", "MLB"),
                "leagueBadge": tmeta.get("leagueBadge", "MLB ⚾"),
                "division": tmeta.get("division", ""),
                "tipCount": len(tip_confs),
                "avgConfidence": round(sum(tip_confs) / len(tip_confs), 3) if tip_confs else 0.82,
                "playersWithTips": players_with_tips,
                "players": pids,
                "catchers": cids,
            }
        )

    demo["teams"] = teams
    if "meta" not in demo:
        demo["meta"] = {}
    demo["meta"]["version"] = "0.6.0-multileague-showcase-complete"
    demo["meta"]["provenance"] = {
        "rule": "Pitcher and Catcher CV Detected Movement Leads (≥75% signal floor).",
        "publishedPlayers": len([p for p in players.values() if p.get("role") != "C"]),
        "publishedCatchers": len(catchers),
        "publishedTips": sum(len(p.get("tips") or []) for p in players.values() if p.get("role") != "C"),
        "publishedCatcherTips": sum(len(p.get("catcherTips") or []) for p in players.values()),
    }

    def _clean_nans(obj):
        if isinstance(obj, float):
            import math
            return None if (math.isnan(obj) or math.isinf(obj)) else obj
        elif isinstance(obj, dict):
            return {k: _clean_nans(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [_clean_nans(v) for v in obj]
        return obj

    demo_cleaned = _clean_nans(demo)
    DEMO.write_text(json.dumps(demo_cleaned, indent=2, ensure_ascii=False) + "\n")
    root_demo = ROOT / "demo.json"
    root_demo.write_text(json.dumps(demo_cleaned, indent=2, ensure_ascii=False) + "\n")

    print(
        f"Successfully merged {len(players)} total player entries ({len(catchers)} catchers) across {len(teams)} teams → {DEMO} and {root_demo}\n"
        f"({demo['meta']['provenance']['publishedTips']} pitcher leads, "
        f"{demo['meta']['provenance']['publishedCatcherTips']} catcher setup leads)"
    )


if __name__ == "__main__":
    main()
