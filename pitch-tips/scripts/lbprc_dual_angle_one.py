#!/usr/bin/env python3
"""Timed ONE-pitcher LBPRC dual-angle publish: CF (behind-2B) + LowHome (X4).

Synergy camera labels (inspected on LBPRC 2024 events):
  - CF = from center / behind second looking HOME (runner-at-2B vantage)
  - LowHome = true hitter view (home looking OUT) — preferred X4; never HighHome/CF

Picks Nelvin Fuentes (Mayagüez): 2024-25 LBPRC 4-0, 1.96 ERA (tied league lead in wins)
with downloadable CF + LowHome film. tipsProtected. Does not wipe MLB board.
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
META = ROOT / "runs" / "lbprc_dual_angle_2024"
BOARDS = [ROOT / "demo.json", ROOT / "data" / "demo.json"]
PYTHON = sys.executable
LOG = META / "run.log"

LEAGUE_LBPRC = "5dd2cbcc4b8b50a3e8e46172"
SEASON_2024 = "65c35c7dae53507efab3bb74"  # 2024-25 winter

PITCHER = {
    "name": "Nelvin Fuentes",
    "slug": "nelvin_fuentes",
    "throws": "L",
    "synergy_id": "5deb67e44b8b4f28d0143e46",
    "team_id": "mayaguez",
    "team_name": "Indios de Mayagüez",
    "team_abbr": "MAY",
    "why_good": "2024-25 LBPRC: 4-0, 1.96 ERA in 18.1 IP for Mayagüez (tied league lead in wins; championship club).",
}
MAX_CLIPS = int(os.environ.get("LBPRC_MAX_CLIPS", "24"))

ANGLES = (
    {
        "key": "cf_behind2b",
        "label": "CF",
        "site_angle": "CF",
        "synergy_mode": "cf",
        "track_camera": "CF",
        "require": "cf",  # literal Synergy CF* (behind 2B looking home)
        "video_spec": "Synergy CF / behind-second looking home (runner-at-2B vantage; NOT LowHome)",
        "work_suffix": "lbprc_cf",
    },
    {
        "key": "lowhome_x4",
        "label": "LowHome",
        "site_angle": "X4",
        "synergy_mode": "hitter_home",
        "track_camera": "X4",
        "require": "lowhome",  # LowHome only — not HighHome, not CF
        "video_spec": "Synergy LowHome / hitter view (home-plate looking out; NOT CF, NOT HighHome)",
        "work_suffix": "lbprc_lowhome",
    },
)

NOTE = (
    "LBPRC 2024-25 Synergy dual-angle (CF behind-2B + LowHome/X4) one-pitcher publish. "
    "Nelvin Fuentes Mayagüez 4-0 / 1.96 ERA. Tips tagged by camera angle. tipsProtected."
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


def work_dir(suffix: str) -> Path:
    # Avoid `_poc` — disk_guard purges runs/*_poc clips.
    return ROOT / "runs" / f"{PITCHER['slug']}_{suffix}"


def save_timing(d: dict[str, Any]) -> None:
    META.mkdir(parents=True, exist_ok=True)
    (META / "timing.json").write_text(json.dumps(d, indent=2) + "\n")


def _event_has_required(ev: dict[str, Any], require: str) -> bool:
    sys.path.insert(0, str(CV))
    from preflight.synergy_events import _track_angle, is_cf_angle

    tracks = ((ev.get("videoGroup") or {}).get("videoTracks")) or []
    for t in tracks:
        a = _track_angle(t)
        al = a.lower()
        if require == "cf" and is_cf_angle(a) and al.startswith("cf"):
            # Prefer literal CF / CFHome / CFAway — not Broadcast.
            return True
        if require == "lowhome" and al.startswith("lowhome"):
            return True
    return False


def ingest_angle(angle: dict[str, Any], *, max_clips: int) -> dict[str, Any]:
    """Download labeled Synergy clips for one hard-gated camera."""
    sys.path.insert(0, str(CV))
    from preflight.synergy_events import (
        ANGLE_MODE_CF,
        ANGLE_MODE_HITTER_HOME,
        DEFAULT_PITCH_KINDS,
        download_event_clip,
        filter_events,
        is_cf_angle,
        is_true_hitter_view_angle,
    )
    from preflight.synergy_web_auth import login_access_token

    work = work_dir(angle["work_suffix"])
    clips_dir = work / "clips"
    if clips_dir.exists():
        shutil.rmtree(clips_dir, ignore_errors=True)
    for f in ("features.csv", "primitives.csv", "spot_diff.json", "report.json", "synergy_manifest.json"):
        (work / f).unlink(missing_ok=True)
    clips_dir.mkdir(parents=True, exist_ok=True)
    (work / "tracks").mkdir(parents=True, exist_ok=True)

    tok = login_access_token()
    Path("/tmp/synergy_token.txt").write_text(tok)
    mode = ANGLE_MODE_CF if angle["synergy_mode"] == "cf" else ANGLE_MODE_HITTER_HOME
    pool = filter_events(
        player_id=PITCHER["synergy_id"],
        season_id=SEASON_2024,
        take=max(200, max_clips * 6),
        token=tok,
    )
    pool = [ev for ev in pool if _event_has_required(ev, angle["require"])]
    # Diversify pitch kinds
    by_kind: dict[str, list] = {}
    for ev in pool:
        kind = str(((ev.get("pitch") or {}).get("pitchKind")) or "Unknown")
        by_kind.setdefault(kind, []).append(ev)
    wanted = [k for k in DEFAULT_PITCH_KINDS if k in by_kind] or sorted(
        by_kind.keys(), key=lambda k: -len(by_kind[k])
    )
    events: list[dict[str, Any]] = []
    seen: set[str] = set()
    per = max(2, (max_clips + max(len(wanted), 1) - 1) // max(len(wanted), 1))
    for kind in wanted:
        for ev in by_kind.get(kind, [])[:per]:
            eid = str(ev.get("id") or "")
            if eid and eid not in seen:
                seen.add(eid)
                events.append(ev)
            if len(events) >= max_clips:
                break
        if len(events) >= max_clips:
            break
    if len(events) < max_clips:
        for ev in pool:
            if len(events) >= max_clips:
                break
            eid = str(ev.get("id") or "")
            if eid and eid not in seen:
                seen.add(eid)
                events.append(ev)

    clips = []
    errors: list[str] = []
    angles: Counter[str] = Counter()
    for ev in events[:max_clips]:
        try:
            meta = download_event_clip(
                ev, clips_dir, pitcher_name=PITCHER["name"], angle_mode=mode
            )
            if not meta:
                errors.append(f"{ev.get('id')}: no_url")
                continue
            cam = str((meta.raw or {}).get("video_meta", {}).get("videoCameraAngle") or "")
            if angle["require"] == "cf":
                if not (is_cf_angle(cam) and cam.lower().startswith("cf")):
                    meta.path.unlink(missing_ok=True)
                    errors.append(f"{ev.get('id')}: rejected_non_cf={cam}")
                    continue
            if angle["require"] == "lowhome":
                if not cam.lower().startswith("lowhome"):
                    meta.path.unlink(missing_ok=True)
                    errors.append(f"{ev.get('id')}: rejected_non_lowhome={cam}")
                    continue
                if is_cf_angle(cam) or not is_true_hitter_view_angle(cam):
                    meta.path.unlink(missing_ok=True)
                    errors.append(f"{ev.get('id')}: rejected_bad_hitter={cam}")
                    continue
            angles[cam or "?"] += 1
            clips.append(meta)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{ev.get('id')}: {exc}")

    # Write manifest compatible with college tooling
    man = {
        "clips": [
            {
                "clip_id": c.clip_id,
                "path": str(c.path),
                "pitch_type": c.pitch_type,
                "raw": c.raw,
            }
            for c in clips
        ],
        "diag": {
            "events_api": {
                "camera_angles_downloaded": dict(angles),
                "n_pool_required": len(pool),
                "n_events_selected": len(events),
                "n_clips": len(clips),
                "download_errors": errors[:20],
                "angle_key": angle["key"],
                "require": angle["require"],
                "league": LEAGUE_LBPRC,
                "season_id": SEASON_2024,
                "player_id": PITCHER["synergy_id"],
            }
        },
    }
    (work / "synergy_manifest.json").write_text(json.dumps(man, indent=2, default=str))

    # Track + mine via run_college_synergy path by writing clips into work and calling track internals
    return {
        "work": work,
        "n_clips": len(clips),
        "angles": dict(angles),
        "n_pool": len(pool),
        "errors": errors[:20],
        "clips": clips,
        "angle": angle,
    }


def track_and_mine(ingest: dict[str, Any]) -> dict[str, Any]:
    """Track downloaded clips and mine tips (college discern path)."""
    sys.path.insert(0, str(CV))
    import pandas as pd
    from preflight.discern import PITCHER_FEATURE_PREFIXES, evaluate_situations
    from preflight.run_college_synergy import _track_batch, _write_features
    from preflight.run_poc import mine_tips
    from preflight.thresholds import TIP_CONFIDENCE_FLOOR

    work: Path = ingest["work"]
    angle = ingest["angle"]
    clips = ingest["clips"]
    clips_dir = work / "clips"
    tracks_dir = work / "tracks"
    feat_path = work / "features.csv"
    progress_path = work / "progress.json"
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    fail: Counter[str] = Counter()
    progress = {
        "phase": "track",
        "pitcher": PITCHER["name"],
        "angle": angle["key"],
        "pct": 20,
    }
    progress_path.write_text(json.dumps(progress))
    _track_batch(
        clips,
        pitcher=PITCHER["name"],
        clips_dir=clips_dir,
        tracks_dir=tracks_dir,
        rows=rows,
        seen_ids=seen,
        fail_reasons=fail,
        progress=progress,
        progress_path=progress_path,
        feat_path=feat_path,
        skip_track=False,
        camera_id=angle["track_camera"],
    )
    _write_features(rows, feat_path)
    tips: list[dict[str, Any]] = []
    feat_df = pd.DataFrame(rows) if rows else pd.DataFrame()
    typed_n = 0
    if not feat_df.empty and "pitch_type" in feat_df.columns:
        typed = feat_df[feat_df["pitch_type"].astype(str) != "UN"]
        typed_n = int(len(typed))
        if typed_n >= 8 and typed["pitch_type"].nunique() >= 2:
            if "context_tags" in typed.columns:
                typed = typed.copy()
                typed["context_tags"] = typed["context_tags"].apply(
                    lambda x: x
                    if isinstance(x, list)
                    else ([t for t in str(x).split("|") if t] if pd.notna(x) else [])
                )
            try:
                mined = mine_tips(typed, 0.0)
            except Exception as exc:  # noqa: BLE001
                log(f"mine_tips failed ({angle['key']}): {exc}")
                mined = []
            try:
                situation = evaluate_situations(
                    typed,
                    floor=TIP_CONFIDENCE_FLOOR,
                    feature_prefixes=PITCHER_FEATURE_PREFIXES,
                    tip_kind="pitcher",
                    id_prefix="lbprc",
                )
                tips = list(situation.get("tips_ge_floor") or mined or [])
            except Exception as exc:  # noqa: BLE001
                log(f"evaluate_situations failed ({angle['key']}): {exc}")
                tips = list(mined or [])

    report = {
        "ok": True,
        "pitcher": PITCHER["name"],
        "league": "LBPRC",
        "angle_key": angle["key"],
        "site_angle": angle["site_angle"],
        "n_clips": ingest["n_clips"],
        "n_tracked": len(rows),
        "n_typed": typed_n,
        "n_tips": len(tips),
        "tips": tips[:5],
        "synergy_angles": ingest["angles"],
        "fail_reasons": dict(fail.most_common(8)),
        "track_camera": angle["track_camera"],
    }
    (work / "report.json").write_text(json.dumps(report, indent=2, default=str))
    return report


def tip_card(tip: dict[str, Any], *, angle: dict[str, Any], rank: int) -> dict[str, Any]:
    out = dict(tip)
    out["rank"] = rank
    out["angle"] = angle["site_angle"]
    out["synergy_camera"] = angle["label"]
    out["video_spec"] = angle["video_spec"]
    out["scouting_note"] = NOTE
    out["status"] = out.get("status") or "active"
    out["tipsProtected"] = True
    look = str(out.get("lookFor") or out.get("what_to_spot") or "")
    prefix = (
        "From Synergy CF (behind second looking home): "
        if angle["site_angle"] == "CF"
        else "From Synergy LowHome (hitter view / home looking out — not CF): "
    )
    if angle["label"] not in look and "Synergy" not in look:
        out["what_to_spot"] = f"{prefix}{look or out.get('title') or 'see cue'}."
    pid = PITCHER["slug"]
    # Distinct A/B placeholders per angle so CF/X4 don't collide.
    suffix = "cf" if angle["site_angle"] == "CF" else "x4"
    out.setdefault("videoA", f"media/video/{pid}_{suffix}_a.mp4")
    out.setdefault("videoB", f"media/video/{pid}_{suffix}_b.mp4")
    return out


def publish(angle_reports: list[dict[str, Any]]) -> None:
    pid = PITCHER["slug"]
    tips: list[dict[str, Any]] = []
    provenance_angles: dict[str, Any] = {}
    n_tracked_by: dict[str, int] = {}
    for rep in angle_reports:
        ang = next(a for a in ANGLES if a["key"] == rep["angle_key"])
        provenance_angles[ang["label"]] = rep.get("synergy_angles")
        n_tracked_by[ang["label"]] = int(rep.get("n_tracked") or 0)
        for i, t in enumerate(rep.get("tips") or []):
            tips.append(tip_card(t, angle=ang, rank=len(tips) + 1))
    # Cap at 5 total but keep angle diversity (prefer 1+ from each if available)
    if len(tips) > 5:
        by_ang: dict[str, list] = {}
        for t in tips:
            by_ang.setdefault(str(t.get("angle")), []).append(t)
        picked: list[dict[str, Any]] = []
        # Round-robin
        while len(picked) < 5 and any(by_ang.values()):
            for k in list(by_ang.keys()):
                if by_ang[k]:
                    picked.append(by_ang[k].pop(0))
                if len(picked) >= 5:
                    break
        tips = picked
    for i, t in enumerate(tips, 1):
        t["rank"] = i

    team_entry = {
        "id": PITCHER["team_id"],
        "name": PITCHER["team_name"],
        "abbr": PITCHER["team_abbr"],
        "league": "LBPRC",
        "leagueBadge": "LBPRC 🇵🇷",
        "division": "Puerto Rico Winter League",
        "players": [pid],
        "catchers": [],
    }

    for board_path in BOARDS:
        doc = json.loads(board_path.read_text())
        teams = doc.setdefault("teams", [])
        if not any(t.get("id") == PITCHER["team_id"] for t in teams):
            teams.append(dict(team_entry))
        team = next(t for t in teams if t.get("id") == PITCHER["team_id"])
        players_list = team.setdefault("players", [])
        if pid not in players_list:
            players_list.append(pid)

        players = doc.setdefault("players", {})
        # Preserve tipsProtected Moss / MLB — only upsert this card
        notes = [
            NOTE,
            PITCHER["why_good"],
            f"Synergy angles: {provenance_angles}",
            f"Tracked by angle: {n_tracked_by}",
        ]
        players[pid] = {
            "id": pid,
            "name": PITCHER["name"],
            "teamId": PITCHER["team_id"],
            "role": "P",
            "throws": PITCHER["throws"],
            "tips": tips,
            "tipsProtected": True,
            "camera": "CF+X4_synergy_lbprc",
            "league": "LBPRC",
            "school": PITCHER["team_name"],
            "season": "2024-25",
            "video_spec": "Synergy CF (behind-2B) + LowHome (X4)",
            "provenance": {
                "source": "synergy_lbprc_dual_angle",
                "league_id": LEAGUE_LBPRC,
                "season_id": SEASON_2024,
                "player_id": PITCHER["synergy_id"],
                "synergy_angles": provenance_angles,
                "n_tracked_by_angle": n_tracked_by,
                "why_good": PITCHER["why_good"],
                "note": "CF = behind second looking home; LowHome = hitter view (not HighHome).",
            },
            "n_tracked": sum(n_tracked_by.values()),
            "n_clips": sum(int(r.get("n_clips") or 0) for r in angle_reports),
            "n_tips": len(tips),
            "notes": notes,
        }
        meta = doc.setdefault("meta", {})
        meta["lbprcDualAngle2024"] = {
            "pitcher": PITCHER["name"],
            "slug": pid,
            "team": PITCHER["team_name"],
            "why_good": PITCHER["why_good"],
            "angles": provenance_angles,
            "n_tracked_by_angle": n_tracked_by,
            "n_tips": len(tips),
            "published_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "note": NOTE,
        }
        board_path.write_text(json.dumps(doc, indent=2) + "\n")
        log(f"wrote {board_path.relative_to(ROOT)} tips={len(tips)}")

    # Mirror combined report
    combined = META / "combined_report.json"
    META.mkdir(parents=True, exist_ok=True)
    combined.write_text(
        json.dumps(
            {
                "ok": True,
                "pitcher": PITCHER,
                "angle_reports": [
                    {k: v for k, v in r.items() if k != "tips"} | {"n_tips": r.get("n_tips"), "tip_titles": [t.get("title") for t in (r.get("tips") or [])]}
                    for r in angle_reports
                ],
                "published_tips": tips,
            },
            indent=2,
            default=str,
        )
    )


def deploy() -> dict[str, Any]:
    log("DEPLOY → PreFlightPitchTips main + gh-pages")
    tmp = Path("/tmp/PreFlightPitchTips_lbprc")
    if tmp.exists():
        shutil.rmtree(tmp, ignore_errors=True)
    env_local = {**os.environ, "GIT_LFS_SKIP_SMUDGE": "1"}
    r = subprocess.run(
        [
            "git",
            "clone",
            "--filter=blob:none",
            "--sparse",
            "--depth",
            "1",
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
        ("main", "Publish LBPRC Nelvin Fuentes dual-angle (CF behind-2B + LowHome/X4) tips"),
        ("gh-pages", "Deploy LBPRC Nelvin Fuentes dual-angle tips to GitHub Pages"),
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


def patch_merge_demo_roster() -> None:
    path = CV / "preflight" / "merge_demo.py"
    text = path.read_text()
    if '"mayaguez"' not in text:
        text = text.replace(
            '    "monclova": {\n'
            '        "name": "Acereros de Monclova",\n'
            '        "abbr": "MVA",\n'
            '        "league": "LMB",\n'
            '        "leagueBadge": "LMB 🇲🇽",\n'
            '        "division": "Zona Norte"\n'
            "    },\n"
            "}",
            '    "monclova": {\n'
            '        "name": "Acereros de Monclova",\n'
            '        "abbr": "MVA",\n'
            '        "league": "LMB",\n'
            '        "leagueBadge": "LMB 🇲🇽",\n'
            '        "division": "Zona Norte"\n'
            "    },\n"
            '    "mayaguez": {\n'
            '        "name": "Indios de Mayagüez",\n'
            '        "abbr": "MAY",\n'
            '        "league": "LBPRC",\n'
            '        "leagueBadge": "LBPRC 🇵🇷",\n'
            '        "division": "Puerto Rico Winter League"\n'
            "    },\n"
            "}",
        )
    entry = f'    "{PITCHER["name"]}": ("{PITCHER["slug"]}", "mayaguez", "{PITCHER["throws"]}"),\n'
    if f'"{PITCHER["name"]}"' not in text:
        text = text.replace(
            '    "Wilmer Ríos": ("wilmer_rios", "monclova", "R"),\n',
            '    "Wilmer Ríos": ("wilmer_rios", "monclova", "R"),\n' + entry,
        )
    path.write_text(text)


def main() -> int:
    t0 = time.time()
    META.mkdir(parents=True, exist_ok=True)
    timing: dict[str, Any] = {
        "started_unix": t0,
        "started_iso": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "pitcher": PITCHER["name"],
        "why_good": PITCHER["why_good"],
        "max_clips": MAX_CLIPS,
    }
    save_timing(timing)
    log(f"START {PITCHER['name']} dual-angle max_clips={MAX_CLIPS}")
    patch_merge_demo_roster()

    angle_reports: list[dict[str, Any]] = []
    for angle in ANGLES:
        t_a = time.time()
        log(f"INGEST {angle['key']} require={angle['require']}")
        ing = ingest_angle(angle, max_clips=MAX_CLIPS)
        timing[f"ingest_{angle['key']}"] = {
            "min": round((time.time() - t_a) / 60, 2),
            "n_clips": ing["n_clips"],
            "angles": ing["angles"],
            "n_pool": ing["n_pool"],
            "errors": ing["errors"][:8],
        }
        save_timing(timing)
        log(f"INGEST DONE {angle['key']} clips={ing['n_clips']} angles={ing['angles']}")
        if ing["n_clips"] < 4:
            log(f"WARN few clips for {angle['key']} — continuing")
        t_t = time.time()
        log(f"TRACK+MINE {angle['key']}")
        rep = track_and_mine(ing)
        timing[f"track_{angle['key']}"] = {
            "min": round((time.time() - t_t) / 60, 2),
            "n_tracked": rep.get("n_tracked"),
            "n_tips": rep.get("n_tips"),
            "fail_reasons": rep.get("fail_reasons"),
        }
        save_timing(timing)
        log(
            f"TRACK DONE {angle['key']} tracked={rep.get('n_tracked')} "
            f"tips={rep.get('n_tips')} fails={rep.get('fail_reasons')}"
        )
        # Best-effort primitives
        subprocess.call(
            [PYTHON, "-u", "-m", "preflight.primitives", "--run-dir", str(ing["work"])],
            cwd=str(CV),
            env=env(),
        )
        angle_reports.append(rep)

    t_pub = time.time()
    publish(angle_reports)
    timing["publish_min"] = round((time.time() - t_pub) / 60, 2)
    save_timing(timing)

    t_dep = time.time()
    dep = deploy()
    timing["deploy"] = dep
    timing["deploy_min"] = round((time.time() - t_dep) / 60, 2)
    timing["wall_min"] = round((time.time() - t0) / 60, 2)
    save_timing(timing)
    log(f"DONE wall_min={timing['wall_min']} deploy_ok={dep.get('ok')}")
    (META / "final.json").write_text(json.dumps({"timing": timing, "reports": [
        {k: r.get(k) for k in ("angle_key", "n_clips", "n_tracked", "n_tips", "synergy_angles", "fail_reasons")}
        for r in angle_reports
    ]}, indent=2, default=str))
    return 0 if dep.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
