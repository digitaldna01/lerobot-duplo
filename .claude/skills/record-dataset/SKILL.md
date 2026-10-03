---
name: record-dataset
description: Prepare a lerobot-record command for a duplo teleoperation dataset (new or resumed) with the project's fixed cameras, gripper guard and patch-7 schema, and check the name against existing datasets. Use when the user wants to record episodes, continue a dataset, or asks for the recording command.
argument-hint: "<repo_id e.g. duplo/stage2_a> [num_episodes] [resume]"
allowed-tools: Bash(uv run python -c *) Bash(ls *) Read
---

# Record a dataset

Arguments: `$ARGUMENTS` → repo id (must start with `duplo/`), optional episodes per session (default 25), optional `resume`.

1. Check `ls ~/.cache/huggingface/lerobot/duplo/` and the inventory table in `duplo/STATUS.md`.
   - New dataset + the folder exists → `FileExistsError`. Ask for another name; never suggest deleting a dataset the table doesn't mark obsolete.
   - `resume` + the folder doesn't exist → it's a new dataset, drop `--resume`.
   - Policy runs are not recorded here: use `lerobot-rollout` via `armconfig.rollout_command()` and a `duplo/rollout_*` name.
2. Build the command (don't hand-edit flags):

   ```bash
   uv run python -c "import sys; sys.path.insert(0,'duplo/tools'); import armconfig as a; print(a.record_command('<repo_id>', num_episodes=<N>))"
   ```

   Append ` --resume=true` for a resumed session. `record_command` already passes `--dataset.root`, the gripper guard, `--dataset.save_teleop_action=true`, both cameras with their v4l2 controls, and `--display_data=true` (raw images).

3. Give the command to the user to run in their own terminal (the hook will ask if you try to run it). Before they start: `session-start` checks done, task string correct for this stage, lighting unchanged since the last session of this dataset.
4. Operator notes to include: keys `→` save/next, `←` discard/redo, `Esc` save/quit; discard failures immediately; after a success, return the arm to the folded pose and **hold still ~2 s before pressing →** (since 2026-10-03: demos that ended 0.28 s after the return left the policy twitching and re-grasping after the task); hands out of frame; match leader/follower pose during reset; 5 min rest + temperature check every 50 episodes.
5. After the session: run the `inspect-dataset` skill on it and update the dataset table and "지금" in `duplo/STATUS.md`.

Never add `--display_compressed_images=true` or `--dataset.video_encoding_batch_size` > 1 (see `.claude/rules/data-integrity.md`).
