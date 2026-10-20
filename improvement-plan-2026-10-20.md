# Improvement plan (2026-10-20)

Goal: raise Stage 2 success (varied brick position/orientation) from ~5 % to the fixed-pose level (70–80 %). Failures concentrate at align (A) and insert/press (I).

Diagnosis (from review, 2026-10-20): ~4 demos per position×orientation, no image augmentation, pixel-level brittleness (8 px camera shift + lighting drop → 2/32 → 1/32), press force near servo limit (C7). Hardware alone will not fix this; data + evaluation must change with it.

## Software: DAgger

Prerequisites (no hardware):

1. Rollout stores post-guard action + gripper `Present_Current` (`src/lerobot/rollout/strategies/core.py:302-305`, `dagger.py:396,578`). Today rollout/DAgger `action` ≠ patch 7 `action`; mixing breaks data integrity.
2. Decide merged schema (`intervention`, `teleop_action`) before recording.
3. `episodes_meta.py cmd_run` checks `len(done)` against dataset `total_episodes`; refuse on mismatch.
4. Training: `--dataset.image_transforms.enable=true`.
5. Offline eval tool: held-out L1 per phase, ±8 px shift, ±30 % brightness. Gate before any robot trial.

Run:

- `lerobot-rollout --strategy.type=dagger --strategy.input_device=pedal`. Policy drives to hover; operator corrects align → press → release → retract. Target 30–50 corrections.
- Safety: on pause the leader is motor-driven to the follower pose (`so_leader.py:155`). Hands off the leader at that moment. Try `--strategy.smooth_handover=false` once.
- Retrain on demos + corrections; evaluate with the protocol below.

## Hardware / environment

New dataset boundary — nothing recorded before it is mixed with anything after.

1. Bandwidth test: 3 × 640×480 MJPG @ 30 fps, 60 s, 0 drops, direct motherboard ports. If it fails: PCIe USB controller, not a hub.
2. Rigid frame: cameras + baseplate on one structure; 4 fiducials on baseplate corners; `camera_align.py check` for all 3 cameras in the session hook.
3. Cameras: top (as now), side/oblique (~45° elevation, opposite the arm — shows seat/tilt), wrist re-aimed 30–45° down at jaw tips.
4. Lighting: mains, non-dimmable or high-frequency LED, one colour temperature, daylight blocked. Re-run `camera_tune.py` on all units; re-verify top-unit auto-WB or replace the unit.
5. Baseplate clamped. Optional: rubber pads on gripper jaws.
6. Camera-only teleop (C10): 10 trials watching the monitor only. If a human cannot align/press from the views, change the layout before recording.
7. r_c (C11) with `press_test.py --points 2`, once, new setup.

## Data and evaluation

- Record denser, not wider: ~3 positions × 4 orientations × 12 ≈ 144 episodes; 2 s end-pause rule.
- Hold out one full orientation for eval, not only positions.
- Fixed trial grid and order, ≥ 48 trials per policy, failure code + start state per trial in the sidecar.

## Order

bandwidth (H1) → frame + lights + cameras (H2–H4) → tune/freeze controls → C10 (H6) → r_c (H7) → software prerequisites (S1–S5) → record → train w/ augmentation → offline eval → 48-trial eval → DAgger → retrain → same eval.

Software prerequisites S1, S3, S4, S5 can start now without hardware.
