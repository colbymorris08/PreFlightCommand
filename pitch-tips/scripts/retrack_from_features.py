#!/usr/bin/env python3
"""Re-download Savant CF clips and track pitches listed in features.csv.

Keeps tracks (and optional primitives). After tracking, prefer
``--archive-clips`` (upload to GitHub Releases, then purge local mp4s) over
``--purge-clips`` (local delete only — emergency / already-archived).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CV = ROOT / "cv"
sys.path.insert(0, str(CV))

from preflight.clip_cache import purge_tracked_clips  # noqa: E402
from preflight.clip_release import archive_then_purge_tracked_clips  # noqa: E402
from preflight.fetch_savant import download_play_clip  # noqa: E402
from preflight.track_pitcher import MAX_TRACK_FRAMES, track_clip  # noqa: E402


def track_has_rwri(track_csv: Path) -> bool:
    if not track_csv.is_file():
        return False
    with track_csv.open() as f:
        return "rwri_x" in f.readline()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--limit", type=int, default=None, help="Max pitches to track")
    ap.add_argument("--force", action="store_true", help="Re-track even if rwri present")
    ap.add_argument(
        "--archive-clips",
        action="store_true",
        help="Upload clips to GitHub Releases then purge local mp4s (preferred)",
    )
    ap.add_argument(
        "--purge-clips",
        action="store_true",
        help="Delete local mp4s only (no upload). Prefer --archive-clips.",
    )
    ap.add_argument("--build-primitives", action="store_true")
    args = ap.parse_args()

    run_dir = args.run_dir.resolve()
    feat_path = run_dir / "features.csv"
    if not feat_path.is_file():
        print(f"Missing {feat_path}")
        return 1

    meta = pd.read_csv(feat_path, dtype={"play_id": str})
    clips_dir = run_dir / "clips"
    tracks_dir = run_dir / "tracks"
    clips_dir.mkdir(parents=True, exist_ok=True)
    tracks_dir.mkdir(parents=True, exist_ok=True)

    play_ids = [str(p) for p in meta["play_id"].dropna().unique().tolist()]
    if args.limit:
        play_ids = play_ids[: args.limit]

    print(f"{run_dir.name}: tracking up to {len(play_ids)} pitches from features.csv", flush=True)

    ok = 0
    skipped = 0
    failed = 0
    for i, play_id in enumerate(play_ids, 1):
        track_csv = tracks_dir / f"{play_id}_tracks.csv"
        if not args.force and track_has_rwri(track_csv):
            skipped += 1
            continue
        try:
            clip = download_play_clip(play_id, clips_dir)
            track_clip(clip, tracks_dir, camera_id="CF", max_frames=MAX_TRACK_FRAMES)
            if not track_has_rwri(track_csv):
                failed += 1
                print(f"  [{i}] no rwri in track {play_id[:8]}…", flush=True)
                continue
            ok += 1
            if args.purge_clips and not args.archive_clips and clip.is_file():
                clip.unlink(missing_ok=True)
        except Exception as exc:
            failed += 1
            print(f"  [{i}] FAIL {play_id[:8]}… {exc}", flush=True)
            continue
        if i % 10 == 0 or i == len(play_ids):
            print(f"  [{i}/{len(play_ids)}] ok={ok} skip={skipped} fail={failed}", flush=True)
        time.sleep(0.15)

    print(f"DONE track: ok={ok} skip={skipped} fail={failed}", flush=True)

    if args.build_primitives and ok + skipped > 0:
        r = subprocess.run(
            [sys.executable, "-u", "-m", "preflight.primitives", "--run-dir", str(run_dir)],
            cwd=str(CV),
        )
        if r.returncode != 0:
            return r.returncode

    if args.archive_clips:
        arch = archive_then_purge_tracked_clips(run_dir, keep_per_arm=0, require_upload=True)
        print(
            f"archive: ok={arch.get('ok')} tag={arch.get('tag')} "
            f"purged={arch.get('purged')} url={arch.get('url') or arch.get('error')}",
            flush=True,
        )
        if not arch.get("ok") and arch.get("held_local"):
            print("kept local mp4s — upload failed; not purged", flush=True)
    elif args.purge_clips:
        print(
            "WARNING: --purge-clips deletes local mp4s without GitHub Release upload; "
            "prefer --archive-clips",
            flush=True,
        )
        n, freed = purge_tracked_clips(run_dir)
        print(f"purged {n} clips locally only ({freed / 1e6:.1f} MB freed)", flush=True)

    return 0 if ok > 0 or skipped > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
