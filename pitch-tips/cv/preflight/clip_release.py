"""
Durable PoC clip store = GitHub Releases (not local disk, not git history).

User intent: free laptop disk by uploading ``runs/<arm>_poc/clips/*.mp4`` to a
Release, *then* deleting local copies. Blind purge without upload is what
orphaned ~286 arms (features.csv kept, pixels gone, no Release archive).

Sidecar ``clips_release.json`` records where the archive lives so restore and
janitor can tell "safely purged" from "lost".
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Any

from preflight.clip_cache import _retain, purge_tracked_clips

DEFAULT_REPO = os.environ.get("PREFLIGHT_CLIPS_REPO", "colbymorris08/PreFlightPitchTips")
MAX_ASSET_BYTES = 2_000_000_000  # GitHub hard limit


def _arm_slug(work: Path) -> str:
    name = work.name
    if name.endswith("_poc"):
        name = name[: -len("_poc")]
    return name.replace("_", "-")


def release_tag_for(work: Path, *, dated: bool = True) -> str:
    slug = _arm_slug(work)
    if dated:
        return f"poc-clips-{slug}-{time.strftime('%Y-%m-%d', time.gmtime())}"
    return f"poc-clips-{slug}"


def sidecar_path(work: Path) -> Path:
    return work / "clips_release.json"


def load_sidecar(work: Path) -> dict[str, Any] | None:
    p = sidecar_path(work)
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def write_sidecar(work: Path, payload: dict[str, Any]) -> None:
    sidecar_path(work).write_text(json.dumps(payload, indent=2) + "\n")


def _mp4s(work: Path) -> list[Path]:
    clips = work / "clips"
    if not clips.is_dir():
        return []
    return sorted(clips.glob("*.mp4"))


def _gh(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["gh", *args],
        check=check,
        capture_output=True,
        text=True,
    )


def verify_release_asset(
    repo: str,
    tag: str,
    asset: str,
    *,
    min_bytes: int = 1,
) -> dict[str, Any]:
    """
    Confirm a Release tag exists and lists ``asset`` with size >= ``min_bytes``.
    """
    proc = _gh(
        "release",
        "view",
        tag,
        "-R",
        repo,
        "--json",
        "assets,url",
        check=False,
    )
    if proc.returncode != 0:
        return {"ok": False, "error": (proc.stderr or proc.stdout or "release not found").strip()}
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return {"ok": False, "error": f"bad gh json: {exc}"}
    for a in data.get("assets") or []:
        name = a.get("name") or ""
        if name != asset:
            continue
        size = int(a.get("size") or 0)
        if size < min_bytes:
            return {
                "ok": False,
                "error": f"asset {asset} size {size} < min {min_bytes}",
            }
        return {
            "ok": True,
            "url": data.get("url"),
            "asset": name,
            "size": size,
        }
    return {"ok": False, "error": f"asset {asset!r} not on release {tag}"}


def purge_local_clips_after_verified_archive(
    work: Path,
    *,
    repo: str = DEFAULT_REPO,
    keep_per_arm: int = 0,
    play_ids: set[str] | None = None,
) -> tuple[int, float]:
    """
    Remove local ``clips/*.mp4`` once the Release asset is verified on GitHub.

    When ``play_ids`` is set, only those stems are candidates (the uploaded set).
    """
    work = work.resolve()
    side = load_sidecar(work)
    if side and side.get("tag") and side.get("asset"):
        min_bytes = int(side.get("asset_bytes") or side.get("total_bytes") or 1)
        ok = verify_release_asset(
            repo,
            str(side["tag"]),
            str(side["asset"]),
            min_bytes=max(1, min_bytes // 2),
        )
        if not ok.get("ok"):
            return (0, 0.0)

    clips = work / "clips"
    if not clips.is_dir():
        return (0, 0.0)
    candidates = sorted(clips.glob("*.mp4"))
    if play_ids is not None:
        candidates = [p for p in candidates if p.stem in play_ids]
    keep = _retain(work, candidates, keep_per_arm)
    freed = 0.0
    n = 0
    for mp4 in candidates:
        if mp4 in keep:
            continue
        try:
            freed += mp4.stat().st_size
            mp4.unlink()
            n += 1
        except OSError:
            continue
    return (n, freed)


def upload_poc_clips_to_release(
    work: Path,
    *,
    repo: str = DEFAULT_REPO,
    purge_after: bool = False,
    keep_per_arm: int = 0,
) -> dict[str, Any]:
    """
    Pack tracked-arm clips into a tar, upload as a GitHub Release asset, write sidecar.

    Returns a result dict with keys: ok, tag, url, n_mp4, total_bytes, purged, error?
    """
    work = work.resolve()
    mp4s = _mp4s(work)
    if not mp4s:
        return {"ok": True, "skipped": True, "reason": "no_mp4s", "n_mp4": 0, "purged": 0}

    tag = release_tag_for(work)
    slug = _arm_slug(work)
    tar_name = f"{slug}_clips.tar"

    staging = Path(tempfile.mkdtemp(prefix=f"preflight_{tag}_"))
    tar_path = Path(tempfile.gettempdir()) / tar_name
    try:
        rows = []
        for p in mp4s:
            dest = staging / p.name
            shutil.copy2(p, dest)
            rows.append(
                {
                    "play_id": p.stem,
                    "bytes": p.stat().st_size,
                    "sha256_16": hashlib.sha256(p.read_bytes()).hexdigest()[:16],
                }
            )
        for meta in (work / "clips").glob("*.meta.json"):
            shutil.copy2(meta, staging / meta.name)

        manifest = {
            "arm": work.name,
            "tag": tag,
            "repo": repo,
            "n_mp4": len(rows),
            "total_bytes": sum(r["bytes"] for r in rows),
            "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "clips": rows,
        }
        (staging / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")

        if tar_path.is_file():
            tar_path.unlink()
        with tarfile.open(tar_path, "w") as tf:
            tf.add(staging, arcname=staging.name)

        asset_bytes = tar_path.stat().st_size
        if asset_bytes > MAX_ASSET_BYTES:
            return {
                "ok": False,
                "error": f"archive {asset_bytes} bytes > 2GB GitHub limit — split before upload",
                "n_mp4": len(mp4s),
                "purged": 0,
            }

        notes = (
            f"Preflight PoC broadcast clips for `{work.name}`.\n\n"
            "- Durable store: this Release (not git history).\n"
            "- Local laptop may purge `clips/*.mp4` after upload; tracks + reports stay.\n"
            "- Re-download this asset or re-fetch by `play_id` from Savant when pixels needed.\n"
        )

        view = _gh("release", "view", tag, "-R", repo, check=False)
        if view.returncode == 0:
            _gh("release", "upload", tag, str(tar_path), "-R", repo, "--clobber")
        else:
            _gh(
                "release",
                "create",
                tag,
                str(tar_path),
                "-R",
                repo,
                "--title",
                f"PoC clips: {work.name}",
                "--notes",
                notes,
            )

        verified = verify_release_asset(repo, tag, tar_name, min_bytes=asset_bytes)
        if not verified.get("ok"):
            return {
                "ok": False,
                "error": f"upload verify failed: {verified.get('error')}",
                "tag": tag,
                "n_mp4": len(mp4s),
                "purged": 0,
            }

        url = f"https://github.com/{repo}/releases/tag/{tag}"
        download = f"https://github.com/{repo}/releases/download/{tag}/{tar_name}"
        payload = {
            **manifest,
            "url": url,
            "download": download,
            "asset": tar_name,
            "asset_bytes": asset_bytes,
            "uploaded_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        write_sidecar(work, payload)

        purged = 0
        freed = 0.0
        if purge_after:
            uploaded_ids = {r["play_id"] for r in rows}
            purged, freed = purge_local_clips_after_verified_archive(
                work,
                repo=repo,
                keep_per_arm=keep_per_arm,
                play_ids=uploaded_ids,
            )

        return {
            "ok": True,
            "tag": tag,
            "url": url,
            "download": download,
            "n_mp4": len(mp4s),
            "total_bytes": manifest["total_bytes"],
            "asset_bytes": asset_bytes,
            "purged": purged,
            "freed_bytes": freed,
        }
    except (OSError, subprocess.CalledProcessError) as exc:
        err = getattr(exc, "stderr", None) or str(exc)
        return {"ok": False, "error": str(err).strip() or str(exc), "n_mp4": len(mp4s), "purged": 0}
    finally:
        shutil.rmtree(staging, ignore_errors=True)
        if tar_path.is_file():
            try:
                tar_path.unlink()
            except OSError:
                pass


def archive_then_purge_tracked_clips(
    work: Path,
    *,
    keep_per_arm: int = 0,
    repo: str = DEFAULT_REPO,
    require_upload: bool = True,
    force_purge_if_already_archived: bool = True,
) -> dict[str, Any]:
    """
    Upload clips to Releases (if any), then purge tracked local mp4s.

    If ``require_upload`` and upload fails, does **not** purge (preserves pixels).
    If a sidecar already proves a prior upload, may purge without re-uploading.
    """
    work = work.resolve()
    n_local = len(_mp4s(work))
    if n_local == 0:
        return {"ok": True, "skipped": True, "reason": "no_mp4s", "purged": 0}

    prior = load_sidecar(work)
    if prior and prior.get("download") and force_purge_if_already_archived:
        # Already on GitHub — safe to free local disk without re-upload.
        purged, freed = purge_local_clips_after_verified_archive(
            work, repo=repo, keep_per_arm=keep_per_arm
        )
        return {
            "ok": True,
            "reused_sidecar": True,
            "tag": prior.get("tag"),
            "url": prior.get("url"),
            "purged": purged,
            "freed_bytes": freed,
            "n_mp4": n_local,
        }

    result = upload_poc_clips_to_release(
        work, repo=repo, purge_after=True, keep_per_arm=keep_per_arm
    )
    if result.get("ok"):
        return result
    if require_upload:
        result["purged"] = 0
        result["held_local"] = True
        return result
    # Emergency only: caller explicitly allows lossy purge.
    purged, freed = purge_tracked_clips(work, keep_per_arm=keep_per_arm)
    result["purged"] = purged
    result["freed_bytes"] = freed
    result["lossy_purge"] = True
    return result


def restore_clips_from_release(
    work: Path,
    *,
    repo: str = DEFAULT_REPO,
    tag: str | None = None,
) -> dict[str, Any]:
    """Download Release tar and extract mp4s into ``work/clips``."""
    work = work.resolve()
    clips = work / "clips"
    clips.mkdir(parents=True, exist_ok=True)
    side = load_sidecar(work) or {}
    tag = tag or side.get("tag")
    if not tag:
        # Try undated stable tag + latest dated listing is left to caller.
        tag = release_tag_for(work, dated=False)
    asset = side.get("asset") or f"{_arm_slug(work)}_clips.tar"
    dest_dir = Path(tempfile.mkdtemp(prefix="preflight_restore_"))
    try:
        _gh(
            "release",
            "download",
            tag,
            "-R",
            repo,
            "-p",
            asset,
            "-D",
            str(dest_dir),
        )
        tar_path = dest_dir / asset
        if not tar_path.is_file():
            # sometimes nested
            cands = list(dest_dir.rglob("*.tar"))
            if not cands:
                return {"ok": False, "error": f"no tar downloaded for {tag}/{asset}"}
            tar_path = cands[0]
        with tarfile.open(tar_path, "r") as tf:
            tf.extractall(dest_dir)
        n = 0
        for mp4 in dest_dir.rglob("*.mp4"):
            shutil.copy2(mp4, clips / mp4.name)
            n += 1
        return {"ok": True, "tag": tag, "n_mp4": n, "clips_dir": str(clips)}
    except (OSError, subprocess.CalledProcessError) as exc:
        err = getattr(exc, "stderr", None) or str(exc)
        return {"ok": False, "error": str(err).strip() or str(exc)}
    finally:
        shutil.rmtree(dest_dir, ignore_errors=True)
