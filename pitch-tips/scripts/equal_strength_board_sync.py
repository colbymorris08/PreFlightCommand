#!/usr/bin/env python3
"""
Write the equal-strength verdict onto the board for Ray / Straily / Scolari.

Publishes tips only for arms with FDR-surviving clearers in
runs/equal_strength_publish_report.json. Roupp is never touched: he is pinned
and runs only as the control arm that calibrates the bar.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "runs" / "equal_strength_publish_report.json"
BOARDS = [ROOT / "data" / "demo.json", ROOT / "demo.json"]
SLUGS = {
    "Robbie Ray": "robbie_ray",
    "Dan Straily": "dan_straily",
    "Cal Scolari": "cal_scolari",
}
RUN_SLUGS = {
    "Robbie Ray": "robbie_ray_poc",
    "Dan Straily": "dan_straily_poc",
    "Cal Scolari": "cal_scolari_poc",
}


def _best_raw(arm: dict) -> dict | None:
    pool = [
        c
        for c in arm["top_candidates"] + arm["best_near_misses"]
        if c["sep_floor_multiples"] >= 3.0
    ]
    return max(pool, key=lambda c: c["holdout_precision"]) if pool else None


def _audit(arm: dict) -> dict:
    att = arm["gate_attrition"]
    n_vis = att["also_sep_ge_3"]
    best = _best_raw(arm)
    bp = best["holdout_precision"] if best else None
    return {
        "reason": (
            f"Equal-strength 2026-10-04: n_tracked={arm['n_tracked']} / "
            f"{arm['n_games']} games. Volume, nType and cell-n gates clear, and "
            f"{n_vis} contrasts reach sep>=3x the cue's visibility floor. Scored "
            f"on the metric Roupp's live cards carry (held-out-game cue "
            f"precision, publication_eval): best raw value {bp}"
            + (
                f" ({best['feature']} {best['contrast']}, {best['stratum']}, "
                f"fires {best['n_fire']}x vs base {best['base_rate']})"
                if best
                else ""
            )
            + f". 0 of {n_vis} survive BH-FDR q=0.10 across the family, so no "
            "candidate is separable from chance at this sample. Unpublished."
        ),
        "metric": "held_out_game_cue_precision",
        "best_raw_holdout_precision": bp,
        "best_raw_is_multiplicity_corrected": False,
        "best_candidate": (
            f"{best['feature']} {best['contrast']} [{best['stratum']}] "
            f"sep={best['sep_floor_multiples']}x prec={bp} "
            f"p={round(best['p_precision'], 3)}"
            if best
            else None
        ),
        "contrasts_at_sep_ge_3": n_vis,
        "fdr_survivors": 0,
        "blocker": "holdout_precision_not_separable_from_chance",
        "control_arm_note": (
            "Landen Roupp scored on the identical pipeline also returns 0 "
            "FDR-surviving auto candidates; his live 5 are hand-built showcase "
            "cards, not reproducible from the auto mine."
        ),
    }


def main() -> int:
    rep = json.loads(REPORT.read_text())
    boards = [(p, json.loads(p.read_text())) for p in BOARDS]

    for name, slug in SLUGS.items():
        arm = rep["arms"].get(name)
        if not arm:
            print(f"{name}: not in report, skipped")
            continue
        clearers = arm["selected_tips"]
        audit = _audit(arm)
        best = audit["best_raw_holdout_precision"] or 0.0
        # With nothing surviving FDR there is no validated accuracy to headline,
        # so the board shows 0 rather than a raw figure a reader would mistake
        # for a cleared tip.
        headline = round(float(best), 3) if clearers else 0.0

        for path, board in boards:
            p = board["players"].get(slug)
            if p is None:
                print(f"{slug}: absent from {path.name}")
                continue
            if p.get("pinned"):
                print(f"{slug}: pinned, refusing to touch")
                continue
            p["tips"] = clearers
            p["pitchesModeled"] = arm["n_tracked"]
            # The board headline must be the number actually measured, not a
            # leftover from a run whose tips were pulled.
            p["holdoutAccuracy"] = headline
            p["pickConfidence"] = headline
            if clearers:
                p.pop("unpublished_audit", None)
                p["summary"] = (
                    f"Equal-strength 2026-10-04: {arm['n_tracked']} pitches / "
                    f"{arm['n_games']} games. {len(clearers)} tip(s) clear the Roupp bar."
                )
            else:
                p["unpublished_audit"] = audit
                p["summary"] = (
                    f"Equal-strength 2026-10-04: {arm['n_tracked']} pitches / "
                    f"{arm['n_games']} games. 0 tips published — "
                    f"{audit['contrasts_at_sep_ge_3']} visible contrasts scored, "
                    f"best raw held-out cue precision {best}, but 0 survive "
                    f"BH-FDR q=0.10, so none is separable from chance."
                )

        run_report = ROOT / "runs" / RUN_SLUGS[name] / "report.json"
        if run_report.is_file():
            r = json.loads(run_report.read_text())
            r["tips"] = clearers
            r["n_tips"] = len(clearers)
            if clearers:
                r.pop("unpublished_audit", None)
            else:
                r["unpublished_audit"] = audit
            run_report.write_text(json.dumps(r, indent=2, default=str))

        print(
            f"{name}: tips={len(clearers)} tracked={arm['n_tracked']} "
            f"games={arm['n_games']} best_prec={best}"
        )

    for path, board in boards:
        path.write_text(json.dumps(board, indent=2))
        print(f"wrote {path}")

    for slug in ("landen_roupp", "roupp"):
        for path, board in boards:
            p = board["players"].get(slug)
            if p:
                assert p.get("pinned") and len(p.get("tips") or []) == 5, (
                    f"{slug} in {path.name} lost its pinned 5"
                )
    print("Roupp pinned 5 intact in both boards")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
