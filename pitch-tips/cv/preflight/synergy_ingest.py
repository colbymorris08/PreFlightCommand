"""
Synergy college video ingest for Preflight.

The Synergy Baseball Mac app authenticates via browser OIDC (authorization code +
refresh token). Password credentials alone cannot call GetMultiGameEvents /
GetPitchAssets without a live access token.

Working paths today:
  1. Local VideoCache HLS → mp4 (clips watched in the desktop app)
  2. Drop-folder inbox: MP4s + optional events.json / events.csv metadata
  3. Optional Bearer token (SYNERGY_ACCESS_TOKEN) for asset CDN / future API base

Pitch strip example (on-screen overlay):
  "Ager, M. VS Cesarini, R. T1, 0 Out, 1-0, Foul, Fastball, 91 MPH"
"""
from __future__ import annotations

import csv
import json
import re
import shutil
import subprocess
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from preflight.synergy_env import synergy_credentials

FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
PITCH_STRIP_RE = re.compile(
    r"^(?P<pitcher>.+?)\s+VS\s+(?P<batter>.+?)\s+"
    r"(?P<inning>[TB]\d+)\s*,\s*"
    r"(?P<outs>\d+)\s*Outs?\s*,\s*"
    r"(?P<balls>\d+)\s*-\s*(?P<strikes>\d+)\s*,\s*"
    r"(?P<result>[^,]+)\s*,\s*"
    r"(?P<pitch_type>[^,]+)\s*,\s*"
    r"(?P<velo>[\d.]+)\s*MPH",
    re.IGNORECASE,
)

PITCH_TYPE_MAP = {
    "fastball": "FF",
    "four-seam": "FF",
    "four seam": "FF",
    "ff": "FF",
    "fa": "FF",
    "sinker": "SI",
    "two-seam": "SI",
    "two seam": "SI",
    "si": "SI",
    "cutter": "FC",
    "fc": "FC",
    "slider": "SL",
    "sl": "SL",
    "curve": "CU",
    "curveball": "CU",
    "cu": "CU",
    "change": "CH",
    "changeup": "CH",
    "ch": "CH",
    "splitter": "FS",
    "split": "FS",
    "fs": "FS",
    "knuckle": "KN",
    "sweeper": "ST",
    "st": "ST",
}


@dataclass
class SynergyClipMeta:
    clip_id: str
    path: Path
    pitch_type: str = "UN"
    balls: int = 0
    strikes: int = 0
    on_1b: bool = False
    on_2b: bool = False
    on_3b: bool = False
    bat_side: str | None = None
    pitcher: str = ""
    batter: str = ""
    result: str = ""
    velo: float | None = None
    inning: str = ""
    outs: int = 0
    asset_id: str = ""
    source: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["path"] = str(self.path)
        return d


def normalize_pitch_type(label: str | None) -> str:
    if not label:
        return "UN"
    key = str(label).strip().lower()
    if key in PITCH_TYPE_MAP:
        return PITCH_TYPE_MAP[key]
    # already a code
    if len(key) <= 3 and key.isalpha():
        return key.upper()
    return PITCH_TYPE_MAP.get(key.replace("_", " "), "UN")


def parse_pitch_strip(text: str) -> dict[str, Any] | None:
    """Parse Synergy on-screen pitch strip into structured fields."""
    m = PITCH_STRIP_RE.match((text or "").strip())
    if not m:
        return None
    g = m.groupdict()
    return {
        "pitcher": g["pitcher"].strip(),
        "batter": g["batter"].strip(),
        "inning": g["inning"].strip(),
        "outs": int(g["outs"]),
        "balls": int(g["balls"]),
        "strikes": int(g["strikes"]),
        "result": g["result"].strip(),
        "pitch_type": normalize_pitch_type(g["pitch_type"]),
        "pitch_type_label": g["pitch_type"].strip(),
        "velo": float(g["velo"]),
    }


def parse_runners_token(token: str | None) -> tuple[bool, bool, bool]:
    """Map Synergy runner filter labels to base occupancy."""
    t = (token or "").strip().lower().replace(" ", "")
    if not t or t in {"none", "empty", "basesempty", "0"}:
        return False, False, False
    if t in {"loaded", "123", "basesloaded"}:
        return True, True, True
    on1 = "1" in t or "first" in t
    on2 = "2" in t or "second" in t
    on3 = "3" in t or "third" in t
    # patterns like "1st&2nd"
    if "1st" in (token or "").lower() or "first" in (token or "").lower():
        on1 = True
    if "2nd" in (token or "").lower() or "second" in (token or "").lower():
        on2 = True
    if "3rd" in (token or "").lower() or "third" in (token or "").lower():
        on3 = True
    return on1, on2, on3


def video_cache_root() -> Path:
    return Path(synergy_credentials()["video_cache"])


def list_cached_assets(cache: Path | None = None) -> list[dict[str, Any]]:
    root = cache or video_cache_root()
    if not root.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for master in sorted(root.glob("*/hls/master.m3u8")):
        asset_id = master.parent.parent.name
        out.append(
            {
                "asset_id": asset_id,
                "master": str(master),
                "size_bytes": sum(p.stat().st_size for p in master.parent.rglob("*") if p.is_file()),
            }
        )
    return out


def stitch_hls_to_mp4(
    master: Path,
    out_mp4: Path,
    *,
    start_sec: float | None = None,
    duration_sec: float | None = None,
) -> Path:
    """Remux Synergy HLS (local cache or remote) to an mp4 clip."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error"]
    if start_sec is not None:
        cmd += ["-ss", str(start_sec)]
    cmd += ["-i", str(master)]
    if duration_sec is not None:
        cmd += ["-t", str(duration_sec)]
    cmd += ["-c", "copy", "-movflags", "+faststart", str(out_mp4)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not out_mp4.is_file():
        # fallback re-encode (some TS streams need it)
        cmd2 = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error"]
        if start_sec is not None:
            cmd2 += ["-ss", str(start_sec)]
        cmd2 += ["-i", str(master)]
        if duration_sec is not None:
            cmd2 += ["-t", str(duration_sec)]
        cmd2 += [
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ]
        r2 = subprocess.run(cmd2, capture_output=True, text=True)
        if r2.returncode != 0 or not out_mp4.is_file():
            raise RuntimeError(f"ffmpeg failed for {master}: {r2.stderr[-400:] or r.stderr[-400:]}")
    return out_mp4


def ingest_from_video_cache(
    out_dir: Path,
    *,
    max_clips: int = 40,
    duration_sec: float = 8.0,
    pitcher: str = "",
) -> list[SynergyClipMeta]:
    """
    Convert cached Synergy HLS assets into short mp4s for Preflight tracking.

    Note: without event timestamps from GetMultiGameEvents, we take the head of
    each cached asset (Synergy often caches the pitch window already).
    Synergy CF clips typically include a stronger pre-set lead-in than Savant.
    """
    assets = list_cached_assets()
    if not assets:
        return []
    out_dir.mkdir(parents=True, exist_ok=True)
    clips: list[SynergyClipMeta] = []
    for asset in assets[:max_clips]:
        asset_id = asset["asset_id"]
        dest = out_dir / f"synergy_{asset_id[:12]}.mp4"
        if not dest.is_file():
            stitch_hls_to_mp4(Path(asset["master"]), dest, duration_sec=duration_sec)
        clips.append(
            SynergyClipMeta(
                clip_id=asset_id,
                path=dest,
                pitcher=pitcher,
                asset_id=asset_id,
                source="video_cache",
                pitch_type="UN",
            )
        )
    return clips


def _meta_from_row(row: dict[str, Any], clip_path: Path) -> SynergyClipMeta:
    strip = row.get("pitch_strip") or row.get("overlay") or ""
    parsed = parse_pitch_strip(str(strip)) if strip else None
    if parsed:
        pitch_type = parsed["pitch_type"]
        balls, strikes = parsed["balls"], parsed["strikes"]
        pitcher, batter = parsed["pitcher"], parsed["batter"]
        result, velo = parsed["result"], parsed.get("velo")
        inning, outs = parsed["inning"], parsed["outs"]
    else:
        pitch_type = normalize_pitch_type(row.get("pitch_type") or row.get("PitchType"))
        balls = int(row.get("balls") or row.get("Balls") or 0)
        strikes = int(row.get("strikes") or row.get("Strikes") or 0)
        pitcher = str(row.get("pitcher") or row.get("Pitcher") or "")
        batter = str(row.get("batter") or row.get("Batter") or "")
        result = str(row.get("result") or row.get("PitchResult") or "")
        velo_raw = row.get("velo") or row.get("Velocity") or row.get("velocity")
        velo = float(velo_raw) if velo_raw not in (None, "") else None
        inning = str(row.get("inning") or "")
        outs = int(row.get("outs") or 0)

    runners = row.get("runners") or row.get("baserunners") or row.get("StartBaserunners")
    if isinstance(runners, dict):
        on1 = bool(runners.get("1b") or runners.get("first"))
        on2 = bool(runners.get("2b") or runners.get("second"))
        on3 = bool(runners.get("3b") or runners.get("third"))
    else:
        on1, on2, on3 = parse_runners_token(str(runners) if runners is not None else "")

    bat_side = row.get("bat_side") or row.get("BatterHands") or row.get("batter_side")
    if bat_side:
        bat_side = str(bat_side)[0].upper()

    return SynergyClipMeta(
        clip_id=str(row.get("clip_id") or row.get("id") or clip_path.stem),
        path=clip_path,
        pitch_type=pitch_type,
        balls=balls,
        strikes=strikes,
        on_1b=on1,
        on_2b=on2,
        on_3b=on3,
        bat_side=bat_side,
        pitcher=pitcher,
        batter=batter,
        result=result,
        velo=velo,
        inning=inning,
        outs=outs,
        asset_id=str(row.get("asset_id") or ""),
        source="inbox",
        raw=row,
    )


def ingest_from_inbox(inbox: Path) -> list[SynergyClipMeta]:
    """
    Read ``inbox/`` for mp4 clips plus optional ``events.json`` or ``events.csv``.

    events.json format: list of objects with at least ``file`` (mp4 name) and
    pitch metadata / optional ``pitch_strip`` string.
    """
    if not inbox.is_dir():
        return []
    events_path = inbox / "events.json"
    rows: list[dict[str, Any]] = []
    if events_path.is_file():
        raw = json.loads(events_path.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            rows = [r for r in raw if isinstance(r, dict)]
        elif isinstance(raw, dict) and isinstance(raw.get("events"), list):
            rows = [r for r in raw["events"] if isinstance(r, dict)]

    csv_path = inbox / "events.csv"
    if not rows and csv_path.is_file():
        with csv_path.open(newline="", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))

    clips: list[SynergyClipMeta] = []
    if rows:
        for row in rows:
            fname = row.get("file") or row.get("filename") or row.get("path") or ""
            clip_path = Path(fname)
            if not clip_path.is_file():
                clip_path = inbox / Path(fname).name
            if not clip_path.is_file():
                continue
            clips.append(_meta_from_row(row, clip_path))
        return clips

    # Bare mp4s without metadata
    for mp4 in sorted(inbox.glob("*.mp4")):
        clips.append(
            SynergyClipMeta(
                clip_id=mp4.stem,
                path=mp4,
                source="inbox_bare",
            )
        )
    return clips


def download_remote_hls(
    asset_id: str,
    out_mp4: Path,
    *,
    token: str | None = None,
    duration_sec: float = 8.0,
) -> Path:
    """Download a Synergy CDN HLS asset (may require auth cookies/token)."""
    url = f"https://asset.synergysportstech.com/{asset_id}/hls/master.m3u8"
    # ffmpeg headers if token present
    headers = []
    if token:
        headers = ["-headers", f"Authorization: Bearer {token}\r\n"]
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *headers, "-i", url, "-t", str(duration_sec), "-c", "copy", str(out_mp4)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not out_mp4.is_file():
        raise RuntimeError(f"remote HLS download failed for {asset_id}: {r.stderr[-300:]}")
    return out_mp4


def api_automation_status() -> dict[str, Any]:
    """Honest status of Synergy live API automation."""
    creds = synergy_credentials()
    return {
        "desktop_app": "Synergy Baseball.app (Avalonia / OIDC browser login)",
        "observed_services": [
            "GetPlayers / GetTeamsBySeason / GetSeasons",
            "GetMultiGameEvents (OData-like pitcher/season/team filters)",
            "GetPitchAssets → asset.synergysportstech.com/{uuid}/hls/master.m3u8",
        ],
        "auth": (
            "Trackman-style Playwright login to baseball-web.synergysports.com "
            "(client.baseball.teamsite) → Bearer for sport.synergysportstech.com "
            "(see synergy_web_auth.py). Desktop Mac client_id still unknown."
        ),
        "password_login_api": "unblocked_via_playwright_web",
        "has_local_credentials": bool(creds.get("email") and creds.get("has_password")),
        "has_access_token": bool(creds.get("has_token")),
        "video_cache_assets": len(list_cached_assets()),
        "working_ingest": [
            "video_cache",
            "inbox_drop",
            "playwright_oidc_web",
            "optional_token_cdn",
        ],
        "next_step_for_full_automation": (
            "Events filter + signed clips work "
            "(baseball.synergysportstech.com/external/api/events/filter). "
            "College jobs prefer live API ingest via synergy_events.ingest_pitcher_clips."
        ),
    }


def collect_clips_for_job(
    work: Path,
    *,
    pitcher: str,
    school: str,
    prefer_inbox: bool = True,
    max_cache_clips: int = 40,
    season_years: list[int] | tuple[int, ...] | None = None,
    angle_mode: str | None = None,
    player_id: str | None = None,
) -> tuple[list[SynergyClipMeta], dict[str, Any]]:
    """
    Resolve clips for a college tip job.

    Priority: live Synergy events API → inbox → VideoCache stitch.
    ``angle_mode``: pass ``hitter_home`` to force LowHome-first/X4 (never CF).
    """
    tip_root = Path(__file__).resolve().parents[2]
    inbox_candidates = [
        tip_root / "data" / "synergy_inbox" / _slug(school) / _slug(pitcher),
        tip_root / "data" / "synergy_inbox" / _slug(pitcher),
        tip_root / "data" / "synergy_inbox",
    ]
    diag: dict[str, Any] = {
        "school": school,
        "pitcher": pitcher,
        "api": api_automation_status(),
        "inbox_checked": [str(p) for p in inbox_candidates],
        "angle_mode": angle_mode,
        "player_id": player_id,
    }
    clips: list[SynergyClipMeta] = []

    # 1) Live Synergy events API (pitch-type labeled clips)
    try:
        from preflight.synergy_events import ANGLE_MODE_CF, ingest_pitcher_clips

        api_clips, api_diag = ingest_pitcher_clips(
            work / "clips",
            school=school,
            pitcher=pitcher,
            max_clips=max_cache_clips,
            across_pitch_types=True,
            season_years=season_years,
            angle_mode=angle_mode or ANGLE_MODE_CF,
            player_id=player_id,
        )
        diag["events_api"] = api_diag
        if api_clips:
            clips = api_clips
            diag["ingest_source"] = "synergy_events_api"
    except Exception as exc:  # noqa: BLE001
        diag["events_api_error"] = f"{type(exc).__name__}: {exc}"

    # 2) Inbox drop (skip when forcing home angle — inbox has no camera guarantee)
    if prefer_inbox and len(clips) < 8 and angle_mode not in {"hitter_home"}:
        for inbox in inbox_candidates:
            inbox_clips = ingest_from_inbox(inbox)
            if inbox_clips:
                clips = inbox_clips
                diag["ingest_source"] = str(inbox)
                break

    # 3) VideoCache top-up (same: skip for forced home angle)
    if len(clips) < max(8, max_cache_clips // 4) and angle_mode not in {"hitter_home"}:
        cache_out = work / "clips"
        cache_clips = ingest_from_video_cache(
            cache_out,
            max_clips=max(0, max_cache_clips - len(clips)),
            pitcher=pitcher,
        )
        if cache_clips:
            seen = {c.clip_id for c in clips} | {c.path.name for c in clips}
            added = 0
            for c in cache_clips:
                if c.clip_id in seen or c.path.name in seen:
                    continue
                clips.append(c)
                seen.add(c.clip_id)
                added += 1
            if added:
                prev = diag.get("ingest_source")
                diag["ingest_source"] = f"{prev}+video_cache" if prev else "video_cache"
                diag["video_cache_added"] = added

    if not clips:
        diag["ingest_source"] = None
    diag["n_clips"] = len(clips)
    work.mkdir(parents=True, exist_ok=True)
    (work / "synergy_manifest.json").write_text(
        json.dumps({"clips": [c.to_dict() for c in clips], "diag": diag}, indent=2),
        encoding="utf-8",
    )
    return clips, diag


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (s or "").lower()).strip("_") or "unknown"


def new_job_id() -> str:
    return uuid.uuid4().hex[:12]
