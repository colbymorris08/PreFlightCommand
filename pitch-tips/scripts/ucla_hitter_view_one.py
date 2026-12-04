#!/usr/bin/env python3
"""Timed ONE-pitcher UCLA 2025 Synergy HITTER-VIEW (LowHome/X4) publish — then STOP.

CRITICAL: angle_mode=hitter_home prefers LowHome (trackable); HighHome is fallback only.
Rejects CF / CFHome / CFAway. Site tag = X4.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CV = ROOT / "cv"
META = ROOT / "runs" / "ucla_hitter_view_2025"
BOARDS = [ROOT / "demo.json", ROOT / "data" / "demo.json"]
PYTHON = sys.executable
LOG = META / "run.log"

# Best LowHome (trackable hitter-view) coverage from 2025 angle screen.
PITCHER = {
    "name": "Wylan Moss",
    "slug": "wylan_moss",
    "throws": "R",
    "synergy_id": "636ac7ded77f9bfacf6d9f89",
}
SCHOOL = "UCLA"
SEASON_YEARS = [2025]
MAX_CLIPS = int(os.environ.get("UCLA_HITTER_MAX_CLIPS", "36"))
ANGLE_MODE = "hitter_home"
SITE_ANGLE = "X4"
VIDEO_SPEC = "Synergy LowHome / hitter view (home-plate looking out; NOT CF)"

NOTE = (
    "UCLA 2025 Synergy HITTER-VIEW (LowHome/X4, home looking out — NOT CF) one-pitcher publish. "
    "HighHome was available but too wide for pose lock; LowHome is the trackable hitter-view camera. tipsProtected."
)


def log(msg: str) -> None:
    META.mkdir(parents=True, exist_ok=True)
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def env() -> dict[str, str]:
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        os.environ.pop(k, None)
    e = {
        **os.environ,
        "PYTHONPATH": str(CV),
        "MPLCONFIGDIR": "/tmp/mpl",
        "PYTHONUNBUFFERED": "1",
        "NO_PROXY": "*",
        "no_proxy": "*",
        "PLAYWRIGHT_BROWSERS_PATH": str(ROOT / ".pw-browsers"),
    }
    tok = Path("/tmp/synergy_token.txt")
    if tok.is_file() and "SYNERGY_ACCESS_TOKEN" not in e:
        e["SYNERGY_ACCESS_TOKEN"] = tok.read_text().strip()
    return e


def work_dir() -> Path:
    # Do NOT end in `_poc` — disk_guard / CF orch purge every `runs/*_poc` clips tree.
    # Keep _x4_highhome dirname for continuity with prior Moss run artifacts.
    return ROOT / "runs" / f"{PITCHER['slug']}_x4_highhome"


def timing_path() -> Path:
    return META / "timing.json"


def save_timing(d: dict[str, Any]) -> None:
    META.mkdir(parents=True, exist_ok=True)
    timing_path().write_text(json.dumps(d, indent=2) + "\n")


def verify_no_cf(work: Path) -> dict[str, Any]:
    """Confirm every downloaded clip's Synergy camera label is true hitter-view."""
    sys.path.insert(0, str(CV))
    from preflight.synergy_events import is_cf_angle, is_true_hitter_view_angle

    man = work / "synergy_manifest.json"
    angles: Counter[str] = Counter()
    bad: list[str] = []
    if not man.is_file():
        return {"ok": False, "error": "no_manifest"}
    doc = json.loads(man.read_text())
    for c in doc.get("clips") or []:
        raw = c.get("raw") or {}
        vm = raw.get("video_meta") or {}
        ang = str(vm.get("videoCameraAngle") or "")
        angles[ang or "?"] += 1
        if is_cf_angle(ang) or not is_true_hitter_view_angle(ang):
            bad.append(f"{c.get('clip_id')}:{ang}")
    api = (doc.get("diag") or {}).get("events_api") or {}
    return {
        "ok": not bad and sum(angles.values()) > 0,
        "n_clips": sum(angles.values()),
        "angles": dict(angles),
        "api_angles": api.get("camera_angles_downloaded"),
        "bad": bad[:20],
    }


def tip_card(pid: str, tip: dict[str, Any], rank: int) -> dict[str, Any]:
    """Normalize college tip → board tip with X4 angle tag."""
    out = dict(tip)
    out["rank"] = rank
    out["angle"] = SITE_ANGLE
    out["video_spec"] = VIDEO_SPEC
    out["scouting_note"] = NOTE
    out["status"] = out.get("status") or "active"
    out["tipsProtected"] = True
    # Honest geometry note
    look = str(out.get("lookFor") or out.get("what_to_spot") or "")
    if "LowHome" not in look and "hitter" not in look.lower():
        out["what_to_spot"] = (
            f"From Synergy LowHome (hitter view / home looking out — not CF): "
            f"{look or out.get('title') or 'see cue'}."
        )
    out.setdefault("videoA", f"media/video/{pid}_a.mp4")
    out.setdefault("videoB", f"media/video/{pid}_b.mp4")
    return out


def publish(work: Path, report: dict[str, Any], verify: dict[str, Any]) -> str:
    pid = PITCHER["slug"]
    tips_raw = list(report.get("tips") or [])
    tips = [tip_card(pid, t, i + 1) for i, t in enumerate(tips_raw[:5])]

    # If college mine returned nothing, still publish a card with angle provenance
    # so the board shows the hitter-view attempt honestly.
    for board_path in BOARDS:
        doc = json.loads(board_path.read_text())
        teams = doc.setdefault("teams", [])
        if not any(t.get("id") == "ucla" for t in teams):
            teams.append(
                {
                    "id": "ucla",
                    "name": "UCLA Bruins",
                    "abbr": "UCLA",
                    "league": "NCAA",
                    "leagueBadge": "NCAA 🎓",
                    "division": "Big Ten Conference",
                    "pitchers": [],
                    "catchers": [],
                }
            )
        team = next(t for t in teams if t.get("id") == "ucla")
        pitchers = team.setdefault("pitchers", [])
        if pid not in pitchers:
            pitchers.append(pid)
        players = doc.setdefault("players", {})
        notes = [
            NOTE,
            f"Synergy cameras: {verify.get('angles')}",
            f"Tracked {report.get('n_tracked')}/{report.get('n_clips')} clips.",
        ]
        if not tips:
            notes.append(
                "No tips cleared floor on LowHome geometry with CF-tuned tracker; "
                "card published for angle provenance only."
            )
        players[pid] = {
            "id": pid,
            "name": PITCHER["name"],
            "teamId": "ucla",
            "role": "P",
            "throws": PITCHER["throws"],
            "tips": tips,
            "tipsProtected": True,
            "camera": "X4_synergy_lowhome",
            "school": "UCLA",
            "season": 2025,
            "angle": SITE_ANGLE,
            "video_spec": VIDEO_SPEC,
            "provenance": {
                "runDir": str(work.relative_to(ROOT)),
                "source": "synergy_hitter_home_x4",
                "season_years": SEASON_YEARS,
                "synergy_angles": verify.get("angles"),
                "angle_mode": ANGLE_MODE,
                "note": "Prefer LowHome over HighHome for trackability; both are home-looking-out hitter view, never CF.",
            },
            "n_tracked": report.get("n_tracked"),
            "n_clips": report.get("n_clips"),
            "n_tips": len(tips),
            "notes": notes,
        }
        meta = doc.setdefault("meta", {})
        meta["uclaHitterView2025"] = {
            "pitcher": PITCHER["name"],
            "slug": pid,
            "angle": SITE_ANGLE,
            "synergy_angles": verify.get("angles"),
            "published_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "note": NOTE,
        }
        board_path.write_text(json.dumps(doc, indent=2) + "\n")
        log(f"wrote {board_path.relative_to(ROOT)}")

    # Mirror into report
    report = dict(report)
    report.update(
        {
            "tips": tips,
            "n_tips": len(tips),
            "angle": SITE_ANGLE,
            "camera": "X4_synergy_lowhome",
            "synergy_angles": verify.get("angles"),
            "tipsProtected": True,
        }
    )
    (work / "report.json").write_text(json.dumps(report, indent=2, default=str))
    return pid


def deploy() -> dict[str, Any]:
    """Push demo boards to PreFlightPitchTips main + gh-pages via sparse clone."""
    log("DEPLOY → PreFlightPitchTips main + gh-pages")
    tmp = Path("/tmp/PreFlightPitchTips_hitter_view")
    if tmp.exists():
        shutil.rmtree(tmp, ignore_errors=True)
    env_local = {**os.environ, "GIT_LFS_SKIP_SMUDGE": "1"}
    r = subprocess.run(
        [
            "git",
            "clone",
            "--depth",
            "1",
            "--no-checkout",
            "git@github.com:colbymorris08/PreFlightPitchTips.git",
            str(tmp),
        ],
        env=env_local,
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        return {"ok": False, "step": "clone", "err": (r.stderr or "")[-800:]}

    results: dict[str, Any] = {}
    for branch, msg in (
        ("main", "Publish UCLA Wylan Moss Synergy LowHome (X4) hitter-view tips"),
        ("gh-pages", "Deploy UCLA Wylan Moss LowHome/X4 hitter-view to GitHub Pages"),
    ):
        steps = [
            f"cd {tmp} && git sparse-checkout init --no-cone",
            f"cd {tmp} && git sparse-checkout set demo.json data/demo.json",
            f"cd {tmp} && git fetch origin {branch} --depth 1",
            f"cd {tmp} && git checkout -B {branch} origin/{branch}",
            f"cp {ROOT}/demo.json {tmp}/demo.json",
            f"mkdir -p {tmp}/data && cp {ROOT}/data/demo.json {tmp}/data/demo.json",
            f"cd {tmp} && git add demo.json data/demo.json",
            (
                f"cd {tmp} && git diff --cached --quiet || "
                f"git commit -m {json.dumps(msg)}"
            ),
            f"cd {tmp} && git push origin {branch}",
            f"cd {tmp} && git rev-parse HEAD",
        ]
        out_lines: list[str] = []
        ok = True
        for s in steps:
            p = subprocess.run(
                ["bash", "-lc", s],
                env=env_local,
                capture_output=True,
                text=True,
            )
            out_lines.append(f"$ {s}\n{(p.stdout or '')}{(p.stderr or '')}")
            if p.returncode != 0 and "nothing to commit" not in (p.stdout + p.stderr):
                # commit may no-op; push/checkout failures are real
                if "git commit" in s and p.returncode != 0:
                    out_lines.append("(commit skipped — no staged changes?)\n")
                    continue
                ok = False
                results[branch] = {"ok": False, "log": "\n".join(out_lines)[-1200:]}
                break
        if ok:
            results[branch] = {"ok": True, "log": "\n".join(out_lines)[-600:]}
        elif not results.get(branch, {}).get("ok"):
            return {"ok": False, "step": branch, "detail": results}
    return {"ok": all(v.get("ok") for v in results.values()), "branches": results}


def main() -> int:
    t_wall0 = time.time()
    META.mkdir(parents=True, exist_ok=True)
    timing: dict[str, Any] = {
        "started_unix": t_wall0,
        "started_iso": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "pitcher": PITCHER["name"],
        "angle_mode": ANGLE_MODE,
        "site_angle": SITE_ANGLE,
    }
    save_timing(timing)
    log(
        f"START {PITCHER['name']} angle_mode={ANGLE_MODE} site={SITE_ANGLE} "
        f"max_clips={MAX_CLIPS} season={SEASON_YEARS}"
    )

    work = work_dir()
    if work.exists():
        # Fresh run — don't mix CF leftovers
        for sub in ("clips", "tracks"):
            p = work / sub
            if p.exists():
                shutil.rmtree(p, ignore_errors=True)
        for f in ("features.csv", "primitives.csv", "spot_diff.json", "report.json", "synergy_manifest.json"):
            (work / f).unlink(missing_ok=True)
    work.mkdir(parents=True, exist_ok=True)

    # --- DOWNLOAD + TRACK ---
    t_dl0 = time.time()
    cmd = [
        PYTHON,
        "-u",
        "-m",
        "preflight.run_college_synergy",
        "--school",
        SCHOOL,
        "--pitcher",
        PITCHER["name"],
        "--work",
        str(work),
        "--max-clips",
        str(MAX_CLIPS),
        "--season-years",
        *[str(y) for y in SEASON_YEARS],
        "--angle-mode",
        ANGLE_MODE,
        "--player-id",
        PITCHER["synergy_id"],
    ]
    log("RUN " + " ".join(cmd))
    rc = subprocess.call(cmd, cwd=str(CV), env=env())
    t_track_done = time.time()
    timing["download_track_min"] = round((t_track_done - t_dl0) / 60, 2)
    timing["college_rc"] = rc
    save_timing(timing)

    verify = verify_no_cf(work)
    timing["camera_verify"] = verify
    save_timing(timing)
    log(f"CAMERA VERIFY {json.dumps(verify)}")
    if not verify.get("ok"):
        log("ABORT: CF or non-hitter angle detected — will not publish")
        timing["aborted"] = "bad_camera"
        timing["wall_min"] = round((time.time() - t_wall0) / 60, 2)
        save_timing(timing)
        return 2

    report_path = work / "report.json"
    report = json.loads(report_path.read_text()) if report_path.is_file() else {}

    # --- PRIMITIVES / SPOT_DIFF (best-effort; LowHome preferred for pose lock) ---
    t_prim0 = time.time()
    for mod in ("preflight.primitives",):
        subprocess.call(
            [PYTHON, "-u", "-m", mod, "--run-dir", str(work)],
            cwd=str(CV),
            env=env(),
        )
    subprocess.call(
        [PYTHON, "-u", "-m", "preflight.spot_diff", "--allow-unready", "--run-dir", str(work)],
        cwd=str(CV),
        env=env(),
    )
    timing["primitives_min"] = round((time.time() - t_prim0) / 60, 2)
    save_timing(timing)

    # Prefer college tips; if empty, leave empty (honest)
    if report_path.is_file():
        report = json.loads(report_path.read_text())

    # --- PUBLISH ---
    t_pub0 = time.time()
    pid = publish(work, report, verify)
    timing["publish_board_min"] = round((time.time() - t_pub0) / 60, 2)
    save_timing(timing)

    t_dep0 = time.time()
    dep = deploy()
    timing["deploy"] = dep
    timing["deploy_min"] = round((time.time() - t_dep0) / 60, 2)
    timing["wall_min"] = round((time.time() - t_wall0) / 60, 2)
    timing["player_id"] = pid
    timing["live_url"] = f"https://colbymorris08.github.io/PreFlightPitchTips/?player={pid}"
    timing["n_clips"] = verify.get("n_clips")
    timing["n_tracked"] = report.get("n_tracked")
    timing["n_tips"] = len(report.get("tips") or [])
    timing["synergy_angles"] = verify.get("angles")
    timing["stopped_after"] = "one_pitcher"
    save_timing(timing)
    log(f"DONE wall_min={timing['wall_min']} pid={pid} angles={verify.get('angles')}")
    log("STOP after one pitcher.")
    print(json.dumps({k: timing[k] for k in timing if k != "deploy"}, indent=2))
    return 0 if dep.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
