"""Inspect a recorded duplo LeRobot dataset without hardware.

    uv run python .claude/skills/inspect-dataset/inspect_dataset.py duplo/stage1_trial
    uv run python .claude/skills/inspect-dataset/inspect_dataset.py duplo/stage1_trial --episodes 0 5 --no-video

Reports per episode: frames, duration, frame-interval stats (30 fps → 33.3 ms), gripper guard engagement
(patch 7 datasets: frames where action.gripper sits above teleop_action.gripper, i.e. the guard held the
target), max |action - state| per joint, and per-camera mean brightness of the first/middle/last frame
(lighting drift). Ends with a list of findings. Read-only.
"""

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np


def _root(repo_id: str) -> Path:
    home = os.getenv("HF_LEROBOT_HOME") or os.path.join(
        os.getenv("HF_HOME", os.path.expanduser("~/.cache/huggingface")), "lerobot"
    )
    return Path(home) / repo_id


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo_id", help="e.g. duplo/stage1_trial")
    ap.add_argument("--episodes", nargs="*", type=int, help="subset of episode indices")
    ap.add_argument("--no-video", action="store_true", help="skip frame decoding (fast)")
    args = ap.parse_args()

    root = _root(args.repo_id)
    if not (root / "meta" / "info.json").exists():
        print(f"not found: {root}")
        return 1
    info = json.loads((root / "meta" / "info.json").read_text())
    feats = info["features"]
    cams = [k for k, v in feats.items() if v["dtype"] in ("video", "image")]
    names = feats["action"]["names"]
    has_teleop = "teleop_action" in feats
    print(f"{args.repo_id}  root={root}")
    print(
        f"episodes={info['total_episodes']} frames={info['total_frames']} fps={info['fps']} "
        f"cameras={cams} teleop_action={'yes (patch 7 schema)' if has_teleop else 'no'} "
        f"codebase={info.get('codebase_version')}"
    )

    from lerobot.datasets.lerobot_dataset import LeRobotDataset

    ds = LeRobotDataset(args.repo_id, root=root, episodes=args.episodes)
    hf = ds.hf_dataset
    ep = np.asarray(hf["episode_index"])
    ts = np.asarray(hf["timestamp"], dtype=float)
    act = np.asarray(hf["action"], dtype=float)
    st = np.asarray(hf["observation.state"], dtype=float)
    tel = np.asarray(hf["teleop_action"], dtype=float) if has_teleop else None
    gi = names.index("gripper.pos") if "gripper.pos" in names else None
    period_ms = 1000.0 / info["fps"]

    findings: list[str] = []
    hdr = (
        f"{'ep':>4} {'frames':>6} {'sec':>6} {'dt p50/max ms':>14} {'guard fr':>8} {'max|act-st| joint':>24}"
    )
    if not args.no_video:
        hdr += "  " + "  ".join(f"{c.split('.')[-1]} br(first/mid/last)" for c in cams)
    print(hdr)
    for e in sorted(set(ep.tolist())):
        m = ep == e
        t = ts[m]
        dt = np.diff(t) * 1000 if m.sum() > 1 else np.array([period_ms])
        err = np.abs(act[m] - st[m]).max(axis=0)
        worst = int(np.argmax(err[:gi] if gi is not None else err))
        guard = ""
        if tel is not None and gi is not None:
            held = (act[m, gi] - tel[m, gi]) > 0.5
            guard = str(int(held.sum()))
        line = (
            f"{e:>4} {m.sum():>6} {t[-1] - t[0] + period_ms / 1000:>6.1f} "
            f"{np.median(dt):>6.1f}/{dt.max():<7.1f} {guard:>8} "
            f"{names[worst]:>16} {err[worst]:>6.1f}"
        )
        if dt.max() > 1.5 * period_ms:
            findings.append(f"ep{e}: frame gap {dt.max():.1f} ms (> 1.5 × {period_ms:.1f})")
        if not args.no_video and cams:
            idxs = np.flatnonzero(m)
            picks = [idxs[0], idxs[len(idxs) // 2], idxs[-1]]
            parts = []
            for c in cams:
                vals = []
                for p in picks:
                    try:
                        img = ds[int(p)][c]  # p = position in this (possibly episode-filtered) dataset
                        vals.append(float(img.float().mean() * (255 if img.max() <= 1.0 else 1)))
                    except Exception as exc:  # noqa: BLE001 - report and keep going
                        findings.append(f"ep{e}: {c} decode failed: {exc}")
                        vals.append(float("nan"))
                parts.append("/".join(f"{v:.0f}" for v in vals))
            line += "  " + "  ".join(f"{p:>22}" for p in parts)
        print(line)

    if tel is not None and gi is not None:
        held_all = (act[:, gi] - tel[:, gi]) > 0.5
        print(f"gripper guard held the target in {held_all.mean() * 100:.1f}% of frames")
    print("findings: " + ("none" if not findings else ""))
    for f in findings:
        print("  - " + f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
