"""
Keep the local clip cache from filling the disk.

Durable video store is **GitHub Releases** (``preflight.clip_release``), not the
laptop. Local ``clips/*.mp4`` are a working set: after tracks exist, upload the
arm archive to Releases, *then* purge local mp4s. Blind purge without upload is
what orphaned league arms (features kept, pixels gone, no Release).

Callers that free disk should use ``clip_release.archive_then_purge_tracked_clips``
(upload → sidecar → purge). This module only deletes local files; it does not
archive.

A clip without a track is never deleted here — those plays still need pixels for
a pending re-track.

RETENTION FLOOR
---------------
``KEEP_PER_ARM`` can leave a tiny park-diverse sample after purge for detector
work. Default is 0 once the Release upload succeeded (full outing lives on GH).
"""
from __future__ import annotations

import csv
from pathlib import Path

# After a successful Release upload, local mp4s may go to zero.
# Prefer archive_then_purge_tracked_clips over calling purge alone.
KEEP_PER_ARM = 0


def _game_of(work: Path) -> dict[str, str]:
    """play_id -> game_date, so the retained sample can span parks and dates."""
    feats = work / "features.csv"
    if not feats.is_file():
        return {}
    try:
        with feats.open(newline="") as fh:
            rows = list(csv.DictReader(fh))
    except OSError:
        return {}
    return {
        str(r.get("play_id")): str(r.get("game_date") or "")
        for r in rows
        if r.get("play_id")
    }


def _retain(work: Path, candidates: list[Path], keep: int) -> set[Path]:
    """
    Choose ``keep`` clips to survive, round-robin over games.

    Round-robin rather than newest-first: a park-diverse sample is what the
    detector needs, and newest-first would hand it two games from one stadium.
    """
    if keep <= 0:
        return set()
    if len(candidates) <= keep:
        return set(candidates)
    by_game: dict[str, list[Path]] = {}
    dates = _game_of(work)
    for p in candidates:
        by_game.setdefault(dates.get(p.stem, ""), []).append(p)
    for v in by_game.values():
        v.sort(key=lambda p: p.stem)
    order = sorted(by_game, reverse=True)

    out: set[Path] = set()
    idx = 0
    while len(out) < keep:
        added = False
        for gd in order:
            if len(out) >= keep:
                break
            rows = by_game[gd]
            if idx < len(rows):
                out.add(rows[idx])
                added = True
        if not added:
            break
        idx += 1
    return out


def purge_tracked_clips(work: Path, keep_per_arm: int = KEEP_PER_ARM) -> tuple[int, float]:
    """
    Delete mp4s that already have a track, keeping a bounded park-diverse sample.

    Returns (n_deleted, bytes_freed).
    """
    clips = work / "clips"
    tracks = work / "tracks"
    if not clips.is_dir() or not tracks.is_dir():
        return (0, 0.0)
    tracked = [
        mp4 for mp4 in clips.glob("*.mp4")
        if (tracks / f"{mp4.stem}_tracks.csv").is_file()
    ]
    keep = _retain(work, tracked, keep_per_arm)
    freed = 0.0
    n = 0
    for mp4 in tracked:
        if mp4 in keep:
            continue
        try:
            freed += mp4.stat().st_size
            mp4.unlink()
            n += 1
        except OSError:
            continue
    return (n, freed)


def free_bytes(path: Path) -> float:
    import shutil

    return float(shutil.disk_usage(path).free)
