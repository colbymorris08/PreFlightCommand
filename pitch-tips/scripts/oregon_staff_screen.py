#!/usr/bin/env python3
"""Screen Oregon 2026 staff (ex-Scolari) for huge eye-visible tells.

Pulls modest Synergy samples, builds primitives + spot_diff distribution, ranks
by max glove/set separation (FDR is NOT the gate). Expands the winner.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CV = ROOT / "cv"
OUT = ROOT / "runs" / "oregon_staff_screen"
PYTHON = sys.executable
ENV = {
    **os.environ,
    "PYTHONPATH": str(CV),
    "MPLCONFIGDIR": "/tmp/mpl",
    "PYTHONUNBUFFERED": "1",
}

# High-usage Oregon arms from Synergy + goducks roster (skip Scolari).
SCREEN_ARMS = [
    ("Will Sanford", "will_sanford"),
    ("Miles Gosztola", "miles_gosztola"),
    ("Collin Clarke", "collin_clarke"),
    ("Ryan Featherston", "ryan_featherston"),
]

SCREEN_CLIPS = 56
EXPAND_CLIPS = 320
EYE_FEATURES = (
    "glove_height_at_set",
    "glove_height_at_lift",
    "glove_rise_set_to_lift",
    "glove_flare_at_lift",
    "glove_flare_at_set",
    "glove_vs_belt_mean",
    "glove_vs_belt_at_set",
    "knee_flex_at_set",
    "hand_gap_at_set",
    "stance_width_at_set",
    "forearm_visible_at_set",
    "glove_drift_set_to_lift",
    "glove_height_above_elbow_at_lift",
)


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def work_dir(slug: str) -> Path:
    return ROOT / "runs" / f"{slug}_poc"


def purge(work: Path) -> None:
    sys.path.insert(0, str(CV))
    from preflight.clip_release import archive_then_purge_tracked_clips

    arch = archive_then_purge_tracked_clips(work, keep_per_arm=0, require_upload=True)
    log(
        f"archive {work.name}: ok={arch.get('ok')} tag={arch.get('tag')} "
        f"purged={arch.get('purged', 0)} url={arch.get('url') or arch.get('error')}"
    )


def run_college(name: str, work: Path, max_clips: int) -> int:
    log(f"Synergy: {name} max_clips={max_clips} → {work.name}")
    work.mkdir(parents=True, exist_ok=True)
    cmd = [
        PYTHON,
        "-u",
        "-m",
        "preflight.run_college_synergy",
        "--school",
        "Oregon Ducks",
        "--pitcher",
        name,
        "--work",
        str(work),
        "--max-clips",
        str(max_clips),
        "--season-years",
        "2025",
        "2026",
    ]
    return subprocess.call(cmd, cwd=str(CV), env=ENV)


def rebuild(work: Path) -> None:
    log(f"primitives+spot_diff: {work.name}")
    subprocess.call(
        [PYTHON, "-u", "-m", "preflight.primitives", "--run-dir", str(work)],
        cwd=str(CV),
        env=ENV,
    )
    subprocess.call(
        [
            PYTHON,
            "-u",
            "-m",
            "preflight.spot_diff",
            "--allow-unready",
            "--run-dir",
            str(work),
        ],
        cwd=str(CV),
        env=ENV,
    )


def score_arm(name: str, work: Path, *, min_ntype: int = 8, min_cell: int = 20) -> list[dict]:
    """Relaxed pool score for screening (full floors applied later on expand)."""
    sys.path.insert(0, str(CV))
    from preflight import publication_eval, spot_diff
    from preflight.tip_select import visual_bonus

    try:
        df = spot_diff.load_pitcher(work)
    except Exception as exc:  # noqa: BLE001
        log(f"load failed {name}: {exc}")
        return []
    s = spot_diff._delivery_series(df)
    rows: list[dict] = []
    for kind in sorted(set(s.unique())):
        frame = df[s == kind].copy()
        if len(frame) < min_cell:
            continue
        types = [
            t
            for t, c in frame["pitch_type"].value_counts().items()
            if isinstance(t, str) and c >= min_ntype
        ]
        if len(types) < 2:
            continue
        disc, hold = spot_diff.split_by_game(frame)
        for col, cue in spot_diff.CUES.items():
            if col not in frame.columns or cue.visible_delta is None:
                continue
            if col not in EYE_FEATURES and visual_bonus({"feature": col}) <= 0:
                continue
            for a, b, ckind in spot_diff._contrasts(frame, types):
                va, vb = spot_diff._groups(frame, col, a, b)
                if len(va) < min_ntype or len(vb) < min_ntype:
                    continue
                cell_n = len(va) + len(vb)
                if cell_n < min_cell:
                    continue
                delta = float(np.mean(va) - np.mean(vb))
                sep = abs(delta) / cue.visible_delta
                prec = base = lift = n_fire = None
                if not disc.empty and not hold.empty:
                    try:
                        r = publication_eval.evaluate(disc, hold, col, a, b)
                        if r and "too_few" not in r and np.isfinite(r.get("precision", np.nan)):
                            prec = float(r["precision"])
                            base = float(r["base_rate"])
                            lift = prec - base
                            n_fire = int(r["n_fire"])
                    except Exception:  # noqa: BLE001
                        pass
                rows.append(
                    {
                        "pitcher": name,
                        "stratum": kind,
                        "feature": col,
                        "cue": cue.label,
                        "contrast": f"{a} vs {b}",
                        "nType": int(len(va)),
                        "n_other": int(len(vb)),
                        "cell_n": int(cell_n),
                        "delta": round(delta, 5),
                        "sep_floor_multiples": round(sep, 2),
                        "holdout_precision": None if prec is None else round(prec, 3),
                        "base_rate": None if base is None else round(base, 3),
                        "lift": None if lift is None else round(lift, 3),
                        "n_fire": n_fire,
                        "n_tracked": int(len(df)),
                        "visual_bonus": visual_bonus({"feature": col}),
                    }
                )
    # Also harvest spot_diff distribution if present (discovery-side sep).
    spot = work / "spot_diff.json"
    if spot.is_file():
        doc = json.loads(spot.read_text())
        for entry in doc.get("distribution") or []:
            col = entry.get("col")
            if col not in EYE_FEATURES:
                continue
            rows.append(
                {
                    "pitcher": name,
                    "stratum": entry.get("delivery"),
                    "feature": col,
                    "cue": entry.get("cue"),
                    "contrast": entry.get("contrast"),
                    "nType": entry.get("n_a"),
                    "n_other": entry.get("n_b"),
                    "cell_n": entry.get("n_discovery"),
                    "delta": entry.get("delta"),
                    "sep_floor_multiples": entry.get("floor_multiples"),
                    "holdout_precision": None,
                    "base_rate": None,
                    "lift": None,
                    "n_fire": None,
                    "n_tracked": doc.get("n_pitches"),
                    "visual_bonus": 1,
                    "source": "spot_diff.distribution",
                    "failed_at": entry.get("failed_at"),
                    "g_discovery": entry.get("g_discovery"),
                }
            )
    return rows


def rank_summary(pool: dict[str, list[dict]]) -> list[dict]:
    summary = []
    for name, rows in pool.items():
        eye = [
            r
            for r in rows
            if (r.get("sep_floor_multiples") or 0) >= 1.5
            and (r.get("visual_bonus") or 0) > 0
            and (r.get("feature") in EYE_FEATURES or True)
        ]
        eye.sort(key=lambda r: float(r.get("sep_floor_multiples") or 0), reverse=True)
        best = eye[0] if eye else None
        summary.append(
            {
                "pitcher": name,
                "n_scored": len(rows),
                "n_huge": sum(1 for r in eye if float(r.get("sep_floor_multiples") or 0) >= 3.0),
                "best_sep": None if not best else best.get("sep_floor_multiples"),
                "best": best,
                "top5": eye[:5],
            }
        )
    summary.sort(key=lambda s: float(s.get("best_sep") or 0), reverse=True)
    return summary


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    log_path = OUT / "screen.log"
    # tee-ish
    class Tee:
        def write(self, s):  # noqa: ANN001
            sys.__stdout__.write(s)
            with log_path.open("a", encoding="utf-8") as f:
                f.write(s)

        def flush(self) -> None:
            sys.__stdout__.flush()

    sys.stdout = Tee()  # type: ignore[assignment]
    log("Oregon staff screen start")
    pool: dict[str, list[dict]] = {}
    reports: dict[str, dict] = {}

    for name, slug in SCREEN_ARMS:
        work = work_dir(slug)
        rc = run_college(name, work, SCREEN_CLIPS)
        reports[name] = {"rc": rc}
        if (work / "report.json").is_file():
            reports[name]["report"] = json.loads((work / "report.json").read_text())
        if not (work / "features.csv").is_file():
            log(f"SKIP score {name}: no features")
            pool[name] = []
            continue
        rebuild(work)
        rows = score_arm(name, work)
        pool[name] = rows
        log(f"{name}: {len(rows)} scored cells; best_sep="
            f"{max((r.get('sep_floor_multiples') or 0) for r in rows) if rows else 0}")
        purge(work)

    summary = rank_summary(pool)
    (OUT / "screen_pool.json").write_text(json.dumps(pool, indent=2))
    (OUT / "screen_rank.json").write_text(json.dumps(summary, indent=2))
    (OUT / "screen_reports.json").write_text(json.dumps(reports, indent=2, default=str))

    log("=== RANK ===")
    for s in summary:
        b = s.get("best") or {}
        log(
            f"  {s['pitcher']}: best_sep={s.get('best_sep')} n_huge>={3}={s.get('n_huge')} "
            f"| {b.get('feature')} {b.get('contrast')} cell={b.get('cell_n')}"
        )

    if not summary or not summary[0].get("best_sep"):
        log("No candidate cleared screen bar")
        return 1

    winner = summary[0]["pitcher"]
    slug = next(s for n, s in SCREEN_ARMS if n == winner)
    work = work_dir(slug)
    log(f"WINNER={winner} expanding to {EXPAND_CLIPS}")
    (OUT / "winner.json").write_text(
        json.dumps({"pitcher": winner, "slug": slug, "screen": summary[0]}, indent=2)
    )
    rc = run_college(winner, work, EXPAND_CLIPS)
    rebuild(work)
    full = score_arm(winner, work, min_ntype=15, min_cell=40)
    (OUT / "winner_pool.json").write_text(json.dumps(full, indent=2))
    readable = [
        r
        for r in full
        if float(r.get("sep_floor_multiples") or 0) >= 1.5
        and (r.get("visual_bonus") or 0) > 0
        and (r.get("lift") is None or r.get("lift", 0) >= -0.02)
    ]
    readable.sort(
        key=lambda r: (
            float(r.get("sep_floor_multiples") or 0),
            float(r.get("holdout_precision") or 0),
            float(r.get("cell_n") or 0),
        ),
        reverse=True,
    )
    (OUT / "winner_readable.json").write_text(json.dumps(readable[:40], indent=2))
    log(f"Winner readable top: {len(readable)}")
    for r in readable[:12]:
        log(
            f"  sep={r.get('sep_floor_multiples')} {r.get('feature')} {r.get('contrast')} "
            f"n={r.get('cell_n')} prec={r.get('holdout_precision')} lift={r.get('lift')}"
        )
    # Keep clips for visual QA on winner
    log(f"done winner work={work} rc={rc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
