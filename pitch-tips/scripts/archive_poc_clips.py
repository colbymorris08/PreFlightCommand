#!/usr/bin/env python3
"""CLI: archive PoC clips to GitHub Releases, optionally purge local mp4s."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cv"))

from preflight.clip_release import (  # noqa: E402
    archive_then_purge_tracked_clips,
    restore_clips_from_release,
    upload_poc_clips_to_release,
)


def _arms_with_mp4() -> list[Path]:
    out: list[tuple[int, Path]] = []
    for d in sorted((ROOT / "runs").glob("*_poc")):
        clips = d / "clips"
        if not clips.is_dir():
            continue
        mp4s = list(clips.glob("*.mp4"))
        if not mp4s:
            continue
        total = sum(p.stat().st_size for p in mp4s)
        out.append((total, d))
    out.sort(reverse=True)
    return [d for _, d in out]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("run_dir", type=Path, nargs="?", help="e.g. runs/logan_webb_poc")
    ap.add_argument("--all", action="store_true", help="Archive every *_poc arm that still has mp4s")
    ap.add_argument("--upload-only", action="store_true", help="Upload, keep local mp4s")
    ap.add_argument("--restore", action="store_true", help="Download Release into clips/")
    ap.add_argument("--tag", default=None, help="Release tag for --restore")
    args = ap.parse_args()

    if args.all:
        arms = _arms_with_mp4()
        if not arms:
            print(json.dumps({"ok": True, "skipped": True, "reason": "no_local_mp4s"}))
            return 0
        rc = 0
        for work in arms:
            if args.restore:
                out = restore_clips_from_release(work, tag=args.tag)
            elif args.upload_only:
                out = upload_poc_clips_to_release(work, purge_after=False)
            else:
                out = archive_then_purge_tracked_clips(work, require_upload=True)
            print(json.dumps({"arm": work.name, **out}, indent=2))
            if not out.get("ok"):
                rc = 1
        return rc

    if not args.run_dir:
        ap.error("run_dir required unless --all")

    work = args.run_dir.resolve()
    if not work.is_dir():
        # allow bare arm name
        alt = ROOT / "runs" / args.run_dir.name
        if alt.is_dir():
            work = alt
        else:
            print(f"missing {work}", file=sys.stderr)
            return 1

    if args.restore:
        out = restore_clips_from_release(work, tag=args.tag)
    elif args.upload_only:
        out = upload_poc_clips_to_release(work, purge_after=False)
    else:
        out = archive_then_purge_tracked_clips(work, require_upload=True)
    print(json.dumps(out, indent=2))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
