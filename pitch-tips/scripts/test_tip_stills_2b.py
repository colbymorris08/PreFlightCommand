#!/usr/bin/env python3
"""Smoke-test tip stills for Roupp + Miller under 2B view (angle X2)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def tip_angles(tip: dict) -> list[str]:
    if isinstance(tip.get("angles"), list) and tip["angles"]:
        return [str(a).upper() for a in tip["angles"]]
    return [str(tip.get("angle") or "CF").upper()]


def passes_angle(tip: dict, angle: str) -> bool:
    want = angle.upper()
    angles = tip_angles(tip)
    if want == "CF":
        return "CF" in angles or not angles
    return want in angles


def pick_x2_cell(tip: dict) -> dict | None:
    byf = tip.get("stillsByFilter") or tip.get("stills_by_filter") or {}
    for key in ("X2", "x2", "second_any", "2b", "runner_2b", "second_any|all"):
        if key in byf:
            return byf[key]
    return None


def check_arm(demo: dict, key: str) -> list[str]:
    errors: list[str] = []
    pl = demo["players"].get(key)
    if not pl:
        return [f"missing player {key}"]
    if pl.get("stillMode") != "prefer_stills":
        errors.append(f"{key}: stillMode != prefer_stills")

    x2_tips = [t for t in (pl.get("tips") or []) if passes_angle(t, "X2")]
    if not x2_tips:
        errors.append(f"{key}: no tips pass angle=X2")
        return errors

    print(f"\n=== {key} ({pl.get('name')}) — {len(x2_tips)} tips at X2 ===")
    for tip in x2_tips:
        tid = tip.get("id")
        cell = pick_x2_cell(tip)
        still_a = (cell or {}).get("stillA") or tip.get("stillA")
        still_b = (cell or {}).get("stillB") or tip.get("stillB")
        phase = (cell or {}).get("phase") or tip.get("stillPhase")
        print(f"  {tid}")
        print(f"    angles={tip_angles(tip)} phase={phase}")
        print(f"    A={still_a}")
        print(f"    B={still_b}")
        for label, path in (("A", still_a), ("B", still_b)):
            if not path:
                errors.append(f"{key}/{tid}: missing still{label}")
                continue
            p = ROOT / path
            if not p.is_file():
                errors.append(f"{key}/{tid}: file missing {path}")
            elif p.stat().st_size < 10_000:
                errors.append(f"{key}/{tid}: still too small {path} ({p.stat().st_size}b)")
            else:
                print(f"    ok {label} {p.stat().st_size // 1024}KB")
        # X2 stills should be tagged runner_2b or _x2 when from-second
        joined = f"{still_a} {still_b}".lower()
        if "miller" in key or "roupp" in key:
            if "runner_2b" not in joined and "_x2" not in joined:
                errors.append(f"{key}/{tid}: X2 cell not 2b/x2 tagged: {still_a}")
    return errors


def main() -> int:
    demo = json.loads((ROOT / "demo.json").read_text(encoding="utf-8"))
    meta_x2 = next((a for a in (demo.get("meta") or {}).get("angles") or [] if a.get("id") == "X2"), None)
    print("meta X2:", meta_x2)

    errors: list[str] = []
    for key in ("landen_roupp", "roupp", "mason_miller"):
        if key in demo["players"]:
            errors.extend(check_arm(demo, key))

    # Alias consistency: landen_roupp vs roupp tip1 stills match
    a = demo["players"].get("landen_roupp", {}).get("tips", [{}])[0]
    b = demo["players"].get("roupp", {}).get("tips", [{}])[0]
    if a and b and a.get("stillA") != b.get("stillA"):
        errors.append("landen_roupp vs roupp tip1 stillA mismatch")

    print("\n---")
    if errors:
        print(f"FAIL ({len(errors)})")
        for e in errors:
            print(" ", e)
        return 1
    print("PASS — Roupp + Miller X2 tip stills resolve on disk")
    return 0


if __name__ == "__main__":
    sys.exit(main())
