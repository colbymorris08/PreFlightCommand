# Remote PoC clips (GitHub Releases)

**Do not** commit `runs/*/clips/*.mp4` into git history. Showcase site videos stay on Pages (`media/video/`); league PoC broadcast clips go to **GitHub Releases**.

## Why Releases

| Store | Use |
|-------|-----|
| Git tree / LFS on `main` | Avoid — history + quota blow up |
| GitHub Pages `media/video/` | Curated tip exemplars only |
| **Releases** (`poc-clips-<arm>-YYYY-MM-DD`) | Full PoC clip archives per arm (**durable store**) |
| Savant re-fetch by `play_id` | Fallback when no Release yet; slower than restore |

GitHub: soft ~100 MB / file advice, hard **2 GB** / asset. Pack one `.tar` per arm.

## Policy (intended)

1. Track the arm (clips land in `runs/<arm>_poc/clips/`).
2. **Upload** the outing to a Release (`clip_release` / `upload_poc_clips_release.sh`).
3. Write `runs/<arm>_poc/clips_release.json` (tag + download URL).
4. **Then** purge local `clips/*.mp4` to free laptop disk.

Scalers (`scale_league` / `scale_nlwest`), `clip_janitor`, and `disk_guard --aggressive` all use **archive → purge**. They will **not** delete local mp4s if upload fails.

```bash
cd pitch-tips
# Shell one-shot
./scripts/upload_poc_clips_release.sh casey_mize_poc --purge

# Python (same policy)
python3 -c "
from pathlib import Path
from preflight.clip_release import archive_then_purge_tracked_clips
print(archive_then_purge_tracked_clips(Path('runs/casey_mize_poc')))
"
```

Retrack after features-only:

```bash
python3 scripts/retrack_from_features.py --run-dir runs/logan_webb_poc \
  --build-primitives --archive-clips
```

## Restore one arm

```bash
cd pitch-tips
# Uses runs/<arm>/clips_release.json for tag + asset name
python3 scripts/archive_poc_clips.py runs/will_sanford_poc --restore

# Manual (casey_mize example)
gh release download poc-clips-casey-mize-2026-09-13 \
  -R colbymorris08/PreFlightPitchTips -p 'casey-mize_clips.tar' -D /tmp/casey_clips
tar -xf /tmp/casey_clips/casey-mize_clips.tar -C runs/casey_mize_poc/clips
```

## Laptop disk cleanup (non-PoC)

```bash
./scripts/free_local_disk.sh              # dry-run
FREE_DISK_CACHES=1 ./scripts/free_local_disk.sh --apply
```

Showcase `media/video/*.mp4` may be deleted locally after Pages publish; restore with `git checkout HEAD -- pitch-tips/media/video/<file>` (see `MEDIA_LOCAL_PURGE_GUARD.md`).

## Live archive

| Arm | Release | Assets |
|-----|---------|--------|
| `casey_mize_poc` | [poc-clips-casey-mize-2026-09-13](https://github.com/colbymorris08/PreFlightPitchTips/releases/tag/poc-clips-casey-mize-2026-09-13) | `casey-mize_clips.tar` (~219 MB) |
| `juan_mejia_poc` | [poc-clips-juan-mejia-2026-10-06](https://github.com/colbymorris08/PreFlightPitchTips/releases/tag/poc-clips-juan-mejia-2026-10-06) | `juan-mejia_clips.tar` (12 mp4 + MANIFEST) |
| `will_sanford_poc` | [poc-clips-will-sanford-2026-10-06](https://github.com/colbymorris08/PreFlightPitchTips/releases/tag/poc-clips-will-sanford-2026-10-06) | `will-sanford_clips.tar` |
| `merrill_kelly_poc` | [poc-clips-merrill-kelly-2026-10-06](https://github.com/colbymorris08/PreFlightPitchTips/releases/tag/poc-clips-merrill-kelly-2026-10-06) | `merrill-kelly_clips.tar` |
| `michael_soroka_poc` | [poc-clips-michael-soroka-2026-10-06](https://github.com/colbymorris08/PreFlightPitchTips/releases/tag/poc-clips-michael-soroka-2026-10-06) | `michael-soroka_clips.tar` |
| `alex_lange_poc` | [poc-clips-alex-lange-2026-10-06](https://github.com/colbymorris08/PreFlightPitchTips/releases/tag/poc-clips-alex-lange-2026-10-06) | `alex-lange_clips.tar` |

## Historical gap (fixed going forward)

~27 GB of finished-PoC `clips/` were deleted **locally without Release upload**. Those MP4s are not on this laptop and were not archived — only `play_id`s in `features.csv` remain. Forward path: **always upload → purge**. Re-fetch from Savant only when pixel work needs an arm that was never archived.

## Related

- `cv/preflight/clip_release.py` — upload / restore / archive-then-purge
- `cv/preflight/clip_cache.py` — local delete helper only
- `scripts/clip_janitor.py` — background archive→purge
- `cv/preflight/disk_guard.py` — `MIN_FREE_GB = 30`
- `docs/MEDIA_LOCAL_PURGE_GUARD.md` — Pages showcase videos
