# Dataset integrity (always loaded)

A policy only learns from data recorded under the same conditions it runs in. Changing any of these mid-dataset silently splits the data into incompatible halves.

**Frozen until a dataset boundary** (change only between datasets, record the date and reason in `duplo/STATUS.md` "결정된 것"):

- `use_degrees=True`, P gain 24, baseline pair (right), 640×480 MJPG @ 30 fps for both cameras.
- Camera roles (top = JYU2C …2602051, wrist = …2602060), `armconfig.CAMERA_CONTROLS`, and the lighting. top uses **auto** white balance because that unit's manual WB drifts on every reopen; wrist uses manual 4550.
- `armconfig.GRIPPER_GUARD` values and the patch 7 meaning of `action` (= target actually sent to the follower).

**Recording**

- Generate commands with `armconfig.record_command()` / `rollout_command()` / `train_command()`; never retype flags.
- `--dataset.root` is always passed (0.6.1 `--resume` refuses without it). `num_episodes` is per session.
- Never `--display_compressed_images=true` (rerun 0.32+ viewer hangs on JPEG; the hook denies it). Never `--dataset.video_encoding_batch_size` > 1.
- Policy runs use `lerobot-rollout` and a `duplo/rollout_*` repo id. Rollout datasets store the pre-guard policy output.
- Datasets live in `~/.cache/huggingface/lerobot/duplo/` and checkpoints in `duplo/outputs/train/`; neither is in Git. The inventory is the table in `duplo/STATUS.md` — update it when you create or delete one, and never delete one the table doesn't mark obsolete.
- `stage0_practice`-era data (before patch 7) must not be mixed with anything newer.
