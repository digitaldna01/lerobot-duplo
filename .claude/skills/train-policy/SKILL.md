---
name: train-policy
description: Start or monitor a lerobot-train run on a duplo dataset (ACT by default) with the project's output layout, and report loss progress. Use when the user wants to train, check how training is going, or compare checkpoints.
argument-hint: "<dataset repo_id> <job_name> [steps]"
allowed-tools: Bash(uv run python -c *) Bash(tail *) Bash(nvidia-smi *) Bash(ls *) Read
---

# Train a policy

Training does not move the arm, so Claude may run it — but it occupies the GPU for hours (50k ACT steps on 100 episodes ≈ 2 h 8 min on the RTX 3080, 2.9 GB of checkpoints). Confirm dataset, job name and steps with the user before starting.

1. Check the dataset exists and is consistent (`inspect-dataset` skill, `--no-video` is enough) and that `duplo/outputs/train/<job_name>` doesn't exist yet.
2. Build the command:

   ```bash
   uv run python -c "import sys; sys.path.insert(0,'duplo/tools'); import armconfig as a; print(a.train_command('<repo_id>', '<job_name>', steps=<steps>))"
   ```

   Defaults match the first policy run (`act_stage1_100ep_50k`): ACT, batch 8, save every 10k, log every 500, wandb off, no Hub push, log to `duplo/outputs/train/<job_name>.log`.

3. Run it in the background (`uv run ` + the command, Bash `run_in_background`), then check after ~90 s that it started: `tr '\r' '\n' < duplo/outputs/train/<job>.log | grep -o "step:[0-9K.]* .*loss:[0-9.]*" | tail -1` and `grep -c Traceback`.
4. Monitoring: report step, loss, step/s, ETA. Reference curve (ACT, stage1_trial 100 ep): loss 0.405@5k → 0.242@10k → 0.169@20k → 0.132@30k → 0.114@40k → 0.100@50k.
5. ACT chunking: `chunk_size` (default 100) is baked into the weights; `n_action_steps` and `temporal_ensemble_coeff` are inference-time and can be overridden at rollout with `--policy.*` flags, so there is no need to retrain to try temporal ensembling. Inference cost on the RTX 3080 is 8.7 ms per chunk (2026-10-03), so per-tick querying fits 30 Hz.
6. When done: add the checkpoint to the inventory table in `duplo/STATUS.md`. Evaluating it on the robot is the `rollout-eval` skill (operator runs it).

Checkpoints: `duplo/outputs/train/<job>/checkpoints/{010000,...,last}/pretrained_model` (git-ignored).
