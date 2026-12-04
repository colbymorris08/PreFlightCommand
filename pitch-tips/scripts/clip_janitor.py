#!/usr/bin/env python3
"""
Archive tracked PoC clips to GitHub Releases, then purge local mp4s.

Policy: durable store = Releases. Laptop clips/ is a working set only.
Never blind-purge without upload (that orphaned league pixels).

Polls while a scaler runs. Prefer scale_* calling archive_then_purge on arm
complete; this catches arms finished before that wiring existed.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cv"))

from preflight.clip_cache import free_bytes  # noqa: E402
from preflight.clip_release import archive_then_purge_tracked_clips  # noqa: E402
from preflight.disk_guardian import MIN_FREE_GB, run_disk_guardian  # noqa: E402
from preflight.readiness import write_index  # noqa: E402

RUNS = ROOT / "runs"
LOG = RUNS / "clip_janitor.log"
POLL = 300
LOW_WATER_GB = MIN_FREE_GB


def main() -> None:
    with LOG.open("a", buffering=1) as log:
        log.write(f"{time.strftime('%H:%M:%S')} clip_janitor start (archive→purge)\n")
        while True:
            try:
                total_purged = 0
                held = 0
                for d in sorted(RUNS.glob("*_poc")):
                    clips = d / "clips"
                    if not clips.is_dir() or not any(clips.glob("*.mp4")):
                        continue
                    arch = archive_then_purge_tracked_clips(
                        d, keep_per_arm=0, require_upload=True
                    )
                    if arch.get("purged"):
                        total_purged += int(arch["purged"])
                        log.write(
                            f"{time.strftime('%H:%M:%S')} archived {d.name} "
                            f"tag={arch.get('tag')} purged={arch.get('purged')} "
                            f"url={arch.get('url')}\n"
                        )
                    elif arch.get("held_local") or arch.get("ok") is False:
                        held += 1
                        log.write(
                            f"{time.strftime('%H:%M:%S')} HOLD {d.name} "
                            f"(upload failed, kept local): {arch.get('error')}\n"
                        )
                write_index(RUNS)
                free_gb = free_bytes(RUNS) / 1e9
                if total_purged:
                    log.write(
                        f"{time.strftime('%H:%M:%S')} purged {total_purged} clips "
                        f"after Release upload, {free_gb:.1f} GB free "
                        f"(held_arms={held})\n"
                    )
                if free_gb < LOW_WATER_GB:
                    log.write(
                        f"{time.strftime('%H:%M:%S')} WARNING low disk: {free_gb:.1f} GB "
                        "(still require_upload — will not blind-delete)\n"
                    )
                    # Guardian may report space; do not force lossy purge.
                    run_disk_guardian(ROOT, min_free_gb=MIN_FREE_GB, aggressive=False)
            except Exception as exc:
                log.write(f"{time.strftime('%H:%M:%S')} error: {exc}\n")
            time.sleep(POLL)


if __name__ == "__main__":
    main()
