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

   ACT execution mode: by default ACT runs each 100-step chunk open-loop and switches chunks every 3.3 s, which makes the target jump (2026-10-03: 6.7× the normal step, landing on the stacking moment in 9/10 rollouts). `temporal_ensemble=True` adds `--policy.n_action_steps=1 --policy.temporal_ensemble_coeff=0.01` (no retraining; 10.9 ms per tick fits 30 Hz). Until the A/B in `duplo/notes/act-chunk-boundary-analysis.md` is decided, change only this one variable between compared runs and name the dataset accordingly (e.g. `_te` suffix).

4. Before the user runs it: `session-start` checks, scene reset to the same start layout as training, follower 12 V plug in reach. The arm moves on its own after each reset period. Tell the operator to end each episode with → once the brick is placed and the arm has returned: past the demo length (~713 frames mean) the policy is out of distribution and produced 30–68° target jumps at frames 700–800 on 2026-09-27.
5. Results: ask the user per episode for outcome and failure code from the plan's §7 failure taxonomy (includes G = grasp never established, I = insertion incomplete, B = brick slip in gripper; look up the full list in `duplo/docs/Duplo_Robot_Project_Plan_v1.2.pdf` §7 rather than inventing codes). Until the C14 sidecar (`episodes_meta.csv`) exists, record the tally in `duplo/STATUS.md`. Baseline to compare against: `act_stage1_100ep_50k` → 7 success, 1 half, 2 fail out of 10, grasp 10/10, all failures I.
6. Optionally run `inspect-dataset` on the rollout dataset (timing, brightness consistency with the training data).
7. For ACT rollouts, measure chunk-boundary jumps and compare with the baseline (ratio ≈ 1 means no boundary artefact):

   ```bash
   uv run python duplo/tools/chunk_boundary_report.py duplo/rollout_act100_50k duplo/rollout_<name>
   ```
