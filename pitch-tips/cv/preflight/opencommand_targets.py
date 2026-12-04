"""
OpenCommand glove/mitt targets for catcher tip discern.

Replaces the Preflight ``cmitt_*`` (parts_gear box) tip path with OpenCommand
inferred mitt targets (broadcast glove CV → camera pose → glove XYZ →
empirical-Bayes target). ``cmitt_*`` remains available for the command-tracking
UI overlay; tip discovery gates on ``oc_target_*`` columns from this module.

Data: Hugging Face ``tomdoyo/open-command`` season files under
``pitch-tips/command-tracking/data/opencommand/`` (targets.csv.gz + pbp_info.csv.gz).
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd

from preflight.thresholds import count_bucket

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OC_DIR = ROOT / "command-tracking" / "data" / "opencommand"

# Tip-discern feature prefix (gated in discern.CATCHER_FEATURE_PREFIXES).
OC_TARGET_PREFIX = "oc_target_"

_PITCHOUT_RE = re.compile(r"pitch\s*out", re.IGNORECASE)


def resolve_oc_dir(oc_dir: Path | str | None = None) -> Path:
    path = Path(oc_dir) if oc_dir else DEFAULT_OC_DIR
    if not path.is_dir():
        raise FileNotFoundError(
            f"OpenCommand data dir missing: {path}. "
            "Download with: hf download tomdoyo/open-command --repo-type dataset "
            f"--local-dir {DEFAULT_OC_DIR}"
        )
    return path


@lru_cache(maxsize=2)
def _load_targets_cached(oc_dir_str: str) -> pd.DataFrame:
    path = Path(oc_dir_str) / "targets.csv.gz"
    cols = [
        "play_id",
        "game_pk",
        "park",
        "status",
        "plausible",
        "naive_x_in",
        "naive_z_in",
        "inferred_x_in",
        "inferred_z_in",
        "plate_x_in",
        "plate_z_in",
        "target_frame",
        "y_depth_ft",
    ]
    df = pd.read_csv(path, usecols=lambda c: c in cols)
    df["play_id"] = df["play_id"].astype(str)
    return df


@lru_cache(maxsize=2)
def _load_pbp_cached(oc_dir_str: str) -> pd.DataFrame:
    path = Path(oc_dir_str) / "pbp_info.csv.gz"
    cols = [
        "play_id",
        "game_pk",
        "date",
        "pitcher_id",
        "pitcher",
        "batter_id",
        "pitch_type",
        "description",
        "plate_x",
        "plate_z",
        "sz_top",
        "sz_bot",
    ]
    df = pd.read_csv(path, usecols=lambda c: c in cols)
    df["play_id"] = df["play_id"].astype(str)
    return df


def load_targets(oc_dir: Path | str | None = None) -> pd.DataFrame:
    return _load_targets_cached(str(resolve_oc_dir(oc_dir))).copy()


def load_pbp(oc_dir: Path | str | None = None) -> pd.DataFrame:
    return _load_pbp_cached(str(resolve_oc_dir(oc_dir))).copy()


def is_pitchout_row(
    *,
    pitch_type: Any = None,
    description: Any = None,
) -> bool:
    """Pitchouts: Statcast ``PO`` / ``FO`` (pitchout) or description text."""
    pt = str(pitch_type or "").strip().upper()
    if pt in {"PO", "FO"}:
        # FO is also forkball in some feeds — require description when FO.
        if pt == "PO":
            return True
        if description is not None and _PITCHOUT_RE.search(str(description)):
            return True
        return False
    if description is not None and _PITCHOUT_RE.search(str(description)):
        return True
    return False


def _feature_row(t: pd.Series) -> dict[str, float]:
    """Derive tip features from one OpenCommand target row (inches)."""
    ix = float(t["inferred_x_in"]) if pd.notna(t.get("inferred_x_in")) else float("nan")
    iz = float(t["inferred_z_in"]) if pd.notna(t.get("inferred_z_in")) else float("nan")
    nx = float(t["naive_x_in"]) if pd.notna(t.get("naive_x_in")) else float("nan")
    nz = float(t["naive_z_in"]) if pd.notna(t.get("naive_z_in")) else float("nan")
    px = float(t["plate_x_in"]) if pd.notna(t.get("plate_x_in")) else float("nan")
    pz = float(t["plate_z_in"]) if pd.notna(t.get("plate_z_in")) else float("nan")

    out = {
        "oc_target_x_in": ix,
        "oc_target_z_in": iz,
        "oc_target_naive_x_in": nx,
        "oc_target_naive_z_in": nz,
        "oc_target_abs_x_in": abs(ix) if ix == ix else float("nan"),
        "oc_target_radial_in": (
            float(np.hypot(ix, iz - 30.0)) if ix == ix and iz == iz else float("nan")
        ),
        "oc_target_vs_plate_x_in": (ix - px) if ix == ix and px == px else float("nan"),
        "oc_target_vs_plate_z_in": (iz - pz) if iz == iz and pz == pz else float("nan"),
        "oc_target_shrink_x_in": (ix - nx) if ix == ix and nx == nx else float("nan"),
        "oc_target_shrink_z_in": (iz - nz) if iz == iz and nz == nz else float("nan"),
        "oc_target_frame": (
            float(t["target_frame"]) if pd.notna(t.get("target_frame")) else float("nan")
        ),
    }
    return out


def build_oc_features_for_catalog(
    catalog: Iterable[dict],
    *,
    oc_dir: Path | str | None = None,
    require_plausible: bool = True,
) -> pd.DataFrame:
    """
    Join a catcher pitch catalog to OpenCommand mitt targets.

    Catalog rows supply play_id, pitch_type, balls/strikes, game context.
    Returns one row per catalog pitch with an OC join (missing targets dropped
    unless ``status`` is present — we keep joined rows only).
    """
    rows = list(catalog)
    if not rows:
        return pd.DataFrame()

    cat = pd.DataFrame(rows)
    cat["play_id"] = cat["play_id"].astype(str)
    oc = resolve_oc_dir(oc_dir)
    targets = _load_targets_cached(str(oc))
    pbp = _load_pbp_cached(str(oc))

    merged = cat.merge(targets, on="play_id", how="inner", suffixes=("", "_oc"))
    if "game_pk_oc" in merged.columns and "game_pk" in merged.columns:
        # Prefer catalog game_pk; drop OC duplicate.
        merged = merged.drop(columns=["game_pk_oc"], errors="ignore")

    pbp_cols = ["play_id", "description", "date", "sz_top", "sz_bot", "pitch_type"]
    pbp_sub = pbp[[c for c in pbp_cols if c in pbp.columns]].rename(
        columns={"pitch_type": "oc_pbp_pitch_type"}
    )
    merged = merged.merge(pbp_sub, on="play_id", how="left")

    if require_plausible and "plausible" in merged.columns:
        merged = merged[merged["plausible"].fillna(False).astype(bool)]
    if "status" in merged.columns:
        merged = merged[merged["status"].astype(str).str.lower().eq("ok") | merged["status"].isna()]

    if merged.empty:
        return pd.DataFrame()

    # Prefer catalog pitch_type; fill from pbp when missing.
    if "pitch_type" not in merged.columns:
        merged["pitch_type"] = merged.get("oc_pbp_pitch_type")
    else:
        miss = merged["pitch_type"].isna() | (merged["pitch_type"].astype(str).str.len() == 0)
        if "oc_pbp_pitch_type" in merged.columns:
            merged.loc[miss, "pitch_type"] = merged.loc[miss, "oc_pbp_pitch_type"]

    feat_rows = [_feature_row(r) for _, r in merged.iterrows()]
    feat_df = pd.DataFrame(feat_rows)
    out = pd.concat([merged.reset_index(drop=True), feat_df], axis=1)

    # Count bucket for strata.
    if "balls" in out.columns and "strikes" in out.columns:
        out["count_bucket"] = [
            count_bucket(int(b or 0), int(s or 0))
            for b, s in zip(out["balls"].fillna(0), out["strikes"].fillna(0))
        ]
    else:
        out["count_bucket"] = "unknown"

    descs = out["description"] if "description" in out.columns else pd.Series([None] * len(out))
    out["is_pitchout"] = [
        is_pitchout_row(pitch_type=pt, description=d)
        for pt, d in zip(out["pitch_type"], descs)
    ]
    out["oc_target_measured"] = out["oc_target_x_in"].notna() & out["oc_target_z_in"].notna()
    out["oc_source"] = "open-command"
    return out


def pitchout_summary(feat_df: pd.DataFrame) -> dict[str, Any]:
    """Surface pitchouts for analyst review (often telegraphed targets)."""
    if feat_df is None or feat_df.empty or "is_pitchout" not in feat_df.columns:
        return {"n_pitchouts": 0, "note": "no pitchout column"}
    po = feat_df[feat_df["is_pitchout"].fillna(False)]
    n = int(len(po))
    if n == 0:
        return {
            "n_pitchouts": 0,
            "note": (
                "No pitchouts (PO / description) in joined OpenCommand subset. "
                "MLB pitchouts are rare; description-flagged pitchouts in season "
                "pbp may not land on this catcher's catalog."
            ),
        }
    summary: dict[str, Any] = {
        "n_pitchouts": n,
        "pitch_types": po["pitch_type"].astype(str).value_counts().to_dict(),
        "count_buckets": (
            po["count_bucket"].astype(str).value_counts().to_dict()
            if "count_bucket" in po.columns
            else {}
        ),
    }
    # Typical target location on pitchouts vs rest.
    for col in ("oc_target_x_in", "oc_target_z_in", "oc_target_abs_x_in"):
        if col not in feat_df.columns:
            continue
        po_m = float(pd.to_numeric(po[col], errors="coerce").mean())
        rest = feat_df[~feat_df["is_pitchout"].fillna(False)]
        rest_m = float(pd.to_numeric(rest[col], errors="coerce").mean()) if len(rest) else float("nan")
        summary[f"mean_{col}_pitchout"] = round(po_m, 3) if po_m == po_m else None
        summary[f"mean_{col}_other"] = round(rest_m, 3) if rest_m == rest_m else None
    summary["play_ids"] = po["play_id"].astype(str).head(20).tolist()
    summary["note"] = (
        "Pitchouts often show extreme lateral mitt targets; inspect means vs arsenal."
    )
    return summary


def oc_coverage_stats(feat_df: pd.DataFrame) -> dict[str, Any]:
    if feat_df is None or feat_df.empty:
        return {"n_oc_measured": 0, "oc_coverage": 0.0, "n_rows": 0}
    n = len(feat_df)
    measured = 0
    if "oc_target_measured" in feat_df.columns:
        measured = int(feat_df["oc_target_measured"].fillna(False).sum())
    elif "oc_target_x_in" in feat_df.columns:
        measured = int(pd.to_numeric(feat_df["oc_target_x_in"], errors="coerce").notna().sum())
    return {
        "n_rows": n,
        "n_oc_measured": measured,
        "oc_coverage": round(measured / max(n, 1), 3),
    }


__all__ = [
    "DEFAULT_OC_DIR",
    "OC_TARGET_PREFIX",
    "build_oc_features_for_catalog",
    "is_pitchout_row",
    "load_pbp",
    "load_targets",
    "oc_coverage_stats",
    "pitchout_summary",
    "resolve_oc_dir",
]
