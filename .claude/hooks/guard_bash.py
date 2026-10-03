#!/usr/bin/env python3
"""PreToolUse(Bash) guard for the duplo robot repo. stdlib only, must stay fast.

- ask:  commands that move a robot arm (lerobot-teleoperate/record/rollout/calibrate/replay/setup-motors and the
        duplo tools that drive the arm). The person at the desk runs these and keeps the 12 V plug in reach;
        Claude prepares the command and analyses the output.
- ask:  deleting recorded datasets, calibration, or training outputs.
- deny: flags that are known to break this setup (see duplo/DESKTOP-SETUP.md §8).

Prints a PreToolUse JSON decision on stdout, or nothing to fall through to the normal permission flow.
"""

import json
import re
import shlex
import sys

ARM_CLIS = {
    "lerobot-teleoperate",
    "lerobot-record",
    "lerobot-rollout",
    "lerobot-calibrate",
    "lerobot-replay",
    "lerobot-setup-motors",
}
# duplo/tools scripts that enable torque. Value: argument that makes the run hardware-free (None = always moves).
ARM_TOOLS = {
    "teleop_log.py": None,
    "teleop_practice.py": "--camera-only",
    "motor_hold_step_test.py": None,
    "gripper_guard_trial.py": "--replay",
    "press_test.py": "report",
}
WRAPPERS = {
    "uv",
    "run",
    "env",
    "timeout",
    "time",
    "nice",
    "nohup",
    "stdbuf",
    "command",
    "exec",
    "sg",
    "dialout",
    "video",
}
DENY_PATTERNS = [
    (
        re.compile(r"--display_compressed_images[= ]true"),
        "--display_compressed_images=true freezes the rerun 0.32+ viewer (JPEG decode hang, confirmed 2026-09-27 on "
        "rerun-sdk 0.33.1). Use raw images; the 'Exceeded gRPC proxy server memory limit' notice is harmless. "
        "See duplo/DESKTOP-SETUP.md §8.",
    ),
    (
        re.compile(r"--dataset\.video_encoding_batch_size[= ]([2-9]|\d{2,})"),
        "video_encoding_batch_size > 1 crashes lerobot 0.6.1 on Esc/exit (_meta.episodes is None). Keep the default 1; "
        "use --dataset.encoder_threads=2 if encoding is slow.",
    ),
]
PROTECTED_DATA = re.compile(r"(\.cache/huggingface/lerobot|duplo/calibration|duplo/outputs|duplo/logs)")


def _segments(cmd: str) -> list[str]:
    return [s.strip() for s in re.split(r"&&|\|\||[;|&\n]", cmd) if s.strip()]


def _argv(segment: str) -> list[str]:
    try:
        return shlex.split(segment, comments=True)
    except ValueError:
        return segment.split()


def _program(argv: list[str]) -> tuple[str, list[str]]:
    """Skip wrappers (uv run, env VAR=x, timeout 5, ...) and return (program basename, remaining args)."""
    i = 0
    while i < len(argv):
        tok = argv[i]
        base = tok.rsplit("/", 1)[-1]
        if tok in (
            "-u",
            "--unset",
            "-C",
            "--chdir",
            "-s",
            "--signal",
            "-k",
            "--kill-after",
            "--with",
            "--extra",
        ):
            i += 2  # option that takes a value (env -u X, timeout -s KILL, uv run --with pkg)
            continue
        if (
            base in WRAPPERS
            or "=" in tok.split("/")[0]
            or tok.startswith("-")
            or re.fullmatch(r"\d+[smh]?", tok)
        ):
            i += 1
            continue
        return base, argv[i + 1 :]
    return "", []


def _arm_reason(segment: str) -> str | None:
    argv = _argv(segment)
    prog, rest = _program(argv)
    if prog in ARM_CLIS:
        if any(a in ("-h", "--help") for a in rest):
            return None
        return f"`{prog}` moves the robot arm."
    if prog.startswith("python"):
        script = next((a for a in rest if a.endswith(".py")), "")
        name = script.rsplit("/", 1)[-1]
        if name in ARM_TOOLS and "duplo/tools" in script:
            safe_flag = ARM_TOOLS[name]
            if safe_flag and safe_flag in rest:
                return None
            if "--help" in rest or "-h" in rest:
                return None
            return f"`{name}` enables torque on the follower arm."
    return None


def _decide(cmd: str) -> tuple[str, str] | None:
    # Only flags passed to a lerobot CLI count; the same text in a commit message or grep pattern is fine.
    for seg in _segments(cmd):
        if _program(_argv(seg))[0] in ARM_CLIS:
            for pattern, reason in DENY_PATTERNS:
                if pattern.search(seg):
                    return "deny", reason
    for seg in _segments(cmd):
        arm = _arm_reason(seg)
        if arm:
            return (
                "ask",
                arm
                + " Project rule: the operator runs arm-moving commands in their own terminal with the follower "
                "12 V plug in reach (.claude/rules/hardware-safety.md). Prefer giving them the command; approve only "
                "if they asked Claude to run it.",
            )
        argv = _argv(seg)
        prog, rest = _program(argv)
        if prog == "rm" and any(PROTECTED_DATA.search(a) for a in rest):
            return (
                "ask",
                "Deletes recorded datasets, calibration, logs, or checkpoints (not in Git). Check duplo/STATUS.md first.",
            )
    return None


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    if data.get("tool_name") != "Bash":
        return 0
    cmd = (data.get("tool_input") or {}).get("command", "")
    decision = _decide(cmd)
    if decision:
        kind, reason = decision
        json.dump(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": kind,
                    "permissionDecisionReason": reason,
                }
            },
            sys.stdout,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
