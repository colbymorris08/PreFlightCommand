"""
Disk headroom helper for Preflight overnight / clip janitor.

Durable video store = GitHub Releases (``clip_release``). Local MP4s are a
working set: upload → purge. Savant re-fetch by play_id remains a fallback when
no Release exists yet.
"""
from __future__ import annotations

import shutil
from pathlib import Path

# Target floor for the laptop running league scale. Prefer Releases over
# retaining clips so this stays achievable.
MIN_FREE_GB = 30.0


def free_bytes(path: Path | None = None) -> float:
    target = path or Path.home()
    try:
        return float(shutil.disk_usage(target).free)
    except OSError:
        return 0.0


def free_gb(path: Path | None = None) -> float:
    return free_bytes(path) / 1e9


def enforce_min_free_gb(path: Path | None = None, min_free_gb: float = MIN_FREE_GB) -> float:
    """Return current free GB; callers decide archive/purge policy when below floor."""
    return free_gb(path)


def run_disk_guardian(
    root: Path,
    min_free_gb: float = MIN_FREE_GB,
    aggressive: bool = False,
) -> float:
    """
    Best-effort headroom pass.

    Aggressive mode: archive each PoC arm to GitHub Releases then purge local
    tracked clips (never blind-delete). Non-aggressive only reports free space.
    """
    from preflight.clip_release import archive_then_purge_tracked_clips

    runs = root / "runs"
    if aggressive and runs.is_dir():
        for work in sorted(runs.glob("*_poc")):
            archive_then_purge_tracked_clips(work, keep_per_arm=0, require_upload=True)
    return free_gb(runs if runs.is_dir() else root)
