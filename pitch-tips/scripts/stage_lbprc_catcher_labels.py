#!/usr/bin/env python3
"""Stage an LBPRC CF labeling pack for catcher_mitt + plate.

Pulls Synergy CF clips via gameIds (pitcher-only filter often returns only
AsLogged), spreads across Santurce 2025-26 nights plus a few other LBPRC parks,
extracts set/pre-pitch stills, and writes an interleaved manifest for label.html.

Usage
-----
    PYTHONPATH=cv python3 scripts/stage_lbprc_catcher_labels.py
    PYTHONPATH=cv python3 scripts/stage_lbprc_catcher_labels.py --target 200 --dry-run
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import sys
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CV = ROOT / "cv"
sys.path.insert(0, str(CV))

from preflight.synergy_events import (  # noqa: E402
    ANGLE_MODE_CF,
    EVENTS_FILTER_URL,
    LOGGING_PHASE_PITCH,
    _api_post,
    _track_angle,
    download_event_clip,
    is_cf_angle,
)
from preflight.synergy_web_auth import login_access_token  # noqa: E402

LEAGUE_LBPRC = "5dd2cbcc4b8b50a3e8e46172"
SEASON_2025 = "6785e5e9501a906266421884"  # 2025-26 winter

# Primary + secondary parks for night/park diversity.
TEAMS: list[tuple[str, str, str]] = [
    ("Cangrejeros de Santurce", "5dd2cf384b8b50a3e8e461bc", "SAN"),
    ("Indios de Mayagüez", "5dd2ceb04b8b50a3e8e461ae", "MAY"),
    ("Criollos de Caguas", "5dd2ce614b8b50a3e8e461a2", "CAG"),
    ("Senadores de San Juan", "67080ee4004b3d1070e35804", "SSJ"),
]

OUT_IMG_DIR = ROOT / "media" / "detection" / "catcher_target_lbprc"
OUT_MANIFEST = ROOT / "data" / "label_manifest_catcher_lbprc.json"
CLIP_WORK = ROOT / "runs" / "lbprc_catcher_label_clips"

CLASSES = [
    {"id": "catcher_mitt", "label": "Catcher mitt (the target he sets)", "color": "#00e5ff"},
    {"id": "plate", "label": "Home plate (the reference)", "color": "#ffd400"},
]

# Set / early delivery span on ~8s Synergy CF clips (pre-pitch mitt set).
STILL_FRACS = (0.28, 0.38, 0.46)

# Right-weighted crop. The first pack ended at x=0.82 and cut the catcher
# off the right edge of CF (behind-2B looking home), so many frames had no mitt.
# Keep the plate and mitt, which sit center-right / low.
CROP = (0.32, 0.22, 0.995, 0.98)
CROP_UPSCALE = 1.5


def _env() -> None:
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        os.environ.pop(k, None)
    os.environ["NO_PROXY"] = "*"
    os.environ["no_proxy"] = "*"
    pw = ROOT / ".pw-browsers"
    if not (pw / "chromium_headless_shell-1155").exists():
        home_pw = Path.home() / "Library/Caches/ms-playwright"
        if home_pw.exists():
            pw = home_pw
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(pw)
    tok = Path("/tmp/synergy_token.txt")
    if tok.is_file() and "SYNERGY_ACCESS_TOKEN" not in os.environ:
        os.environ["SYNERGY_ACCESS_TOKEN"] = tok.read_text().strip()


def team_schedule(team_id: str, *, token: str) -> list[dict[str, Any]]:
    url = (
        "https://operations.synergysportstech.com/api/customer/game/schedule"
        f"?leagueIds[0]={LEAGUE_LBPRC}&seasonIds[0]={SEASON_2025}&teamId={team_id}"
    )
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": "PreflightLBPRC/0.1",
        },
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        doc = json.loads(resp.read().decode("utf-8"))
    rows = doc.get("result") if isinstance(doc, dict) else doc
    return rows if isinstance(rows, list) else []


def event_has_literal_cf(ev: dict[str, Any]) -> bool:
    tracks = ((ev.get("videoGroup") or {}).get("videoTracks")) or []
    for t in tracks:
        a = _track_angle(t)
        if is_cf_angle(a) and str(a).lower().startswith("cf"):
            return True
    return False


def pitcher_of(ev: dict[str, Any]) -> tuple[str, str]:
    """LBPRC lineup uses nameFirst/nameLast; NCAA often uses firstName/lastName."""
    p = (((ev.get("defense") or {}).get("lineup") or {}).get("pitcher") or {})
    pid = str(p.get("id") or "")
    name = str(p.get("name") or "").strip()
    if not name:
        first = str(
            p.get("nameFirst") or p.get("firstName") or ""
        ).strip()
        last = str(p.get("nameLast") or p.get("lastName") or "").strip()
        name = f"{first} {last}".strip() or "Unknown"
    return pid, name


def is_team_home(g: dict[str, Any], team_id: str) -> bool:
    """Operations schedule: isOpponentAway=True ⇒ this team is home."""
    if "isOpponentAway" in g:
        return bool(g.get("isOpponentAway"))
    home_id = str(((g.get("homeTeam") or {}).get("id")) or "")
    return home_id == team_id


def game_label(g: dict[str, Any], team_abbr: str) -> str:
    date = str(g.get("gameDate") or "")[:10]
    opp = g.get("opponent") or {}
    opp_abbr = opp.get("abbr") or opp.get("abbreviation") or opp.get("name") or "?"
    # Prefer explicit home/away when present on event-enriched games.
    home = g.get("homeTeam") or {}
    away = g.get("awayTeam") or {}
    if home or away:
        hn = home.get("abbreviation") or home.get("abbr") or home.get("name") or "?"
        an = away.get("abbreviation") or away.get("abbr") or away.get("name") or "?"
        return f"{date} {an}@{hn}"
    # Schedule shape: opponent + isOpponentAway relative to the queried team.
    if bool(g.get("isOpponentAway")):
        return f"{date} {opp_abbr}@{team_abbr}"
    return f"{date} {team_abbr}@{opp_abbr}"


def park_from_event(ev: dict[str, Any]) -> tuple[str, str]:
    """Return (home_team_name, home_abbr_or_id) as park proxy."""
    game = ev.get("game") or {}
    home = game.get("homeTeam") or {}
    name = str(home.get("name") or home.get("fullName") or "unknown")
    hid = str(home.get("id") or "")[:8]
    return name, hid


def collect_cf_candidates(
    *,
    token: str,
    max_games_per_team: int,
    events_per_game: int,
    rng: random.Random,
) -> list[dict[str, Any]]:
    """Return CF pitch events stratified across teams/games/pitchers."""
    cands: list[dict[str, Any]] = []
    seen_eid: set[str] = set()

    for team_name, team_id, abbr in TEAMS:
        games = team_schedule(team_id, token=token)
        games = sorted(games, key=lambda g: str(g.get("gameDate") or ""))
        # Prefer home games for that park; keep some road for opponent parks.
        home_games = [g for g in games if is_team_home(g, team_id)]
        road_games = [g for g in games if not is_team_home(g, team_id)]

        def spaced(seq: list, n: int) -> list:
            if not seq:
                return []
            if len(seq) <= n:
                return list(seq)
            step = max(1, len(seq) // n)
            out = seq[::step][:n]
            return out

        # More weight on Santurce home; others fill park diversity.
        home_n = max_games_per_team if abbr == "SAN" else max(3, max_games_per_team // 2)
        road_n = max(0, max_games_per_team - home_n)
        probe = spaced(home_games, home_n) + spaced(road_games, road_n + 2)

        cf_games: list[dict[str, Any]] = []
        for g in probe:
            if len(cf_games) >= max_games_per_team:
                break
            gid = str(g.get("id") or "")
            if not gid:
                continue
            try:
                doc = _api_post(
                    EVENTS_FILTER_URL,
                    {
                        "gameIds": [gid],
                        "loggingPhases": [LOGGING_PHASE_PITCH],
                        "take": 120,
                    },
                    token=token,
                )
            except Exception as e:  # noqa: BLE001
                print(f"  skip game {gid[:12]}…: {e}")
                continue
            rows = [ev for ev in (doc.get("result") or []) if event_has_literal_cf(ev)]
            if not rows:
                continue
            g = dict(g)
            g["_cf_events"] = rows
            g["_team_name"] = team_name
            g["_team_abbr"] = abbr
            g["_team_id"] = team_id
            g["_is_home"] = is_team_home(g, team_id)
            cf_games.append(g)
            print(
                f"  {abbr} CF game {game_label(g, abbr)}  events_cf={len(rows)}  "
                f"{'HOME' if g['_is_home'] else 'ROAD'}"
            )

        for g in cf_games:
            rows = list(g["_cf_events"])
            rng.shuffle(rows)
            by_pitcher: dict[str, list] = defaultdict(list)
            for ev in rows:
                pid, _ = pitcher_of(ev)
                if pid:
                    by_pitcher[pid].append(ev)
            buckets = [by_pitcher[k] for k in sorted(by_pitcher, key=lambda x: -len(by_pitcher[x]))]
            picked = 0
            while picked < events_per_game and any(buckets):
                for b in buckets:
                    if picked >= events_per_game:
                        break
                    if not b:
                        continue
                    ev = b.pop(0)
                    eid = str(ev.get("id") or "")
                    if not eid or eid in seen_eid:
                        continue
                    seen_eid.add(eid)
                    pid, pname = pitcher_of(ev)
                    pitch = ev.get("pitch") or {}
                    park_name, park_id = park_from_event(ev)
                    cands.append(
                        {
                            "event": ev,
                            "event_id": eid,
                            "pitcher_id": pid,
                            "pitcher": pname,
                            "team": g["_team_name"],
                            "team_abbr": g["_team_abbr"],
                            "park": park_name,
                            "park_id": park_id,
                            "game_id": str(g.get("id") or ""),
                            "game_date": str(g.get("gameDate") or "")[:10],
                            "game_label": game_label(g, abbr),
                            "home": bool(g["_is_home"]),
                            "pitch_kind": str(pitch.get("pitchKind") or "?"),
                        }
                    )
                    picked += 1
        print(f"  {abbr}: kept {sum(1 for c in cands if c['team_abbr']==abbr)} candidates")

    return cands


def select_balanced(
    cands: list[dict[str, Any]], *, target_clips: int, rng: random.Random
) -> list[dict[str, Any]]:
    """Round-robin across pitchers, then games, for park/pitcher diversity."""
    by_pitcher: dict[str, list] = defaultdict(list)
    for c in cands:
        by_pitcher[c["pitcher"]].append(c)
    for v in by_pitcher.values():
        rng.shuffle(v)
    order = sorted(by_pitcher, key=lambda p: -len(by_pitcher[p]))
    chosen: list[dict[str, Any]] = []
    while len(chosen) < target_clips:
        progressed = False
        for p in order:
            if len(chosen) >= target_clips:
                break
            pool = by_pitcher[p]
            if not pool:
                continue
            # Prefer a game not already heavily represented.
            game_counts = Counter(x["game_id"] for x in chosen)
            pool.sort(key=lambda c: game_counts[c["game_id"]])
            chosen.append(pool.pop(0))
            progressed = True
        if not progressed:
            break
    return chosen


def crop_frame(frame):
    import cv2

    h, w = frame.shape[:2]
    x0, y0, x1, y1 = CROP
    sub = frame[int(y0 * h) : int(y1 * h), int(x0 * w) : int(x1 * w)]
    if CROP_UPSCALE != 1.0 and sub.size:
        sub = cv2.resize(
            sub, None, fx=CROP_UPSCALE, fy=CROP_UPSCALE, interpolation=cv2.INTER_CUBIC
        )
    return sub


def extract_stills(clip: Path, fracs: tuple[float, ...], per_clip: int) -> list[tuple[int, Any]]:
    import cv2

    cap = cv2.VideoCapture(str(clip))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    out: list[tuple[int, Any]] = []
    if n <= 0:
        cap.release()
        return out
    for f in fracs[:per_clip]:
        fi = int(max(0, min(n - 1, n * f)))
        cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
        ok, frame = cap.read()
        if not ok:
            continue
        out.append((fi, crop_frame(frame)))
    cap.release()
    return out


def interleave_by_pitcher(frames: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_p: dict[str, list] = defaultdict(list)
    for f in frames:
        by_p[f["pitcher"]].append(f)
    keys = sorted(by_p, key=lambda p: -len(by_p[p]))
    out: list[dict[str, Any]] = []
    while any(by_p[k] for k in keys):
        for k in keys:
            if by_p[k]:
                out.append(by_p[k].pop(0))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=200, help="stills to emit")
    ap.add_argument("--per-clip", type=int, default=2)
    ap.add_argument("--max-games-per-team", type=int, default=8)
    ap.add_argument("--events-per-game", type=int, default=10)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--keep-clips", action="store_true", help="do not delete mp4s after stills")
    ap.add_argument("--append", action="store_true", help="keep existing stills; manifest is only the new frames")
    ap.add_argument("--exclude-ids", type=Path, default=None, help="JSON list of event-id prefixes to skip")
    a = ap.parse_args(argv)

    _env()
    rng = random.Random(a.seed)
    target_clips = max(1, (a.target + a.per_clip - 1) // a.per_clip)

    print("auth…")
    tok = login_access_token(force=True)
    Path("/tmp/synergy_token.txt").write_text(tok)

    print("collecting CF candidates via gameIds…")
    cands = collect_cf_candidates(
        token=tok,
        max_games_per_team=a.max_games_per_team,
        events_per_game=a.events_per_game,
        rng=rng,
    )
    print(f"pool={len(cands)} pitchers={len({c['pitcher'] for c in cands})} "
          f"games={len({c['game_id'] for c in cands})}")
    exclude: set[str] = set()
    if a.exclude_ids and a.exclude_ids.is_file():
        exclude = set(json.loads(a.exclude_ids.read_text()))
    if exclude:
        cands = [c for c in cands if c["event_id"][:8] not in exclude and c["event_id"] not in exclude]
        print(f"after exclude pool={len(cands)}")
    chosen = select_balanced(cands, target_clips=target_clips, rng=rng)
    print(f"selected clips={len(chosen)} for ~{len(chosen)*a.per_clip} stills")

    if a.dry_run:
        for c in chosen[:20]:
            print(f"  {c['game_date']} {c['team_abbr']} {c['pitcher']:24s} {c['pitch_kind']}")
        per_p = Counter(c["pitcher"] for c in chosen)
        print("pitcher counts:", per_p.most_common(15))
        return 0

    import cv2

    if OUT_IMG_DIR.exists() and not a.append:
        shutil.rmtree(OUT_IMG_DIR)
    OUT_IMG_DIR.mkdir(parents=True, exist_ok=True)
    CLIP_WORK.mkdir(parents=True, exist_ok=True)
    clips_dir = CLIP_WORK / "clips"
    if clips_dir.exists():
        shutil.rmtree(clips_dir)
    clips_dir.mkdir(parents=True)

    frames_out: list[dict[str, Any]] = []
    errors: list[str] = []

    for i, c in enumerate(chosen):
        try:
            meta = download_event_clip(
                c["event"],
                clips_dir,
                pitcher_name=c["pitcher"],
                angle_mode=ANGLE_MODE_CF,
            )
        except Exception as e:  # noqa: BLE001
            errors.append(f"{c['event_id']}: {e}")
            continue
        if not meta or not meta.path.is_file():
            errors.append(f"{c['event_id']}: no_clip")
            continue
        cam = str((meta.raw or {}).get("video_meta", {}).get("videoCameraAngle") or "")
        if not (is_cf_angle(cam) and cam.lower().startswith("cf")):
            errors.append(f"{c['event_id']}: got_angle={cam!r}")
            meta.path.unlink(missing_ok=True)
            continue

        stills = extract_stills(meta.path, STILL_FRACS, a.per_clip)
        if not a.keep_clips:
            meta.path.unlink(missing_ok=True)
            meta.path.with_suffix(".meta.json").unlink(missing_ok=True)

        slug = "".join(ch if ch.isalnum() else "_" for ch in c["pitcher"].lower())[:18]
        for fi, img in stills:
            fid = f"lbprc_{c['team_abbr'].lower()}_{slug}_{c['event_id'][:8]}_f{fi}"
            rel = f"media/detection/catcher_target_lbprc/{fid}.jpg"
            cv2.imwrite(str(ROOT / rel), img, [cv2.IMWRITE_JPEG_QUALITY, 94])
            frames_out.append(
                {
                    "id": fid,
                    "src": rel,
                    "pitcher": c["pitcher"],
                    "team": c["team"],
                    "teamAbbr": c["team_abbr"],
                    "park": c.get("park"),
                    "league": "LBPRC",
                    "pitchType": c["pitch_kind"],
                    "angle": "CF",
                    "game": c["game_id"],
                    "gameDate": c["game_date"],
                    "gameLabel": c["game_label"],
                    "frame": fi,
                    "boundsMethod": "set_prepitch_frac",
                    "crop": list(CROP),
                    "cropUpscale": CROP_UPSCALE,
                    "videoCameraAngle": cam,
                }
            )
        if (i + 1) % 10 == 0 or i + 1 == len(chosen):
            print(f"  downloaded {i+1}/{len(chosen)}  stills={len(frames_out)}  errs={len(errors)}")
        if len(frames_out) >= a.target:
            break

    frames_out = interleave_by_pitcher(frames_out)[: a.target]
    n_pitchers = len({f["pitcher"] for f in frames_out})
    n_games = len({f["game"] for f in frames_out})
    n_teams = len({f["teamAbbr"] for f in frames_out})
    n_parks = len({f.get("park") for f in frames_out if f.get("park")})

    manifest = {
        "version": 2,
        "league": "LBPRC",
        "angle": "CF_synergy_lbprc",
        "mode": "catcher_mitt_plate",
        "classes": CLASSES,
        "ordering": "round_robin_by_pitcher",
        "note": (
            "Prioritize catcher mitt + home plate on every frame. Box both whenever "
            "visible — plate is the measurement unit for mitt position, so a mitt "
            "without a plate in the same frame is not usable. Synergy CF (behind-2B "
            "looking home) from LBPRC 2025-26, mostly Cangrejeros de Santurce with "
            "additional parks for night/park diversity. Do NOT box the umpire's mitt "
            "or mask. If the catcher's mitt is not visible, skip the mitt box rather "
            "than guessing."
        ),
        "provenance": {
            "purpose": "LBPRC park coverage for catcher_mitt + plate (parts_gear.pt)",
            "season_id": SEASON_2025,
            "season": "2025-26",
            "league_id": LEAGUE_LBPRC,
            "fetch": "gameIds + literal CF track (not pitcher-only AsLogged)",
            "n_frames": len(frames_out),
            "n_pitchers": n_pitchers,
            "n_games": n_games,
            "n_teams": n_teams,
            "n_parks": n_parks,
            "seed": a.seed,
            "errors": len(errors),
        },
        "frames": frames_out,
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")

    if not a.keep_clips and clips_dir.exists():
        shutil.rmtree(clips_dir, ignore_errors=True)

    print(f"\nwrote {OUT_MANIFEST}")
    print(f"  frames   {len(frames_out)}")
    print(f"  pitchers {n_pitchers}")
    print(f"  games    {n_games}")
    print(f"  teams    {n_teams}")
    print(f"  parks    {n_parks}")
    print(f"  errors   {len(errors)}")
    per_p = Counter(f["pitcher"] for f in frames_out)
    for name, n in per_p.most_common():
        print(f"    {name:28s} {n}")
    per_park = Counter(f.get("park") or "?" for f in frames_out)
    print("parks:")
    for name, n in per_park.most_common():
        print(f"    {name:36s} {n}")
    if errors[:8]:
        print("sample errors:")
        for e in errors[:8]:
            print("   ", e)
    return 0 if frames_out else 1


if __name__ == "__main__":
    raise SystemExit(main())
