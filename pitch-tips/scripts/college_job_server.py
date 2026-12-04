#!/usr/bin/env python3
"""
Local job API for Preflight college Synergy tip generation.

  cd pitch-tips
  python3 scripts/college_job_server.py
  open http://127.0.0.1:8787/college.html

Endpoints:
  GET  /api/college/schools
  GET  /api/college/players?school=...
  GET  /api/college/status
  POST /api/college/jobs   {school, pitcher, max_clips?}
  GET  /api/college/jobs/<id>
"""
from __future__ import annotations

import json
import re
import sys
import threading
import traceback
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
CV = ROOT / "cv"
sys.path.insert(0, str(CV))

from preflight.synergy_env import load_synergy_env, synergy_credentials  # noqa: E402
from preflight.synergy_ingest import api_automation_status, new_job_id  # noqa: E402

load_synergy_env()

JOBS: dict[str, dict[str, Any]] = {}
JOBS_LOCK = threading.Lock()
RUNS = ROOT / "runs" / "college_jobs"
RUNS.mkdir(parents=True, exist_ok=True)


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (s or "").lower()).strip("_")


def _schools_doc() -> dict[str, Any]:
    path = ROOT / "data" / "college_schools.json"
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"schools": []}


def _knct_root() -> Path:
    return Path(synergy_credentials()["knct_root"])


def _catalog_teams() -> list[dict[str, Any]]:
    cat = _knct_root() / "data" / "college_bbref_catalog.json"
    if not cat.is_file():
        return []
    try:
        doc = json.loads(cat.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    teams = doc.get("teams") if isinstance(doc, dict) else None
    return teams if isinstance(teams, list) else []


def _normalize_school_label(label: str) -> str:
    s = (label or "").lower()
    for noise in (
        " university",
        " college",
        " state",
        " wildcats",
        " tigers",
        " bulldogs",
        " eagles",
        " bears",
        " lions",
        " panthers",
        " cardinals",
        " crimson tide",
        " fighting irish",
        " yellow jackets",
        " demon deacons",
        " seminoles",
        " gators",
        " volunteers",
        " razorbacks",
        " longhorns",
        " sooners",
        " ducks",
        " beavers",
        " huskies",
        " cougars",
        " bruins",
        " trojans",
        " sun devils",
        " redbirds",
        " mean green",
    ):
        s = s.replace(noise, " ")
    return re.sub(r"\s+", " ", s).strip()


def match_team_for_school(school: str) -> dict[str, Any] | None:
    teams = _catalog_teams()
    if not teams:
        return None
    target = _normalize_school_label(school)
    # Exact-ish: school label starts with team name or vice versa
    best: dict[str, Any] | None = None
    best_score = 0
    for t in teams:
        name = str(t.get("name") or "")
        n = _normalize_school_label(name)
        score = 0
        if n == target:
            score = 100
        elif target.startswith(n) or n.startswith(target):
            score = 80
        elif n and n in target:
            score = 60
        elif target and target in n:
            score = 50
        if score > best_score:
            best_score = score
            best = t
    return best if best_score >= 50 else None


def _players_from_bbref(school: str) -> list[dict[str, Any]]:
    team = match_team_for_school(school)
    if not team:
        return []
    key = str(team.get("key") or "")
    roster_path = _knct_root() / "data" / "college_bbref_rosters" / f"{key}.json"
    if not roster_path.is_file():
        return []
    try:
        doc = json.loads(roster_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    players = doc.get("players") if isinstance(doc, dict) else None
    if not isinstance(players, list):
        return []
    out: list[dict[str, Any]] = []
    for p in players:
        if not isinstance(p, dict):
            continue
        pos = str(p.get("position") or "").upper()
        pitching = p.get("pitching")
        # Cube/BBRef college rosters often ship pitcher-only; include anyone with P or pitching lines.
        # If position is missing entirely, keep the row (catalog already filtered toward arms).
        is_pitcher = (not pos) or ("P" in pos) or bool(pitching)
        if not is_pitcher:
            continue
        out.append(
            {
                "key": p.get("key"),
                "name": p.get("name"),
                "position": p.get("position") or "P",
                "class": p.get("class"),
                "throws": p.get("throws"),
                "number": p.get("number"),
                "source": "bbref_roster",
            }
        )
    out.sort(key=lambda x: str(x.get("name") or ""))
    return out


def _players_from_fangraphs(school: str, *, season: int | None = None) -> list[dict[str, Any]]:
    """Fallback pitcher list from FanGraphs D1 leaders (public JSON)."""
    try:
        import requests
    except ImportError:
        return []
    from datetime import date

    y = int(season or date.today().year)
    # FanGraphs college seasons often lag calendar year early; try y then y-1.
    years = [y, y - 1] if y >= 2022 else [y]
    target = _normalize_school_label(school)
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for season_y in years:
        url = (
            "https://www.fangraphs.com/api/leaders/college/data"
            f"?position=&type=1&stats=pit&qual=0&seasonstart={season_y}"
            f"&seasonend={season_y}&team=0&players=0&conference=0"
            "&pageitems=10000&pagenum=1&sortdir=default"
        )
        try:
            r = requests.get(
                url,
                timeout=40,
                headers={
                    "User-Agent": "Mozilla/5.0 (compatible; PreflightCollege/1.0)",
                    "Accept": "application/json",
                    "Referer": "https://www.fangraphs.com/leaders/college?stats=pit",
                },
            )
            r.raise_for_status()
            rows = (r.json() or {}).get("data") or []
        except Exception:
            continue
        for row in rows:
            if not isinstance(row, dict):
                continue
            team_name = str(row.get("FullTeamName") or row.get("TeamName") or row.get("Team") or "")
            tn = _normalize_school_label(team_name)
            if not tn:
                continue
            if not (
                tn == target
                or target.startswith(tn)
                or tn.startswith(target)
                or target in tn
                or tn in target
            ):
                continue
            name = str(row.get("PlayerName") or row.get("Name") or "").strip()
            if not name or name.lower() in seen:
                continue
            seen.add(name.lower())
            out.append(
                {
                    "key": re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_"),
                    "name": name,
                    "position": "P",
                    "class": None,
                    "throws": row.get("Throws") or row.get("Handedness"),
                    "number": None,
                    "source": f"fangraphs_{season_y}",
                }
            )
        if out:
            break
    out.sort(key=lambda x: str(x.get("name") or ""))
    return out


def players_for_school(school: str) -> list[dict[str, Any]]:
    players = _players_from_bbref(school)
    if players:
        return players
    return _players_from_fangraphs(school)


def _run_job(job_id: str, school: str, pitcher: str, max_clips: int) -> None:
    from preflight.run_college_synergy import run_college_synergy

    work = RUNS / job_id
    with JOBS_LOCK:
        JOBS[job_id]["status"] = "running"
        JOBS[job_id]["work"] = str(work)
    try:
        report = run_college_synergy(school, pitcher, work, max_clips=max_clips)
        with JOBS_LOCK:
            JOBS[job_id]["status"] = "done" if report.get("ok") else "error"
            JOBS[job_id]["report"] = report
            JOBS[job_id]["error"] = report.get("error") or report.get("message")
    except Exception as exc:  # noqa: BLE001
        with JOBS_LOCK:
            JOBS[job_id]["status"] = "error"
            JOBS[job_id]["error"] = str(exc)
            JOBS[job_id]["traceback"] = traceback.format_exc()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _json(self, code: int, payload: Any) -> None:
        body = json.dumps(payload, default=str, ensure_ascii=True, allow_nan=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/api/college/schools":
            doc = _schools_doc()
            self._json(200, {"schools": doc.get("schools") or [], "source": doc.get("source")})
            return

        if path == "/api/college/players":
            school = (qs.get("school") or [""])[0]
            team = match_team_for_school(school)
            players = players_for_school(school)
            self._json(
                200,
                {
                    "school": school,
                    "team": team,
                    "players": players,
                    "n": len(players),
                },
            )
            return

        if path == "/api/college/status":
            creds = synergy_credentials()
            web_auth = None
            try:
                from preflight.synergy_web_auth import auth_status

                # Lightweight: don't force a fresh login on every status poll unless asked
                qforce = (qs.get("login") or [""])[0] in {"1", "true", "yes"}
                if qforce:
                    web_auth = auth_status()
                else:
                    web_auth = {
                        "mode": "playwright_oidc_web",
                        "hint": "Add ?login=1 to verify Playwright Synergy login (Trackman-style).",
                    }
            except Exception as exc:  # noqa: BLE001
                web_auth = {"error": str(exc)}
            self._json(
                200,
                {
                    "ok": True,
                    "credentials": {
                        "email_set": bool(creds.get("email")),
                        "password_set": bool(creds.get("has_password")),
                        "token_set": bool(creds.get("has_token")),
                        "env_files": creds.get("env_files_present"),
                    },
                    "api": api_automation_status(),
                    "web_auth": web_auth,
                    "jobs_dir": str(RUNS),
                },
            )
            return

        if path.startswith("/api/college/jobs/"):
            job_id = path.rsplit("/", 1)[-1]
            with JOBS_LOCK:
                job = JOBS.get(job_id)
            if not job:
                # try disk
                work = RUNS / job_id
                progress_p = work / "progress.json"
                report_p = work / "report.json"
                if report_p.is_file():
                    report = json.loads(report_p.read_text(encoding="utf-8"))
                    self._json(
                        200,
                        {
                            "id": job_id,
                            "status": "done" if report.get("ok") else "error",
                            "report": report,
                            "progress": json.loads(progress_p.read_text()) if progress_p.is_file() else None,
                        },
                    )
                    return
                self._json(404, {"error": "not_found"})
                return
            progress = None
            work = Path(job.get("work") or "")
            if work.is_dir() and (work / "progress.json").is_file():
                try:
                    progress = json.loads((work / "progress.json").read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    progress = None
            self._json(
                200,
                {
                    "id": job_id,
                    "status": job.get("status"),
                    "school": job.get("school"),
                    "pitcher": job.get("pitcher"),
                    "progress": progress,
                    "report": job.get("report"),
                    "error": job.get("error"),
                },
            )
            return

        return super().do_GET()

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path != "/api/college/jobs":
            self._json(404, {"error": "not_found"})
            return
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self._json(400, {"error": "invalid_json"})
            return
        school = str(body.get("school") or "").strip()
        pitcher = str(body.get("pitcher") or body.get("player") or "").strip()
        max_clips = int(body.get("max_clips") or 40)
        if not school or not pitcher:
            self._json(400, {"error": "school_and_pitcher_required"})
            return
        job_id = new_job_id()
        with JOBS_LOCK:
            JOBS[job_id] = {
                "id": job_id,
                "status": "queued",
                "school": school,
                "pitcher": pitcher,
                "max_clips": max_clips,
            }
        t = threading.Thread(
            target=_run_job,
            args=(job_id, school, pitcher, max_clips),
            daemon=True,
        )
        t.start()
        self._json(202, {"id": job_id, "status": "queued", "poll": f"/api/college/jobs/{job_id}"})


def main() -> int:
    host = "127.0.0.1"
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8787
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"Preflight college job server → http://{host}:{port}/college.html", flush=True)
    print(f"API status → http://{host}:{port}/api/college/status", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nbye", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
