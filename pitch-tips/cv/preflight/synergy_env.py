"""Load Synergy / college Preflight secrets from gitignored env files."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]  # pitch-tips/

_ENV_CANDIDATES = (
    ROOT / ".env.synergy",
    Path.home() / ".config" / "apex-preflight" / "synergy.env",
)


def _parse_env_file(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.is_file():
        return out
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return out
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip("'").strip('"')
        if key:
            out[key] = val
    return out


def load_synergy_env(*, override: bool = False) -> dict[str, str]:
    """
    Merge env files into process env (files first, then existing OS env wins unless override).
    Returns the merged key→value map (never prints secrets).
    """
    merged: dict[str, str] = {}
    for path in _ENV_CANDIDATES:
        merged.update(_parse_env_file(path))
    gb_emails = {"colby.morris08@gmail.com"}
    email = (merged.get("SYNERGY_EMAIL") or os.environ.get("SYNERGY_EMAIL") or "").strip().lower()
    if email in gb_emails:
        # Great Britain Synergy account is logged out — never auto-inject those creds.
        merged.pop("SYNERGY_EMAIL", None)
        merged.pop("SYNERGY_PASSWORD", None)
        merged.pop("SYNERGY_ACCESS_TOKEN", None)
        os.environ.pop("SYNERGY_EMAIL", None)
        os.environ.pop("SYNERGY_PASSWORD", None)
        os.environ.pop("SYNERGY_ACCESS_TOKEN", None)
    for key, val in merged.items():
        if override or key not in os.environ or not str(os.environ.get(key) or "").strip():
            os.environ[key] = val
    # Re-read so OS-provided values still win when override=False
    result: dict[str, str] = {}
    for key in (
        "SYNERGY_EMAIL",
        "SYNERGY_PASSWORD",
        "SYNERGY_LEVEL",
        "SYNERGY_ACCESS_TOKEN",
        "SYNERGY_API_BASE",
        "SYNERGY_CLIENT_ID",
        "SYNERGY_CLIENT_SECRET",
        "SYNERGY_TOKEN_URL",
        "SYNERGY_SCOPE",
        "SYNERGY_VIDEO_CACHE",
        "KNCT_DASHBOARD_ROOT",
    ):
        v = (os.environ.get(key) or merged.get(key) or "").strip()
        if v:
            result[key] = v
    return result


def synergy_credentials() -> dict[str, Any]:
    cfg = load_synergy_env()
    return {
        "email": cfg.get("SYNERGY_EMAIL") or "",
        "password": cfg.get("SYNERGY_PASSWORD") or "",
        "access_token": cfg.get("SYNERGY_ACCESS_TOKEN") or "",
        "api_base": cfg.get("SYNERGY_API_BASE") or "",
        "level": cfg.get("SYNERGY_LEVEL") or "college",
        "video_cache": Path(
            cfg.get("SYNERGY_VIDEO_CACHE")
            or str(Path.home() / "SynergySports" / "VideoCache")
        ),
        "knct_root": Path(
            cfg.get("KNCT_DASHBOARD_ROOT")
            or str(Path.home() / "knctdashboard")
        ),
        "has_password": bool(cfg.get("SYNERGY_PASSWORD")),
        "has_token": bool(cfg.get("SYNERGY_ACCESS_TOKEN")),
        "env_files_present": [str(p) for p in _ENV_CANDIDATES if p.is_file()],
    }
