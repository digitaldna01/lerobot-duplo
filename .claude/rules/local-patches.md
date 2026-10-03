---
paths:
  - "src/lerobot/**"
  - "tests/**"
---

# Editing upstream lerobot code

`src/lerobot/` is lerobot v0.6.1 plus seven local patches listed in `duplo/PATCHES.md`. Anything else under `src/` and `tests/` should stay byte-identical to upstream so a future upgrade is a clean merge.

- Prefer solving it in `duplo/tools/` (config, wrapper, helper) over touching `src/lerobot/`.
- If upstream code must change: keep the change minimal and opt-in (default = upstream behaviour, like `gripper_guard.enabled=False`), mark it with a `Local patch:` comment, add a regression test next to the upstream tests, and add a row plus a section to `duplo/PATCHES.md` (and a grep check under "적용 확인").
- Mypy is strict for `lerobot.cameras`, `lerobot.motors`, `lerobot.configs`, `lerobot.envs`, `lerobot.optim`, `lerobot.model`, `lerobot.transport`: annotate new code there.
- New config fields are draccus dataclass fields; they become CLI flags (`--robot.gripper_guard.enabled=true`) automatically.
- Do not edit root `AGENTS.md` (upstream file). Project guidance goes in `CLAUDE.md` and `.claude/`.
- Patch regression suite (expect 161 passed, 4 skipped):
  `uv run pytest tests/motors tests/utils/test_rerun_visualization.py tests/cameras/test_opencv.py tests/robots/test_so_follower_gripper_guard.py tests/test_control_robot.py -q`
