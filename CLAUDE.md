# CLAUDE.md

This repo is **lerobot v0.6.1 + 8 local patches + the `duplo/` project**: an SO-101 arm (leader/follower teleop, two USB cameras, RTX 3080, native Ubuntu 26.04) learning to pick and press DUPLO bricks through gated stages. Upstream lerobot guidance is imported below; everything after it is specific to this fork.

@AGENTS.md

## duplo: start here

- **Where we are**: `duplo/STATUS.md` ("지금" is also injected by the SessionStart hook). Governing plan: `duplo/docs/Duplo_Robot_Project_Plan_v1.2.pdf` — it wins over any other doc. It bundles the v1.2 addendum (C9–C17), the v1.1 addendum (C1–C8) and the v1.0 body; addenda override the body. The body (PDF pp. 13–31, stage definitions from p. 16) is scanned images: read it with `Read` + `pages`, not pdftotext. Every stage ends with an ACT training run and an on-robot evaluation (user decision 2026-10-03).
- **Setup and per-session procedure**: `duplo/DESKTOP-SETUP.md` (§7 session, §8 troubleshooting). **Upstream changes**: `duplo/PATCHES.md`. **Hardware facts and defect history**: `duplo/notes/hardware-notes.md`. Superseded environments (Mac 0.4.0, WSL2): `duplo/archive/` — don't follow them.
- **Single config source**: `duplo/tools/armconfig.py` (ports, ids, cameras + v4l2 controls, gripper guard, P gain) and its command builders `teleop_command`, `record_command`, `train_command`, `rollout_command`, `dagger_command`. Generate commands from it; never retype flags.
- **Artifacts outside Git**: datasets in `~/.cache/huggingface/lerobot/duplo/`, checkpoints in `duplo/outputs/train/`, logs in `duplo/logs/`. Inventory table in `duplo/STATUS.md`.

## Working agreements

- The user writes in Korean and is learning the lerobot codebase: answer in Korean, explain _why_ before changing code, offer options with a recommendation, and point to `file:line`. `duplo/` docs are written in Korean.
- **The operator runs anything that moves an arm**; Claude prepares commands and analyses pasted output (`.claude/rules/hardware-safety.md`, enforced by the `guard_bash.py` hook). sudo commands: give short single lines for the user to type.
- Data recorded under different camera/lighting/guard/`use_degrees` settings must not be mixed (`.claude/rules/data-integrity.md`).
- Reproduce without hardware and change one variable at a time before blaming a component or changing a default (`.claude/rules/debugging.md`).
- Commit only when the user says so; never push. End-of-session doc updates: `/wrap-up`.

## Key commands

```bash
uv sync --locked --extra feetech --extra test --extra dev --extra dataset --extra viz --extra training --extra xvla
uv run python duplo/tools/identify_arms.py            # arms: serial, voltage, calibration, udev links (no motion)
uv run pytest tests/motors tests/utils/test_rerun_visualization.py tests/cameras/test_opencv.py \
  tests/robots/test_so_follower_gripper_guard.py tests/test_control_robot.py -q   # patch regression: 161 passed, 4 skipped
PYTHONPATH=. uv run pytest duplo/tests -q
uv run pre-commit run --files <changed files>         # ruff, mypy, bandit, typos, prettier
```

## `.claude/` in this repo

| Path                                                            | What                                                                                                                                                    |
| --------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `rules/hardware-safety.md`, `data-integrity.md`, `debugging.md` | Always loaded                                                                                                                                           |
| `rules/local-patches.md`                                        | Loaded when touching `src/lerobot/**`, `tests/**`                                                                                                       |
| `rules/duplo-tools.md`, `rules/duplo-docs.md`                   | Loaded when touching `duplo/tools/**` / `duplo/**/*.md`                                                                                                 |
| `skills/`                                                       | `/session-start`, `/record-dataset`, `/train-policy`, `/rollout-eval`, `/inspect-dataset`, `/camera-check`, `/patch-check`, `/wrap-up`                  |
| `agents/`                                                       | `dataset-inspector`, `log-analyst` (read-only analysis subagents)                                                                                       |
| `hooks/`                                                        | `session_start.py` (git + STATUS "지금" + device links + leftover processes), `guard_bash.py` (asks before arm-moving commands, denies known-bad flags) |
| `settings.json`                                                 | Shared permissions and hook wiring. Personal overrides go in `.claude/settings.local.json` (git-ignored)                                                |
