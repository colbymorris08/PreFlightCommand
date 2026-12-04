#!/usr/bin/env python3
"""
Rescore published pitcher tips under the new product rules:
  - no batter-handedness strata
  - no R3-only strata
  - max 3 strongest / visually obvious tips per pitcher
  - pin Landen Roupp (skip overwrite)

Rewrites runs/*_poc/report.json tips from features.csv, then merge_demo.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cv"))

import pandas as pd

from preflight.context import MAX_PUBLISHED_PITCHER_TIPS, PINNED_PITCHER_NAMES
from preflight.discern import (
    CATCHER_FEATURE_PREFIXES,
    PITCHER_FEATURE_PREFIXES,
    evaluate_situations,
)
from preflight.merge_demo import main as merge_demo_main
from preflight.run_poc import mine_tips
from preflight.thresholds import TIP_CONFIDENCE_FLOOR
from preflight.tip_select import (
    attach_contrast_videos,
    select_pitcher_tips,
    sit_suffix_for_tip,
)

RUNS = ROOT / "runs"

# Media file prefixes that differ from player id slug.
MEDIA_PREFIX = {
    "robbie_ray": "ray",
    "landen_roupp": "roupp",
    "eduardo_rodriguez": "erod",
    "brandon_pfaadt": "pfaadt",
    "merrill_kelly": "kelly",
    "kevin_gausman": "gausman",
    "tanner_gordon": "gordon",
    "logan_webb": "webb",
    "blake_snell": "snell",
    "walker_buehler": "buehler",
    "randy_vasquez": "vasquez",
    "michael_king": "king",
}


def media_prefix_for(run_name: str, pitcher: str) -> str:
    slug = run_name.replace("_poc", "")
    if slug in MEDIA_PREFIX:
        return MEDIA_PREFIX[slug]
    for key, pref in MEDIA_PREFIX.items():
        if key in slug:
            return pref
    # common short names already match file prefixes
    short = slug.split("_")[-1] if "_" in slug else slug
    return short


def rescore_arm(work: Path, *, dry_run: bool = False) -> dict | None:
    feat_path = work / "features.csv"
    report_path = work / "report.json"
    if not feat_path.exists() or not report_path.exists():
        return None
    report = json.loads(report_path.read_text())
    pitcher = report.get("pitcher") or ""
    if pitcher in PINNED_PITCHER_NAMES:
        return {"run": work.name, "pitcher": pitcher, "status": "pinned_skip", "n_tips": len(report.get("tips") or [])}

    df = pd.read_csv(feat_path)
    if "pitch_type" not in df.columns or len(df) < 12:
        return {"run": work.name, "pitcher": pitcher, "status": "insufficient", "n_tips": 0}

    # Ensure context columns exist
    if "runner_bucket" not in df.columns and {"on_1b", "on_2b", "on_3b"} <= set(df.columns):
        from preflight.context import runner_test_bucket

        df["runner_bucket"] = [
            runner_test_bucket(bool(r.on_1b), bool(r.on_2b), bool(r.on_3b)) for r in df.itertuples()
        ]
    if "batter_tag" not in df.columns and "bat_side" in df.columns:
        from preflight.context import batter_side_tag

        df["batter_tag"] = [batter_side_tag(x) for x in df["bat_side"]]

    holdout = float(report.get("holdout_accuracy") or 0.5)
    mined = mine_tips(df, holdout)
    pitcher_cov = evaluate_situations(
        df,
        floor=TIP_CONFIDENCE_FLOOR,
        feature_prefixes=PITCHER_FEATURE_PREFIXES,
        tip_kind="pitcher",
        id_prefix="disc",
    )
    catcher_cov = evaluate_situations(
        df,
        floor=TIP_CONFIDENCE_FLOOR,
        feature_prefixes=CATCHER_FEATURE_PREFIXES,
        tip_kind="catcher",
        id_prefix="catch",
    )
    published = select_pitcher_tips(list(mined) + list(pitcher_cov["tips_ge_floor"]))
    prefix = media_prefix_for(work.name, pitcher)
    published = [
        attach_contrast_videos(t, prefix=prefix, sit_suffix=sit_suffix_for_tip(t)) for t in published
    ]

    report["tips"] = published
    report["exploratory_tips"] = mined[:12]
    report["situation_coverage"] = {
        "arsenal": pitcher_cov["arsenal"],
        "arsenal_n": pitcher_cov["arsenal_n"],
        "tip_floor": pitcher_cov["tip_floor"],
        "n_tips_ge_floor": len(published),
        "best_situation": pitcher_cov["best_situation"],
        "situations": pitcher_cov["situations"],
    }
    report["catcherTips"] = catcher_cov["tips_ge_floor"]
    report["catcher_coverage"] = {
        "arsenal": catcher_cov["arsenal"],
        "arsenal_n": catcher_cov["arsenal_n"],
        "tip_floor": catcher_cov["tip_floor"],
        "n_tips_ge_floor": catcher_cov["n_tips_ge_floor"],
        "best_situation": catcher_cov["best_situation"],
        "situations": catcher_cov["situations"],
    }
    report["discernable_summary"] = {
        s["id"]: {
            "label": s["label"],
            "coverage": s["coverage"],
            "discernable_types": s["discernable_types"],
            "n": s["n"],
        }
        for s in pitcher_cov["situations"]
    }
    report["tip_rules"] = {
        "max_tips": MAX_PUBLISHED_PITCHER_TIPS,
        "no_handedness": True,
        "no_r3_only": True,
        "prefer_visual_contrast": True,
    }

    if not dry_run:
        report_path.write_text(json.dumps(report, indent=2) + "\n")

    return {
        "run": work.name,
        "pitcher": pitcher,
        "status": "updated",
        "n_tips": len(published),
        "tips": [
            {
                "rank": t.get("rank"),
                "confidence": t.get("confidence"),
                "predicts": t.get("predicts"),
                "feature": t.get("feature"),
                "title": t.get("title"),
                "videoA": t.get("videoA"),
                "videoB": t.get("videoB"),
                "situation": t.get("situationLabel") or t.get("stratum"),
            }
            for t in published
        ],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", action="append", default=[], help="Substring filter on run dir name")
    ap.add_argument("--skip-merge", action="store_true")
    args = ap.parse_args()

    results = []
    for report_path in sorted(RUNS.glob("*_poc/report.json")):
        if "catcher_" in report_path.parent.name:
            continue
        if args.only and not any(s in report_path.parent.name for s in args.only):
            continue
        info = rescore_arm(report_path.parent, dry_run=args.dry_run)
        if info:
            results.append(info)
            print(f"{info['status']:12s} {info['run']:40s} tips={info['n_tips']}  {info.get('pitcher','')}")

    updated = [r for r in results if r["status"] == "updated"]
    pinned = [r for r in results if r["status"] == "pinned_skip"]
    print(f"\nUpdated {len(updated)} pitchers; pinned/skipped {len(pinned)}; total scanned {len(results)}")

    # Highlight Ray
    for r in results:
        if "robbie_ray" in r["run"]:
            print("\n=== Robbie Ray tips ===")
            for t in r.get("tips") or []:
                print(json.dumps(t, indent=2))

    out = RUNS / "pitcher_tip_rework_summary.json"
    if not args.dry_run:
        out.write_text(json.dumps({"updated": len(updated), "pinned": pinned, "results": results}, indent=2) + "\n")
        if not args.skip_merge:
            print("\nMerging demo.json …")
            merge_demo_main()
            # Mirror root demo.json
            src = ROOT / "data" / "demo.json"
            dst = ROOT / "demo.json"
            if src.exists():
                dst.write_text(src.read_text())
            print("merge_demo done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
