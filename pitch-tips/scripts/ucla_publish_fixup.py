#!/usr/bin/env python3
"""Re-score completed UCLA *_poc runs and publish tip cards (fixup after orch)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "cv"))

from ucla_staff_orch import (  # noqa: E402
    STAFF,
    META,
    log,
    rebuild,
    score_arm,
    select_tips,
    publish_cards,
    patch_merge_demo_roster,
    work_dir,
)


def main() -> int:
    META.mkdir(parents=True, exist_ok=True)
    patch_merge_demo_roster()
    results = []
    for arm in STAFF:
        work = work_dir(arm["slug"])
        if not (work / "features.csv").is_file():
            log(f"fixup SKIP {arm['name']}: no features")
            results.append({"ok": False, "name": arm["name"], "slug": arm["slug"], "error": "no_features"})
            continue
        if not (work / "primitives.csv").is_file() or not (work / "spot_diff.json").is_file():
            rebuild(work)
        rows = score_arm(arm["name"], work, min_ntype=4, min_cell=10)
        tips = select_tips(arm["slug"], rows)
        n_tracked = sum(1 for _ in (work / "features.csv").open()) - 1
        log(
            f"fixup {arm['name']}: tracked={n_tracked} scored={len(rows)} tips={len(tips)} "
            f"feats={[t.get('feature') for t in tips]}"
        )
        results.append(
            {
                "ok": bool(tips) or n_tracked > 0,
                "name": arm["name"],
                "slug": arm["slug"],
                "throws": arm.get("throws"),
                "n_tracked": n_tracked,
                "n_scored": len(rows),
                "tips": tips,
                "n_tips": len(tips),
                "features": [t.get("feature") for t in tips],
            }
        )
    (META / "staff_results_fixup.json").write_text(json.dumps(results, indent=2, default=str))
    publish_cards(results)
    print(json.dumps([{k: r[k] for k in ("name", "ok", "n_tracked", "n_tips", "features") if k in r} for r in results], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
