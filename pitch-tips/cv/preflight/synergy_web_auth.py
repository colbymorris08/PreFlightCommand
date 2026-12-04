"""
Synergy web login via Playwright — same pattern as KNCT Trackman portal fetch.

Uses baseball-web.synergysports.com → auth.synergysportstech.com OIDC
(client.baseball.teamsite) with SYNERGY_EMAIL / SYNERGY_PASSWORD from .env.synergy.

Returns a Bearer access_token for sport.synergysportstech.com APIs.
Never logs the password or full token.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from preflight.synergy_env import load_synergy_env, synergy_credentials

SPORT_API = "https://sport.synergysportstech.com"
SPORT_ID_BASEBALL = "570aaedc46c5d11de0f8c0bd"
LEAGUE_NCAA = "58248a3d35be47a927412839"
WEB_HOME = "https://baseball-web.synergysports.com/"
AUTH_ISSUER = "https://auth.synergysportstech.com"

_TOKEN_CACHE: dict[str, Any] = {"access_token": "", "expires_at": 0.0}


def _playwright_browsers_path() -> str | None:
    candidates = [
        os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "").strip(),
        str(Path.home() / "knctdashboard" / ".pw-browsers"),
        "/Users/colbymorris/knctdashboard/.pw-browsers",
    ]
    for c in candidates:
        if c and Path(c).is_dir():
            return c
    return None


async def _login_access_token_async(*, headed: bool = False) -> dict[str, Any]:
    load_synergy_env()
    creds = synergy_credentials()
    email = creds.get("email") or ""
    password = (os.environ.get("SYNERGY_PASSWORD") or "").strip()
    if (email or "").strip().lower() in {"colby.morris08@gmail.com"}:
        raise RuntimeError(
            "Great Britain Synergy account is logged out. Do not call this login. "
            "Use the new Santurce Synergy account tomorrow."
        )
    if not email or not password:
        raise RuntimeError("SYNERGY_EMAIL / SYNERGY_PASSWORD missing in .env.synergy")

    browsers = _playwright_browsers_path()
    if browsers:
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = browsers

    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=not headed)
        page = await browser.new_page()
        await page.goto(WEB_HOME, wait_until="domcontentloaded", timeout=60000)
        await page.locator('input[type="password"]').first.wait_for(timeout=25000)
        await page.locator(
            'input[type="email"], input[name="Username"], input#Username'
        ).first.fill(email)
        await page.locator('input[type="password"]').first.fill(password)
        await page.get_by_role("button", name=re.compile("login", re.I)).click()

        user: dict[str, Any] | None = None
        for _ in range(50):
            await page.wait_for_timeout(600)
            user = await page.evaluate(
                """() => {
                  const k = Object.keys(localStorage).find(x => x.startsWith('oidc.user:'));
                  if (!k) return null;
                  return JSON.parse(localStorage.getItem(k));
                }"""
            )
            if user and user.get("access_token"):
                break
        await browser.close()

    if not user or not user.get("access_token"):
        raise RuntimeError("Synergy OIDC login did not yield an access_token")

    return {
        "access_token": user["access_token"],
        "refresh_token": user.get("refresh_token") or "",
        "expires_at": float(user.get("expires_at") or (time.time() + 3500)),
        "scope": user.get("scope") or "",
        "token_type": user.get("token_type") or "Bearer",
    }


def login_access_token(*, headed: bool = False, force: bool = False) -> str:
    """Return a cached Synergy Bearer access token (Playwright OIDC login)."""
    now = time.time()
    if (
        not force
        and _TOKEN_CACHE.get("access_token")
        and float(_TOKEN_CACHE.get("expires_at") or 0) - 60 > now
    ):
        return str(_TOKEN_CACHE["access_token"])

    # Prefer explicit env token if present
    load_synergy_env()
    env_tok = (os.environ.get("SYNERGY_ACCESS_TOKEN") or "").strip()
    if env_tok and not force:
        _TOKEN_CACHE.update({"access_token": env_tok, "expires_at": now + 3000})
        return env_tok

    sess = asyncio.run(_login_access_token_async(headed=headed))
    _TOKEN_CACHE.update(
        {
            "access_token": sess["access_token"],
            "expires_at": sess["expires_at"],
        }
    )
    return str(sess["access_token"])


def api_get(path: str, *, token: str | None = None, params: dict | None = None) -> Any:
    tok = token or login_access_token()
    url = path if path.startswith("http") else f"{SPORT_API}{path}"
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params, doseq=True)
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {tok}",
            "Accept": "application/json",
            "User-Agent": "PreflightCollege/0.1",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def ncaa_teams(*, token: str | None = None) -> list[dict[str, Any]]:
    """Full NCAA team list (search endpoint; league /teams is capped/incomplete)."""
    doc = api_get(
        "/api/teams/searchByMultipleParams",
        token=token,
        params={
            "sportId": SPORT_ID_BASEBALL,
            "leagueIds[0]": LEAGUE_NCAA,
            "take": 4096,
        },
    )
    rows = doc.get("result") if isinstance(doc, dict) else None
    return rows if isinstance(rows, list) else []


def find_team(school_label: str, *, token: str | None = None) -> dict[str, Any] | None:
    """Match Trackman-style school label to a Synergy NCAA team."""
    target = re.sub(r"\s+", " ", (school_label or "").strip().lower())
    if not target:
        return None
    # normalize UC / University of
    target_compact = target.replace("university of", "").replace("university", "").strip()
    # Strip mascot tokens for core school match (UCLA Bruins → ucla).
    mascot_re = re.compile(
        r"\b(bruins|ducks|wildcats|tigers|bulldogs|eagles|bears|lions|panthers|"
        r"gauchos|demon deacons|trojans|huskies|gators|seminoles|cavaliers)\b"
    )
    target_core = re.sub(r"\s+", " ", mascot_re.sub(" ", target)).strip()
    best = None
    best_score = 0
    for t in ncaa_teams(token=token):
        abbr = str(t.get("abbreviation") or "").lower()
        names = [
            str(t.get("fullName") or ""),
            str(t.get("name") or ""),
            abbr,
            f"{t.get('name') or ''} {abbr}".strip(),
        ]
        for name in names:
            n = re.sub(r"\s+", " ", name.strip().lower())
            score = 0
            if not n:
                continue
            if n == target or n == target_compact or n == target_core:
                score = 100
            elif abbr and (abbr == target or abbr == target_core):
                # Exact abbr only (avoids UC matching UCLA Bruins via startswith).
                score = 98
            elif len(n) >= 4 and (
                target.startswith(n + " ")
                or n.startswith(target + " ")
                or target_compact.startswith(n + " ")
                or (target_core and target_core.startswith(n + " "))
            ):
                # Require word boundary for prefix matches — "uc" must not beat "ucla".
                score = 80
            elif len(n) >= 4 and (n in target or target in n or target_compact in n):
                score = 70
            n2 = re.sub(
                r"\b(university|college|state|the|of|wildcats|tigers|bulldogs|eagles|bears|lions|panthers|gauchos|bruins|ducks)\b",
                " ",
                n,
            )
            t2 = re.sub(
                r"\b(university|college|state|the|of|wildcats|tigers|bulldogs|eagles|bears|lions|panthers|gauchos|bruins|ducks)\b",
                " ",
                target,
            )
            n2, t2 = re.sub(r"\s+", " ", n2).strip(), re.sub(r"\s+", " ", t2).strip()
            if n2 and t2 and len(n2) >= 3 and (n2 == t2 or (len(n2) >= 4 and (n2 in t2 or t2 in n2))):
                score = max(score, 75)
            if score > best_score:
                best_score = score
                best = t
    return best if best_score >= 60 else None


def team_schedule_games(
    team_id: str,
    season_id: str,
    *,
    token: str | None = None,
) -> list[dict[str, Any]]:
    """Operations schedule for a college team (includes Synergy game ids)."""
    tok = token or login_access_token()
    url = (
        "https://operations.synergysportstech.com/api/customer/game/schedule"
        f"?leagueIds[0]={LEAGUE_NCAA}&seasonIds[0]={season_id}&teamId={team_id}"
    )
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {tok}",
            "Accept": "application/json",
            "User-Agent": "PreflightCollege/0.1",
        },
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        doc = json.loads(resp.read().decode("utf-8"))
    rows = doc.get("result") if isinstance(doc, dict) else doc
    return rows if isinstance(rows, list) else []


def get_player(player_id: str, *, token: str | None = None) -> dict[str, Any]:
    doc = api_get(f"/api/players/{player_id}", token=token)
    row = doc.get("result") if isinstance(doc, dict) else None
    return row if isinstance(row, dict) else {}


def team_players(team_id: str, season_id: str, *, token: str | None = None) -> list[dict[str, Any]]:
    """Deprecated stub — use synergy_events.discover_team_pitchers."""
    from preflight.synergy_events import discover_team_pitchers

    return discover_team_pitchers(team_id, season_id, token=token)


def ncaa_seasons(*, token: str | None = None) -> list[dict[str, Any]]:
    doc = api_get(f"/api/leagues/{LEAGUE_NCAA}/seasons", token=token)
    rows = doc.get("result") if isinstance(doc, dict) else None
    if not isinstance(rows, list):
        return []
    return [r for r in rows if isinstance(r, dict)]


def latest_ncaa_season_id(*, token: str | None = None) -> str | None:
    rows = ncaa_seasons(token=token)
    if not rows:
        return None
    # prefer highest iid / name year
    def key(r: dict) -> tuple:
        try:
            year = int(str(r.get("name") or "0")[:4])
        except ValueError:
            year = 0
        return (year, int(r.get("iid") or 0))

    rows = sorted(rows, key=key, reverse=True)
    return str(rows[0].get("id") or "") or None


def ncaa_season_ids_for_years(
    years: list[int] | tuple[int, ...],
    *,
    token: str | None = None,
) -> list[str]:
    """Return Synergy NCAA season ids whose name/year matches any of ``years``."""
    want = {int(y) for y in years}
    out: list[str] = []
    for r in ncaa_seasons(token=token):
        try:
            year = int(str(r.get("name") or "0")[:4])
        except ValueError:
            continue
        sid = str(r.get("id") or "")
        if year in want and sid and sid not in out:
            out.append(sid)
    return out


def auth_status() -> dict[str, Any]:
    """Non-secret status for /api/college/status."""
    load_synergy_env()
    creds = synergy_credentials()
    out: dict[str, Any] = {
        "mode": "playwright_oidc_web",
        "web": WEB_HOME,
        "issuer": AUTH_ISSUER,
        "sport_api": SPORT_API,
        "email_set": bool(creds.get("email")),
        "password_set": bool(creds.get("has_password")),
        "cached_token": bool(_TOKEN_CACHE.get("access_token")),
        "playwright_browsers": _playwright_browsers_path(),
    }
    try:
        tok = login_access_token()
        out["login_ok"] = bool(tok)
        out["token_chars"] = len(tok)
        teams = ncaa_teams(token=tok)
        out["ncaa_teams"] = len(teams)
    except Exception as exc:  # noqa: BLE001
        out["login_ok"] = False
        out["login_error"] = f"{type(exc).__name__}: {exc}"
    return out
