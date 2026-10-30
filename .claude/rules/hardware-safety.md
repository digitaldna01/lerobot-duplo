# Hardware safety (always loaded)

Two SO-101 arm pairs, two USB cameras, and a person at the desk. These rules exist because each was broken once.

- **The operator runs anything that moves an arm** (`lerobot-teleoperate`, `lerobot-record`, `lerobot-rollout`, `lerobot-calibrate`, `lerobot-replay`, `duplo/tools/teleop_log.py`, `teleop_practice.py` without `--camera-only`, `motor_hold_step_test.py`, `gripper_guard_trial.py --teleop`, `press_test.py teach|press|check`). Build the command with `duplo/tools/armconfig.py` helpers, hand it over, and analyse the pasted output. The `guard_bash.py` hook asks before these; approve only when the user explicitly asked Claude to run it.
- Hardware-free tools are fine to run: `identify_arms.py`, `motor_latency_bench.py` and `start_pose_check.py` (read only), `camera_test.py`, `camera_tune.py`, `camera_align.py`, `rerun_viewer_check.py`, `chunk_boundary_report.py`, `press_test.py report`, `--replay` modes, dataset inspection, training.
- `release_arms.py` turns follower torque **off** — the arm sags under gravity. Ask first.
- Emergency stop is pulling the follower 12 V plug; normal stop is Ctrl+C (never Ctrl+Z: it keeps the serial port). Leftover processes: `pgrep -fl lerobot`.
- Before telling the user to start: `camera_align.py check duplo/stage2_pick` OK (top camera moved ~8 px unnoticed between 2026-10-04 and 10-09; the battery lamp died mid-eval), power profile `performance` (`powerprofilesctl get`; under `balanced` 15 % of 30 Hz policy ticks overran, 2026-10-30), arms powered (`identify_arms.py` shows 12 V / 7.4 V), `/dev/cam_*` present, no leftover `rerun_cli/rerun` on port 9876.
- Collection sessions: 5 min rest and a temperature check (`release_arms.py` table) every 50 episodes (plan C16). Servo temps seen so far: 35–44 °C.
- The left leader (5B14115168) is held back for an unexplained power dropout; the baseline pair is right leader + right follower. Don't switch pairs without the user.
- sudo commands: the user types them. Give short one-line commands (long pasted lines wrap and break).
