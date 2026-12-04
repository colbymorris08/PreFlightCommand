#!/usr/bin/env python3
"""Extract tip-phase stills and attach stillA/stillB to showcase tips.

Primary path (Roupp seed): copy labeled deck stills into media/stills/{pitcher}/
keyed by pitch type + delivery phase + optional situation filter.

Secondary path: when exemplar MP4s exist, grab the frame at tip.anchor_a / anchor_b
(or phase defaults) so arms like Mason Miller can be filled from runner-on-2nd film.

Angle X2 ("2B view") uses runner_2b exemplars — the product's CF second-base look
(true club X2 camera remains schema-ready when footage lands).

Usage:
  python3 scripts/extract_tip_stills.py --pitcher landen_roupp
  python3 scripts/extract_tip_stills.py --pitcher landen_roupp --from-video --angle X2
  python3 scripts/extract_tip_stills.py --pitcher mason_miller --from-video --angle X2
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STILLS_ROOT = ROOT / "media" / "stills"
VIDEO_DIRS = [ROOT / "media" / "video", ROOT / "media" / "videos"]
DEMO_PATHS = [ROOT / "demo.json", ROOT / "data" / "demo.json"]

# Tip-id → deck still seed (CF) when videos are purged.
ROUPP_TIP_SEEDS: dict[str, dict] = {
    "lead_landen_roupp_glove_elevation_lift_1": {
        "phase": "peak_lift",
        "a_code": "cu",
        "b_code": "si",
        "a_src": "media/deck/roupp_cu_curve_lift.png",
        "b_src": "media/deck/roupp_si_sinker_lift.png",
        "filter": "all|all",
        "x2": True,
    },
    "lead_landen_roupp_hand_depth_pocket_2": {
        "phase": "set",
        "a_code": "ch",
        "b_code": "si",
        "a_src": "media/deck/roupp_ch_change_set.png",
        "b_src": "media/deck/roupp_si_sinker_set.png",
        "filter": "stretch|all",
        "x2": True,
    },
    "lead_landen_roupp_settle_lift_tempo_3": {
        "phase": "set",
        "a_code": "cu",
        "b_code": "si",
        "a_src": "media/deck/roupp_cu_curve_set.png",
        "b_src": "media/deck/roupp_si_sinker_set.png",
        "filter": "stretch|runners_on",
        "x2": False,
    },
    "lead_landen_roupp_glove_pocket_flare_4": {
        "phase": "peak_lift",
        "a_code": "cu",
        "b_code": "si",
        "a_src": "media/deck/roupp_cu_curve_lift.png",
        "b_src": "media/deck/roupp_si_sinker_lift.png",
        "filter": "stretch|all",
        "x2": True,  # mitt leather toward 2B
    },
    "lead_landen_roupp_glove_drift_dx_5": {
        "phase": "hand_break",
        "a_code": "si",
        "b_code": "cu",
        "a_src": "media/deck/roupp_si_sinker_still.png",
        "b_src": "media/deck/roupp_cu_curve_still.png",
        "filter": "stretch|runners_on",
        "x2": True,
    },
}

# Mason Miller — prefer runner_2b film for X2 / from-second tips.
MILLER_TIP_SEEDS: dict[str, dict] = {
    "lead_mason_miller_glove_flare_at_lift_sl_ff_1": {
        "phase": "peak_lift",
        "a_code": "sl",
        "b_code": "ff",
        "filter": "second_any|all",
        "a_video": "media/video/mason_miller_sl_runner_2b.mp4",
        "b_video": "media/video/mason_miller_ff_runner_2b.mp4",
        "t_a": 2.40,
        "t_b": 2.20,
        "x2": True,
    },
    "lead_mason_miller_knee_flex_at_set_sl_ff_2": {
        "phase": "set",
        "a_code": "sl",
        "b_code": "ff",
        "filter": "second_any|all",
        "a_video": "media/video/mason_miller_sl_knee.mp4",
        "b_video": "media/video/mason_miller_ff_knee.mp4",
        "t_a": 1.80,
        "t_b": 1.60,
        "x2": True,
    },
    "lead_mason_miller_stance_width_at_set_ff_sl_4": {
        "phase": "set",
        "a_code": "ff",
        "b_code": "sl",
        "filter": "stretch|all",
        "a_video": "media/video/mason_miller_ff.mp4",
        "b_video": "media/video/mason_miller_sl.mp4",
        "t_a": 2.00,
        "t_b": 1.80,
        "x2": False,
    },
    "lead_mason_miller_hand_gap_at_lift_ff_sl_stretch_0": {
        "phase": "peak_lift",
        "a_code": "ff",
        "b_code": "sl",
        "filter": "stretch|all",
        "a_video": "media/video/mason_miller_ff.mp4",
        "b_video": "media/video/mason_miller_sl.mp4",
        "t_a": 2.40,
        "t_b": 2.20,
        "x2": False,
    },
    "lead_mason_miller_hand_vis_at_lift_ff_sl_stretch_0": {
        "phase": "peak_lift",
        "a_code": "ff",
        "b_code": "sl",
        "filter": "stretch|all",
        "a_video": "media/video/mason_miller_ff.mp4",
        "b_video": "media/video/mason_miller_sl.mp4",
        "t_a": 2.40,
        "t_b": 2.20,
        "x2": False,
    },
}

# Roupp X2: extract from runner_2b exemplars at tip anchors / phase defaults.
# Prefer base CF exemplars for matched A/B camera. Some *_runner_2b files are
# high-home cuts and break side-by-side compare if mixed with CF.
ROUPP_X2_VIDEOS = {
    "cu": "media/video/roupp_cu.mp4",
    "si": "media/video/roupp_si.mp4",
    "ch": "media/video/roupp_ch.mp4",
}

PHASE_FROM_DELIVERY = (
    (re.compile(r"peak|lift apex|balance point", re.I), "peak_lift"),
    (re.compile(r"set position|stationary set|at the set", re.I), "set"),
    (re.compile(r"hand (break|separation)|stride", re.I), "hand_break"),
    (re.compile(r"mid.?lift|set\s*→\s*peak", re.I), "mid_lift"),
)

PHASE_DEFAULT_T = {
    "peak_lift": 2.40,
    "mid_lift": 2.20,
    "set": 1.80,
    "hand_break": 2.80,
}


def pitch_code(label: str) -> str:
    p = (label or "").lower()
    if re.search(r"\bcu\b|curve", p):
        return "cu"
    if re.search(r"\bch\b|change", p):
        return "ch"
    if re.search(r"\bsl\b|slider|sweep", p):
        return "sl"
    if re.search(r"\bst\b|sweeper", p):
        return "st"
    if re.search(r"\bsi\b|sink", p):
        return "si"
    if re.search(r"\bfc\b|cutter", p):
        return "fc"
    if re.search(r"\bfs\b|split|fork", p):
        return "fs"
    if re.search(r"\bff\b|four|fastball|\bfast\b", p):
        return "ff"
    return "xx"


def phase_for_tip(tip: dict, seed: dict | None = None) -> str:
    if seed and seed.get("phase"):
        return str(seed["phase"])
    if tip.get("stillPhase") or tip.get("still_phase"):
        return str(tip.get("stillPhase") or tip.get("still_phase"))
    text = " ".join(
        str(tip.get(k) or "")
        for k in ("delivery_phase", "cue", "feature", "title", "what_to_spot")
    )
    for rx, phase in PHASE_FROM_DELIVERY:
        if rx.search(text):
            return phase
    return "peak_lift"


def sit_suffix(filter_id: str) -> str:
    c = (filter_id or "").lower()
    if "2b" in c or "second" in c:
        return "_runner_2b"
    if "1b" in c or "first" in c:
        return "_runner_1b"
    if "runners_on" in c or "runner" in c:
        return "_runners_on"
    if "bases_empty" in c or "empty" in c:
        return "_bases_empty"
    return ""


def still_rel(pitcher: str, code: str, phase: str, filt: str = "", angle: str = "") -> str:
    suf = sit_suffix(filt)
    ang = ""
    if angle and angle.upper() not in ("", "CF", "ALL"):
        ang = f"_{angle.lower()}"
    name = f"{code}_{phase}{suf}{ang}.png"
    return f"media/stills/{pitcher}/{name}"


def ensure_copy(src_rel: str, dest_rel: str) -> Path | None:
    src = ROOT / src_rel
    dest = ROOT / dest_rel
    if not src.is_file():
        print(f"  missing source: {src_rel}")
        return None
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists() or src.stat().st_mtime > dest.stat().st_mtime:
        shutil.copy2(src, dest)
    return dest


def find_video(rel_or_stem: str) -> Path | None:
    raw = (rel_or_stem or "").split("?")[0]
    if not raw:
        return None
    cand = ROOT / raw
    if cand.is_file():
        return cand
    stem = Path(raw).stem
    for d in VIDEO_DIRS:
        p = d / f"{stem}.mp4"
        if p.is_file():
            return p
        base = re.sub(
            r"_(runner_2b|runner_1b|runners_on|bases_empty|vs_rhb|vs_lhb|windup|stretch)$",
            "",
            stem,
        )
        plain = d / f"{base}.mp4"
        if plain.is_file():
            return plain
    return None


def video_duration(video: Path) -> float:
    try:
        import cv2
    except ImportError:
        return 0.0
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        return 0.0
    n = float(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30) or 30.0
    cap.release()
    return n / fps if n else 0.0


def extract_frame_from_video(video: Path, seconds: float, dest: Path) -> bool:
    try:
        import cv2
    except ImportError:
        print("  cv2 not available; skip video extract")
        return False
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        return False
    dur = video_duration(video)
    t = float(seconds)
    if dur > 0:
        t = min(max(0.05, t), max(0.1, dur - 0.05))
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
    ok, frame = cap.read()
    if not ok or frame is None:
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if n > 0:
            cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, n // 2))
            ok, frame = cap.read()
    cap.release()
    if not ok or frame is None:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    return bool(cv2.imwrite(str(dest), frame))


def tip_anchors(tip: dict, seed: dict | None = None) -> tuple[float, float]:
    phase = phase_for_tip(tip, seed)
    default = PHASE_DEFAULT_T.get(phase, 2.40)

    def num(*keys: str) -> float | None:
        for k in keys:
            if tip.get(k) is not None:
                try:
                    v = float(tip[k])
                except (TypeError, ValueError):
                    continue
                # tip.lift is often a separation multiple, not seconds — ignore <0.3 or >8
                if k == "lift" and (v < 0.4 or v > 8.0):
                    continue
                if 0.2 <= v <= 12.0:
                    return v
        return None

    t_a = num("anchor_a", "tA")
    t_b = num("anchor_b", "tB")
    if seed:
        t_a = t_a if t_a is not None else seed.get("t_a")
        t_b = t_b if t_b is not None else seed.get("t_b")
    return float(t_a if t_a is not None else default), float(t_b if t_b is not None else default)


def tip_is_x2(tip: dict, seed: dict | None = None) -> bool:
    if seed and seed.get("x2"):
        return True
    blob = " ".join(
        str(tip.get(k) or "")
        for k in ("situationId", "situationLabel", "video_spec", "what_to_spot", "context", "angle")
    ).lower()
    ctx = tip.get("context") or []
    if isinstance(ctx, list) and any("2b" in str(c).lower() or "second" in str(c).lower() for c in ctx):
        return True
    return any(x in blob for x in ("second", "2b", "runner_2b", "from second", "x2"))


def filter_aliases(filt: str, tip: dict) -> list[str]:
    out: list[str] = []
    ctx = tip.get("context") or []
    if isinstance(ctx, list):
        out.extend(str(x) for x in ctx)
    for key in ("situation", "situationLabel", "situationId"):
        if tip.get(key):
            out.append(str(tip[key]))
    for part in re.split(r"[|&,/]+", filt or ""):
        part = part.strip()
        if part and part not in ("all",):
            out.append(part)
    # 2B context aliases used by the UI select
    if tip_is_x2(tip):
        out.extend(["second_any", "2b", "runner_2b", "X2", "x2"])
    seen: set[str] = set()
    uniq = []
    for x in out:
        k = x.lower()
        if k not in seen:
            seen.add(k)
            uniq.append(x)
    return uniq


def attach_still_fields(
    tip: dict,
    *,
    still_a: str,
    still_b: str,
    phase: str,
    filt: str,
    angle: str,
    x2_cell: dict | None = None,
    force_x2: bool = False,
) -> None:
    tip["stillA"] = still_a
    tip["stillB"] = still_b
    tip["stillPhase"] = phase
    tip["stillFilter"] = filt
    tip["still_phase"] = phase
    tip["still_filter"] = filt
    tip["stillAngle"] = angle or tip.get("stillAngle") or "CF"
    tip["still_angle"] = tip["stillAngle"]

    by_filter = dict(tip.get("stillsByFilter") or tip.get("stills_by_filter") or {})
    cell = {"stillA": still_a, "stillB": still_b, "phase": phase, "angle": tip["stillAngle"]}
    by_filter[filt] = cell
    for alias in filter_aliases(filt, tip):
        by_filter.setdefault(alias, cell)
    if x2_cell:
        for key in ("X2", "x2", "second_any", "2b", "runner_2b", "second_any|all"):
            by_filter[key] = x2_cell
    tip["stillsByFilter"] = by_filter
    tip["stills_by_filter"] = by_filter

    # Dual-angle: keep CF tips visible on CF, X2-tagged tips also pass X2 filter.
    angles = tip.get("angles")
    if not isinstance(angles, list):
        angles = [tip.get("angle") or "CF"]
    angles = [str(a) for a in angles if a]
    if "CF" not in angles:
        angles.insert(0, "CF")
    if (force_x2 or tip_is_x2(tip)) and "X2" not in angles:
        angles.append("X2")
    tip["angles"] = angles
    # Primary angle for X2 tips becomes X2 when we extracted that view; else keep CF.
    if angle.upper() == "X2" and (force_x2 or tip_is_x2(tip)):
        tip["angle"] = "X2"
    elif not tip.get("angle"):
        tip["angle"] = "CF"


def seed_roupp_tip(tip: dict, pitcher: str, from_video: bool, angle: str) -> dict:
    tid = tip.get("id") or ""
    seed = ROUPP_TIP_SEEDS.get(tid)
    phase = phase_for_tip(tip, seed)
    filt = (seed or {}).get("filter") or tip.get("situationId") or "all|all"
    a_code = (seed or {}).get("a_code") or pitch_code(tip.get("pitch_a_label") or tip.get("pitchType") or "")
    b_code = (seed or {}).get("b_code") or pitch_code(tip.get("pitch_b_label") or "si")

    # Base CF stills from deck (or video if asked without X2).
    still_a = still_rel(pitcher, a_code, phase, filt)
    still_b = still_rel(pitcher, b_code, phase, filt)
    a_base = still_rel(pitcher, a_code, phase, "")
    b_base = still_rel(pitcher, b_code, phase, "")
    if seed:
        ensure_copy(seed["a_src"], a_base)
        ensure_copy(seed["b_src"], b_base)
        if still_a != a_base:
            ensure_copy(seed["a_src"], still_a)
        if still_b != b_base:
            ensure_copy(seed["b_src"], still_b)

    t_a, t_b = tip_anchors(tip, seed)
    if from_video and angle.upper() != "X2":
        for rel, vkey, t in (
            (still_a, tip.get("videoA") or tip.get("video_a"), t_a),
            (still_b, tip.get("videoB") or tip.get("video_b"), t_b),
        ):
            vid = find_video(str(vkey or ""))
            if vid and extract_frame_from_video(vid, t, ROOT / rel):
                print(f"  CF extract {rel} @ {t:.2f}s ← {vid.name}")

    x2_cell = None
    if tip_is_x2(tip, seed) or angle.upper() == "X2":
        x2_a = still_rel(pitcher, a_code, phase, "second_any|all", angle="X2")
        x2_b = still_rel(pitcher, b_code, phase, "second_any|all", angle="X2")
        want_video = from_video or angle.upper() == "X2"
        if want_video:
            for rel, code, t in ((x2_a, a_code, t_a), (x2_b, b_code, t_b)):
                vrel = ROUPP_X2_VIDEOS.get(code) or f"media/video/roupp_{code}_runner_2b.mp4"
                vid = find_video(vrel)
                if not vid:
                    print(f"  missing X2 video for {code}: {vrel}")
                    continue
                if extract_frame_from_video(vid, t, ROOT / rel):
                    print(f"  X2 extract {rel} @ {t:.2f}s ← {vid.name}")
        if (ROOT / x2_a).is_file() and (ROOT / x2_b).is_file():
            x2_cell = {"stillA": x2_a, "stillB": x2_b, "phase": phase, "angle": "X2"}
            if angle.upper() == "X2":
                still_a, still_b = x2_a, x2_b

    attach_still_fields(
        tip,
        still_a=still_a,
        still_b=still_b,
        phase=phase,
        filt=filt,
        angle="X2" if (angle.upper() == "X2" and x2_cell) else "CF",
        x2_cell=x2_cell,
        force_x2=bool((seed or {}).get("x2")) or tip_is_x2(tip, seed),
    )
    return tip


def seed_miller_tip(tip: dict, pitcher: str, from_video: bool, angle: str) -> dict:
    tid = tip.get("id") or ""
    seed = MILLER_TIP_SEEDS.get(tid)
    phase = phase_for_tip(tip, seed)
    filt = (seed or {}).get("filter") or tip.get("situationId") or "stretch|all"
    a_code = (seed or {}).get("a_code") or pitch_code(tip.get("pitchType") or tip.get("contrast") or "sl")
    b_code = (seed or {}).get("b_code") or "ff"
    t_a, t_b = tip_anchors(tip, seed)

    use_x2 = angle.upper() == "X2" or tip_is_x2(tip, seed)
    ang_tag = "X2" if use_x2 and tip_is_x2(tip, seed) else ""
    still_a = still_rel(pitcher, a_code, phase, filt, angle=ang_tag)
    still_b = still_rel(pitcher, b_code, phase, filt, angle=ang_tag)

    a_video = (seed or {}).get("a_video") or tip.get("videoA")
    b_video = (seed or {}).get("b_video") or tip.get("videoB")
    # Prefer runner_2b exemplars for X2 pass.
    if use_x2 and tip_is_x2(tip, seed):
        a_video = (seed or {}).get("a_video") or f"media/video/mason_miller_{a_code}_runner_2b.mp4"
        b_video = (seed or {}).get("b_video") or f"media/video/mason_miller_{b_code}_runner_2b.mp4"

    if from_video or use_x2:
        for rel, vkey, t in ((still_a, a_video, t_a), (still_b, b_video, t_b)):
            vid = find_video(str(vkey or ""))
            if not vid:
                print(f"  missing video: {vkey}")
                continue
            if extract_frame_from_video(vid, t, ROOT / rel):
                print(f"  extract {rel} @ {t:.2f}s ← {vid.name}")

    x2_cell = None
    if tip_is_x2(tip, seed) and (ROOT / still_a).is_file() and (ROOT / still_b).is_file():
        x2_cell = {"stillA": still_a, "stillB": still_b, "phase": phase, "angle": "X2"}

    attach_still_fields(
        tip,
        still_a=still_a,
        still_b=still_b,
        phase=phase,
        filt=filt,
        angle="X2" if (use_x2 and tip_is_x2(tip, seed)) else "CF",
        x2_cell=x2_cell,
        force_x2=bool((seed or {}).get("x2")) or tip_is_x2(tip, seed),
    )
    return tip


def pitcher_slug(pitcher_id: str) -> str:
    if "roupp" in pitcher_id:
        return "landen_roupp"
    if "miller" in pitcher_id:
        return "mason_miller"
    return pitcher_id


def patch_player(demo: dict, pitcher_id: str, from_video: bool, angle: str) -> dict:
    players = demo.get("players") or {}
    slug = pitcher_slug(pitcher_id)
    targets = []
    for key in players:
        if key == pitcher_id or pitcher_id in key or key in pitcher_id:
            targets.append(key)
        elif "roupp" in slug and "roupp" in key:
            targets.append(key)
        elif "miller" in slug and "miller" in key and "bobby" not in key:
            targets.append(key)
    if not targets:
        raise SystemExit(f"pitcher not found: {pitcher_id}")

    manifest = {"pitcher": slug, "angle": angle, "stills_dir": f"media/stills/{slug}", "tips": []}
    patched: set[str] = set()

    for key in targets:
        pl = players[key]
        for tip in pl.get("tips") or []:
            if "roupp" in slug:
                seed_roupp_tip(tip, slug, from_video=from_video, angle=angle)
            elif "miller" in slug:
                seed_miller_tip(tip, slug, from_video=from_video, angle=angle)
            else:
                raise SystemExit(f"no seed path for {slug}")
            tid = tip.get("id") or ""
            if tid not in patched:
                patched.add(tid)
                manifest["tips"].append(
                    {
                        "id": tid,
                        "phase": tip.get("stillPhase"),
                        "filter": tip.get("stillFilter"),
                        "angle": tip.get("angle"),
                        "angles": tip.get("angles"),
                        "stillA": tip.get("stillA"),
                        "stillB": tip.get("stillB"),
                        "stillsByFilter": {
                            k: v
                            for k, v in (tip.get("stillsByFilter") or {}).items()
                            if k in ("X2", "x2", "second_any", "2b", "runner_2b", tip.get("stillFilter"))
                        },
                    }
                )
        pl["stillMode"] = "prefer_stills"
        players[key] = pl

    # Mark meta X2 active once we have stills.
    meta = demo.setdefault("meta", {})
    for ang in meta.get("angles") or []:
        if ang.get("id") == "X2" and any(
            (ROOT / "media" / "stills" / slug).glob("*_x2.png")
        ):
            ang["status"] = "active"
            ang["note"] = "CF second-base look (runner on 2nd) tip stills; club X2 camera pending"

    out_dir = STILLS_ROOT / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    man_name = "manifest_x2.json" if angle.upper() == "X2" else "manifest.json"
    (out_dir / man_name).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"manifest → {out_dir / man_name} ({len(manifest['tips'])} tips)")
    return demo


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pitcher", default="landen_roupp")
    ap.add_argument("--from-video", action="store_true")
    ap.add_argument(
        "--angle",
        default="CF",
        help="CF (default) or X2 (2B view / runner-on-2nd look)",
    )
    args = ap.parse_args()

    demo = json.loads(DEMO_PATHS[0].read_text(encoding="utf-8"))
    demo = patch_player(demo, args.pitcher, from_video=args.from_video, angle=args.angle)
    payload = json.dumps(demo, indent=2, ensure_ascii=False) + "\n"
    for path in DEMO_PATHS:
        path.write_text(payload, encoding="utf-8")
        print(f"updated {path.relative_to(ROOT)}")

    slug = pitcher_slug(args.pitcher)
    still_dir = STILLS_ROOT / slug
    pngs = sorted(still_dir.glob("*.png")) if still_dir.is_dir() else []
    x2 = [p for p in pngs if "_x2" in p.name or "runner_2b" in p.name]
    print(f"stills on disk: {len(pngs)} png ({len(x2)} 2B/x2-tagged) in {still_dir.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
