---
name: rollout-eval
description: Prepare an on-robot policy evaluation (lerobot-rollout, episodic) for a duplo checkpoint, then tally the results with failure codes. Use when the user wants to test a trained policy on the arm or record evaluation runs.
argument-hint: "<checkpoint dir or job_name> <rollout repo name e.g. duplo/rollout_act_xyz> [episodes]"
allowed-tools: Bash(uv run python -c *) Bash(uv run python duplo/tools/chunk_boundary_report.py *) Bash(ls *) Read
---

# Evaluate a policy on the robot

The operator runs the rollout; Claude prepares it and scores it.

1. Resolve the checkpoint: a job name means `duplo/outputs/train/<job>/checkpoints/last/pretrained_model`. Check it exists.
2. The dataset name must start with `rollout_` (the helper raises otherwise) and must not exist yet.
3. Build the command:

   ```bash
   uv run python -c "import sys; sys.path.insert(0,'duplo/tools'); import armconfig as a; print(a.rollout_command('<ckpt>', 'duplo/rollout_<name>', num_episodes=5))"
   ```

   It includes the gripper guard and both cameras. Rollout datasets store the policy output **before** the guard (open item in `duplo/STATUS.md`).

   ACT execution mode: `temporal_ensemble=True` is the default since the 2026-10-03 A/B (`--policy.n_action_steps=1 --policy.temporal_ensemble_coeff=0.01`, no retraining, 10.9 ms per tick fits 30 Hz). It removed the chunk-boundary target jump (ratio 6.6× → 0.8×) and the tremor at the stacking moment, at the cost of placing ~2 s later. Pass `temporal_ensemble=False` only to compare against plain chunk execution, or for a non-ACT policy (the flags are ACT-specific). Details: `duplo/notes/act-chunk-boundary-analysis.md`.

4. Before the user runs it, **check the follower start pose** (read-only, torque untouched):

   ```bash
   uv run python duplo/tools/start_pose_check.py --dataset <dataset the policy was trained on>
   ```

   Exit 1 = a joint is outside the training start range; the user must move the follower by hand and re-run the check. `lerobot-rollout` holds the arm at the pose captured at startup during every reset, so a bad start pose ruins every episode (2026-10-03 `rollout_act100_50k_r2`: wrist_roll −94° vs training 2.6 ± 3.9° → 5/5 fail). Then the `session-start` checks, scene reset to the same start layout as training, follower 12 V plug in reach. The arm moves on its own after each reset period. Explain the keys when handing over the command (the operator did not know them on 2026-10-03). `lerobot-rollout` reads keys **only from its own terminal** (log: "Using terminal keyboard input — keep this terminal focused"; `n`/`r`/`q` also work), unlike `lerobot-record`, so with the `episodes_meta.py run` sidecar in a second terminal the operator clicks back and forth. Never Ctrl+Z: on 2026-10-04 it suspended a rollout that kept both cameras and the serial port, and the next run failed with `Failed to open OpenCVCamera(/dev/cam_top)` (fix: `fg`, then Ctrl+C, which saves the in-progress episode). Keys: **→** ends the episode and saves it (during reset: skip the rest of the reset), **←** discards and re-records it, **Esc** stops and saves everything so far. Tell the operator to press → once the brick is placed and the arm has returned: past the demo length (~713 frames mean) the policy is out of distribution (30–68° target jumps at frames 700–800 on 2026-09-27; re-closing the gripper after release on 2026-10-03).

5. Results: ask the user per episode for outcome and failure code from the plan's §7 failure taxonomy (includes G = grasp never established, I = insertion incomplete, B = brick slip in gripper; look up the full list in `duplo/docs/Duplo_Robot_Project_Plan_v1.2.pdf` §7 rather than inventing codes). Record outcomes with the C14 sidecar: `episodes_meta.py make duplo/rollout_<name> --centers ... --repeats 1` before the run, `run` beside it, `summary` after; held-out positions go in the README and are tallied separately. Episodes are saved only after the reset phase, so `total_episodes` lags by one while a reset is running. Baselines for `act_stage1_100ep_50k`: chunk execution (`rollout_act100_50k`) → 11 success, 1 half, 3 fail out of 15, no grasp failures, known failures all I; with ensembling → 8 success, 1 half, 3 fail out of 12 (`rollout_act100_50k_te` 6/7, `rollout_act100_50k_r3` 2/5 + 1 half; failures I, plus te ep5 never released). `rollout_act100_50k_r2` is invalid (bad start pose).
6. Optionally run `inspect-dataset` on the rollout dataset (timing, brightness consistency with the training data).
7. For ACT rollouts, measure chunk-boundary jumps and compare with the baseline (ratio ≈ 1 means no boundary artefact):

   ```bash
   uv run python duplo/tools/chunk_boundary_report.py duplo/rollout_act100_50k duplo/rollout_<name>
   ```
