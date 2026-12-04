#!/usr/bin/env python3
"""Checkpointed LowHome (hitter-view) download-only for UCLA Wylan Moss (no tracking)."""
from __future__ import annotations

import json
import os
import sys
import time
import traceback
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CV = ROOT / "cv"
sys.path.insert(0, str(CV))

WORK = ROOT / "runs" / "wylan_moss_x4_highhome"
META = ROOT / "runs" / "ucla_hitter_view_2025"
STATUS = ROOT / "runs" / "ucla_hitter_view_status.json"
CLIPS = WORK / "clips"
MAX_CLIPS = int(os.environ.get("UCLA_HITTER_MAX_CLIPS", "24"))
PLAYER_ID = "636ac7ded77f9bfacf6d9f89"
PITCHER = "Wylan Moss"


def save_status(**kw) -> None:
    STATUS.parent.mkdir(parents=True, exist_ok=True)
    d = json.loads(STATUS.read_text()) if STATUS.is_file() else {}
    d.update(kw)
    d["updated_iso"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    d["updated_unix"] = time.time()
    STATUS.write_text(json.dumps(d, indent=2) + "\n")


def env_prep() -> None:
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        os.environ.pop(k, None)
    os.environ["NO_PROXY"] = "*"
    os.environ["no_proxy"] = "*"
    os.environ["PYTHONUNBUFFERED"] = "1"
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(ROOT / ".pw-browsers")
    os.environ["MPLCONFIGDIR"] = "/tmp/mpl"
    tok = Path("/tmp/synergy_token.txt")
    if tok.is_file() and "SYNERGY_ACCESS_TOKEN" not in os.environ:
        os.environ["SYNERGY_ACCESS_TOKEN"] = tok.read_text().strip()


def build_manifest_from_clips(clips: list) -> dict:
    from preflight.synergy_events import is_cf_angle, is_true_hitter_view_angle

    man_clips = []
    angles: Counter[str] = Counter()
    bad: list[str] = []
    for c in clips:
        raw = getattr(c, "raw", None) or {}
        if not isinstance(raw, dict):
            raw = {}
        vm = raw.get("video_meta") or {}
        if not vm and isinstance(raw.get("raw"), dict):
            vm = (raw["raw"] or {}).get("video_meta") or {}
        ang = str(vm.get("videoCameraAngle") or "")
        angles[ang or "?"] += 1
        cid = getattr(c, "clip_id", None) or "?"
        if is_cf_angle(ang) or not is_true_hitter_view_angle(ang):
            bad.append(f"{cid}:{ang}")
        path = getattr(c, "path", None) or getattr(c, "local_path", None)
        man_clips.append(
            {
                "clip_id": cid,
                "path": str(path) if path else None,
                "raw": raw if raw else {"video_meta": vm},
            }
        )
    return {
        "clips": man_clips,
        "angles": dict(angles),
        "bad": bad,
        "ok": (not bad) and sum(angles.values()) > 0,
    }


def main() -> int:
    env_prep()
    META.mkdir(parents=True, exist_ok=True)
    CLIPS.mkdir(parents=True, exist_ok=True)
    (WORK / "tracks").mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    existing = list(CLIPS.glob("*.mp4"))
    print(f"START download-only max={MAX_CLIPS} existing_mp4={len(existing)}", flush=True)
    save_status(
        phase="download_running",
        pitcher=PITCHER,
        clip_limit=MAX_CLIPS,
        n_clips=len(existing),
        download_started_iso=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        download_started_unix=t0,
        errors=[],
    )
    try:
        from preflight.synergy_events import ingest_pitcher_clips

        clips, diag = ingest_pitcher_clips(
            CLIPS,
            school="UCLA",
            pitcher=PITCHER,
            max_clips=MAX_CLIPS,
            season_years=[2025],
            angle_mode="hitter_home",
            player_id=PLAYER_ID,
        )
        print(f"ingest returned n={len(clips)}", flush=True)
        built = build_manifest_from_clips(list(clips or []))
        man = {
            "clips": built["clips"],
            "diag": {"events_api": diag if isinstance(diag, dict) else {"raw": str(diag)}},
        }
        (WORK / "synergy_manifest.json").write_text(json.dumps(man, indent=2, default=str) + "\n")
        (META / "download_diag.json").write_text(json.dumps(diag, indent=2, default=str) + "\n")
        n_files = len(list(CLIPS.glob("*.mp4")))
        ok = bool(built["ok"]) and n_files > 0
        save_status(
            phase="download_done" if ok else "download_bad_camera",
            n_clips=n_files,
            camera_labels=built["angles"],
            camera_verify={
                "ok": ok,
                "bad": built["bad"][:20],
                "angles": built["angles"],
                "n_files": n_files,
                "n_ingest": len(clips or []),
            },
            download_min=round((time.time() - t0) / 60, 2),
            errors=([] if ok else [f"bad_camera:{built['bad'][:5]}"]),
        )
        print(
            json.dumps(
                {
                    "ok": ok,
                    "n_files": n_files,
                    "angles": built["angles"],
                    "bad": built["bad"][:5],
                    "min": round((time.time() - t0) / 60, 2),
                },
                indent=2,
            ),
            flush=True,
        )
        return 0 if ok else 2
    except Exception as e:
        traceback.print_exc()
        save_status(
            phase="download_failed",
            errors=[f"{type(e).__name__}: {e}"],
            download_min=round((time.time() - t0) / 60, 2),
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
