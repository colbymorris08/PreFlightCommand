# College Synergy → Preflight tips

## What works now

1. **Full-site UI** — `college.html` with KNCT-style cascading **school → pitcher** dropdowns (D1 Trackman school list + Baseball Cube/BBRef pitchers from KNCTDashboard).
2. **Local job server** — `scripts/college_job_server.py` queues tip jobs, polls progress, returns tip cards.
3. **Ingest** (priority order)
   - **Live Synergy events API** — Playwright OIDC login → `events/filter` by `pitcherId` + pitch types → signed mp4 clips with pitch/count/runner labels (`synergy_events.py`)
   - Optional **inbox**: `data/synergy_inbox/<school>/<player>/` with `*.mp4` + `events.json` (pitch type, runners, count, or full pitch-strip string)
   - Synergy Mac **VideoCache** HLS → mp4 (clips you’ve already played in the app) as fallback
4. **Pipeline** — reuses `track_pitcher` + `discern` / `mine_tips`. Synergy CF is typically **60 fps** with stronger pre-set lead-in than Savant (good for PitchCom / coming-set).

## How to run

```bash
cd /Users/colbymorris/apexstats/pitch-tips

# Credentials (gitignored) — already loadable from .env.synergy
# cp .env.synergy.example .env.synergy   # then fill email/password locally

python3 scripts/college_job_server.py
# open http://127.0.0.1:8787/college.html
```

CLI one-shot:

```bash
cd cv
python3 -m preflight.run_college_synergy --school "Wake Forest Demon Deacons" --pitcher "Chase Burns"
```

## Synergy automation status (honest)

| Piece | Status |
| --- | --- |
| Desktop app | Installed (`Synergy Baseball.app`); logs show `GetPlayers` / `GetMultiGameEvents` / HLS on `asset.synergysportstech.com` |
| Config | `SynergyWebClientBaseAddress=https://{0}.synergysportstech.com`, `IdentityServerAuthorityUrl=https://auth.synergysportstech.com`, AssetUri HLS template |
| Auth IdP | OpenID config supports `authorization_code`, `password`, `client_credentials`, scopes include `api.baseball.customer` |
| Web login (Trackman-style) | **Works** — Playwright + `.env.synergy` → `baseball-web` OIDC (`client.baseball.teamsite`) → Bearer token (`synergy_web_auth.py`) |
| Sport API | **Works** — NCAA league/teams/players/seasons on `sport.synergysportstech.com` |
| Desktop Mac `client_id` | Still unknown in appSettings (password grant on IdP unused by us now) |
| Events filter + labeled clips | **Works** — `POST baseball…/external/api/events/filter` with `pitcherId` / `seasonIds`; signed clip URLs on each event. (`pitchTypes` server filter is unreliable — Preflight diversifies by `pitch.pitchKind` client-side) |
| Team → pitcher resolve | **Works** — NCAA teams via `searchByMultipleParams`; pitchers discovered from recent schedule game events (roster endpoints are unreliable) |
| VideoCache / inbox path | **Works** as fallback |

Observed Synergy cues used by Preflight:

- Left-rail filters: pitch type (`pitchTypes`), pitcher, season (runners/count available on each event for tip strata)
- Pitch strip style labels map via `synergy_ingest.parse_pitch_strip` / `normalize_pitch_type`
- Clip URLs: `videoGroup…videoVariants[].endpointRelativePath` (HTTPS); HLS fallback on `asset.synergysportstech.com`
## Inbox `events.json` example

```json
[
  {
    "file": "pitch_001.mp4",
    "pitch_strip": "Ager, M. VS Cesarini, R. T1, 0 Out, 1-0, Foul, Fastball, 91 MPH",
    "runners": "empty",
    "bat_side": "R"
  }
]
```

## Secrets

- Use `pitch-tips/.env.synergy` (gitignored via `.env.*`)
- Example placeholders only: `.env.synergy.example`
- **Do not commit or push the password**
