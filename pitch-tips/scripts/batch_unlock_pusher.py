#!/usr/bin/env python3
"""Watch batch unlock progress; commit+push demo boards when both-hand count rises."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path("/Users/colbymorris/apexstats/pitch-tips")
WS = Path("/Users/colbymorris/apexstats")
LOG = ROOT / "runs" / "batch_unlock_hand_depth.log"
STATE = ROOT / "runs" / "batch_unlock_pusher_state.json"
CLONE = {
    "main": Path("/tmp/PreFlightPitchTips_main_push"),
    "gh-pages": Path("/tmp/PreFlightPitchTips_ghpages"),
}
PID_FILE = ROOT / "runs" / "batch_unlock_detached.pid"

sys.path.insert(0, str(ROOT / "scripts"))
from publish_hand_insertion_all import catcher_ids, has_hand_feature, is_pitcher  # noqa: E402


def both_pids() -> list[str]:
    doc = json.loads((ROOT / "demo.json").read_text())
    c = catcher_ids(doc)
    out = []
    for pid, card in doc["players"].items():
        if not is_pitcher(card, pid, c):
            continue
        tips = card.get("tips") or []
        if has_hand_feature(tips, "hand_gap_at_lift") and has_hand_feature(
            tips, "hand_vis_at_lift"
        ):
            out.append(pid)
    return sorted(out)


def batch_alive() -> bool:
    try:
        raw = PID_FILE.read_text().strip().split()[0]
        pid = int(raw)
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def ensure_clone(branch: str) -> Path:
    dest = CLONE[branch]
    if dest.exists() and (dest / ".git").is_dir():
        # Verify we're on the right branch tip
        cur = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=str(dest),
            capture_output=True,
            text=True,
        ).stdout.strip()
        if cur == branch:
            subprocess.run(
                ["git", "fetch", "--depth", "1", "origin", branch],
                cwd=str(dest),
                check=False,
            )
            subprocess.run(
                ["git", "reset", "--hard", f"origin/{branch}"],
                cwd=str(dest),
                check=False,
            )
            return dest
        subprocess.run(["rm", "-rf", str(dest)], check=False)
    subprocess.run(["rm", "-rf", str(dest)], check=False)
    subprocess.run(
        [
            "git",
            "clone",
            "--filter=blob:none",
            "--sparse",
            "--depth",
            "1",
            "--branch",
            branch,
            "--single-branch",
            "git@github.com:colbymorris08/PreFlightPitchTips.git",
            str(dest),
        ],
        check=True,
        env={**os.environ, "GIT_LFS_SKIP_SMUDGE": "1"},
    )
    subprocess.run(
        ["git", "sparse-checkout", "set", "--no-cone", "/demo.json", "/data/demo.json"],
        cwd=str(dest),
        check=True,
    )
    return dest


def push_live(msg: str) -> None:
    subprocess.run(
        ["git", "add", "pitch-tips/demo.json", "pitch-tips/data/demo.json"],
        cwd=str(WS),
        check=False,
    )
    r = subprocess.run(
        ["git", "commit", "-m", msg],
        cwd=str(WS),
        capture_output=True,
        text=True,
    )
    print("apex commit:", (r.stdout or r.stderr or "").strip()[:200], flush=True)

    for branch in ("main", "gh-pages"):
        try:
            dest = ensure_clone(branch)
            (dest / "demo.json").write_bytes((ROOT / "demo.json").read_bytes())
            (dest / "data").mkdir(exist_ok=True)
            (dest / "data" / "demo.json").write_bytes(
                (ROOT / "data" / "demo.json").read_bytes()
            )
            subprocess.run(
                ["git", "add", "demo.json", "data/demo.json"],
                cwd=str(dest),
                check=False,
            )
            subprocess.run(
                ["git", "commit", "-m", msg],
                cwd=str(dest),
                capture_output=True,
                text=True,
            )
            pr = subprocess.run(
                ["git", "push", "origin", f"HEAD:{branch}"],
                cwd=str(dest),
                capture_output=True,
                text=True,
            )
            print(
                f"pushed {branch} rc={pr.returncode} {(pr.stderr or pr.stdout or '')[-200:]}",
                flush=True,
            )
        except Exception as e:
            print(f"push {branch} failed: {e}", flush=True)
            subprocess.run(["rm", "-rf", str(CLONE[branch])], check=False)


def main() -> int:
    print("pusher start", flush=True)
    prev = both_pids()
    print(f"initial both={len(prev)}", flush=True)
    STATE.write_text(json.dumps({"prev_both": prev, "ts": time.time()}))
    idle_dead = 0
    while True:
        cur = both_pids()
        if len(cur) > len(prev):
            newly = sorted(set(cur) - set(prev))
            msg = (
                f"feat(preflight): CF hand-insertion unlock "
                f"(+{len(newly)} → {len(cur)} both-hand)"
            )
            print(f"both {len(prev)} -> {len(cur)} newly={newly} pushing", flush=True)
            push_live(msg)
            prev = cur
            STATE.write_text(
                json.dumps({"prev_both": prev, "newly": newly, "ts": time.time()})
            )
        text = LOG.read_text() if LOG.exists() else ""
        if "parallel batch wave complete" in text:
            print("wave complete; final push", flush=True)
            push_live(
                f"feat(preflight): CF hand-insertion batch wave ({len(both_pids())} both-hand)"
            )
            break
        if not batch_alive():
            idle_dead += 1
            print(f"batch not alive ({idle_dead})", flush=True)
            if idle_dead >= 4:
                # one last push if demo dirty
                push_live(
                    f"feat(preflight): CF hand-insertion progress ({len(both_pids())} both-hand)"
                )
                break
        else:
            idle_dead = 0
        time.sleep(60)
    print("pusher exit", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
