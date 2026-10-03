---
paths:
  - "duplo/tools/**"
  - "duplo/tests/**"
---

# duplo/tools conventions

- `duplo/tools/armconfig.py` is the single source for ports, ids, cameras, camera controls, gripper guard, P gain, and command builders (`teleop_command`, `record_command`, `train_command`, `rollout_command`, `cameras_json`, `gripper_guard_args`). Other tools import it with `sys.path.insert(0, str(Path(__file__).parent))`; never duplicate a value from it.
- Environment overrides (`DUPLO_LEADER`, `DUPLO_FOLLOWER`, `DUPLO_P_GAIN`, `DUPLO_*_PORT`) are for one-off runs; permanent changes go into `armconfig.py`.
- Scripts start with a Korean docstring: what it does, example invocations, and whether it moves the arm. Hardware-free modes (`--replay`, `--camera-only`) are preferred for anything that can be checked offline.
- Comments record measured facts with dates (`2026-09-27 실측`), not intentions.
- pre-commit runs ruff, mypy, bandit, typos on `duplo/`. bandit B607: call external tools by resolved path (`shutil.which("v4l2-ctl")`), not a bare name.
- Tests for duplo code live in `duplo/tests/` (`PYTHONPATH=. uv run pytest duplo/tests`). `gripper_guard.py` / `gripper_guard_trial.py` are the frozen experimental version; the production guard is patch 6 in `src/lerobot/robots/so_follower/gripper_guard.py`.
- CSV logs go to `duplo/logs/` (git-ignored); training output to `duplo/outputs/train/<job>` with `<job>.log` beside it.
