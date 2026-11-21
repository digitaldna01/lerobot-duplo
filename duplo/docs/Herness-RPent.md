# DUPLO New Direction: Research Plan for Smooth Skill Handoffs on SO-101

Self-contained research plan. Written so that someone (or a new Claude session) can understand the whole project from this page alone.

Last updated: 2026-11-21 · Owner: Jay (Jae Hong Lee) · Collaborator: Ryan

---

## 1. One-paragraph summary

We build a Harness VLA–style system on a low-cost SO-101 arm for DUPLO brick assembly: an upper planner chains a small library of skills (a learned grasp policy plus analytic motion primitives and a scripted insertion routine). The research focus is the **handoff between skills**: the end state of one skill is often not a valid start state for the next, and the arm pauses or jerks at boundaries. Low-cost servos make this much worse than on precise arms, so handoffs are likely the main bottleneck. We measure the gap between isolated and chained skill success (the **handoff gap**) and try to close it with a separate handoff layer: learned feasibility checks, connectors, chained-state data, and cross-skill action blending.

## 2. Project context

### Hardware

- SO-101 leader + follower arms (STS3215 servos). Stock gripper first
- One fixed camera; OV9782 global-shutter wrist camera only if alignment/occlusion failures justify it
- Desktop with RTX 3080 (10 GB VRAM), dual boot, Ubuntu 24.04 on a separate NVMe for robot work
- Fixed DUPLO baseplate and bounded pickup zone. First object: 2×2 DUPLO brick, 3 distinct colors

### Software

- LeRobot 0.6.x, Python 3.12, arms recalibrated on the new machine
- `vla_act` model: X-VLA-0.9B, decided 2026-11-21 (§5)
- Policies available in LeRobot: ACT, Diffusion Policy, SmolVLA, Pi0 / Pi0.5, X-VLA (and others: GR00T, Evo-1, VLA-JEPA, MolmoAct2, WALL-OSS)

### Physical limits that drive the design

- DUPLO stud pitch 16 mm, alignment tolerance roughly 1–2 mm (estimate)
- SO-101 joint backlash ~0.87° → end-effector error ~4–9 mm (estimate), repeatability ±2–4 mm (claimed)
- So open-loop error is 2–5× the DUPLO tolerance. Insertion needs a compliant routine (XY search + press), and end states of skills scatter a lot

### Existing project plan (Duplo_Robot_Project_Plan v1.1)

Already hierarchical: neural policies for contact, geometry for frames, symbolic planner for order, vision for verification, rule-based recovery. Stages are gate-driven:

| Stage | Capability                           | Gate                                  |
| ----- | ------------------------------------ | ------------------------------------- |
| 0     | Reproducible system                  | teleop + cameras recover after reboot |
| 1     | Fixed DUPLO workspace                | teleop insertion ≥95/100              |
| 2     | Tolerant insertion routine           | ≥90% across target cells              |
| 3     | Versioned dataset                    | split frozen                          |
| 4     | ACT baseline                         | 70–80% → toward 90%                   |
| 5     | ACT vs Diffusion, optional wrist cam | best stack chosen by trials           |
| 6     | Generalized pickup/target            | ≥80% held-out                         |
| 7     | Verification and recovery            | known failures detected and retried   |
| 8     | Multi-brick composition              | 5–10 brick held-out builds            |
| 9     | Structured representation / LDraw    | parser/planner validation             |
| 10    | Language/VLA, optional HIL-SERL      | only if it beats baseline             |
| 11–12 | Manual interpretation, evaluation    | stretch / write-up                    |

Failure taxonomy (from the plan): G grasp, T transport, A alignment, I insertion, R release, V verification, P planner, S safety.

**This research track sits on top of Stages 4–8.** It needs a working grasp policy (Stage 4) and insertion routine (Stage 2), and it is the core of Stages 7–8.

## 3. Research question

- **Main question:** On a low-cost arm, how much of long-horizon failure comes from skill handoffs, and can a lightweight handoff layer close that gap without retraining the skills end-to-end?
- **Hypothesis 1:** Chained success is much lower than the product of isolated skill successes, and most of the loss is at boundaries (next skill can't start), not inside skills.
- **Hypothesis 2:** A learned feasibility check + connector recovers most of the gap with little data.
- **Hypothesis 3:** Cross-skill action blending + async inference removes boundary pauses/jerk without hurting success.

## 4. Background

### Trend: skill composition / agentic orchestration

Instead of one end-to-end VLA, an LLM/VLM planner chains skills like tools (Gemini Robotics ER 2, GaP, EmbodiedSkills, ROS MCP). Details: see the "Skill Composition / Agentic Orchestration Trends (2026)" page.

### Harness VLA (the template for our system)

Paper · Code: RPent

- Keeps the VLA frozen and uses it only for local contact-rich phases (`vla_act`)
- Moves three jobs to the planner:
  - semantic re-grounding: planner parses the instruction and finds the target in RGB-D (frozen VLAs mostly ignore changed text)
  - non-contact execution: approach/transport/rotate/release by analytic primitives via IK
  - re-staging: put the robot in a familiar start pose before calling the VLA; on failure, re-stage and retry (2–3 retries saturate)
- Memory: the planner learns each primitive's operating range from traces and failures (notes, not weights)
- LIBERO-Pro 82.4% vs 50.0% for the same VLA alone; standard LIBERO unchanged (96.0 vs 95.3)
- Tested on Franka arms. RPent lists SO-101 but it is not marked supported yet

### Handoff literature

- **Hand-off failure**: end state of skill i falls outside the feasible start range of skill i+1 (LodeStar)
- **Transition feasibility function** (Sequential Dexterity): learn which states the next policy can succeed from. Used as switch trigger and as auxiliary reward to fine-tune the previous policy
- **Connectors / funnels** (SPIN / Skill-RRT): goal-conditioned policies that bring the robot into a skill's applicable states
- **Chained-state robustness** (BEHAVIOR-1K handoff study): skills tested from clean snapshots vs chained end states; chained success drops sharply. Clean demos underrepresent messy chained states
- **Verification heads** (AGM): tiny trained head (2.43M params) on top of frozen VLA decides whether a subgoal was achieved
- **Async inference** (LeRobot): robot keeps acting while the next chunk is computed

## 5. System architecture

```
┌─ Planner ────────────────────────────────────────────────┐
│  Python state machine first → LLM agent later        │
│  (Claude Code / RPent custom planner)                 │
└───────────────────────────┬───────────────────────────┘
                           │ skill call (typed interface)
┌───────────────────────────▼───────────────────────────┐
│ Handoff Layer  ← research focus                       │
│  - precondition check (can the next skill start?)     │
│  - connector (if not, move to a valid start state)    │
│  - postcondition check (did it really finish?)        │
└───────────────────────────┬───────────────────────────┘
┌───────────────────────────▼───────────────────────────┐
│ Skills                                                │
│  vla_act("pick red brick")      ← X-VLA (ACT baseline) │
│  move_to(pose), rotate(), set_gripper()  ← IK         │
│  press(stud)    ← script (XY search + press)          │
│  verify()       ← camera color/position check or VLM  │
└───────────────────────────┬───────────────────────────┘
                           │
                LeRobot (SO-101 follower)
```

### Skill contract (proposed interface)

Every skill exposes the same contract so the handoff layer can reason about boundaries:

```python
class Skill:
    name: str                      # "pick", "move_to", "press", "verify"
    args: dict                     # e.g. {"color": "red"} or {"stud": (3, 4)}

    def precondition(obs) -> float:   # P(success if started now), rule or learned
    def connector(obs) -> Skill|None: # how to reach a valid start state
    def run(obs) -> Result:           # executes, bounded steps / timeout
    def postcondition(obs) -> bool:   # did it really achieve its goal?
    max_retries: int = 2
```

Handoff loop per boundary: `postcondition(prev)` → `precondition(next)` → if low, run `connector` → re-check → `run(next)`. Every decision is logged with images and joint state for analysis.

### Skill library (initial)

| Skill                                        | Implementation                                                                              | Notes                                           |
| -------------------------------------------- | ------------------------------------------------------------------------------------------- | ----------------------------------------------- |
| `vla_act(pick, color)`                       | X-VLA-0.9B fine-tuned on DUPLO grasp demos (decided 2026-11-21, see below); ACT as baseline | only the grasp phase, called from a staged pose |
| `move_to(pose)`, `rotate()`, `set_gripper()` | IK on SO-101 URDF                                                                           | approach, transport, re-staging                 |
| `press(stud)`                                | scripted: pre-align → slow descent → XY search → press → release → retreat                  | from Stage 2                                    |
| `verify()`                                   | fixed camera + AprilTag grid, color/occupancy check; VLM later                              | from Stage 7                                    |

### `vla_act` model: X-VLA-0.9B (decided 2026-11-21)

**Decision.** The grasp skill uses X-VLA-0.9B (`lerobot/xvla-base`) fine-tuned on DUPLO grasp demos. ACT (the current Stage 2 policy) stays as the baseline. Chosen after measuring the two finalists, X-VLA and the π0.5 SO-101 community checkpoint, on our RTX 3080 (numbers under "Measurement record").

**Why X-VLA over π0.5**

- Neither can be used frozen. π0.5's zero-shot check on our frames failed (first-action error 18.2 vs 1.8 for holding still; wrist roll alone 83°), so both need fine-tuning, and only X-VLA fine-tunes here at a usable batch: frozen-VLM bs8 at 6.1 GiB, 0.26 s/step. π0.5 allows only action-expert LoRA (1.4M params) at bs ≤ 4, 1.6 s/step.
- Inference: 93 ms per 30 actions at 1.8 GiB peak, against 161 ms per 50 actions at 6.6 GiB. X-VLA leaves about 6 GiB for the feasibility classifier and verification.
- Stock LeRobot end to end (`lerobot-train`, `lerobot-rollout`, saved processors). π0.5 needs our own loader, a gated tokenizer and joint-convention alignment.
- Apache-2.0, against cc-by-sa-4.0 plus Gemma terms.
- What we give up: π0.5 has the stronger third-party record (best average on the SO-101 benchmark 2606.08881, 56.25%; tied first in PhAIL). X-VLA has no published SO-101 success numbers. The ACT comparison in X3–X4 is the guard.

**X-VLA configuration** (all of this ran on `duplo/stage2_pick` on 2026-11-21)

| Item                    | Value                                                                                                                                                                                          |
| ----------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Base checkpoint         | `lerobot/xvla-base`: 0.88 B, Florence-2 backbone, soft prompts for embodiment, pretrained on 290K episodes (DROID, RoboMIND, AgiBot). Apache-2.0                                               |
| Cameras                 | `top` → `observation.images.image`, `wrist` → `observation.images.image2` (rename map), `empty_cameras=1` for the third view slot                                                              |
| Actions                 | `action_mode=auto`: 6-D absolute joint targets in our units (degrees, gripper 0–100)                                                                                                           |
| Precision               | `dtype=bfloat16`                                                                                                                                                                               |
| Chunk                   | 30 actions, `n_action_steps=30`, 10 denoising steps; the task prompt becomes 50 tokens                                                                                                         |
| Training mode A (first) | VLM frozen (`freeze_vision_encoder=true`, `freeze_language_encoder=true`); policy transformer and soft prompts trained. 311 M trainable, bs8, 6.1 GiB, 0.26 s/step (about 1.4 h per 20k steps) |
| Training mode B         | Everything trained (LeRobot's recommendation for a new embodiment). 879 M, bs2 only: 8.4 GiB, 0.19 s/step; bs8 OOM. `lerobot-train` has no gradient accumulation, so bs2 is the real batch     |
| Inference               | 93 ms per chunk (median; p95 97 ms), peak 1.8 GiB, through the rollout path with saved processors on real frames                                                                               |
| Not known yet           | Grasp quality (no full training run yet); whether a community SO-101 fine-tune such as `whosricky/xvla-so101-pick-red-cube-2cam` is a better starting point than `xvla-base`                   |

Commands come from `duplo/tools/armconfig.py` (done 2026-11-21, X1): `xvla_train_command(repo_id, job_name, mode="frozen_vlm" | "full")` and `xvla_rollout_command(policy_path, repo_id)`. The rollout command must carry the same `--rename_map` as training: without it `lerobot-rollout` stops at its camera check and overwrites the map saved in the checkpoint with an empty one. The main venv needs `--extra xvla` (transformers).

**Adoption steps**

| Step | Work                                                                                                                                                                                                                                                                                                                                              | Pass condition                                                                                                                         |
| ---- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| X1   | Done 2026-11-21: `armconfig.xvla_train_args` / `xvla_train_command` / `xvla_rollout_command`; tools `duplo/tools/policy_latency.py` (chunk latency through the rollout path, GPU-busy warning), `train_vram_probe.py` (training memory and step time), `pi05_trimmed.py` (π0.5 loader for fallback 2); tests `duplo/tests/test_armconfig_xvla.py` | verified: generated args train X-VLA in the main venv (6.1 GiB, 0.253 s/step); latency tool reproduces 93 ms (X-VLA) and 164 ms (π0.5) |
| X2   | Grasp-only dataset: staged pre-grasp pose (IK `move_to`) → grasp → lift and hold. Fixed prompt set, frozen camera and lighting settings, held-out pickup positions and orientations                                                                                                                                                               | split frozen and recorded in `duplo/STATUS.md`                                                                                         |
| X3   | Train mode A (VLM frozen, bs8) and ACT on the same grasp data; offline action error on held-out segments                                                                                                                                                                                                                                          | X-VLA not worse than ACT offline                                                                                                       |
| X4   | On-robot isolated grasp test, X-VLA vs ACT: same placements, ≥ 30 trials each (100 where feasible), success = brick lifted and held 2 s, failures coded G/B, Wilson 95% intervals                                                                                                                                                                 | X-VLA ≥ ACT; otherwise try mode B, then the fallbacks below                                                                            |
| X5   | Chunk-boundary behaviour at 30 Hz: measure stalls (93 ms ≈ 3 ticks every second) and try async inference                                                                                                                                                                                                                                          | input to R6                                                                                                                            |

**Fallbacks** if X-VLA loses to ACT on grasping: (1) mode B, full fine-tune; (2) the π0.5 SO-101 community checkpoint with joint-convention alignment and action-expert LoRA (the loader already works); (3) keep ACT as `vla_act`.

**Measurement record** (2026-11-21, RTX 3080 with 9.64 GiB usable and about 1.3 GiB held by desktop apps, LeRobot 0.6.1 fork, torch 2.11, transformers 5.5.4, idle GPU)

|                             | X-VLA-0.9B (chosen)                                            | π0.5 SO-101 community (Project-IRA `V4_Lego` step 030000)                                                                                |
| --------------------------- | -------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Size                        | 0.88 B                                                         | 4.14 B shipped; 3.35 B without the two unused `lm_head`s                                                                                 |
| Inference                   | 93 ms / 30 actions, peak 1.8 GiB                               | 161 ms / 50 actions (p95 164 ms), peak 6.6 GiB, only with our loader (LeRobot `from_pretrained` runs out of memory: 8.71 GiB of weights) |
| Fine-tuning                 | mode A bs8 6.1 GiB 0.26 s/step; mode B bs2 8.4 GiB 0.19 s/step | action-expert LoRA bs1 6.9 GiB 0.47 s/step, bs4 7.6 GiB 1.6 s/step; whole action expert OOM                                              |
| Prior                       | no SO-101 data                                                 | SO-101 LEGO colour sorting (460 episodes, 46 prompts), degrees like ours                                                                 |
| Third-party SO-101 evidence | none found                                                     | best average of 4 on the SO-101 benchmark (56.25%)                                                                                       |

How they were measured: X-VLA training numbers come from 20 real `lerobot-train` steps on `duplo/stage2_pick` (process peak from `nvidia-smi`), and its latency from a checkpoint saved by that run. π0.5 numbers come from the real checkpoint, loaded by `duplo/tools/pi05_trimmed.py`: build on CPU in bf16, drop both `lm_head`s, vision tower in bf16, action/time projections kept in float32 as LeRobot does, then stream the safetensors (811 of 813 tensors loaded, none missing). Both latencies use the rollout path (prepare → saved preprocessor → `predict_action_chunk` → postprocessor) on real frames. An earlier π0.5 reading of 244 ms was taken while another program used the GPU at 43 %; the idle rerun gave 165 ms. Check `nvidia-smi` utilization before any timing run.

Latency in control terms (30 Hz loop, 33 ms per tick): synchronous X-VLA stalls about 3 ticks once per second; π0.5 about 5 ticks every 1.7 s. Per second of motion the cost is about equal (3.1 vs 3.2 ms per action); what differs is the length of each stall. ACT is queried every tick at 10.9 ms mean (2026-10-03). Neither VLA can do the per-tick temporal ensembling our ACT rollouts use, so smooth boundaries need async inference (R6).

π0.5 zero-shot check (no hardware; a hint, not a success measure): on 30 `duplo/stage2_pick` frames the first predicted action differs from the recorded action by 18.2 on average (degrees; gripper 0–100), against 1.8 for holding the current state. Per joint (pan, lift, elbow, wrist flex, wrist roll, gripper): 3.1 / 5.2 / 12.2 / 3.3 / **83.1** / 2.4, against hold 0.9 / 1.9 / 2.1 / 1.2 / 4.1 / 0.4. The prompt made no difference ("Sort Lego by color", one of their training prompts: 18.2; our task string: 18.7). Wrist roll averages −82° in their LEGO data and +31° in ours, so their calibration zero or task range differs (inferred, not checked).

**Considered and set aside** (2026-11-21): π0.5 SO-101 community (reasons above; fallback 2). SmolVLA: fits easily, but the weakest VLA in both real-robot comparisons (32.5% vs ACT 33.75% on SO-101, clearly last in PhAIL). StrongRoboticsLab `pi05-so100-diverse`: SO-100 data, joint units −100..100. Evo-1: its full stage-2 fine-tune does not run on the 3080. VLA-JEPA: frozen Qwen fits only at bs ≤ 2 (7.5 GiB, 0.30 s/step). GR00T N1.7, WALL-OSS and EO-1: 3–4 B, not measured. MolmoAct2: 12.1 GiB for inference alone. TurboVLA: 0.2 B, not in LeRobot; revisit if X-VLA is too slow.

## 6. Methods for the handoff layer

### (A) State handoff

1. **Rule-based preconditions** (first): gripper height/angle above brick within a window, brick visible, brick held (gripper position), target stud visible
2. **Learned feasibility classifier**: small CNN/MLP on wrist or fixed image + joint state → P(next skill succeeds). Labels come for free from chained runs (did the next skill succeed?)
3. **Connectors**: start with IK re-staging (`move_to` a canonical pre-grasp / pre-insert pose). Later: small learned connector policy
4. **Chained-state data**: record extra teleop demos starting from real end states of the previous skill (DAgger style), retrain the skill
5. **Optional: feasibility as reward**: fine-tune the previous skill to end in states the next skill likes (Sequential Dexterity), e.g. with HIL-SERL in Stage 10

### (B) Motion handoff

1. **Async inference**: precompute the next skill's first action chunk while the current skill finishes
2. **Cross-skill blending**: overlap the last chunk of skill i with the first chunk of skill i+1 and blend with ACT-style temporal ensemble weights $w_i = \exp(-m \cdot i)$
3. **Velocity continuity**: analytic primitives start from the current joint velocity instead of from rest

## 7. Experimental design

### Task ladder

- **T1**: pick one brick → transport → insert on a fixed stud → verify (4 skills, 3 boundaries)
- **T2**: same with randomized pickup position and target cell
- **T3**: 3–5 brick structure (Stage 8 entry)

### Conditions (ablation)

| ID    | Handoff layer                                | Motion handoff    |
| ----- | -------------------------------------------- | ----------------- |
| C0    | none (naive chaining)                        | sync, no blending |
| C1    | rule preconditions + IK re-staging + retries | sync              |
| C2    | C1 + learned feasibility classifier          | sync              |
| C3    | C2 + chained-state data retraining           | sync              |
| C4    | C3                                           | async + blending  |
| (opt) | end-to-end single policy on the whole task   | —                 |

### Metrics

- **Isolated skill success** (each skill from clean start states)
- **Chained success** (full task)
- **Handoff gap** = product of isolated successes − chained success, and per-boundary failure rate
- Failure codes (G/T/A/I/R/V/P/S) + new boundary code **H** (next skill could not start from previous end state)
- Retries and connector calls per task
- Motion: pause time at boundaries, peak jerk, total completion time
- Data cost: demos needed for C3 gains
- 100 trials per condition where feasible (plan convention), report Wilson 95% intervals

## 8. Stages for this research track

| Step | Work                                                        | Output                             | Depends on  |
| ---- | ----------------------------------------------------------- | ---------------------------------- | ----------- |
| R1   | Skill contract + logging, state machine baseline (C0) on T1 | handoff gap number                 | Stages 2, 4 |
| R2   | Failure taxonomy over C0 runs                               | weakest boundary                   | R1          |
| R3   | Rule preconditions + re-staging + retries (C1)              | gap reduction                      | R2          |
| R4   | Feasibility classifier (C2)                                 | classifier accuracy, gap reduction | R3 logs     |
| R5   | Chained-state demos + retrain (C3)                          | gain per demo                      | R4          |
| R6   | Async + blending (C4)                                       | pause/jerk/time                    | R1          |
| R7   | LLM planner, port to RPent if SO-101 support lands          | new instructions, reordered builds | R5          |
| R8   | T2/T3 evaluation, write-up                                  | results package                    | all         |

Rule: no LLM until R6. Otherwise planner errors and handoff errors get mixed up.

## 9. Why this is a good research angle

- Harness VLA–style systems were shown on precise arms (Franka). Low-cost arms are untested
- SO-101 backlash makes end states scatter, so handoff failures are amplified. A clean measurement of the handoff gap on cheap hardware is itself a contribution
- Lightweight fixes (small classifier, IK connectors, few extra demos) fit consumer GPUs and match Bera lab's interests (low-cost hardware, fast policies, planning)

## 10. Risks and mitigations

- **Base skills too weak** (grasp/insertion below gates) → handoff results meaningless. Mitigation: don't start R1 until Stages 2 and 4 pass
- **IK inaccuracy on SO-101** → analytic primitives miss. Mitigation: closed-loop correction with camera, measure IK error early
- **Classifier overfits to one setup** → test on held-out positions (T2)
- **3080 VRAM** → X-VLA training mode A fits at bs8 (6.1 GiB); mode B only at bs2 (8.4 GiB) with no gradient accumulation in `lerobot-train`. Inference (1.8 GiB) leaves room for the classifier. Close GPU-heavy apps before training or timing: a program using the GPU at 43 % inflated one latency reading by about 50 %. Cloud only after a documented bottleneck
- **X-VLA has no published SO-101 results** → compare against ACT on the same grasp data (X3–X4 in §5); fallbacks: full fine-tune, then π0.5 SO-101 community with LoRA, then ACT
- **Known hardware defects** (left leader intermittent power loss, gripper overload protection, USB hub packet loss) → fixed in Stage 0 first

## 11. Open decisions

- ~~Which model for `vla_act`~~ Decided 2026-11-21: X-VLA-0.9B (§5), ACT as baseline
- X-VLA training mode A (VLM frozen, bs8) vs mode B (everything, bs2): decided by X3–X4
- Grasp data source: new demos from staged poses vs grasp segments cut from existing datasets
- Wrist camera: needed for the feasibility classifier, or fixed camera enough?
- Where the boundary between `vla_act` and `move_to` sits (how close does IK bring the gripper before the VLA takes over?)
- Write own harness vs wait for RPent SO-101 support

## 12. References

- Harness VLA (2026): https://arxiv.org/abs/2607.08448 · code https://github.com/RLinf/RPent
- What Matters in Orchestrating Robot Policies (2026): https://arxiv.org/abs/2606.10267
- EmbodiedSkills (2026): https://arxiv.org/abs/2609.01281
- GaP: Graph-as-Policy (2026): https://arxiv.org/abs/2607.05369
- Semantic handoff failures, BEHAVIOR-1K (2026): https://arxiv.org/abs/2607.06256
- AGM: Achievement-Grounded Memory (2026): https://arxiv.org/abs/2608.29537
- Gemini Robotics ER 2 (2026): https://blog.google/innovation-and-ai/models-and-research/google-deepmind/gemini-robotics-er-2/
- Sequential Dexterity (2023): https://arxiv.org/abs/2309.00987
- SPIN / Skill-RRT (2025): https://arxiv.org/abs/2502.18015
- LodeStar (2025): https://arxiv.org/abs/2508.17547
- ACT (2023): https://arxiv.org/abs/2304.13705
- SmolVLA (2025): https://huggingface.co/blog/smolvla
- LeRobot async inference: https://huggingface.co/docs/lerobot/async
- π0.5 SO-101 LEGO (Project-IRA): https://huggingface.co/Project-IRA/TPSoSe2026_Pi05_LeRobot_SO101_Finetuning_V4_Lego · all Project-IRA models https://huggingface.co/Project-IRA
- π0.5 SO-100/101 mixture (hqfang): https://huggingface.co/hqfang/pi05-so100_101
- X-VLA (LeRobot docs): https://huggingface.co/docs/lerobot/xvla · base model https://huggingface.co/lerobot/xvla-base
- Benchmarking VLAs on SO-101: failure and recovery (2026): https://arxiv.org/abs/2606.08881
- SO-101 Bench: accessible spatial manipulation (2026): https://arxiv.org/abs/2610.36420 · https://so101-bench.github.io/
- PhAIL real-robot VLA benchmark (2026): https://arxiv.org/abs/2605.29710
- pi05-so100-diverse (set aside): https://huggingface.co/StrongRoboticsLab/pi05-so100-diverse

## Related pages

- Physical AI (parent): ACT notes
- Skill Composition / Agentic Orchestration Trends (2026)
- Prof. Aniket Bera reading list, RMFP Primer
- Colosseum V2, Physical Intelligence and World Models
