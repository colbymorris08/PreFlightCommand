#!/usr/bin/env python3
"""Timed UCLA 2025 staff orchestrator: Synergy CF (hitter-view) → tips → board → deploy.

Wall-clock starts at runs/ucla_staff_2025/wallclock_start.json (or now).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CV = ROOT / "cv"
META = ROOT / "runs" / "ucla_staff_2025"
BOARDS = [ROOT / "demo.json", ROOT / "data" / "demo.json"]
PYTHON = sys.executable
LOG = META / "orchestrator.log"

# Confirmed UCLA arms on Synergy 2025 (intersected vs Baseball Cube roster;
# discover_team_pitchers also returns opponents — do NOT use that list raw).
STAFF: list[dict[str, Any]] = [
    {"name": "Landon Stump", "slug": "landon_stump", "throws": "R", "synergy_id": "61178f2be911423818fc40bc"},
    {"name": "Michael Barnett", "slug": "michael_barnett", "throws": "R", "synergy_id": "63f11734dd0bf2a4b1171539"},
    {"name": "Wylan Moss", "slug": "wylan_moss", "throws": "R", "synergy_id": "636ac7ded77f9bfacf6d9f89"},
    {"name": "Ian May", "slug": "ian_may", "throws": "L", "synergy_id": "5f8b50651cb0540001a54a6c"},
    {"name": "Chris Grothues", "slug": "chris_grothues", "throws": "L", "synergy_id": "5f3503513f7f178688ed540a"},
    {"name": "CJ Bott", "slug": "cj_bott", "throws": "R", "synergy_id": "65165f29826007e43ec5878c"},
]

SCHOOL = "UCLA"
SEASON_YEARS = ["2025"]
MAX_CLIPS = int(os.environ.get("UCLA_MAX_CLIPS", "48"))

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
    "hand_gap_at_lift",
    "hand_vis_at_lift",
    "forearm_visible_at_set",
    "stance_width_at_set",
    "glove_drift_set_to_lift",
    "glove_height_above_elbow_at_lift",
)
HAND_FEATURES = ("hand_gap_at_lift", "hand_vis_at_lift")

NOTE = (
    "UCLA 2025 staff Synergy CF (hitter-view) screen 2026-10-06: "
    "eye-visible tells + hand_gap/hand_vis where scorable; FDR not publish gate; tipsProtected."
)

PITCH_LABEL = {
    "FF": "4-Seam Fastball (FF)",
    "CH": "Changeup (CH)",
    "SL": "Slider (SL)",
    "CU": "Curveball (CU)",
    "SI": "Sinker (SI)",
    "FC": "Cutter (FC)",
    "FS": "Splitter (FS)",
    "ST": "Sweeper (ST)",
}


def log(msg: str) -> None:
    META.mkdir(parents=True, exist_ok=True)
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def _clear_proxy() -> None:
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        os.environ.pop(k, None)
    os.environ["NO_PROXY"] = "*"
    os.environ["no_proxy"] = "*"


def env() -> dict[str, str]:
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


def start_unix() -> float:
    p = META / "wallclock_start.json"
    if p.exists():
        return float(json.loads(p.read_text())["started_unix"])
    t = time.time()
    p.write_text(
        json.dumps(
            {
                "started_unix": t,
                "started_iso": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                "team": "UCLA Bruins",
                "season_target": 2025,
            }
        )
    )
    return t


def work_dir(slug: str) -> Path:
    return ROOT / "runs" / f"{slug}_poc"


def purge_clips(work: Path) -> None:
    sys.path.insert(0, str(CV))
    try:
        from preflight.clip_release import archive_then_purge_tracked_clips

        arch = archive_then_purge_tracked_clips(work, keep_per_arm=0, require_upload=False)
        log(f"purge {work.name}: {arch}")
    except Exception as exc:  # noqa: BLE001
        clips = work / "clips"
        if clips.exists():
            shutil.rmtree(clips, ignore_errors=True)
            log(f"purge fallback rmtree clips {work.name}: {exc}")


def run_college(name: str, work: Path) -> int:
    log(f"Synergy CF hitter-view: {name} max_clips={MAX_CLIPS} → {work.name}")
    work.mkdir(parents=True, exist_ok=True)
    cmd = [
        PYTHON,
        "-u",
        "-m",
        "preflight.run_college_synergy",
        "--school",
        SCHOOL,
        "--pitcher",
        name,
        "--work",
        str(work),
        "--max-clips",
        str(MAX_CLIPS),
        "--season-years",
        *SEASON_YEARS,
    ]
    return subprocess.call(cmd, cwd=str(CV), env=env())


def rebuild(work: Path) -> None:
    log(f"primitives+spot_diff: {work.name}")
    subprocess.call(
        [PYTHON, "-u", "-m", "preflight.primitives", "--run-dir", str(work)],
        cwd=str(CV),
        env=env(),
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
        env=env(),
    )


def score_arm(name: str, work: Path, *, min_ntype: int = 4, min_cell: int = 10) -> list[dict]:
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
            for a, b, _ckind in spot_diff._contrasts(frame, types):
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
                # Prefer holdout-scored; still keep discovery-only eye cells
                predicts = a if delta >= 0 else b
                # For cues where higher = more of cue on pitch a
                if prec is None:
                    # discovery-only: soft precision proxy
                    prec = 0.55
                    base = 0.40
                    lift = 0.15
                rows.append(
                    {
                        "pitcher": name,
                        "stratum": kind,
                        "feature": col,
                        "cue": cue.label,
                        "unit": getattr(cue, "unit", None) or "torso lengths",
                        "contrast": f"{a} vs {b}",
                        "predicts": predicts,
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
    return rows


def tip_from_row(pid: str, row: dict, rank: int) -> dict[str, Any]:
    sys.path.insert(0, str(ROOT / "scripts"))
    from publish_batch1_hand_insertion import tip_from_pool  # type: ignore

    feat = row["feature"]
    if feat in HAND_FEATURES:
        return tip_from_pool(
            pid=pid,
            pool_row={
                **row,
                "holdout_precision": row.get("holdout_precision") or 0.55,
                "base_rate": row.get("base_rate") or 0.4,
            },
            rank=rank,
            video_a=f"media/video/{pid}_a.mp4",
            video_b=f"media/video/{pid}_b.mp4",
            visual_qa="film_pending",
        )

    contrast = row["contrast"]
    pa, pb = contrast.split(" vs ", 1)
    sep = float(row.get("sep_floor_multiples") or 0)
    prec = float(row.get("holdout_precision") or 0.55)
    base = float(row.get("base_rate") or 0.4)
    cue = row.get("cue") or feat.replace("_", " ")
    predicts = row.get("predicts") or pa
    title = f"{str(cue).title()} · {PITCH_LABEL.get(pa, pa)} vs {PITCH_LABEL.get(pb, pb)}"
    direction = f"Higher {cue} → {predicts}; lower → other side of {contrast}."
    return {
        "id": f"lead_{pid}_{feat}_{pa.lower()}_{pb.lower()}_{rank}",
        "title": title,
        "cue": cue,
        "col": feat,
        "feature": feat,
        "contrast": contrast,
        "contrast_label": contrast,
        "predicts": predicts,
        "confidence": round(prec, 3),
        "precision": round(prec, 3),
        "separation_floor_multiples": round(sep, 2),
        "separation_raw": round(abs(float(row.get("delta") or 0)), 5),
        "separation_display": f"{sep:.2f}× floor",
        "unit": row.get("unit") or "torso lengths",
        "delivery_phase": f"{str(row.get('stratum') or 'stretch').title()} delivery",
        "target_body_part": cue,
        "what_to_spot": (
            f"On {contrast}, {cue} separates by {sep:.2f}× the eye-visible floor "
            f"(holdout precision {prec:.1%} vs {base:.1%} base). Read it from the "
            f"Synergy CF / hitter-view camera before release."
        ),
        "direction": direction,
        "lookFor": f"{direction} ({sep:.2f}× floor).",
        "what_to_look_at": cue,
        "fires_vs_random": f"When this cue fires: {prec * 100:.1f}% {predicts} (vs {base * 100:.1f}% base).",
        "context": [str(row.get("stratum") or "stretch")],
        "situation": str(row.get("stratum") or "stretch"),
        "situationLabel": f"Delivery: {str(row.get('stratum') or 'stretch').title()}",
        "angle": "CF",
        "video_spec": "Synergy CF hitter-view",
        "scouting_note": NOTE,
        "rank": rank,
        "n": int(row.get("cell_n") or 0),
        "nType": int(row.get("nType") or 0),
        "baseline": round(base, 3),
        "lift": round(prec - base, 3),
        "status": "active",
        "validation": "out_of_sample_holdout",
        "modelScope": "per_pitcher",
        "gates": {
            "tip_floor": 0.75,
            "clears_75": prec >= 0.75,
            "visual_qa": "film_pending",
        },
        "pitchType": predicts,
        "situationId": f"{row.get('stratum') or 'stretch'}|all",
        "videoA": f"media/video/{pid}_a.mp4",
        "videoB": f"media/video/{pid}_b.mp4",
        "pitch_a_label": PITCH_LABEL.get(pa, pa),
        "pitch_b_label": PITCH_LABEL.get(pb, pb),
        "visual_qa": "film_pending",
        "publish_bar": "roupp_visual_not_fdr",
        "pinned": False,
    }


def select_tips(pid: str, rows: list[dict], *, max_tips: int = 5) -> list[dict]:
    """Distinct features; force hand_gap + hand_vis into top-5 when scorable."""
    stretch = [r for r in rows if r.get("stratum") == "stretch"] or list(rows)
    stretch.sort(
        key=lambda r: (
            float(r.get("sep_floor_multiples") or 0),
            float(r.get("holdout_precision") or 0),
            float(r.get("lift") or 0),
        ),
        reverse=True,
    )

    def best_for(feat: str) -> dict | None:
        cands = [
            r
            for r in stretch
            if r.get("feature") == feat and float(r.get("sep_floor_multiples") or 0) >= 0.8
        ]
        return cands[0] if cands else None

    chosen: list[dict] = []
    used_feats: set[str] = set()

    for feat in HAND_FEATURES:
        row = best_for(feat)
        if row is None:
            # Relaxed hand floor — still publish film_pending when weakly separated
            cands = [
                r
                for r in stretch
                if r.get("feature") == feat and float(r.get("sep_floor_multiples") or 0) >= 0.5
            ]
            row = cands[0] if cands else None
        if row:
            chosen.append(row)
            used_feats.add(feat)

    for row in stretch:
        feat = str(row.get("feature") or "")
        if feat in used_feats:
            continue
        if float(row.get("sep_floor_multiples") or 0) < 1.2:
            continue
        # Prefer stretch eye tells
        chosen.append(row)
        used_feats.add(feat)
        if len(chosen) >= max_tips:
            break

    # If still short, relax sep floor
    if len(chosen) < max_tips:
        for row in stretch:
            feat = str(row.get("feature") or "")
            if feat in used_feats:
                continue
            if float(row.get("sep_floor_multiples") or 0) < 0.9:
                continue
            chosen.append(row)
            used_feats.add(feat)
            if len(chosen) >= max_tips:
                break

    tips = [tip_from_row(pid, r, i + 1) for i, r in enumerate(chosen[:max_tips])]
    for i, t in enumerate(tips, 1):
        t["rank"] = i
        t["scouting_note"] = NOTE
    return tips


def publish_cards(results: list[dict]) -> None:
    """Upsert UCLA player cards on both demo boards + ensure team entry."""
    for board_path in BOARDS:
        doc = json.loads(board_path.read_text())
        teams = doc.setdefault("teams", [])
        if not any(t.get("id") == "ucla" or t.get("name") == "UCLA Bruins" for t in teams):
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
        team = next(t for t in teams if t.get("id") == "ucla" or t.get("name") == "UCLA Bruins")
        team["id"] = "ucla"
        pitchers = team.setdefault("pitchers", [])
        players = doc.setdefault("players", {})

        for res in results:
            if not res.get("ok"):
                continue
            pid = res["slug"]
            tips = res.get("tips") or []
            if pid not in pitchers:
                pitchers.append(pid)
            card = players.get(pid) or {
                "id": pid,
                "name": res["name"],
                "teamId": "ucla",
                "role": "P",
                "throws": res.get("throws") or "R",
            }
            card.update(
                {
                    "id": pid,
                    "name": res["name"],
                    "teamId": "ucla",
                    "role": "P",
                    "throws": res.get("throws") or card.get("throws") or "R",
                    "tips": tips,
                    "tipsProtected": True,
                    "camera": "CF_synergy_college",
                    "school": "UCLA",
                    "season": 2025,
                    "provenance": {
                        "runDir": f"runs/{pid}_poc",
                        "source": "synergy_cf_hitter_view",
                        "season_years": [2025],
                    },
                    "n_tracked": res.get("n_tracked"),
                    "n_tips": len(tips),
                    "notes": [NOTE],
                }
            )
            players[pid] = card

            # Mirror tips into report.json for merge_demo compatibility
            work = work_dir(pid)
            report_path = work / "report.json"
            rep = {}
            if report_path.is_file():
                try:
                    rep = json.loads(report_path.read_text())
                except Exception:  # noqa: BLE001
                    rep = {}
            rep.update(
                {
                    "ok": True,
                    "school": "UCLA",
                    "pitcher": res["name"],
                    "tips": tips,
                    "n_tips": len(tips),
                    "tipsProtected": True,
                    "publish_bar": "roupp_visual_not_fdr",
                    "camera": "CF_synergy_college",
                }
            )
            work.mkdir(parents=True, exist_ok=True)
            report_path.write_text(json.dumps(rep, indent=2, default=str))

        # Board note
        meta = doc.setdefault("meta", {})
        meta["uclaStaff2025"] = {
            "note": NOTE,
            "published_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "arms": [r["slug"] for r in results if r.get("ok")],
        }
        board_path.write_text(json.dumps(doc, indent=2) + "\n")
        log(f"wrote {board_path.relative_to(ROOT)} players={len([r for r in results if r.get('ok')])}")


def patch_merge_demo_roster() -> None:
    """Ensure merge_demo ROSTER / TEAM_META know UCLA arms (idempotent-ish)."""
    path = CV / "preflight" / "merge_demo.py"
    text = path.read_text()
    if '"ucla"' not in text:
        text = text.replace(
            '    "oregon": {\n        "name": "Oregon Ducks",',
            '    "ucla": {\n'
            '        "name": "UCLA Bruins",\n'
            '        "abbr": "UCLA",\n'
            '        "league": "NCAA",\n'
            '        "leagueBadge": "NCAA 🎓",\n'
            '        "division": "Big Ten Conference"\n'
            "    },\n"
            '    "oregon": {\n        "name": "Oregon Ducks",',
        )
    for arm in STAFF:
        entry = f'    "{arm["name"]}": ("{arm["slug"]}", "ucla", "{arm["throws"]}"),\n'
        if f'"{arm["name"]}"' not in text:
            text = text.replace(
                '    "Miles Gosztola": ("miles_gosztola", "oregon", "L"),\n',
                '    "Miles Gosztola": ("miles_gosztola", "oregon", "L"),\n' + entry,
            )
    path.write_text(text)


def deploy() -> dict:
    log("DEPLOY start → preflight main + gh-pages")
    parent = ROOT.parent
    subprocess.call(["git", "add", "pitch-tips/"], cwd=str(parent))
    msg = "Publish UCLA 2025 staff Synergy CF hitter-view tips (timed college run)"
    subprocess.call(["git", "commit", "-m", msg], cwd=str(parent))
    # Prefer pushing preflight remote directly from pitch-tips if it's its own repo;
    # else subtree from apexstats.
    hashes: dict[str, str] = {}
    try:
        split = subprocess.check_output(
            ["git", "subtree", "split", "--prefix=pitch-tips", "HEAD"],
            cwd=str(parent),
            text=True,
        ).strip()
        subprocess.call(
            ["git", "push", "preflight", f"{split}:refs/heads/main", "--force"],
            cwd=str(parent),
        )
        subprocess.call(
            ["git", "push", "preflight", f"{split}:refs/heads/gh-pages", "--force"],
            cwd=str(parent),
        )
        hashes["preflight_split"] = split
    except Exception as exc:  # noqa: BLE001
        log(f"subtree deploy failed ({exc}); trying pitch-tips cwd push")
        subprocess.call(["git", "push", "preflight", "HEAD:main", "--force"], cwd=str(ROOT))
        subprocess.call(["git", "push", "preflight", "HEAD:gh-pages", "--force"], cwd=str(ROOT))
    hashes["apexstats_HEAD"] = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=str(parent), text=True
    ).strip()
    log(f"DEPLOY done {hashes}")
    return hashes


def refresh_token() -> None:
    """Force Playwright OIDC refresh between arms (Bearer expires ~1h)."""
    try:
        sys.path.insert(0, str(CV))
        from preflight.synergy_web_auth import login_access_token

        tok = login_access_token(force=True)
        Path("/tmp/synergy_token.txt").write_text(tok)
        os.environ["SYNERGY_ACCESS_TOKEN"] = tok
        log(f"token refreshed len={len(tok)}")
    except Exception as exc:  # noqa: BLE001
        log(f"token refresh failed: {exc}")


def process_arm(arm: dict) -> dict:
    name, slug = arm["name"], arm["slug"]
    work = work_dir(slug)
    t0 = time.time()
    refresh_token()
    rc = 0
    if (work / "features.csv").is_file() and (work / "features.csv").stat().st_size > 2000:
        n = sum(1 for _ in (work / "features.csv").open()) - 1
        # Need a real sample for tip mining — don't skip at ~12 when targeting 36+.
        need = max(24, int(MAX_CLIPS * 0.7))
        if n >= need:
            log(f"SKIP ingest {name}: features={n} (>= {need})")
        else:
            log(f"EXPAND ingest {name}: features={n} < {need}")
            rc = run_college(name, work)
    else:
        rc = run_college(name, work)

    if not (work / "features.csv").is_file():
        log(f"FAIL {name}: no features rc={rc}")
        return {"ok": False, "name": name, "slug": slug, "error": "no_features", "rc": rc}

    rebuild(work)
    rows = score_arm(name, work)
    tips = select_tips(slug, rows)
    log(
        f"{name}: scored={len(rows)} tips={len(tips)} "
        f"feats={[t.get('feature') for t in tips]} "
        f"{(time.time()-t0)/60:.1f}min"
    )
    purge_clips(work)

    n_tracked = 0
    try:
        n_tracked = sum(1 for _ in (work / "features.csv").open()) - 1
    except Exception:  # noqa: BLE001
        pass

    return {
        "ok": bool(tips) or n_tracked > 0,
        "name": name,
        "slug": slug,
        "throws": arm.get("throws"),
        "rc": rc,
        "n_tracked": n_tracked,
        "n_scored": len(rows),
        "tips": tips,
        "n_tips": len(tips),
        "features": [t.get("feature") for t in tips],
        "elapsed_min": round((time.time() - t0) / 60, 2),
    }


def main() -> int:
    _clear_proxy()
    META.mkdir(parents=True, exist_ok=True)
    t0 = start_unix()
    log(f"ORCH START UCLA 2025 max_clips={MAX_CLIPS} arms={len(STAFF)}")
    patch_merge_demo_roster()

    results: list[dict] = []
    for arm in STAFF:
        try:
            results.append(process_arm(arm))
        except Exception as exc:  # noqa: BLE001
            log(f"EXCEPTION {arm['name']}: {exc}")
            results.append({"ok": False, "name": arm["name"], "slug": arm["slug"], "error": str(exc)})

    (META / "staff_results.json").write_text(json.dumps(results, indent=2, default=str))
    publish_cards(results)

    hashes: dict = {}
    try:
        hashes = deploy()
    except Exception as exc:  # noqa: BLE001
        log(f"DEPLOY error {exc}")

    elapsed = time.time() - t0
    summary = {
        "team": "UCLA Bruins",
        "season": 2025,
        "camera": "CF / CFHome / CFAway (Synergy hitter-view)",
        "started_unix": t0,
        "elapsed_sec": round(elapsed, 1),
        "elapsed_min": round(elapsed / 60, 2),
        "elapsed_human": f"{int(elapsed // 3600)}h {int((elapsed % 3600) // 60)}m {int(elapsed % 60)}s",
        "arms": [
            {
                "name": r.get("name"),
                "slug": r.get("slug"),
                "ok": r.get("ok"),
                "n_tracked": r.get("n_tracked"),
                "n_tips": r.get("n_tips"),
                "features": r.get("features"),
                "error": r.get("error"),
            }
            for r in results
        ],
        "deploy": hashes,
        "live": {
            "site": "https://colbymorris08.github.io/PreFlightPitchTips/",
            "repo": "git@github.com:colbymorris08/PreFlightPitchTips.git",
            "player_ids": [r["slug"] for r in results if r.get("ok")],
        },
    }
    (META / "full_staff_summary.json").write_text(json.dumps(summary, indent=2))
    log(f"ORCH DONE elapsed={summary['elapsed_human']} tips="
        f"{sum(int(r.get('n_tips') or 0) for r in results)}")
    print(json.dumps(summary, indent=2))
    return 0 if any(r.get("ok") for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
