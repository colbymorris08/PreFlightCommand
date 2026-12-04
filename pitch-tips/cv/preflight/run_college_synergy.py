"""
College Synergy → Preflight tip mining.

Reuses track_pitcher + discern on Synergy CF clips (often better pre-set lead-in
than Savant — helpful for PitchCom / coming-set features).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))

from preflight.context import (  # noqa: E402
    batter_side_tag,
    context_tags,
    delivery_from_runners,
    runner_state,
    runner_test_bucket,
)
from preflight.discern import (  # noqa: E402
    PITCHER_FEATURE_PREFIXES,
    evaluate_situations,
)
from preflight.run_poc import _feature_vector, mine_tips  # noqa: E402
from preflight.synergy_ingest import SynergyClipMeta, collect_clips_for_job  # noqa: E402
from preflight.thresholds import TIP_CONFIDENCE_FLOOR, confidence_tier  # noqa: E402
from preflight.track_pitcher import MAX_TRACK_FRAMES, track_clip  # noqa: E402
from preflight.window import actionable_window  # noqa: E402

# Tip mining needs enough typed tracks across ≥2 pitch kinds.
MIN_TRACKED_FOR_TIPS = 12
MAX_OVERSAMPLE_ROUNDS = 2


def _synergy_game_pk(meta: SynergyClipMeta) -> int:
    """Stable game key for holdout — prefer Synergy game id over per-clip hash."""
    raw = meta.raw or {}
    game = raw.get("game") if isinstance(raw, dict) else None
    if not isinstance(game, dict):
        # download_event_clip nests game under raw.raw in some paths
        nested = raw.get("raw") if isinstance(raw, dict) else None
        if isinstance(nested, dict):
            game = nested.get("game")
    gid = None
    if isinstance(game, dict):
        gid = game.get("id") or game.get("gameId") or game.get("_id")
    if gid:
        # Keep numeric-ish ids; otherwise hash the string stably.
        try:
            return int(str(gid)[-9:]) if str(gid).isdigit() else abs(hash(str(gid))) % (10**9)
        except Exception:  # noqa: BLE001
            return abs(hash(str(gid))) % (10**9)
    return abs(hash(meta.asset_id or meta.clip_id)) % (10**9)


def _row_from_clip(meta: SynergyClipMeta, feats: dict[str, Any], pitcher: str) -> dict[str, Any]:
    on1, on2, on3 = meta.on_1b, meta.on_2b, meta.on_3b
    delivery = delivery_from_runners(on1, on2, on3)
    bat = batter_side_tag(meta.bat_side) or "rhh"
    tags = context_tags(on1=on1, on2=on2, on3=on3, bat_side=meta.bat_side, delivery=delivery)
    out = dict(feats)
    out.update(
        {
            "play_id": meta.clip_id,
            "pitch_type": meta.pitch_type if meta.pitch_type != "UN" else "UN",
            "balls": meta.balls,
            "strikes": meta.strikes,
            "game_pk": _synergy_game_pk(meta),
            "game_date": None,
            "pitcher_name": pitcher or meta.pitcher,
            "on_1b": on1,
            "on_2b": on2,
            "on_3b": on3,
            "runner_exact": runner_state(on1, on2, on3),
            "runner_bucket": runner_test_bucket(on1, on2, on3),
            "bat_side": meta.bat_side or "R",
            "batter_tag": bat,
            "delivery": delivery,
            "context_tags": tags,
            "source": meta.source,
            "velo": meta.velo,
        }
    )
    return out


def _track_batch(
    clips: list[SynergyClipMeta],
    *,
    pitcher: str,
    clips_dir: Path,
    tracks_dir: Path,
    rows: list[dict[str, Any]],
    seen_ids: set[str],
    fail_reasons: Counter[str],
    progress: dict[str, Any],
    progress_path: Path,
    feat_path: Path,
    skip_track: bool,
    camera_id: str = "CF",
) -> None:
    for i, meta in enumerate(clips):
        if meta.clip_id in seen_ids:
            continue
        seen_ids.add(meta.clip_id)
        try:
            dest = clips_dir / meta.path.name
            if meta.path.resolve() != dest.resolve():
                if not dest.is_file():
                    dest.write_bytes(meta.path.read_bytes())
                meta.path = dest
            if skip_track:
                continue
            track = track_clip(
                meta.path, tracks_dir, camera_id=camera_id, max_frames=MAX_TRACK_FRAMES
            )
            # Diagnose empty feature vectors (usually no_delivery_found on high/wide CF).
            win_method: str | None = None
            try:
                import pandas as _pd

                win = actionable_window(_pd.read_csv(track))
                if not win.valid:
                    win_method = str(win.method or "invalid_window")
                    fail_reasons[win_method] += 1
            except Exception:  # noqa: BLE001
                win_method = "window_diag_error"
                fail_reasons[win_method] += 1
            feats = _feature_vector(track)
            if not feats:
                if win_method is None:
                    fail_reasons["empty_features"] += 1
                continue
            rows.append(_row_from_clip(meta, feats, pitcher))
            progress.update(
                {
                    "phase": "track",
                    "tracked": len(rows),
                    "of": len(seen_ids),
                    "pct": 15 + int(70 * len(seen_ids) / max(len(seen_ids) + 8, 1)),
                }
            )
            progress_path.write_text(json.dumps(progress), encoding="utf-8")
            if len(rows) % 5 == 0:
                _write_features(rows, feat_path)
        except Exception as exc:  # noqa: BLE001 — keep job alive across bad clips
            fail_reasons[f"exception:{type(exc).__name__}"] += 1
            print(f"skip {meta.clip_id}: {exc}")


def _build_notes(
    *,
    n_clips: int,
    n_tracked: int,
    n_typed: int,
    n_tips: int,
    fail_reasons: Counter[str],
    ingest_source: str | None,
) -> list[str]:
    notes = [
        "Live Synergy events API supplies labeled clips (pitch type / count / runners) via Playwright OIDC.",
        "Synergy CF often includes longer pre-set lead-in than Savant — good for PitchCom/coming-set.",
    ]
    if ingest_source:
        notes.append(f"Ingest source: {ingest_source}.")
    if n_tracked < MIN_TRACKED_FOR_TIPS:
        top = ", ".join(f"{k}×{v}" for k, v in fail_reasons.most_common(3)) or "unknown"
        notes.append(
            f"Only {n_tracked}/{n_clips} clips produced a usable delivery track "
            f"(need ~{MIN_TRACKED_FOR_TIPS}+ typed across 2+ pitch types). "
            f"Common drop reason: {top}. High/wide CF film often fails here — "
            "retry pulls more Synergy events automatically."
        )
    elif n_tips == 0:
        notes.append(
            f"Tracked {n_tracked} clips ({n_typed} typed) but nothing cleared the tip confidence floor."
        )
    return notes


def run_college_synergy(
    school: str,
    pitcher: str,
    work: Path,
    *,
    max_clips: int = 40,
    skip_track: bool = False,
    season_years: list[int] | tuple[int, ...] | None = None,
    angle_mode: str | None = None,
    camera_id: str | None = None,
    player_id: str | None = None,
) -> dict[str, Any]:
    work.mkdir(parents=True, exist_ok=True)
    clips_dir = work / "clips"
    tracks_dir = work / "tracks"
    clips_dir.mkdir(exist_ok=True)
    tracks_dir.mkdir(exist_ok=True)
    progress_path = work / "progress.json"
    feat_path = work / "features.csv"

    # Site X4 = LowHome-first hitter view (HighHome fallback); CF geom tracker for PoC scoring.
    track_camera = camera_id or ("X4" if angle_mode == "hitter_home" else "CF")

    progress = {
        "phase": "ingest",
        "school": school,
        "pitcher": pitcher,
        "pct": 5,
        "season_years": list(season_years) if season_years else None,
        "angle_mode": angle_mode,
        "camera_id": track_camera,
        "player_id": player_id,
    }
    progress_path.write_text(json.dumps(progress), encoding="utf-8")

    clips, diag = collect_clips_for_job(
        work,
        pitcher=pitcher,
        school=school,
        max_cache_clips=max_clips,
        season_years=season_years,
        angle_mode=angle_mode,
        player_id=player_id,
    )
    if not clips:
        report = {
            "ok": False,
            "error": "no_clips",
            "message": (
                "No Synergy clips found. Live events API failed or returned empty — "
                "check .env.synergy login, or play pitches in Synergy Baseball (VideoCache), "
                "or drop mp4 + events.json into data/synergy_inbox/<school>/<player>/."
            ),
            "diag": diag,
            "tips": [],
        }
        (work / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report

    progress.update({"phase": "track", "n_clips": len(clips), "pct": 15})
    progress_path.write_text(json.dumps(progress), encoding="utf-8")

    rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    if feat_path.is_file():
        prior = pd.read_csv(feat_path)
        if "play_id" in prior.columns and not prior.empty:
            rows = prior.to_dict(orient="records")
            seen_ids = {str(r.get("play_id") or "") for r in rows if r.get("play_id")}
            print(f"Resuming college run: {len(rows)} pitches already featured", flush=True)
    fail_reasons: Counter[str] = Counter()
    all_clips = list(clips)

    _track_batch(
        clips,
        pitcher=pitcher,
        clips_dir=clips_dir,
        tracks_dir=tracks_dir,
        rows=rows,
        seen_ids=seen_ids,
        fail_reasons=fail_reasons,
        progress=progress,
        progress_path=progress_path,
        feat_path=feat_path,
        skip_track=skip_track,
        camera_id=track_camera,
    )

    # Oversample when track yield is low (common on high/wide college CF).
    oversample_diag: list[dict[str, Any]] = []
    if not skip_track and len(rows) < MIN_TRACKED_FOR_TIPS:
        from preflight.synergy_events import ingest_pitcher_clips

        for round_i in range(1, MAX_OVERSAMPLE_ROUNDS + 1):
            if len(rows) >= MIN_TRACKED_FOR_TIPS:
                break
            progress.update(
                {
                    "phase": "oversample",
                    "round": round_i,
                    "tracked": len(rows),
                    "pct": min(85, 15 + 10 * round_i),
                }
            )
            progress_path.write_text(json.dumps(progress), encoding="utf-8")
            more, more_diag = ingest_pitcher_clips(
                clips_dir,
                school=school,
                pitcher=pitcher,
                max_clips=max_clips,
                across_pitch_types=True,
                exclude_ids=seen_ids,
                season_years=season_years,
                angle_mode=angle_mode or "cf",
                player_id=player_id,
            )
            oversample_diag.append(more_diag)
            if not more:
                break
            all_clips.extend(more)
            _track_batch(
                more,
                pitcher=pitcher,
                clips_dir=clips_dir,
                tracks_dir=tracks_dir,
                rows=rows,
                seen_ids=seen_ids,
                fail_reasons=fail_reasons,
                progress=progress,
                progress_path=progress_path,
                feat_path=feat_path,
                skip_track=False,
                camera_id=track_camera,
            )

    diag = dict(diag or {})
    diag["track_fail_reasons"] = dict(fail_reasons)
    diag["oversample"] = oversample_diag
    diag["n_clips_total"] = len(all_clips)

    if not rows:
        report = {
            "ok": False,
            "error": "track_failed",
            "message": (
                f"Downloaded {len(all_clips)} Synergy clips but none produced a usable "
                f"delivery track. Common: {dict(fail_reasons.most_common(3))}."
            ),
            "diag": diag,
            "n_clips": len(all_clips),
            "tips": [],
            "notes": _build_notes(
                n_clips=len(all_clips),
                n_tracked=0,
                n_typed=0,
                n_tips=0,
                fail_reasons=fail_reasons,
                ingest_source=diag.get("ingest_source"),
            ),
        }
        (work / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report

    feat_df = pd.DataFrame(rows)
    _write_features(rows, feat_path)

    progress.update({"phase": "discern", "pct": 90, "tracked": len(rows)})
    progress_path.write_text(json.dumps(progress), encoding="utf-8")

    typed = feat_df[feat_df["pitch_type"].astype(str) != "UN"]
    tips: list[dict[str, Any]] = []
    situation: dict[str, Any] = {}
    if len(typed) >= 8 and typed["pitch_type"].nunique() >= 2:
        if "context_tags" in typed.columns:
            typed = typed.copy()
            typed["context_tags"] = typed["context_tags"].apply(
                lambda x: x
                if isinstance(x, list)
                else ([t for t in str(x).split("|") if t] if pd.notna(x) else [])
            )
        holdout = 0.0
        mined = mine_tips(typed, holdout)
        situation = evaluate_situations(
            typed,
            floor=TIP_CONFIDENCE_FLOOR,
            feature_prefixes=PITCHER_FEATURE_PREFIXES,
            tip_kind="pitcher",
            id_prefix="college",
        )
        tips = situation.get("tips_ge_floor") or mined or []

    report = {
        "ok": True,
        "school": school,
        "pitcher": pitcher,
        "n_clips": len(all_clips),
        "n_tracked": int(len(feat_df)),
        "n_typed": int(len(typed)),
        "pitch_mix": feat_df["pitch_type"].value_counts().to_dict(),
        "tip_floor": TIP_CONFIDENCE_FLOOR,
        "tier": confidence_tier(0.0),
        "tips": tips,
        "n_tips": len(tips),
        "angle_mode": angle_mode,
        "camera_id": track_camera,
        "situation_coverage": {
            "n_tips_ge_floor": situation.get("n_tips_ge_floor"),
            "arsenal": situation.get("arsenal"),
        }
        if situation
        else None,
        "diag": diag,
        "notes": _build_notes(
            n_clips=len(all_clips),
            n_tracked=int(len(feat_df)),
            n_typed=int(len(typed)),
            n_tips=len(tips),
            fail_reasons=fail_reasons,
            ingest_source=diag.get("ingest_source"),
        ),
        "finished_at": time.time(),
    }
    progress.update({"phase": "done", "pct": 100, "n_tips": len(tips)})
    progress_path.write_text(json.dumps(progress), encoding="utf-8")
    (work / "report.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    return report


def _write_features(rows: list[dict[str, Any]], path: Path) -> None:
    df = pd.DataFrame(rows)
    if "context_tags" in df.columns:
        df = df.copy()
        df["context_tags"] = df["context_tags"].apply(
            lambda x: "|".join(x) if isinstance(x, list) else (x or "")
        )
    df.to_csv(path, index=False)


def main() -> int:
    p = argparse.ArgumentParser(description="College Synergy → Preflight tips")
    p.add_argument("--school", required=True)
    p.add_argument("--pitcher", required=True)
    p.add_argument("--work", type=Path, default=None)
    p.add_argument("--max-clips", type=int, default=40)
    p.add_argument(
        "--season-years",
        type=int,
        nargs="+",
        default=None,
        help="NCAA season years to pull (e.g. 2025 2026). Default: latest only.",
    )
    p.add_argument(
        "--angle-mode",
        choices=["cf", "hitter_home"],
        default="cf",
        help="cf=Synergy CF (default). hitter_home=X4 LowHome-first (HighHome fallback; never CF).",
    )
    p.add_argument(
        "--player-id",
        default=None,
        help="Optional Synergy player id (skips slow team pitcher discovery).",
    )
    args = p.parse_args()
    tip_root = Path(__file__).resolve().parents[2]
    work = args.work or (tip_root / "runs" / f"college_{args.pitcher.lower().replace(' ', '_')}")
    rep = run_college_synergy(
        args.school,
        args.pitcher,
        work,
        max_clips=args.max_clips,
        season_years=args.season_years,
        angle_mode=args.angle_mode,
        player_id=args.player_id,
    )
    print(json.dumps({k: rep[k] for k in ("ok", "n_tracked", "n_tips", "error") if k in rep}, indent=2))
    return 0 if rep.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
