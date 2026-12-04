# Media local purge guard

**Live site = GitHub Pages**, not this laptop.

- Videos: `https://colbymorris08.github.io/PreFlightPitchTips/media/video/*.mp4`
- Label pools: `media/detection/label_pool|hard_gloves|hand_in_glove/` on the same host
- Archive remotes: `origin` (`apexstats-dashboard`) + `preflight` (`PreFlightPitchTips` `main` / `gh-pages`)

## Rules

1. After publish, local `pitch-tips/media/video/*.mp4` may be **empty**. Deployed Pages still works.
2. Local `file://` / `python -m http.server` preview **will** 404 videos until you re-fetch specific files.
3. **Never** `git add pitch-tips/` wholesale after a purge. That stages deletions and can wipe Pages on the next subtree push.
4. Orchestrator deploy (`chc_full_staff_orch.deploy`) must only `git add` specific new `.mp4`s + JSON.
5. Tracked media paths use `git update-index --skip-worktree` so accidental status/add does not stage local deletions.
6. `_KEEP_FIXED.txt` means **keep on GitHub** — not “must exist on disk locally.”

## PoC run clips (league / overnight)

Showcase `media/video/` ≠ Savant PoC `runs/*/clips/`. Pack PoC MP4s to **GitHub Releases**, then purge locally. See `REMOTE_CLIPS.md`.

## Re-fetch one video for local work

```bash
git checkout HEAD -- pitch-tips/media/video/roupp_cu.mp4
# then clear skip-worktree for that path if needed:
git update-index --no-skip-worktree pitch-tips/media/video/roupp_cu.mp4
```
