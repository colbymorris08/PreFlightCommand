"""
Select the strongest published pitcher tips under product rules.

Rules:
  - No batter-handedness strata for pitchers
  - No R3-only strata
  - Cap at MAX_PUBLISHED_PITCHER_TIPS (3), preferring higher precision/lift/floor
    and visually obvious cues (glove height, flare, tempo) over micro-motion
"""
from __future__ import annotations

import re
from typing import Any

from preflight.context import MAX_PUBLISHED_PITCHER_TIPS
from preflight.thresholds import TIP_CONFIDENCE_FLOOR

# Features a runner/coach can actually see in side-by-side CF video.
_VISUAL_OBVIOUS = (
    "glove_vs_belt",
    "glove_elevation",
    "glove_flare",
    "hand_gap",
    "set_hold",
    "tempo",
    "glove_drift",
    "settle",
)

_BANNED_STRATA_RE = re.compile(
    r"(?:^|[+|_\s,\[])(?:lhh|rhh|3b)(?:[+|_\s,\]]|$)|"
    r"lefties|righties|third only|vs left|vs right|"
    r"runner_batter",
    re.I,
)


def tip_mentions_banned_stratum(tip: dict[str, Any]) -> bool:
    """True if tip is LHH/RHH-only or R3-only (or runner×batter)."""
    parts = [
        tip.get("title"),
        tip.get("situationLabel"),
        tip.get("situationId"),
        tip.get("situation"),
        " ".join(str(x) for x in (tip.get("context") or [])),
        str((tip.get("stratum") or {}).get("kind") or ""),
        str((tip.get("stratum") or {}).get("value") or ""),
    ]
    blob = " ".join(str(p) for p in parts if p)
    if _BANNED_STRATA_RE.search(blob):
        return True
    sk = str((tip.get("stratum") or {}).get("kind") or "")
    sv = str((tip.get("stratum") or {}).get("value") or "")
    if sk == "batter":
        return True
    if sk == "runner_batter":
        return True
    if sk == "runner" and sv in {"3b", "third"}:
        return True
    return False


def _feature_key(tip: dict[str, Any]) -> str:
    feat = str(tip.get("feature") or tip.get("col") or tip.get("title") or "").lower()
    # strip arrow / brackets noise from mined titles
    feat = feat.split("→")[0].split("->")[0].strip()
    return feat


def visual_bonus(tip: dict[str, Any]) -> float:
    feat = _feature_key(tip)
    if any(v in feat for v in _VISUAL_OBVIOUS):
        return 1.0
    if "wrist" in feat:
        return -0.35
    return 0.0


def tip_strength(tip: dict[str, Any]) -> tuple:
    """Higher is better: visual clarity, then precision/lift/confidence/sample."""
    prec = float(tip.get("precision") or tip.get("confidence") or 0.0)
    conf = float(tip.get("confidence") or tip.get("accuracy") or 0.0)
    lift = float(tip.get("lift") or 0.0)
    floor_m = float(tip.get("separation_floor_multiples") or 0.0)
    n = int(tip.get("nType") or tip.get("n") or 0)
    # Visual bonus dominates so glove-height/flare beat wrist micro-motion
    # even when the latter has a slightly higher raw accuracy.
    return (visual_bonus(tip), prec, lift, conf, floor_m, n)


def _pitch_pair_key(tip: dict[str, Any]) -> str:
    pred = str(tip.get("predicts") or tip.get("pitchType") or "").upper()
    codes = [c for c in re.findall(r"\b([A-Z]{2})\b", pred) if c not in {"VS", "OF", "TO"}]
    if len(codes) >= 2:
        return " vs ".join(sorted(codes[:2]))
    if len(codes) == 1:
        return codes[0]
    return pred or "unknown"


def _pair_key(tip: dict[str, Any]) -> str:
    """Dedupe key: one published tip per pitch-type contrast."""
    return _pitch_pair_key(tip)


def select_pitcher_tips(
    tips: list[dict[str, Any]],
    *,
    max_tips: int = MAX_PUBLISHED_PITCHER_TIPS,
    floor: float = TIP_CONFIDENCE_FLOOR,
) -> list[dict[str, Any]]:
    """
    Filter banned strata, keep tips clearing the floor, rank by strength,
    diversify by pitch-pair, cap at max_tips.
    """
    eligible = []
    for t in tips:
        if tip_mentions_banned_stratum(t):
            continue
        conf = float(t.get("confidence") or t.get("accuracy") or t.get("precision") or 0)
        if conf < floor:
            continue
        eligible.append(t)

    eligible.sort(key=tip_strength, reverse=True)
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for tip in eligible:
        key = _pair_key(tip)
        if key in seen:
            continue
        seen.add(key)
        ranked = dict(tip)
        ranked["rank"] = len(out) + 1
        out.append(ranked)
        if len(out) >= max_tips:
            break
    return out


def attach_contrast_videos(
    tip: dict[str, Any],
    *,
    prefix: str,
    sit_suffix: str = "",
) -> dict[str, Any]:
    """
    Attach videoA/videoB paths from predicts 'A vs B' (or single pitch vs baseline).
    Preserves explicit video paths already set on visual-QA / showcase tips.
    """
    out = dict(tip)
    if out.get("videoA") and out.get("videoB"):
        return out
    pred = str(tip.get("predicts") or tip.get("pitchType") or "")
    codes = [c for c in re.findall(r"\b([A-Z]{2})\b", pred.upper()) if c not in {"VS", "OF", "TO"}]
    if len(codes) >= 2:
        a, b = codes[0].lower(), codes[1].lower()
    elif len(codes) == 1:
        a = codes[0].lower()
        b = "ff" if a != "ff" else "sl"
    else:
        return out
    # Map knuckle-curve publish code used for Ray exemplars.
    remap = {"kc": "cu"}
    a = remap.get(a, a)
    b = remap.get(b, b)
    out["videoA"] = f"media/video/{prefix}_{a}{sit_suffix}.mp4"
    out["videoB"] = f"media/video/{prefix}_{b}{sit_suffix}.mp4"
    out["pitch_a_label"] = tip.get("pitch_a_label") or codes[0]
    if len(codes) >= 2:
        out["pitch_b_label"] = tip.get("pitch_b_label") or codes[1]
    return out


def sit_suffix_for_tip(tip: dict[str, Any]) -> str:
    """Match media/video situational exemplar naming when present."""
    blob = " ".join(
        str(x)
        for x in [
            tip.get("situationLabel"),
            tip.get("situationId"),
            tip.get("situation"),
            " ".join(str(c) for c in (tip.get("context") or [])),
            str((tip.get("stratum") or {}).get("value") or ""),
        ]
        if x
    ).lower()
    if "second" in blob or "2b" in blob or "risp" in blob or "second_any" in blob:
        return "_runner_2b"
    if re.search(r"\b1b\b|first only|first", blob):
        return "_runner_1b"
    if "runners_on" in blob or "runners on" in blob:
        return "_runners_on"
    if "empty" in blob or "bases empty" in blob:
        return "_bases_empty"
    # Delivery-only strata usually publish as the default tip1 clip (no suffix).
    return ""
