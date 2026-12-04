"""
Synergy MultiGame-style event fetch + clip download.

POST https://baseball.synergysportstech.com/external/api/events/filter
Auth: Playwright OIDC Bearer (synergy_web_auth.login_access_token).

Each event includes pitchKind / count / runners and a signed clip.mp4 URL under
videoGroup.videoTracks[].segments[].video.videoVariants[].
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from preflight.synergy_env import load_synergy_env
from preflight.synergy_ingest import SynergyClipMeta, normalize_pitch_type
from preflight.synergy_web_auth import (
    LEAGUE_NCAA,
    login_access_token,
)

EVENTS_FILTER_URL = "https://baseball.synergysportstech.com/external/api/events/filter"
LOGGING_PHASE_PITCH = 16

# Common Synergy pitchKind labels → codes (normalize_pitch_type also handles these)
DEFAULT_PITCH_KINDS = (
    "Fastball",
    "Sinker",
    "Cutter",
    "Slider",
    "Curveball",
    "Changeup",
    "Splitter",
    "Sweeper",
)


def _api_post(url: str, payload: dict[str, Any], *, token: str) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "PreflightCollege/0.1",
        },
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        return json.loads(resp.read().decode("utf-8"))


def filter_events(
    *,
    player_id: str,
    season_id: str | None = None,
    pitch_kinds: list[str] | None = None,
    logging_phases: list[int] | None = None,
    take: int = 80,
    skip: int = 0,
    token: str | None = None,
) -> list[dict[str, Any]]:
    """Fetch pitch events for a pitcher (Synergy pitcherId)."""
    load_synergy_env()
    tok = token or login_access_token()
    body: dict[str, Any] = {
        "pitcherId": player_id,
        "loggingPhases": logging_phases or [LOGGING_PHASE_PITCH],
        "skip": skip,
        "take": take,
    }
    if season_id:
        body["seasonIds"] = [season_id]
    if pitch_kinds:
        body["pitchTypes"] = list(pitch_kinds)
    # Note: do not attach teamIds with pitcherId — teamIds alone returns mixed
    # opponent/context rows and is not needed once pitcherId is known.

    doc = _api_post(EVENTS_FILTER_URL, body, token=tok)
    rows = doc.get("result") if isinstance(doc, dict) else None
    if not isinstance(rows, list):
        return []
    return [
        r
        for r in rows
        if str(r.get("eventType") or "") == "Pitch"
        or (r.get("pitch") or {}).get("pitchKind")
    ]



def _runner_flags(ev: dict[str, Any]) -> tuple[bool, bool, bool]:
    start = ((ev.get("runners") or {}).get("runnerConfigurationStart")) or {}
    if not isinstance(start, dict):
        return False, False, False
    on1 = bool(start.get("runnerOn1b") or start.get("runnerOnFirst") or start.get("1b"))
    on2 = bool(start.get("runnerOn2b") or start.get("runnerOnSecond") or start.get("2b"))
    on3 = bool(start.get("runnerOn3b") or start.get("runnerOnThird") or start.get("3b"))
    return on1, on2, on3


# Center-field looking IN (pitcher's back / batter face). NOT the site X4 hitter view.
CF_ANGLES = (
    "CF",
    "CFHome",
    "CFAway",
    "CenterField",
    "Center Field",
)
# True hitter view = home-plate looking OUT at the pitcher (site angle X4).
# Prefer LowHome* (pitcher large enough to track). HighHome* is valid hitter-view
# but often too wide/far for MediaPipe — keep as fallback. NEVER CF.
TRUE_HITTER_VIEW_ANGLES = (
    "LowHome",
    "LowHomeHome",
    "LowHomeAway",
    "LHHOpen",
    "RHHOpen",
    "LHHOpenAway",
    "RHHOpenAway",
    "LHHOpenHome",
    "RHHOpenHome",
    "HighHome",
    "HighHomeHome",
    "HighHomeAway",
)
# Legacy college default: CF first (broadcast PoC path). Distinct from TRUE_HITTER_VIEW.
HITTER_VIEW_ANGLES = CF_ANGLES
HITTER_VIEW_FALLBACKS = (
    "HighHome",
    "HighHomeHome",
    "HighHomeAway",
    "LowHome",
    "AsLogged",
)

ANGLE_MODE_CF = "cf"
ANGLE_MODE_HITTER_HOME = "hitter_home"  # X4 / LowHome-first (HighHome fallback) — reject CF


def _track_angle(track: dict[str, Any]) -> str:
    return str(track.get("videoCameraAngle") or track.get("cameraAngle") or "").strip()


def is_cf_angle(angle: str) -> bool:
    a = (angle or "").strip()
    if not a:
        return False
    if a.upper().startswith("CF"):
        return True
    return any(a.lower() == name.lower() for name in CF_ANGLES)


def is_true_hitter_view_angle(angle: str) -> bool:
    a = (angle or "").strip()
    if not a or is_cf_angle(a):
        return False
    al = a.lower()
    for name in TRUE_HITTER_VIEW_ANGLES:
        if al == name.lower():
            return True
    # Prefix match for Home/Away variants Synergy may mint later.
    return al.startswith(("highhome", "lowhome", "lhhopen", "rhhopen"))


def _angle_preference(angle: str, *, mode: str = ANGLE_MODE_CF) -> int:
    """Lower = better. Unknown angles sort last. CF mode keeps legacy college path."""
    a = (angle or "").strip()
    if mode == ANGLE_MODE_HITTER_HOME:
        if is_cf_angle(a):
            return 10_000  # hard reject
        for i, name in enumerate(TRUE_HITTER_VIEW_ANGLES):
            if a.lower() == name.lower():
                return i
        if is_true_hitter_view_angle(a):
            return 50
        return 1000
    for i, name in enumerate(HITTER_VIEW_ANGLES):
        if a.lower() == name.lower():
            return i
    for i, name in enumerate(HITTER_VIEW_FALLBACKS):
        if a.lower() == name.lower():
            return 100 + i
    return 1000


def _ordered_hitter_view_tracks(
    tracks: list[dict[str, Any]], *, mode: str = ANGLE_MODE_CF
) -> list[dict[str, Any]]:
    """Order camera tracks by preference for the selected angle mode."""
    if not tracks:
        return []
    ordered = sorted(
        tracks, key=lambda t: (_angle_preference(_track_angle(t), mode=mode), _track_angle(t))
    )
    if mode == ANGLE_MODE_HITTER_HOME:
        ordered = [t for t in ordered if is_true_hitter_view_angle(_track_angle(t))]
    return ordered


def _clip_url_and_asset(
    ev: dict[str, Any], *, angle_mode: str = ANGLE_MODE_CF
) -> tuple[str | None, str, dict[str, Any]]:
    """Pick a signed clip URL for the requested angle mode.

    ``hitter_home`` (X4) prefers LowHome, then Open/HighHome URLs — never CF.
    """
    tracks = ((ev.get("videoGroup") or {}).get("videoTracks")) or []
    for track in _ordered_hitter_view_tracks(tracks, mode=angle_mode):
        angle = _track_angle(track)
        if angle_mode == ANGLE_MODE_HITTER_HOME and not is_true_hitter_view_angle(angle):
            continue
        for seg in track.get("segments") or []:
            video = seg.get("video") or {}
            asset_id = str(video.get("id") or "")
            for var in video.get("videoVariants") or []:
                path = var.get("endpointRelativePath") or var.get("url")
                if path:
                    url = str(path).replace("http://", "https://")
                    return url, asset_id, {
                        "position_start": None,
                        "position_end": None,
                        "quality": var.get("videoQuality"),
                        "components": video.get("videoComponents"),
                        "videoCameraAngle": angle or None,
                        "hitter_view": is_true_hitter_view_angle(angle),
                        "angle_mode": angle_mode,
                    }
            comps = video.get("videoComponents") or []
            if comps and asset_id:
                # HLS fallback
                return (
                    f"https://asset.synergysportstech.com/{asset_id}/hls/master.m3u8",
                    asset_id,
                    {
                        "position_start": (comps[0] or {}).get("positionStart"),
                        "position_end": (comps[0] or {}).get("positionEnd"),
                        "hls": True,
                        "videoCameraAngle": angle or None,
                        "hitter_view": is_true_hitter_view_angle(angle),
                        "angle_mode": angle_mode,
                    },
                )
    return None, "", {}


def event_to_meta(
    ev: dict[str, Any], *, pitcher_name: str = "", angle_mode: str = ANGLE_MODE_CF
) -> dict[str, Any]:
    pitch = ev.get("pitch") or {}
    count = ev.get("count") or {}
    batter_info = ev.get("batterInfo") or {}
    pitcher_info = ev.get("pitcherInfo") or {}
    on1, on2, on3 = _runner_flags(ev)
    url, asset_id, video_meta = _clip_url_and_asset(ev, angle_mode=angle_mode)
    bat_side = batter_info.get("battingSide") or batter_info.get("batSide")
    if bat_side:
        bat_side = str(bat_side)[0].upper()
    return {
        "event_id": str(ev.get("id") or ""),
        "clip_url": url,
        "asset_id": asset_id,
        "pitch_type": normalize_pitch_type(pitch.get("pitchKind")),
        "pitch_kind": pitch.get("pitchKind"),
        "pitch_result": pitch.get("pitchResult"),
        "velo": pitch.get("pitchSpeedMph"),
        "balls": int(count.get("balls") or 0),
        "strikes": int(count.get("strikes") or 0),
        "outs": int(ev.get("outs") or 0),
        "inning": ev.get("inning"),
        "on_1b": on1,
        "on_2b": on2,
        "on_3b": on3,
        "bat_side": bat_side,
        "delivery": pitcher_info.get("delivery"),
        "pitcher": pitcher_name,
        "video_meta": video_meta,
        "raw": {
            "game": ev.get("game"),
            "plateAppearanceResult": ev.get("plateAppearanceResult"),
        },
    }


def download_url(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.stat().st_size > 10_000:
        return dest
    if str(url).endswith(".m3u8") or "/hls/" in str(url):
        return _download_hls(str(url), dest)
    req = urllib.request.Request(url, headers={"User-Agent": "PreflightCollege/0.1"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        dest.write_bytes(resp.read())
    return dest


def _download_hls(url: str, dest: Path) -> Path:
    """Remux remote HLS via ffmpeg."""
    import subprocess

    from preflight.synergy_ingest import FFMPEG

    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        url,
        "-t",
        "8",
        "-c",
        "copy",
        "-movflags",
        "+faststart",
        str(dest),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not dest.is_file():
        raise RuntimeError(f"HLS download failed: {r.stderr[-300:]}")
    return dest


def download_event_clip(
    ev: dict[str, Any],
    out_dir: Path,
    *,
    pitcher_name: str = "",
    angle_mode: str = ANGLE_MODE_CF,
) -> SynergyClipMeta | None:
    meta = event_to_meta(ev, pitcher_name=pitcher_name, angle_mode=angle_mode)
    url = meta.get("clip_url")
    if not url:
        return None
    # Hard gate: never write a CF clip when caller asked for home hitter-view.
    cam = str((meta.get("video_meta") or {}).get("videoCameraAngle") or "")
    if angle_mode == ANGLE_MODE_HITTER_HOME and (is_cf_angle(cam) or not is_true_hitter_view_angle(cam)):
        return None
    eid = meta["event_id"] or meta["asset_id"] or "clip"
    dest = out_dir / f"synergy_{eid[:16]}.mp4"
    try:
        if str(url).endswith(".m3u8") or "/hls/" in str(url):
            _download_hls(str(url), dest)
        else:
            download_url(str(url), dest)
    except Exception:
        # HLS fallback via asset id
        asset_id = meta.get("asset_id")
        if not asset_id:
            raise
        _download_hls(f"https://asset.synergysportstech.com/{asset_id}/hls/master.m3u8", dest)

    # Track filenames use dest.stem (synergy_{eid[:16]}); keep play_id identical
    # so primitives.csv can join features.csv without a remapping pass.
    return SynergyClipMeta(
        clip_id=str(dest.stem),
        path=dest,
        pitch_type=str(meta["pitch_type"] or "UN"),
        balls=int(meta["balls"] or 0),
        strikes=int(meta["strikes"] or 0),
        on_1b=bool(meta["on_1b"]),
        on_2b=bool(meta["on_2b"]),
        on_3b=bool(meta["on_3b"]),
        bat_side=meta.get("bat_side"),
        pitcher=pitcher_name or str(meta.get("pitcher") or ""),
        result=str(meta.get("pitch_result") or ""),
        velo=float(meta["velo"]) if meta.get("velo") is not None else None,
        inning=str(meta.get("inning") or ""),
        outs=int(meta.get("outs") or 0),
        asset_id=str(meta.get("asset_id") or ""),
        source="synergy_events_api",
        raw=meta,
    )


def _norm_name(s: str) -> str:
    s = (s or "").lower().strip()
    s = s.replace(",", " ")
    s = re.sub(r"[^a-z0-9\s]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def match_player(players: list[dict[str, Any]], pitcher: str) -> dict[str, Any] | None:
    target = _norm_name(pitcher)
    if not target:
        return None
    # support "Last, First"
    if "," in pitcher:
        parts = [p.strip() for p in pitcher.split(",", 1)]
        target_alt = _norm_name(f"{parts[1]} {parts[0]}") if len(parts) == 2 else target
    else:
        target_alt = target

    best = None
    best_score = 0
    for p in players:
        first = str(p.get("firstName") or "")
        last = str(p.get("lastName") or "")
        full = str(p.get("name") or f"{first} {last}").strip()
        last_first = f"{last} {first}".strip()
        for cand in (_norm_name(full), _norm_name(last_first), _norm_name(f"{last}, {first}")):
            score = 0
            if cand == target or cand == target_alt:
                score = 100
            elif target in cand or cand in target or target_alt in cand:
                score = 75
            elif last and _norm_name(last) in target:
                score = 50
            if score > best_score:
                best_score = score
                best = p
    return best if best_score >= 50 else None


def discover_team_pitchers(
    team_id: str,
    season_id: str,
    *,
    token: str | None = None,
    max_games: int = 8,
) -> list[dict[str, Any]]:
    """Pitchers seen in recent schedule games for this team (name-resolved)."""
    from preflight.synergy_web_auth import get_player, team_schedule_games

    tok = token or login_access_token()
    games = team_schedule_games(team_id, season_id, token=tok)
    games = sorted(games, key=lambda g: str(g.get("gameDate") or ""), reverse=True)[:max_games]
    pitcher_ids: dict[str, int] = {}
    for g in games:
        gid = str(g.get("id") or "")
        if not gid:
            continue
        try:
            doc = _api_post(
                EVENTS_FILTER_URL,
                {"gameIds": [gid], "loggingPhases": [LOGGING_PHASE_PITCH], "take": 150},
                token=tok,
            )
        except Exception:
            continue
        for ev in doc.get("result") or []:
            game = ev.get("game") or {}
            home_id = str(((game.get("homeTeam") or {}).get("id")) or "")
            away_id = str(((game.get("awayTeam") or {}).get("id")) or "")
            if team_id not in {home_id, away_id}:
                continue
            pid = str(
                ((((ev.get("defense") or {}).get("lineup") or {}).get("pitcher") or {}).get("id"))
                or ""
            )
            if pid:
                pitcher_ids[pid] = pitcher_ids.get(pid, 0) + 1

    out: list[dict[str, Any]] = []
    for pid, n in sorted(pitcher_ids.items(), key=lambda x: -x[1])[:80]:
        try:
            p = get_player(pid, token=tok)
        except Exception:
            p = {"id": pid}
        p = dict(p)
        p["id"] = pid
        p["_event_n"] = n
        if not p.get("name"):
            p["name"] = f"{p.get('firstName') or ''} {p.get('lastName') or ''}".strip() or pid
        out.append(p)
    return out


def resolve_college_pitcher(
    school: str,
    pitcher: str,
    *,
    token: str | None = None,
    player_id: str | None = None,
) -> dict[str, Any]:
    """Map school label + pitcher name → Synergy team/player/season ids.

    When ``player_id`` is known (roster / prior screen), skip slow game-scan discovery.
    """
    from preflight.synergy_web_auth import find_team, get_player, latest_ncaa_season_id

    tok = token or login_access_token()
    team = find_team(school, token=tok)
    if not team:
        raise RuntimeError(f"No Synergy NCAA team matched school={school!r}")
    team_id = str(team.get("id") or "")
    season_id = latest_ncaa_season_id(token=tok)
    if not season_id:
        raise RuntimeError("No NCAA season id from Synergy")

    known_id = (player_id or "").strip()
    if known_id:
        try:
            player = dict(get_player(known_id, token=tok) or {})
        except Exception:  # noqa: BLE001
            player = {}
        player["id"] = known_id
        if not player.get("name"):
            player["name"] = pitcher
        return {
            "team": team,
            "team_id": team_id,
            "season_id": season_id,
            "player": player,
            "player_id": known_id,
            "player_name": str(player.get("name") or pitcher),
        }

    players = discover_team_pitchers(team_id, season_id, token=tok)
    player = match_player(players, pitcher)
    if not player:
        raise RuntimeError(
            f"No Synergy pitcher matched {pitcher!r} on team="
            f"{team.get('fullName') or team.get('name')} "
            f"(scanned {len(players)} pitchers from recent games)"
        )
    return {
        "team": team,
        "team_id": team_id,
        "season_id": season_id,
        "player": player,
        "player_id": str(player.get("id") or ""),
        "player_name": str(player.get("name") or pitcher),
    }


def event_has_angle_mode(ev: dict[str, Any], angle_mode: str) -> bool:
    """True when the event has at least one downloadable track for angle_mode."""
    url, _, meta = _clip_url_and_asset(ev, angle_mode=angle_mode)
    if not url:
        return False
    if angle_mode == ANGLE_MODE_HITTER_HOME:
        return is_true_hitter_view_angle(str(meta.get("videoCameraAngle") or ""))
    return True


def ingest_pitcher_clips(
    out_dir: Path,
    *,
    school: str,
    pitcher: str,
    max_clips: int = 40,
    pitch_kinds: list[str] | None = None,
    across_pitch_types: bool = True,
    exclude_ids: set[str] | None = None,
    pool_take: int | None = None,
    season_years: list[int] | tuple[int, ...] | None = None,
    angle_mode: str = ANGLE_MODE_CF,
    player_id: str | None = None,
) -> tuple[list[SynergyClipMeta], dict[str, Any]]:
    """
    Resolve college pitcher, pull filtered Synergy events, download labeled clips.

    If across_pitch_types, diversify by pitch.pitchKind client-side (Synergy's
    pitchTypes server filter is unreliable).

    ``season_years`` (e.g. (2025, 2026)) pulls each matching NCAA season id and
    unions the event pools before clip selection.

    ``angle_mode``: ``cf`` (default college path) or ``hitter_home`` (X4 LowHome-first;
    HighHome fallback; CF tracks are discarded, never downloaded).

    ``player_id``: optional Synergy player id to skip slow roster discovery.
    """
    from preflight.synergy_web_auth import ncaa_season_ids_for_years

    tok = login_access_token()
    resolved = resolve_college_pitcher(
        school, pitcher, token=tok, player_id=player_id
    )
    player_id = resolved["player_id"]
    season_id = resolved["season_id"]
    team_id = resolved["team_id"]
    name = resolved["player_name"]

    kinds = pitch_kinds
    if across_pitch_types and not kinds:
        kinds = list(DEFAULT_PITCH_KINDS)

    skip_ids = set(exclude_ids or ())
    # Synergy's pitchTypes filter is unreliable (often returns Fastball for any
    # label). Fetch a wide unfiltered window and diversify client-side.
    take_n = pool_take or max(160, max_clips * 5, len(skip_ids) + max_clips * 4)
    season_ids = [season_id]
    if season_years:
        wanted = ncaa_season_ids_for_years(list(season_years), token=tok)
        if wanted:
            season_ids = wanted
    pool: list[dict[str, Any]] = []
    seen_pool: set[str] = set()
    for sid in season_ids:
        rows = filter_events(
            player_id=player_id,
            season_id=sid,
            take=take_n,
            token=tok,
        )
        for ev in rows:
            eid = str(ev.get("id") or "")
            if not eid or eid in seen_pool or eid in skip_ids:
                continue
            seen_pool.add(eid)
            pool.append(ev)

    # When forcing home hitter-view, drop events that only have CF/Broadcast.
    if angle_mode == ANGLE_MODE_HITTER_HOME:
        pool = [ev for ev in pool if event_has_angle_mode(ev, angle_mode)]

    by_kind: dict[str, list[dict[str, Any]]] = {}
    for ev in pool:
        kind = str(((ev.get("pitch") or {}).get("pitchKind")) or "Unknown")
        by_kind.setdefault(kind, []).append(ev)

    wanted = [k for k in (kinds or []) if k in by_kind] or sorted(
        by_kind.keys(), key=lambda k: -len(by_kind[k])
    )
    events: list[dict[str, Any]] = []
    seen: set[str] = set()
    n_kinds = max(len(wanted), 1)
    per_kind = max(2, (max_clips + n_kinds - 1) // n_kinds)

    # Round-robin preference: take up to per_kind from each wanted kind first.
    for kind in wanted:
        for ev in by_kind.get(kind, [])[:per_kind]:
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

    events = events[:max_clips]
    out_dir.mkdir(parents=True, exist_ok=True)
    clips: list[SynergyClipMeta] = []
    errors: list[str] = []
    angle_counts: dict[str, int] = {}
    for ev in events:
        try:
            meta = download_event_clip(
                ev, out_dir, pitcher_name=name, angle_mode=angle_mode
            )
            if meta:
                cam = str((meta.raw or {}).get("video_meta", {}).get("videoCameraAngle") or "?")
                if angle_mode == ANGLE_MODE_HITTER_HOME and is_cf_angle(cam):
                    # Belt-and-suspenders: never keep a CF download in this mode.
                    try:
                        meta.path.unlink(missing_ok=True)
                    except Exception:  # noqa: BLE001
                        pass
                    errors.append(f"{ev.get('id')}: discarded_cf_angle={cam}")
                    continue
                angle_counts[cam] = angle_counts.get(cam, 0) + 1
                clips.append(meta)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{ev.get('id')}: {exc}")

    diag = {
        "source": "synergy_events_api",
        "school": school,
        "pitcher": pitcher,
        "angle_mode": angle_mode,
        "camera_angles_downloaded": angle_counts,
        "resolved": {
            "team": resolved["team"].get("fullName") or resolved["team"].get("name"),
            "team_id": team_id,
            "season_id": season_id,
            "season_ids": season_ids,
            "season_years": list(season_years) if season_years else None,
            "player_id": player_id,
            "player_name": name,
        },
        "n_events": len(events),
        "n_clips": len(clips),
        "n_pool": len(pool),
        "excluded": len(skip_ids),
        "pitch_kinds_requested": kinds,
        "download_errors": errors[:12],
        "league": LEAGUE_NCAA,
    }
    return clips, diag
