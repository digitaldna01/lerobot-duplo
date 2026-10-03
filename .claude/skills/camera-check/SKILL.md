---
name: camera-check
description: Diagnose the duplo cameras and rerun viewer — fps drops, wrong colours (cyan/purple), dark images, "Record loop slower" warnings, viewer freezes — and re-tune exposure/white balance after a lighting change. Use for any camera or rerun viewer problem.
allowed-tools: Bash(uv run python duplo/tools/camera_test.py *) Bash(uv run python duplo/tools/camera_tune.py *) Bash(uv run python duplo/tools/rerun_viewer_check.py *) Bash(v4l2-ctl *) Bash(lsusb *) Bash(journalctl -k *) Bash(pgrep *) Read
---

# Camera and viewer diagnosis

All of these are hardware-free for the arms. Stop any running preview/teleop first (they hold the cameras).

| Symptom                                                  | Check                                                                                                   | Known cause (2026-09-23/27)                                                                                       |
| -------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| ~24 fps / 40–44 ms frame gaps                            | `uv run python duplo/tools/camera_test.py /dev/cam_top 640 480 10`                                      | Auto exposure stretched by dim light. Controls must be sent after stream start (patch 5); check `CAMERA_CONTROLS` |
| Second camera gives 0 frames                             | `journalctl -k --since -10min \| grep -i bandwidth`; `lsusb -t`                                         | Both cameras on one USB 2.0 hub with the arms → move each camera to a motherboard port                            |
| Image all cyan / purple                                  | `v4l2-ctl -d /dev/cam_top --get-ctrl=white_balance_automatic`                                           | top unit's manual WB drifts every reopen; top must stay on auto WB                                                |
| Too dark / washed out after a lighting change            | `uv run python duplo/tools/camera_tune.py top wrist --out <scratch>` then look at the before/after JPGs | Exposure/WB tuned for the old lighting. Update `armconfig.CAMERA_CONTROLS` (dataset boundary!)                    |
| Colour differs between sessions                          | `uv run python duplo/tools/camera_tune.py wrist --repeat 4`                                             | B/R spread > 0.1 across reopens = that unit can't hold manual WB                                                  |
| rerun window "not responding", `Sender has been blocked` | `uv run python duplo/tools/rerun_viewer_check.py`                                                       | `--display_compressed_images=true` (JPEG decode hang in viewer 0.32+). Use raw                                    |
| Viewer shows nothing / old session                       | `pgrep -af rerun_cli/rerun`                                                                             | Stale viewer on port 9876 → user stops it                                                                         |
| warmup timeout on connect                                | `v4l2-ctl -d /dev/cam_top --list-formats-ext`                                                           | `fourcc` not MJPG, or another process holds the device                                                            |

Exposure is quantised by the 60 Hz anti-flicker setting (100–160 → 16.7 ms, 180–220 → 25 ms) and must stay ≤ 250 for 30 fps. Driver read-backs (`--get-ctrl`) don't prove the sensor applied a value; measure frame intervals and brightness instead.

Changing `CAMERA_CONTROLS`, camera roles, or lighting starts a new dataset (`.claude/rules/data-integrity.md`); record the new values and date in `duplo/notes/hardware-notes.md` §5.
