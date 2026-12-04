#!/usr/bin/env bash
# Upload a PoC run's clips/ to a GitHub Release, then optionally purge local MP4s.
#
# Durable store = Releases (not git history / LFS on main). Tracks + reports stay local.
# Prefer: upload first, purge only after success (this script's --purge does that).
# Python equivalent: preflight.clip_release.archive_then_purge_tracked_clips
#
# Usage:
#   ./scripts/upload_poc_clips_release.sh casey_mize_poc
#   ./scripts/upload_poc_clips_release.sh casey_mize_poc --purge
#   REPO=colbymorris08/PreFlightPitchTips ./scripts/upload_poc_clips_release.sh brandon_pfaadt_poc --purge
#
# Limits: prefer one .tar per arm (files are typically 4-20 MB each; archive <2 GB).
# Never commit raw runs/*/clips/*.mp4 into main.

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPO="${REPO:-colbymorris08/PreFlightPitchTips}"
ARM="${1:-}"
PURGE=0
shift || true
for arg in "$@"; do
  case "$arg" in
    --purge) PURGE=1 ;;
    -h|--help)
      sed -n '1,20p' "$0"
      exit 0
      ;;
  esac
done

if [[ -z "$ARM" ]]; then
  echo "usage: $0 <arm_dir_name> [--purge]" >&2
  exit 2
fi

WORK="$ROOT/runs/$ARM"
CLIPS="$WORK/clips"
if [[ ! -d "$CLIPS" ]]; then
  echo "no clips dir: $CLIPS" >&2
  exit 1
fi

N_MP4=$(find "$CLIPS" -maxdepth 1 -name '*.mp4' | wc -l | tr -d ' ')
if [[ "$N_MP4" -eq 0 ]]; then
  echo "no mp4s under $CLIPS — nothing to upload (already purged or never fetched)"
  exit 0
fi

# casey_mize_poc -> poc-clips-casey-mize-YYYY-MM-DD (dated to avoid tag collisions)
SLUG="${ARM%_poc}"
SLUG="${SLUG%-poc}"
SLUG="${SLUG//_/-}"
TAG="poc-clips-${SLUG}-$(date -u +%Y-%m-%d)"
STAGING="/tmp/preflight_${TAG}"
TAR="/tmp/${SLUG}_clips.tar"
rm -rf "$STAGING" "$TAR"
mkdir -p "$STAGING"
cp "$CLIPS"/*.mp4 "$STAGING/"
shopt -s nullglob
cp "$CLIPS"/*.meta.json "$STAGING/" 2>/dev/null || true
shopt -u nullglob

python3 - <<PY
from pathlib import Path
import json, hashlib, time
d = Path("$STAGING")
rows = []
for p in sorted(d.glob("*.mp4")):
    rows.append({
        "play_id": p.stem,
        "bytes": p.stat().st_size,
        "sha256_16": hashlib.sha256(p.read_bytes()).hexdigest()[:16],
    })
manifest = {
    "arm": "$ARM",
    "tag": "$TAG",
    "repo": "$REPO",
    "n_mp4": len(rows),
    "total_bytes": sum(r["bytes"] for r in rows),
    "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "clips": rows,
}
(d / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
print(f"packed {manifest['n_mp4']} mp4s ({manifest['total_bytes']/1e6:.1f} MB)")
PY

tar -cf "$TAR" -C "$(dirname "$STAGING")" "$(basename "$STAGING")"
BYTES=$(stat -f%z "$TAR" 2>/dev/null || stat -c%s "$TAR")
if [[ "$BYTES" -gt 2000000000 ]]; then
  echo "archive >2GB — split before upload (GitHub hard limit)" >&2
  exit 1
fi

NOTES=$(cat <<NOTEEOF
Preflight PoC broadcast clips for \`$ARM\`.

- Durable store: this Release (not git history).
- After upload, local \`clips/*.mp4\` may be purged; tracks + reports stay.
- Restore via \`scripts/archive_poc_clips.py <arm> --restore\` or Savant \`play_id\`.
- Do **not** commit these MP4s into git history.
NOTEEOF
)

if gh release view "$TAG" -R "$REPO" >/dev/null 2>&1; then
  gh release upload "$TAG" "$TAR" -R "$REPO" --clobber
else
  gh release create "$TAG" "$TAR" -R "$REPO" --title "PoC clips: $ARM" --notes "$NOTES"
fi

export PYTHONPATH="$ROOT/cv"
python3 - <<PY
import sys
from preflight.clip_release import verify_release_asset
v = verify_release_asset("$REPO", "$TAG", "$(basename "$TAR")", min_bytes=int("$BYTES"))
if not v.get("ok"):
    print(f"upload verify failed: {v.get('error')}", file=sys.stderr)
    sys.exit(1)
print(f"verified asset on release ({v.get('size')} bytes)")
PY

URL="https://github.com/${REPO}/releases/tag/${TAG}"
ASSET_SIZE=$(ls -lh "$TAR" | awk '{print $5}')
echo "uploaded: $URL"
echo "asset:    $(basename "$TAR") ($ASSET_SIZE)"
echo "download: https://github.com/${REPO}/releases/download/${TAG}/$(basename "$TAR")"

# Sidecar so janitor/scalers know this arm is safely archived on GitHub.
python3 - <<PY
import json, time
from pathlib import Path
work = Path("$WORK")
manifest = json.loads(Path("$STAGING/MANIFEST.json").read_text()) if Path("$STAGING/MANIFEST.json").is_file() else {}
# STAGING may already be mid-clean; rebuild minimal sidecar from env
payload = {
    "arm": "$ARM",
    "tag": "$TAG",
    "repo": "$REPO",
    "url": "$URL",
    "download": "https://github.com/${REPO}/releases/download/${TAG}/$(basename "$TAR")",
    "asset": "$(basename "$TAR")",
    "n_mp4": int("$N_MP4"),
    "uploaded_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
}
(work / "clips_release.json").write_text(json.dumps(payload, indent=2) + "\n")
print(f"wrote {work / 'clips_release.json'}")
PY

if [[ "$PURGE" -eq 1 ]]; then
  python3 - <<PY
from pathlib import Path
from preflight.clip_release import purge_local_clips_after_verified_archive
work = Path("$WORK")
n, freed = purge_local_clips_after_verified_archive(work, repo="$REPO")
print(f"purged {n} mp4s ({freed/1e9:.2f} GB); tracks/reports retained")
PY
fi

rm -rf "$STAGING" "$TAR"
df -h /
