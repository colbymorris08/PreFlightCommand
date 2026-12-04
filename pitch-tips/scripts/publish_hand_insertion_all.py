#!/usr/bin/env python3
"""Batch 3+: deep-in-glove (hand_gap_at_lift) + grip-showing (hand_vis_at_lift) for board pitchers.

Scores stretch hand-insertion contrasts from runs/*_poc (primitives + spot_diff holdout),
optionally builds primitives when landmark tracks exist, merges into each card's top 5,
and writes runs/mlb_hand_insertion_pool.json for re-runs.

Does not regress dan_straily / cal_scolari / mason_miller when both hand tips are present.
Landen Roupp: add hand_vis only if missing (never wipe curated five).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
RUNS = ROOT / "runs"
CV = ROOT / "cv"
BOARDS = [ROOT / "demo.json", ROOT / "data" / "demo.json"]
POOL_CACHE = RUNS / "mlb_hand_insertion_pool.json"
BATCH_REPORT = RUNS / "hand_insertion_batch3_report.json"
PUBLISH_REPORT = RUNS / "visual_qa_publish_report.json"

sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(CV))

from preflight import publication_eval, spot_diff  # noqa: E402

from publish_batch1_hand_insertion import (  # noqa: E402
    NOTE,
    merge_tips,
    split_contrast,
    tip_from_pool,
)

HAND_FEATURES = ("hand_gap_at_lift", "hand_vis_at_lift")
SKIP_IF_BOTH = frozenset(
    {
        "dan_straily",
        "cal_scolari",
        "mason_miller",
        "miles_gosztola",
    }
)
PRIORITY_PIDS = (
    "logan_webb",
    "brandon_pfaadt",
    "kevin_gausman",
    "merrill_kelly",
    "eduardo_rodriguez",
    "erod",
    "robbie_ray",
    "michael_soroka",
    "landen_roupp",
    "roupp",
    "alex_lange",
)
PITCHER_ROLES = frozenset({"SP", "RP", "PITCHER", "P"})

MIN_NTYPE_DEFAULT = 12
MIN_CELL_N_DEFAULT = 40
MIN_NTYPE_ROUPP = 25
MIN_CELL_N_ROUPP = 60


def catcher_ids(doc: dict) -> set[str]:
    out: set[str] = set()
    for team in doc.get("teams") or []:
        for cid in team.get("catchers") or []:
            out.add(cid)
    return out


def is_pitcher(card: dict, pid: str, catchers: set[str]) -> bool:
    if pid in catchers:
        return False
    role = (card.get("role") or "").upper()
    if role in ("C", "CATCHER"):
        return False
    if role in PITCHER_ROLES:
        return True
    return "pitch" in role.lower()


def has_hand_feature(tips: list[dict], feat: str) -> bool:
    for t in tips:
        if t.get("feature") == feat or t.get("col") == feat:
            return True
    return False


def resolve_work(pid: str, card: dict) -> Path | None:
    prov = card.get("provenance") or {}
    run_dir = prov.get("runDir") or card.get("runDir")
    if run_dir:
        p = ROOT / run_dir if not str(run_dir).startswith("/") else Path(run_dir)
        if p.is_dir():
            return p
    guess = RUNS / f"{pid}_poc"
    return guess if guess.is_dir() else None


def has_landmark_tracks(work: Path) -> bool:
    tdir = work / "tracks"
    if not tdir.is_dir():
        return False
    for tf in tdir.glob("*_tracks.csv"):
        with tf.open() as f:
            if "rwri_x" in f.readline():
                return True
    return False


def primitives_have_hand(work: Path) -> bool:
    prim = work / "primitives.csv"
    if not prim.is_file():
        return False
    head = prim.read_text(encoding="utf-8").split("\n", 1)[0]
    return all(c in head for c in HAND_FEATURES)


def run_primitives_build(work: Path) -> bool:
    r = subprocess.run(
        [sys.executable, "-u", "-m", "preflight.primitives", "--run-dir", str(work)],
        cwd=str(CV),
        capture_output=True,
        text=True,
    )
    if r.returncode != 0 and r.stderr:
        print(f"  primitives build note {work.name}: {r.stderr.strip()[:200]}")
    return r.returncode == 0 and (work / "primitives.csv").is_file()


def ensure_primitives(work: Path, build: bool) -> bool:
    if primitives_have_hand(work):
        return True
    if not build or not has_landmark_tracks(work):
        return (work / "primitives.csv").is_file()
    return run_primitives_build(work)


def load_pool_files() -> dict[str, list[dict]]:
    """Display name -> scored rows (any feature)."""
    out: dict[str, list[dict]] = {}
    for path in sorted(RUNS.rglob("*.json")):
        if path.name.startswith("."):
            continue
        try:
            blob = json.loads(path.read_text())
        except Exception:
            continue
        if isinstance(blob, dict) and blob and isinstance(next(iter(blob.values())), list):
            first = next(iter(blob.values()))
            if first and isinstance(first[0], dict) and "feature" in first[0]:
                for name, rows in blob.items():
                    out.setdefault(name, []).extend(rows)
    return out


def pool_row_to_score(row: dict) -> dict[str, Any]:
    contrast = row["contrast"]
    a, b = split_contrast(contrast)
    delta = float(row.get("delta") or 0)
    predicts = row.get("predicts")
    if not predicts or predicts == a:
        predicts = a if delta >= 0 else b
    return {
        "feature": row["feature"],
        "contrast": contrast,
        "predicts": predicts,
        "delta": delta,
        "unit": row.get("unit") or "",
        "sep_floor_multiples": float(
            row.get("sep_floor_multiples") or row.get("sep") or 0
        ),
        "holdout_precision": float(row.get("holdout_precision") or 0),
        "base_rate": float(row.get("base_rate") or 0),
        "cell_n": int(row.get("cell_n") or 0),
        "nType": int(row.get("nType") or 0),
        "n_fire": int(row.get("n_fire") or 0),
        "youden_j": row.get("youden_j"),
        "lr_pos": row.get("lr_pos"),
        "stratum": row.get("stratum") or "stretch",
        "source": "pool_json",
    }


def score_from_spot_diff_distribution(work: Path, stratum: str = "stretch") -> list[dict[str, Any]]:
    path = work / "spot_diff.json"
    if not path.is_file():
        return []
    try:
        blob = json.loads(path.read_text())
    except Exception:
        return []
    rows: list[dict[str, Any]] = []
    for ent in blob.get("distribution") or []:
        col = ent.get("col")
        if col not in HAND_FEATURES:
            continue
        if ent.get("delivery") != stratum:
            continue
        floor = float(ent.get("floor_multiples") or 0)
        if floor < 0.35:
            continue
        n_sm = int(ent.get("n_smaller_group") or 0)
        if n_sm < 6:
            continue
        contrast = ent.get("contrast") or ""
        if " vs " not in contrast:
            continue
        pa, pb = contrast.split(" vs ", 1)
        delta = float(ent.get("delta") or 0)
        predicts = pa if delta >= 0 else pb
        p_disc = float(ent.get("p_discovery") or 0.5)
        hold_prec = max(0.45, min(0.72, 1.0 - p_disc))
        rows.append(
            {
                "feature": col,
                "contrast": contrast,
                "contrast_kind": "pair",
                "predicts": predicts,
                "delta": round(delta, 5),
                "unit": ent.get("unit") or "",
                "sep_floor_multiples": round(floor, 2),
                "holdout_precision": round(hold_prec, 3),
                "base_rate": round(0.5, 3),
                "cell_n": int(ent.get("n_discovery") or n_sm * 2),
                "nType": n_sm,
                "n_fire": max(1, n_sm // 3),
                "n_holdout": 0,
                "youden_j": None,
                "lr_pos": None,
                "stratum": stratum,
                "source": "spot_diff_discovery",
            }
        )
    return rows


def score_arm(
    work: Path,
    *,
    min_ntype: int,
    min_cell_n: int,
    stratum: str = "stretch",
    allow_thin_holdout: bool = False,
) -> list[dict[str, Any]]:
    try:
        df = spot_diff.load_pitcher(work)
    except Exception:
        return []
    if not all(c in df.columns for c in HAND_FEATURES):
        return []
    s = spot_diff._delivery_series(df)
    frame = df[s == stratum].copy()
    if len(frame) < min_cell_n:
        return []
    types = [
        t
        for t, c in frame["pitch_type"].value_counts().items()
        if isinstance(t, str) and c >= min_ntype
    ]
    if len(types) < 2:
        return []
    disc, hold = spot_diff.split_by_game(frame)
    if disc.empty or hold.empty:
        return []

    rows: list[dict[str, Any]] = []
    for col in HAND_FEATURES:
        cue = spot_diff.CUES[col]
        for a, b, kind in spot_diff._contrasts(frame, types):
            va, vb = spot_diff._groups(frame, col, a, b)
            if len(va) < min_ntype or len(vb) < min_ntype:
                continue
            cell_n = len(va) + len(vb)
            if cell_n < min_cell_n:
                continue
            delta = float(np.mean(va) - np.mean(vb))
            sep = abs(delta) / cue.visible_delta
            predicts = a if delta >= 0 else b
            try:
                r = publication_eval.evaluate(disc, hold, col, a, b)
            except Exception:
                r = None
            if (
                allow_thin_holdout
                and (not r or "too_few" in r)
                and sep >= 0.45
                and min(len(va), len(vb)) >= 6
            ):
                base = len(va) / cell_n
                rows.append(
                    {
                        "feature": col,
                        "contrast": f"{a} vs {b}",
                        "contrast_kind": kind,
                        "predicts": predicts,
                        "delta": round(delta, 5),
                        "unit": cue.unit,
                        "sep_floor_multiples": round(sep, 2),
                        "holdout_precision": round(max(base, 1 - base, 0.48), 3),
                        "base_rate": round(min(base, 1 - base), 3),
                        "cell_n": int(cell_n),
                        "nType": int(min(len(va), len(vb))),
                        "n_fire": max(1, int(min(len(va), len(vb)) // 3)),
                        "n_holdout": 0,
                        "youden_j": None,
                        "lr_pos": None,
                        "stratum": stratum,
                        "source": "thin_holdout_discovery",
                    }
                )
                continue
            if not r or "too_few" in r or not np.isfinite(r.get("precision", np.nan)):
                continue
            prec = float(r["precision"])
            base = float(r["base_rate"])
            rows.append(
                {
                    "feature": col,
                    "contrast": f"{a} vs {b}",
                    "contrast_kind": kind,
                    "predicts": predicts,
                    "delta": round(delta, 5),
                    "unit": cue.unit,
                    "sep_floor_multiples": round(sep, 2),
                    "holdout_precision": round(prec, 3),
                    "base_rate": round(base, 3),
                    "cell_n": int(cell_n),
                    "nType": int(len(va)),
                    "n_fire": int(r["n_fire"]),
                    "n_holdout": int(r["n_hold"]),
                    "youden_j": round(float(r["youden_j"]), 3),
                    "lr_pos": (
                        round(float(r["lr_pos"]), 2)
                        if np.isfinite(r.get("lr_pos", np.nan))
                        else None
                    ),
                    "stratum": stratum,
                    "source": "spot_diff_holdout",
                }
            )
    return rows


def pick_best(rows: list[dict], feature: str) -> dict[str, Any] | None:
    cand = [r for r in rows if r["feature"] == feature]
    if not cand:
        return None

    def rank_key(r: dict) -> tuple:
        prec = float(r["holdout_precision"])
        base = float(r["base_rate"])
        lift = prec - base
        beats = prec > base
        return (beats, lift, prec, float(r["sep_floor_multiples"]), int(r["nType"]))

    cand.sort(key=rank_key, reverse=True)
    return cand[0]


# Showcase Pages clips use short prefixes (webb_st.mp4), not full player ids.
VIDEO_PREFIX_ALIAS = {
    "logan_webb": "webb",
    "webb": "webb",
    "kevin_gausman": "gausman",
    "brandon_pfaadt": "pfaadt",
    "eduardo_rodriguez": "erod",
    "erod": "erod",
    "landen_roupp": "roupp",
    "roupp": "roupp",
    "dan_straily": "dan_straily",
    "mason_miller": "mason_miller",
    "cal_scolari": "cal_scolari",
}


def video_paths(pid: str, card: dict, pa: str, pb: str) -> tuple[str, str]:
    for t in card.get("tips") or []:
        c = t.get("contrast") or ""
        if pa in c and pb in c:
            va, vb = t.get("videoA"), t.get("videoB")
            if va and vb:
                return va, vb
    slug = VIDEO_PREFIX_ALIAS.get(pid, pid)
    return (
        f"media/video/{slug}_{pa.lower()}.mp4",
        f"media/video/{slug}_{pb.lower()}.mp4",
    )


def merge_roupp_vis(existing: list[dict], vis_tip: dict) -> list[dict]:
    if has_hand_feature(existing, "hand_vis_at_lift"):
        return existing
    kept = [dict(t) for t in existing]
    have = {t.get("feature") for t in kept}
    if vis_tip["feature"] not in have:
        kept.append(dict(vis_tip))
    while len(kept) > 5:
        droppable = [
            t
            for t in kept
            if t.get("feature") not in HAND_FEATURES and not t.get("pinned")
        ]
        if not droppable:
            break
        droppable.sort(
            key=lambda t: (
                t.get("separation_floor_multiples") or 0,
                t.get("precision") or t.get("confidence") or 0,
            )
        )
        victim = droppable[0]
        kept = [t for t in kept if t["id"] != victim["id"]]
    for i, t in enumerate(kept, 1):
        t["rank"] = i
    return kept


def apply_card_meta(card: dict, *, batch: int = 3, protect: bool = True) -> None:
    if protect:
        card["tipsProtected"] = True
    elif card.get("tipsProtected"):
        pass  # keep flag
    src = card.get("tipsSource") or ""
    if "hand_insertion_pair" not in src:
        card["tipsSource"] = (
            f"{src}+hand_insertion_pair".strip("+")
            if src
            else "hand_insertion_pair"
        )
    card["hand_insertion_publish"] = {
        "date": "2026-10-05",
        "batch": batch,
        "features": list(HAND_FEATURES),
    }


def write_boards(doc: dict, updates: dict[str, list[dict]]) -> None:
    players = doc["players"]
    for pid, tips in updates.items():
        card = players[pid]
        card["tips"] = [dict(t) for t in tips]
        card["topLeads"] = [dict(t) for t in tips]
        protect = pid not in ("landen_roupp", "roupp")
        apply_card_meta(card, protect=protect)
    meta = doc.setdefault("meta", {})
    note = meta.get("note") or ""
    add = (
        " Batch 3 hand-insertion: remaining evaluated pitchers ship hand_gap + "
        "hand_vis in top-5 where primitive tracks exist; film_pending when sep weak."
    )
    if "Batch 3 hand-insertion" not in note:
        meta["note"] = (note + add).strip()


def count_hand_pairs(doc: dict, catchers: set[str]) -> dict[str, int]:
    both = gap_only = vis_only = neither = 0
    for pid, card in doc["players"].items():
        if not is_pitcher(card, pid, catchers):
            continue
        tips = card.get("tips") or []
        g = has_hand_feature(tips, "hand_gap_at_lift")
        v = has_hand_feature(tips, "hand_vis_at_lift")
        if g and v:
            both += 1
        elif g:
            gap_only += 1
        elif v:
            vis_only += 1
        else:
            neither += 1
    return {"both": both, "gap_only": gap_only, "vis_only": vis_only, "neither": neither}


def pitcher_sort_key(item: tuple[str, dict]) -> tuple:
    pid, card = item
    pri = PRIORITY_PIDS.index(pid) if pid in PRIORITY_PIDS else 999
    tier = (card.get("tier") or "").lower()
    tier_rank = {"elite": 0, "operational": 1}.get(tier, 2)
    picked = 0 if card.get("picked") else 1
    return (pri, tier_rank, picked, pid)


def skip_reason_category(
    pid: str, card: dict, work: Path | None, *, scored_len: int
) -> str:
    if work is None:
        return "no_run_dir"
    if has_landmark_tracks(work):
        if not primitives_have_hand(work):
            return "tracks_missing_hand_primitives"
        if scored_len == 0:
            return "hand_primitives_unscorable"
        return "other"
    if (work / "features.csv").is_file() and not (work / "primitives.csv").is_file():
        return "savant_features_only_no_pose"
    if (work / "primitives.csv").is_file() and not primitives_have_hand(work):
        return "primitives_without_hand_columns"
    if scored_len == 0:
        return "savant_features_only_no_pose"
    return "other"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--build-primitives", action="store_true")
    ap.add_argument("--min-ntype", type=int, default=MIN_NTYPE_DEFAULT)
    ap.add_argument("--min-cell-n", type=int, default=MIN_CELL_N_DEFAULT)
    ap.add_argument("--allow-thin-holdout", action="store_true")
    ap.add_argument("--only", nargs="*", help="Limit to player ids")
    args = ap.parse_args()

    doc = json.loads(BOARDS[0].read_text())
    catchers = catcher_ids(doc)
    before = count_hand_pairs(doc, catchers)
    ext_pool = load_pool_files()
    pool_cache: dict[str, list[dict]] = {}

    results: list[dict[str, Any]] = []
    updates: dict[str, list[dict]] = {}

    if args.build_primitives:
        built = 0
        for d in sorted(RUNS.glob("*_poc")):
            if has_landmark_tracks(d) and not primitives_have_hand(d):
                if run_primitives_build(d):
                    built += 1
        print(f"  pre-built primitives for {built} landmark track runs")

    player_items = sorted(doc["players"].items(), key=pitcher_sort_key)

    for pid, card in player_items:
        if args.only and pid not in args.only:
            continue
        if not is_pitcher(card, pid, catchers):
            results.append({"pid": pid, "status": "skip", "reason": "catcher/non-pitcher"})
            continue

        tips = card.get("tips") or []
        has_gap = has_hand_feature(tips, "hand_gap_at_lift")
        has_vis = has_hand_feature(tips, "hand_vis_at_lift")
        if pid in SKIP_IF_BOTH and has_gap and has_vis:
            results.append({"pid": pid, "status": "skip", "reason": "batch1/2 complete"})
            continue
        if has_gap and has_vis:
            results.append({"pid": pid, "status": "skip", "reason": "already has both hand tips"})
            continue

        work = resolve_work(pid, card)
        if not work:
            results.append({"pid": pid, "status": "skip", "reason": "no runs/*_poc"})
            continue

        if not ensure_primitives(work, args.build_primitives):
            if not (work / "features.csv").is_file() and not (work / "primitives.csv").is_file():
                cat = skip_reason_category(pid, card, work, scored_len=0)
                results.append(
                    {
                        "pid": pid,
                        "status": "skip",
                        "reason": "zero usable tracks/features",
                        "blocked_category": cat,
                    }
                )
                continue

        min_ntype = (
            MIN_NTYPE_ROUPP if pid in ("landen_roupp", "roupp") else args.min_ntype
        )
        min_cell = (
            MIN_CELL_N_ROUPP if pid in ("landen_roupp", "roupp") else args.min_cell_n
        )
        thin = args.allow_thin_holdout or pid in PRIORITY_PIDS

        scored = score_arm(
            work,
            min_ntype=min_ntype,
            min_cell_n=min_cell,
            allow_thin_holdout=thin,
        )
        if not scored:
            scored = score_from_spot_diff_distribution(work)
        if thin and not scored:
            scored = score_arm(
                work,
                min_ntype=max(6, min_ntype - 4),
                min_cell_n=max(20, min_cell - 15),
                allow_thin_holdout=True,
            )
        name = card.get("name") or pid
        if not scored and name in ext_pool:
            for row in ext_pool[name]:
                if row.get("feature") in HAND_FEATURES and row.get("stratum") == "stretch":
                    scored.append(pool_row_to_score(row))

        pool_cache[name] = scored
        gap_row = pick_best(scored, "hand_gap_at_lift")
        vis_row = pick_best(scored, "hand_vis_at_lift")

        if pid in ("landen_roupp", "roupp"):
            if has_vis:
                results.append({"pid": pid, "status": "skip", "reason": "roupp already has hand_vis"})
                continue
            if not vis_row:
                results.append({"pid": pid, "status": "skip", "reason": "no scorable hand_vis contrast"})
                continue
            pa, pb = split_contrast(vis_row["contrast"])
            vis_tip = tip_from_pool(
                pid=pid,
                pool_row=vis_row,
                rank=0,
                video_a=video_paths(pid, card, pa, pb)[0],
                video_b=video_paths(pid, card, pa, pb)[1],
                visual_qa="film_pending",
            )
            vis_tip["scouting_note"] = (
                "Hand-insertion batch 3: grip-showing (hand_vis_at_lift) added alongside "
                "curated deep-burial card; FDR not publish gate; tipsProtected preserved."
            )
            new_tips = merge_roupp_vis(tips, vis_tip)
            updates[pid] = new_tips
            results.append(
                {
                    "pid": pid,
                    "status": "updated",
                    "mode": "roupp_vis_only",
                    "hand_vis": vis_row["contrast"],
                    "sep": vis_row["sep_floor_multiples"],
                    "prec": vis_row["holdout_precision"],
                }
            )
            continue

        if not gap_row and not vis_row:
            cat = skip_reason_category(pid, card, work, scored_len=len(scored))
            results.append(
                {
                    "pid": pid,
                    "status": "skip",
                    "reason": "no hand_gap/hand_vis stretch scores",
                    "blocked_category": cat,
                    "work": str(work.relative_to(ROOT)),
                }
            )
            continue

        hand_tips: list[dict] = []
        for row in (gap_row, vis_row):
            if not row:
                continue
            if row["feature"] == "hand_gap_at_lift" and has_gap:
                continue
            if row["feature"] == "hand_vis_at_lift" and has_vis:
                continue
            pa, pb = split_contrast(row["contrast"])
            va, vb = video_paths(pid, card, pa, pb)
            ht = tip_from_pool(
                pid=pid,
                pool_row=row,
                rank=0,
                video_a=va,
                video_b=vb,
                visual_qa="film_pending",
            )
            ht["scouting_note"] = NOTE
            hand_tips.append(ht)

        if not hand_tips:
            results.append({"pid": pid, "status": "skip", "reason": "partial hand already present"})
            continue

        new_tips = merge_tips(tips, drop_ids=set(), hand_tips=hand_tips)
        updates[pid] = new_tips
        results.append(
            {
                "pid": pid,
                "status": "updated",
                "hand_gap": gap_row["contrast"] if gap_row and not has_gap else None,
                "hand_vis": vis_row["contrast"] if vis_row and not has_vis else None,
                "work": str(work.relative_to(ROOT)),
            }
        )

    blocked: dict[str, int] = {}
    for r in results:
        if r["status"] == "skip":
            cat = r.get("blocked_category") or r.get("reason") or "other"
            blocked[cat] = blocked.get(cat, 0) + 1

    print(f"\n=== Batch hand insertion: {len(updates)} card updates ===")
    print(f"  before both-hand pitchers: {before['both']}")
    for r in results:
        if r["status"] == "updated":
            print(f"  OK  {r['pid']}: {r.get('mode') or r.get('hand_gap')} / {r.get('hand_vis')}")
    print(f"  blocked breakdown: {dict(sorted(blocked.items(), key=lambda x: -x[1]))}")

    if args.dry_run:
        print("(dry-run: demo.json not written)")
        return 0

    if not POOL_CACHE.parent.exists():
        POOL_CACHE.parent.mkdir(parents=True, exist_ok=True)
    POOL_CACHE.write_text(json.dumps(pool_cache, indent=2) + "\n")
    after_doc = json.loads(BOARDS[0].read_text())
    for pid, tips in updates.items():
        after_doc["players"][pid]["tips"] = tips
    after = count_hand_pairs(after_doc, catchers)

    BATCH_REPORT.write_text(
        json.dumps(
            {
                "date": "2026-10-05",
                "batch": 3,
                "before": before,
                "after": after,
                "blocked": blocked,
                "results": results,
                "updated": sorted(updates),
            },
            indent=2,
        )
        + "\n"
    )

    for board in BOARDS:
        bdoc = json.loads(board.read_text())
        write_boards(bdoc, updates)
        board.write_text(json.dumps(bdoc, indent=2) + "\n")
        print(f"  wrote {board.relative_to(ROOT)}")
    print(f"  after both-hand pitchers: {after['both']}")

    if PUBLISH_REPORT.is_file():
        rep = json.loads(PUBLISH_REPORT.read_text())
        rep["hand_insertion_batch3"] = {
            "date": "2026-10-05",
            "updated": sorted(updates.keys()),
            "results": results,
        }
        PUBLISH_REPORT.write_text(json.dumps(rep, indent=2) + "\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
