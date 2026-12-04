#!/usr/bin/env python3
"""Dump the full scored cue x contrast pool for one arm, no sep>=3 prefilter.

Used to fill Straily tips 4-5 under the Roupp visual bar (readable separation +
holdout not worse than base), since equal_strength_publish.py only persists the
sep>=3 slice.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cv"))

from preflight import publication_eval, spot_diff  # noqa: E402
from preflight.tip_select import visual_bonus  # noqa: E402

MIN_NTYPE = 25
MIN_CELL_N = 60

ARMS = {
    "Dan Straily": ROOT / "runs" / "dan_straily_poc",
    "Cal Scolari": ROOT / "runs" / "cal_scolari_poc",
}


def score(name: str, work: Path) -> list[dict]:
    df = spot_diff.load_pitcher(work)
    s = spot_diff._delivery_series(df)
    strata = {}
    for kind in sorted(set(s.unique())):
        sub = df[s == kind].copy()
        if len(sub) >= MIN_CELL_N:
            strata[kind] = sub

    rows = []
    for stratum, frame in strata.items():
        types = [
            t
            for t, c in frame["pitch_type"].value_counts().items()
            if isinstance(t, str) and c >= MIN_NTYPE
        ]
        if len(types) < 2:
            continue
        disc, hold = spot_diff.split_by_game(frame)
        if disc.empty or hold.empty:
            continue
        for col, cue in spot_diff.CUES.items():
            if col not in frame.columns or cue.visible_delta is None:
                continue
            for a, b, kind in spot_diff._contrasts(frame, types):
                va, vb = spot_diff._groups(frame, col, a, b)
                if len(va) < MIN_NTYPE or len(vb) < MIN_NTYPE:
                    continue
                cell_n = len(va) + len(vb)
                if cell_n < MIN_CELL_N:
                    continue
                delta = float(np.mean(va) - np.mean(vb))
                sep = abs(delta) / cue.visible_delta
                try:
                    r = publication_eval.evaluate(disc, hold, col, a, b)
                except Exception:
                    r = None
                if not r or "too_few" in r or not np.isfinite(r.get("precision", np.nan)):
                    continue
                prec = float(r["precision"])
                base = float(r["base_rate"])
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
                            round(float(r["lr_pos"]), 2)
                            if np.isfinite(r["lr_pos"])
                            else None
                        ),
                        "g_holdout": round(float(r["g_hold"]), 3),
                        "direction_high": cue.high,
                        "direction_low": cue.low,
                        "visual_bonus": visual_bonus({"feature": col}),
                    }
                )
    return rows


def main() -> int:
    out = {}
    for name, work in ARMS.items():
        rows = score(name, work)
        out[name] = rows
        print(f"\n=== {name}: {len(rows)} scored cells ===", flush=True)
        readable = [
            c
            for c in rows
            if c["sep_floor_multiples"] >= 1.25
            and c["lift"] >= 0.0
            and c["visual_bonus"] > 0
            and c["n_fire"] >= 10
        ]
        readable.sort(
            key=lambda c: (c["holdout_precision"], c["lift"], c["sep_floor_multiples"]),
            reverse=True,
        )
        print(f"readable+lift>=0+glove/posture+fire>=10: {len(readable)}")
        for c in readable[:40]:
            print(
                f"  [{c['stratum']:8s}] {c['feature']:32s} {c['contrast']:10s} "
                f"nType={c['nType']:3d} cell={c['cell_n']:3d} sep={c['sep_floor_multiples']:5.2f}x "
                f"prec={c['holdout_precision']:.3f} base={c['base_rate']:.3f} "
                f"lift={c['lift']:+.3f} fire={c['n_fire']:3d} J={c['youden_j']:+.3f} d={c['delta']:+.4f}"
            )

    dest = ROOT / "runs" / "straily_scolari_full_pool.json"
    dest.write_text(json.dumps(out, indent=2))
    print(f"\nWrote {dest}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
