#!/usr/bin/env python3
"""SessionStart context for the duplo robot repo. stdlib only, must finish in well under a second.

Prints plain text that Claude Code adds to the session context: git state, the "지금" section of
duplo/STATUS.md, which device links exist, and leftover robot/viewer processes that would block a new run.
"""

import glob
import os
import subprocess
import sys

ROOT = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
DEVICE_LINKS = ["leader_right", "follower_right", "leader_left", "follower_left", "cam_top", "cam_wrist"]


def _run(*cmd: str) -> str:
    try:
        return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _status_now() -> str:
    path = os.path.join(ROOT, "duplo", "STATUS.md")
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return "(duplo/STATUS.md not found)"
    start = text.find("## 지금")
    if start < 0:
        return "(no '## 지금' section in duplo/STATUS.md)"
    end = text.find("\n## ", start + 1)
    return text[start : end if end > 0 else None].strip()


def main() -> int:
    lines = ["# duplo session context (from .claude/hooks/session_start.py)"]

    branch = _run("git", "rev-parse", "--abbrev-ref", "HEAD")
    head = _run("git", "log", "-1", "--format=%h %s (%cr)")
    dirty = _run("git", "status", "--porcelain")
    n_dirty = len(dirty.splitlines()) if dirty else 0
    lines.append(f"git: {branch} @ {head}; uncommitted files: {n_dirty}")

    lines.append("")
    lines.append(_status_now())

    present = [n for n in DEVICE_LINKS if os.path.exists(f"/dev/{n}")]
    missing = [n for n in DEVICE_LINKS if n not in present]
    dev = f"device links present: {', '.join(present) or 'none'}"
    if missing:
        dev += f"; missing: {', '.join(missing)}"
    if present and not os.path.exists("/etc/udev/rules.d/99-duplo.rules"):
        dev += " (udev rule not installed?)"
    lines.append("")
    lines.append(
        dev + ". Links only show USB presence; motor power is confirmed by duplo/tools/identify_arms.py."
    )

    # 2026-10-30: under the "balanced" power profile the 30 Hz ACT loop spent 21 ms median per tick and
    # 15 % of ticks overran 33 ms (CPU clocks down between ticks); "performance" gives 10.8 ms and 0 %.
    profile = _run("powerprofilesctl", "get")
    if profile and profile != "performance":
        lines.append("")
        lines.append(
            f"WARNING power profile is '{profile}', not 'performance': policy loops run late "
            "(15 % of ticks > 33 ms measured 2026-10-30). Fix: powerprofilesctl set performance"
        )

    procs = _run(
        "pgrep", "-af", "lerobot-|rerun_cli/rerun|duplo/tools/(teleop|motor_hold|gripper_guard_trial)"
    )
    procs = "\n".join(p for p in procs.splitlines() if "pgrep" not in p and "session_start" not in p)
    if procs:
        lines.append("")
        lines.append("RUNNING robot/viewer processes (may hold serial ports, cameras, or rerun port 9876):")
        lines.extend("  " + p[:160] for p in procs.splitlines()[:6])

    ckpts = sorted(glob.glob(os.path.join(ROOT, "duplo", "outputs", "train", "*", "checkpoints", "last")))
    if ckpts:
        lines.append("")
        lines.append("checkpoints: " + ", ".join(p.split(os.sep)[-3] for p in ckpts))

    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
