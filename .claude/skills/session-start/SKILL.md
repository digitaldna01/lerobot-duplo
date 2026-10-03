---
name: session-start
description: Pre-flight check before a hardware session (teleop, recording, rollout) on the duplo SO-101 setup — device links, arm power and calibration, cameras at 30 fps, leftover processes — then hand the operator the commands. Use when the user says they are starting a session, turned the robot on, or asks "준비됐어?".
allowed-tools: Bash(ls -l /dev/leader_* /dev/follower_* /dev/cam_*) Bash(uv run python duplo/tools/identify_arms.py *) Bash(uv run python duplo/tools/camera_test.py *) Bash(pgrep *) Read
---

# Hardware session pre-flight

Nothing here moves an arm. Run the checks, report a short table, then give the operator the commands to run themselves.

1. Leftovers: `pgrep -af "lerobot-|rerun_cli/rerun|duplo/tools/teleop"`. A running `lerobot-*` holds the serial port; a stale rerun viewer on port 9876 makes the next run log into a dead window. Tell the user what to stop (they decide).
2. Links: `ls -l /dev/leader_* /dev/follower_* /dev/cam_*` — expect 6. Missing arm links → USB/udev (`duplo/DESKTOP-SETUP.md` §4). Missing camera → it must be on a motherboard port, not the arm hub.
3. Arms: `uv run python duplo/tools/identify_arms.py` — 4 × OK, followers ~12 V, leaders ~7.4 V. 0 V or no reply = motor power is off.
4. Cameras: `uv run python duplo/tools/camera_test.py /dev/cam_top,/dev/cam_wrist 640 480 5` — both ~30 fps, 0 gaps > 50 ms. ~24 fps means auto exposure (lighting or patch 5 problem, see DESKTOP-SETUP §6).
5. Read `duplo/STATUS.md` "지금" to know what this session is for.

Then print the commands from `duplo/tools/armconfig.py` (do not run them):

```bash
uv run python -c "import sys; sys.path.insert(0,'duplo/tools'); import armconfig as a; print(a.teleop_command('top','wrist'))"
```

and, if recording, use the `record-dataset` skill. Remind: follower 12 V plug in reach, Ctrl+C to stop, don't squeeze the leader gripper and hold, rest every 50 episodes.
