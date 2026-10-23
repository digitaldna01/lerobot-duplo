# Improvement plan (written 2026-10-20, updated 2026-10-23)

Goal: raise Stage 2 success (varied brick position/orientation) from ~5 % to the fixed-pose level (70–80 %). Failures concentrate at align (A) and insert/press (I); grasp and transport mostly work.

## 1. Diagnosis (code + methodology review, 2026-10-20)

| Finding | Evidence | Fixable by |
| --- | --- | --- |
| Too few demos per condition | 95 eps ÷ 24 pos×orient ≈ 4 each; both successes at an unseen position | Data |
| Pixel-level brittleness | `image_transforms.enable=False`; 8 px camera shift → 4–8° target change; lamp dimming → 5 of 13 grasp failures | Training flag + environment |
| Press force at mechanical limit | 52/52 centre presses failed, shoulder current 234/250, wrist deflects (C7) | Mechanics / force feedback — no model fixes this |
| Uncontrolled experiments | Round 2 changed data + camera + lighting at once; n=32 over 8 cells; no offline metric | Protocol |
| Action semantics split | Record stores post-guard target (patch 7); rollout/DAgger store pre-guard (`src/lerobot/rollout/strategies/core.py:302-305`, `dagger.py:396,578`) | Code |
| Instrumentation gaps | No gripper current or sent target in rollouts; sidecar can desync from dataset (`duplo/tools/episodes_meta.py:395`) | Code |

## 2. Recommended order

### Phase 0 — software, no hardware (start now)

1. Extend patch 7 to rollout + DAgger: store sent action and gripper `Present_Current`.
2. `episodes_meta.py` refuses to continue when its row count ≠ dataset `total_episodes`.
3. Offline eval tool: held-out L1 per phase; ±8 px shift and ±30 % brightness perturbation. Gate before any robot trial.
4. `--dataset.image_transforms.enable=true` in `train_command`.

### Phase 1 — environment (new dataset boundary; nothing before mixes with anything after)

1. Bandwidth test: 3 × 640×480 MJPG @ 30 fps, 60 s, zero drops, direct motherboard ports. If it fails: PCIe USB controller, not a hub.
2. Rigid frame holding cameras + baseplate; fiducials on baseplate corners; `camera_align.py check` for all cameras in the session hook. Baseplate clamped.
3. Lighting: mains-powered, non-dimmable or high-frequency LED, one colour temperature, daylight blocked. Re-tune (`camera_tune.py`) and freeze controls; re-verify top-unit auto-WB or replace the unit.
4. Cameras: top (tilted 10–15° toward the side opposite the arm, tightened to the working quadrant) · oblique (30–40° elevation, ~90° from arm approach, 40–60 cm, blue brick centred) · wrist (re-aimed 30–45° down at jaw tips, both brick ends visible when hovering).
5. C10 test: 10 teleop trials watching the monitor only. If a human cannot align/press from the views, fix the layout before recording.
6. r_c measurement (`press_test.py --points 2`) once with the new setup — separates "didn't align" from "can't seat".

### Phase 2 — data and evaluation protocol

- Record denser, not wider: ~3 positions × 4 orientations × 12 ≈ 144 episodes; 2 s end-pause rule.
- Hold out one full orientation for eval, not just positions.
- Fixed trial grid and order, ≥ 48 trials per policy, failure code + start state in the synced sidecar.

### Phase 3 — ACT hyperparameter sweep (same data, offline-gated)

Defaults since September; several target the "averaging two valid approaches" hypothesis directly.

| Knob (`configuration_act.py`) | Current | Try |
| --- | --- | --- |
| `image_transforms.enable` | False | True (always on from here) |
| `chunk_size` | 100 (3.3 s) | 30 |
| `use_vae` / `kl_weight` | True / 10.0 | `use_vae=false`, or KL 1.0 |
| Image crop | none (300 tokens/cam, 900 with 3 cams) | crop to working region |
| `dropout` | 0.1 | 0.2 |
| `n_decoder_layers` | 1 | 7 (original ACT) — one run |
| Temporal ensembling | on | keep |

### Phase 4 — DAgger (after Phase 0 items 1–2)

- `lerobot-rollout --strategy.type=dagger --strategy.input_device=pedal`, keep `smooth_handover=true`.
- Mechanics: policy drives to hover → pause: leader servos enable torque and are driven to the follower pose over 2 s (`control_utils.py:187-210`, `so_leader.py:133,155`) — hands off → correction: leader torque off, operator aligns, presses both ends, releases, retracts → correction key again saves the episode.
- Target 30–50 corrections at the place/press state. Retrain on demos + corrections; same ≥ 48-trial protocol.
- Caveats: leader gripper is driven to the policy's commanded (tighter) value — the guard catches it; hold the leader before torque-off to avoid sag.

### Phase 5 — architecture / learning-method experiments (only if Phases 3–4 plateau)

See sections 3–5.

## 3. Model candidates vs ACT

Hardware: RTX 3080 10 GB, 30 Hz closed loop, 2→3 cameras at 640×480.

| Policy | Fits 10 GB | Keeps 30 Hz + ensembling | Adds | Verdict |
| --- | --- | --- | --- | --- |
| ACT (tuned) | yes | yes | unexplored headroom (Phase 3) | primary |
| Diffusion Policy | yes (~250 M) | no — receding horizon = chunked execution, stochastic re-plans, `n_obs_steps=2`, needs `num_inference_steps≈10` | true multimodal actions (180° symmetry ambiguity) | one controlled run after Phase 3 |
| SmolVLA (450 M) | yes | no — cannot infer per frame | pretrained VLA, language | weak fit for a precision task |
| VQ-BeT | yes | partly | multimodal via VQ | asserts single camera (`configuration_vqbet.py:156`) — blocked |
| multi_task_dit | yes | partly | small DiT | no robot pretraining; speculative |
| π0 / π0.5 (3.3 B) | no (LoRA > 22 GB) | no | — | needs another GPU |
| MolmoAct2 (~11 B) | no (inference 12.1 GiB, cheapest fine-tune 16.5 GiB, `docs/source/molmoact2.mdx:36-41`) | no (180 ms, open-loop chunks) | SO-101 checkpoint exists | not on this machine |

Evidence on tight-tolerance insertion (NIST board): vision-only ACT 10 %, Diffusion 15 %, π0 19 %; tactile feedback 91 %. Architecture is not the lever for the press; contact/force feedback is (hence Phase 0 item 1).

RTC (real-time chunking) is in the repo but wired only into flow-matching VLAs (smolvla, pi0/pi05/pi0_fast, molmoact2, groot, evo1) — not ACT, not Diffusion.

## 4. Temporal ensembling on Diffusion Policy

- Mechanically trivial: `ACTTemporalEnsembler.update()` is model-agnostic (`modeling_act.py:221`); wrap `DiffusionPolicy.select_action` (`modeling_diffusion.py:125-160`) to query every frame. ~30–50 lines, in `duplo/tools/` or as local patch 8.
- Latency: per-frame denoising = image encoding (2 obs steps × 3 cams) + K U-Net passes. Estimate 20–50 ms on the 3080 (추정) — measure offline first. Fallback: query every 2nd frame.
- Conceptual trap: plain averaging collapses modes (left-approach sample + right-approach sample → midpoint), reproducing ACT's failure. Use warm-start denoising (initialise from the previous chunk shifted by one step + small noise) or a BID-style consistency check (resample on mode jump instead of averaging). Multimodality only matters at decision points; after commitment ensembling is harmless.
- Verdict: plausible as "ensembling + warm-start"; "ensembling alone" discards the reason to use diffusion. Phase 5.

## 5. Reinforcement learning

Not "into" ACT: ACT is a deterministic L1 chunk regressor; no distribution for policy gradients, no standard RL fine-tuning. Options:

| | DAgger | Residual RL on frozen ACT | HIL-SERL (`src/lerobot/rl/`, `docs/source/hilserl.mdx`) |
| --- | --- | --- | --- |
| Pipeline change | none | new SAC head outputting bounded deltas (±2–3°) during press; custom code | new policy (`gaussian_actor`), env wrapper, reward classifier; parallel system |
| Signal per episode | dense supervised trajectory | sparse reward | sparse reward |
| Needs reward classifier | no | yes | yes |
| Resets | per episode (already doing) | human, 1–3 h online | human, 1–3 h online |
| Exploration risk at press (234/250) | none | bounded | real — needs current-based termination |
| Action space | joint | joint | EE deltas need URDF/IK (`gym_manipulator.py:415-418`; no SO-101 URDF here) or joint space |

Order: DAgger → if place/press plateaus > ~50 % with residual fine-alignment failures, residual RL on frozen ACT → HIL-SERL as the larger bet. No learning method can press harder than the servo allows; r_c (Phase 1 item 6) comes first.

## 6. Hardware decisions reached

- Third camera: UVC module with M12 lens and reliable manual exposure/WB (OV9782-class). Prefer 3 identical units; otherwise JYU2C pair + one OV9782. Avoid a third JYU2C unless it passes `camera_tune.py --repeat 4`. Within-camera drift over time matters more than between-camera differences (per-camera MEAN_STD normalisation absorbs static offsets).
- Layout: top + oblique + wrist. Two obliques only if C10 shows seating is unreadable from the top.
- Lighting: mains, fixed colour temperature, no daylight.

## 7. Overall order

bandwidth → frame + lights + cameras → tune/freeze controls → C10 → r_c → Phase 0 code → record → train with augmentation → offline eval → 48-trial eval → ACT sweep → DAgger → retrain → same eval → (Phase 5 only if needed).
