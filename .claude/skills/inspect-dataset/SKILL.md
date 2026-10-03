---
name: inspect-dataset
description: Check a recorded duplo LeRobot dataset (frame timing, gripper guard engagement, action vs state error, camera brightness drift, video decoding) without hardware. Use after a recording or rollout session, before training, or when the user asks whether a dataset is OK.
argument-hint: "<repo_id, e.g. duplo/stage1_trial> [episode indices...]"
allowed-tools: Bash(uv run python .claude/skills/inspect-dataset/inspect_dataset.py *) Read
---

# Inspect a duplo dataset

Run the bundled script (read-only, ~3 s for 5 episodes with video, use `--no-video` for 100+ episodes first):

```bash
uv run python ${CLAUDE_SKILL_DIR}/inspect_dataset.py $ARGUMENTS
```

If `$ARGUMENTS` has episode numbers, pass them as `--episodes N M`. If no repo id was given, list `~/.cache/huggingface/lerobot/duplo/` and compare with the inventory table in `duplo/STATUS.md`.

## What healthy looks like (2026-09-27 references)

| Column          | Expected                                                                                                                                    |
| --------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| `dt p50/max`    | 33.3 / 33.3 ms everywhere. A gap > 50 ms is a dropped frame (slow loop, camera on auto exposure)                                            |
| `guard fr`      | Patch 7 datasets only. 0 when the brick was released gently; 150–240 frames when the operator kept squeezing. `stage1_trial` overall 26.7 % |
| `max\|act-st\|` | Largest joint tracking error; elbow ~18–28° during fast moves is normal                                                                     |
| brightness      | top ≈ 44–57, wrist ≈ 25–45 under the 2026-09-27 lighting. A jump of > 15 between episodes means the lighting or camera settings changed     |
| `teleop_action` | Must be "yes" for anything recorded after patch 7. Don't mix "no" datasets with "yes" ones                                                  |

## Report

Summarise in the user's language: totals, any findings, guard engagement, and whether the dataset is consistent with the others it will be trained with (same cameras, same schema, similar brightness). If something looks off, say what you'd check next rather than guessing a cause (see `.claude/rules/debugging.md`).
