---
name: patch-check
description: Verify the seven local lerobot patches are present and their regression tests pass. Use after a fresh clone, after changing anything under src/lerobot/ or tests/, after a dependency or upstream update, or before committing patch work.
allowed-tools: Bash(grep -c *) Bash(uv run pytest *) Bash(git lfs *) Read
---

# Local patch check

1. Grep counts (expected values in `duplo/PATCHES.md` "적용 확인"):

   ```bash
   grep -c "could not disable torque"  src/lerobot/motors/motors_bus.py              # 1
   grep -c "default_num_write_retries" src/lerobot/motors/motors_bus.py              # 5
   grep -c "_RerunLogWorker"           src/lerobot/utils/rerun_visualization.py      # 3
   grep -c "_apply_v4l2_controls"      src/lerobot/cameras/opencv/camera_opencv.py   # 2
   grep -c "gripper_guard"             src/lerobot/robots/so_follower/so_follower.py # 9
   grep -c "TELEOP_ACTION"             src/lerobot/scripts/lerobot_record.py         # 4
   ```

2. Regression suite (expect 161 passed, 4 skipped as of 2026-09-27):

   ```bash
   uv run pytest tests/motors tests/utils/test_rerun_visualization.py tests/cameras/test_opencv.py tests/robots/test_so_follower_gripper_guard.py tests/test_control_robot.py -q
   PYTHONPATH=. uv run pytest duplo/tests -q
   ```

   Many `tests/cameras` failures at once → LFS artifacts missing: `git lfs pull`.

3. If a count changed because a patch was intentionally extended, update the expected number in `duplo/PATCHES.md` and here in the same commit. If a patch was lost (e.g. after an upstream merge), restore it from `git log -p -- <file>` and say which one.

Report a one-line verdict per patch.
