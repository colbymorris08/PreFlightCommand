#!/usr/bin/env python3
"""
Mine Ray / Straily / Scolari tips against the Roupp bar, using the same metric
the live Roupp tips carry.

Roupp's published cards report `confidence` / `precision` as the held-out
"when this fires, how often is it right" number from publication_eval -- not a
balanced two-class accuracy. runs/equal_strength_bar_report.json scored the
other arms on a median-threshold balanced accuracy, which Roupp himself fails
(0 of 4 candidates clear), so that report cannot say whether anyone reaches
Roupp strength.

This scores every cue x contrast (pairs and one-vs-rest, matching Roupp's
"CU vs SI/CH" style cards) inside a single delivery stratum, fits the threshold
on discovery games, and reads precision on disjoint holdout games. Roupp runs as
the control arm so the bar is calibrated, not asserted.

Writes runs/equal_strength_publish_report.json. Publishing is a separate step.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cv"))

from preflight import publication_eval, spot_diff  # noqa: E402
from preflight.tip_select import visual_bonus  # noqa: E402

MIN_NTYPE = 25
MIN_CELL_N = 60
MIN_SEP_FLOOR = 3.0
MIN_HOLDOUT_PRECISION = 0.75
# A rule that fires twice in the holdout is not a rule. Roupp's thinnest live
# card sits on nType=56, so require the holdout to actually exercise the cue.
MIN_N_FIRE = 12
MIN_TRACKED_MLB = 150
MIN_TRACKED_COLLEGE = 120
MIN_GAMES_COLLEGE = 4
MAX_TIPS = 3

ARMS = {
    "Robbie Ray": ROOT / "runs" / "robbie_ray_poc",
    "Dan Straily": ROOT / "runs" / "dan_straily_poc",
    "Cal Scolari": ROOT / "runs" / "cal_scolari_poc",
    "Landen Roupp": ROOT / "runs" / "landen_roupp_poc",
}


def _strata(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    s = spot_diff._delivery_series(df)
    out = {}
    for kind in sorted(set(s.unique())):
        sub = df[s == kind].copy()
        if len(sub) >= MIN_CELL_N:
            out[kind] = sub
    return out


def _candidates(name: str, df: pd.DataFrame, stratum: str) -> list[dict]:
    types = [
        t
        for t, c in df["pitch_type"].value_counts().items()
        if isinstance(t, str) and c >= MIN_NTYPE
    ]
    if len(types) < 2:
        return []
    disc, hold = spot_diff.split_by_game(df)
    if disc.empty or hold.empty:
        return []

    rows = []
    for col, cue in spot_diff.CUES.items():
        if col not in df.columns or cue.visible_delta is None:
            continue
        for a, b, kind in spot_diff._contrasts(df, types):
            va, vb = spot_diff._groups(df, col, a, b)
            if len(va) < MIN_NTYPE or len(vb) < MIN_NTYPE:
                continue
            cell_n = len(va) + len(vb)
            delta = float(np.mean(va) - np.mean(vb))
            sep = abs(delta) / cue.visible_delta
            if cell_n < MIN_CELL_N:
                continue
            try:
                r = publication_eval.evaluate(disc, hold, col, a, b)
            except Exception:
                r = None
            if not r or "too_few" in r or not np.isfinite(r.get("precision", np.nan)):
                continue
            prec = float(r["precision"])
            base = float(r["base_rate"])
            clears = (
                len(va) >= MIN_NTYPE
                and len(vb) >= MIN_NTYPE
                and cell_n >= MIN_CELL_N
                and sep >= MIN_SEP_FLOOR
                and prec >= MIN_HOLDOUT_PRECISION
                and int(r["n_fire"]) >= MIN_N_FIRE
                and prec > base
            )
            rows.append(
                {
                    "pitcher": name,
                    "stratum": stratum,
                    "feature": col,
                    "cue": cue.label,
                    "unit": cue.unit,
                    "contrast": f"{a} vs {b}",
                    "contrast_kind": kind,
                    "predicts": a,
                    "nType": int(len(va)),
                    "n_other": int(len(vb)),
                    "cell_n": int(cell_n),
                    "delta": round(delta, 5),
                    "visibility_floor": cue.visible_delta,
                    "sep_floor_multiples": round(sep, 2),
                    "holdout_precision": round(prec, 3),
                    "base_rate": round(base, 3),
                    "lift": round(prec - base, 3),
                    "n_fire": int(r["n_fire"]),
                    "n_holdout": int(r["n_hold"]),
                    "youden_j": round(float(r["youden_j"]), 3),
                    "lr_pos": (
                        round(float(r["lr_pos"]), 2) if np.isfinite(r["lr_pos"]) else None
                    ),
                    "g_holdout": round(float(r["g_hold"]), 3),
                    "direction_high": cue.high,
                    "direction_low": cue.low,
                    "clears_quantitative_bar": bool(clears),
                    "visual_qa": "pending",
                }
            )
    return rows


def _fdr(cands: list[dict], q: float = 0.10) -> None:
    """One-sided binomial p per cell vs its own base rate, then BH at q."""
    for c in cands:
        tp = int(round(c["holdout_precision"] * c["n_fire"]))
        base = min(max(c["base_rate"], 1e-6), 1 - 1e-6)
        c["p_precision"] = float(
            stats.binomtest(tp, c["n_fire"], base, alternative="greater").pvalue
        )
    ordered = sorted(cands, key=lambda c: c["p_precision"])
    m = len(ordered)
    cutoff = 0.0
    for i, c in enumerate(ordered, 1):
        if c["p_precision"] <= i / m * q:
            cutoff = c["p_precision"]
    for c in cands:
        c["fdr_survivor"] = bool(m and c["p_precision"] <= cutoff)


def _rank(c: dict) -> tuple:
    return (
        visual_bonus({"feature": c["feature"]}),
        c["holdout_precision"],
        c["lift"],
        c["sep_floor_multiples"],
        c["nType"],
    )


def _polarity_conflict(chosen: list[dict], cand: dict) -> bool:
    """Reject a tip that reverses an already-published feature direction for a type."""
    for c in chosen:
        if c["feature"] != cand["feature"]:
            continue
        shared = {c["predicts"], cand["predicts"]}
        if len(shared) == 1 and np.sign(c["delta"]) != np.sign(cand["delta"]):
            return True
    return False


def _select(cands: list[dict]) -> list[dict]:
    clears = sorted(
        [c for c in cands if c["clears_quantitative_bar"]], key=_rank, reverse=True
    )
    out: list[dict] = []
    seen_pairs: set[frozenset] = set()
    for c in clears:
        a, b = c["contrast"].split(" vs ")
        key = frozenset((a, b))
        if key in seen_pairs or _polarity_conflict(out, c):
            continue
        seen_pairs.add(key)
        c = dict(c)
        c["rank"] = len(out) + 1
        out.append(c)
        if len(out) >= MAX_TIPS:
            break
    return out


def evaluate_arm(name: str, work: Path) -> dict:
    df = spot_diff.load_pitcher(work)
    n_tracked = int(len(df))
    n_games = int(df["game_pk"].nunique()) if "game_pk" in df.columns else 0
    college = name == "Cal Scolari"
    vol_ok = (
        (n_tracked >= MIN_TRACKED_COLLEGE and n_games >= MIN_GAMES_COLLEGE)
        if college
        else n_tracked >= MIN_TRACKED_MLB
    )

    cands: list[dict] = []
    strata_seen = {}
    for stratum, sub in _strata(df).items():
        strata_seen[stratum] = int(len(sub))
        cands += _candidates(name, sub, stratum)

    visible = [c for c in cands if c["sep_floor_multiples"] >= MIN_SEP_FLOOR]
    # Hundreds of cue x contrast cells are scored per arm, so a handful landing
    # above 0.75 is what chance alone produces. Each surviving cell gets a
    # one-sided binomial test against its own base rate, then BH-FDR across the
    # visible family -- the same discipline spot_diff applies to differences.
    _fdr(visible)
    for c in cands:
        if c.get("fdr_survivor") is None:
            c["fdr_survivor"] = False
        c["clears_quantitative_bar"] = bool(
            c["clears_quantitative_bar"] and c["fdr_survivor"]
        )
    selected = _select(cands)
    precise = [c for c in cands if c["holdout_precision"] >= MIN_HOLDOUT_PRECISION]
    # Which gate is actually binding: count survivors one gate at a time so the
    # blocker is a number, not an impression.
    attrition = {
        "scored_nType_and_cell_ok": len(cands),
        "also_sep_ge_3": len(visible),
        "also_holdout_precision_ge_0.75": len(
            [c for c in visible if c["holdout_precision"] >= MIN_HOLDOUT_PRECISION]
        ),
        "also_fires_ge_min": len(
            [
                c
                for c in visible
                if c["holdout_precision"] >= MIN_HOLDOUT_PRECISION
                and c["n_fire"] >= MIN_N_FIRE
            ]
        ),
        "also_beats_base_rate": sum(1 for c in cands if c["clears_quantitative_bar"]),
        "best_holdout_precision_any_sep": max(
            (c["holdout_precision"] for c in cands), default=None
        ),
        "best_holdout_precision_at_sep_ge_3": max(
            (c["holdout_precision"] for c in visible), default=None
        ),
        "n_precise_but_not_visible": len(precise) - len(
            [c for c in visible if c["holdout_precision"] >= MIN_HOLDOUT_PRECISION]
        ),
    }
    return {
        "pitcher": name,
        "work": str(work),
        "n_tracked": n_tracked,
        "n_games": n_games,
        "volume_ok": vol_ok,
        "strata": strata_seen,
        "n_candidates_scored": len(cands),
        "n_candidates_sep_ge_3": len(visible),
        "n_clear_bar": sum(1 for c in cands if c["clears_quantitative_bar"]),
        "gate_attrition": attrition,
        "selected_tips": selected,
        "top_candidates": sorted(visible, key=_rank, reverse=True)[:15],
        "best_near_misses": sorted(
            [c for c in cands if not c["clears_quantitative_bar"]],
            key=lambda c: c["holdout_precision"],
            reverse=True,
        )[:8],
    }


def main() -> int:
    report = {
        "bar": {
            "metric": "held-out-game cue precision (publication_eval), Roupp-equivalent",
            "min_nType": MIN_NTYPE,
            "min_cell_n": MIN_CELL_N,
            "min_sep_floor": MIN_SEP_FLOOR,
            "min_holdout_precision": MIN_HOLDOUT_PRECISION,
            "min_n_fire": MIN_N_FIRE,
            "max_tips": MAX_TIPS,
        },
        "arms": {},
    }
    for name, work in ARMS.items():
        if not (work / "features.csv").is_file():
            print(f"{name}: no features.csv at {work}", flush=True)
            continue
        a = evaluate_arm(name, work)
        report["arms"][name] = a
        print(
            f"\n{name}: tracked={a['n_tracked']} games={a['n_games']} "
            f"vol_ok={a['volume_ok']} scored={a['n_candidates_scored']} "
            f"clear={a['n_clear_bar']} selected={len(a['selected_tips'])}",
            flush=True,
        )
        for c in a["selected_tips"] or a["top_candidates"][:5]:
            mark = "PASS" if c["clears_quantitative_bar"] else "   ."
            print(
                f"  {mark} [{c['stratum']}] {c['feature']} {c['contrast']} "
                f"nType={c['nType']} cell={c['cell_n']} sep={c['sep_floor_multiples']}x "
                f"prec={c['holdout_precision']} base={c['base_rate']} fire={c['n_fire']}",
                flush=True,
            )

    out = ROOT / "runs" / "equal_strength_publish_report.json"
    out.write_text(json.dumps(report, indent=2))
    print(f"\nWrote {out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
