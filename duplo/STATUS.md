# 프로젝트 현황 (Stage, 데이터, 결정 사항)

계획서 v1.2 ([docs/Duplo_Robot_Project_Plan_v1.2.pdf](docs/Duplo_Robot_Project_Plan_v1.2.pdf)) 의 Stage 기준. 셋업과 세션 절차는 [DESKTOP-SETUP.md](DESKTOP-SETUP.md), 패치는 [PATCHES.md](PATCHES.md), 하드웨어 이력은 [notes/hardware-notes.md](notes/hardware-notes.md). 이 파일은 **단계가 바뀌거나 결정이 생길 때마다** 고친다 (아래 "지금" 절은 Claude Code 세션 시작 훅이 그대로 보여 준다).

## 지금

- **Stage 0 종료 (2026-09-27), Stage 1 게이트 통과 (100/100, 2026-09-27).** 우리 Stage 1 과제는 **2×4 노랑을 2×4 파랑 위에 쌓기**, 카메라 2 대(top + wrist)로 녹화 (계획서 대비 차이는 "결정된 것"). 게이트는 팔을 직접 보며 했다 (C10 미준수, 사용자 확인 2026-10-03).
- **지금: Stage 2 (사용자 정의, 2026-10-03): 파랑 2×4 는 판 정중앙 고정, 노랑의 집는 위치·방향을 다양화** — 계획서 Dataset B 성격. 판의 top 화면 왼쪽 위 1/4 (8×8 스터드, a~h × 1~8, 파랑은 g8·h8) 에서 노랑(2×4) 중심 6 곳(c3 c5 d4 e3 g3 h3, 위치 이름 = 그 스터드의 오른쪽 아래 교차점) × 0/45/90/135° × 4 = 96 에피소드 `duplo/stage2_pick`, 평가용 c4·f3 는 학습에서 뺀다. 네 방향 모두 판 안·파랑과 1 스터드 이상 떨어지는 곳만 골랐다. 배치표·결과 기록(C14): `duplo/tools/episodes_meta.py`, `duplo/data_meta/stage2_pick/`. C11 rc 측정과 계획서 Stage 2 의 여러 칸 삽입 게이트는 하지 않는다 (작업 기록 13).
- **Stage 2 평가 기록.** 첫 평가 (2026-10-04) 32 회 중 **성공 2**: 잡기 30/32, 놓기 26/32 까지는 되지만 정렬(A 7)·삽입(I 14, "로봇 쪽 4 스터드만" 반쪽 삽입)에서 막힌다. 누르기 데이터 추가 실험 (10/9, 성공 1/32) 은 그 사이 top 카메라 이동·조명 꺼짐으로 **비교 무효**, 확인된 것은 누르기 데이터가 놓기를 막는다는 것 (그리퍼를 열려는 비율 19/32 → 5/32, `stage2_press` 는 학습에서 뺀다). 카메라를 되돌린 뒤 같은 정책 8 회 (`rollout_stage2_50k_r3`) 성공 1 — 1 회차 앞 8 개와 같은 수. 작업 기록 15–20.
- **지금: DAgger 교정 1 회차 (2026-10-30).** 로컬 패치 8 (교정 구간 action = 실제 보낸 목표). `rollout_dagger_stage2_r1` 교정 40 개 중 ep0 은 조명이 밝아 (판 밝기 132) 빼고 39 개 = 누르기만 19 + 다시 잡아 맞춤 20. `stage2_pick` 95 + 39 = `stage2_pick_dagger1` 134 에피소드 → `act_stage2_pick_dagger1_50k` 학습 (같은 설정) → 1 회차와 같은 배치로 32 회 평가, 그리퍼 여는 비율도 잰다 (누르기 교정이 놓기를 막는지). 작업 기록 22.
- **정책 세션 전 점검**: `camera_align.py check duplo/stage2_pick` 위치·밝기 OK (10/30 시작 때 밝기 134 → 조명 맞춘 뒤 95–106), 전원 모드 `performance` (`balanced` 면 30 Hz 정책 틱 15 % 지연, 작업 기록 21), `start_pose_check.py`.
- 병렬 작업: C14 `episodes_meta.csv` 사이드카(Stage 3 전 필수), 결함 1(왼쪽 리더) 30 분 검증, top 카메라 교체 여부, 조명 전원(배터리 → 어댑터), 수직 탑뷰·측면 카메라는 다음 데이터셋 경계에서 검토. ensembling 이 rollout 기본 → [notes/act-chunk-boundary-analysis.md](notes/act-chunk-boundary-analysis.md).

## 데이터셋·체크포인트 (Git 밖)

| 이름                             | 위치                                                                | 내용                                                                                                                                                                                                                         |
| -------------------------------- | ------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `duplo/stage2_pick`              | `~/.cache/huggingface/lerobot/duplo/stage2_pick`                    | Stage 2 (2026-10-03): 노랑 위치 6 곳 × 4 방향, 파랑 판 중앙. 녹화 96 → ep86 삭제(손이 보이고 10 s 정지) → 95 에피소드 80681 프레임. 배치·결과 `duplo/data_meta/stage2_pick/`                                                 |
| `duplo/rollout_stage2_50k`       | `~/.cache/huggingface/lerobot/duplo/rollout_stage2_50k`             | `act_stage2_pick_50k` 평가 32 회 (8 위치 × 4 방향, c4·f3 처음 보는 위치), ensembling, 43030 프레임. 2/32 성공. 결과 `duplo/data_meta/rollout_stage2_50k/`                                                                    |
| `duplo/rollout_stage2_50k_r2`    | `~/.cache/huggingface/lerobot/duplo/rollout_stage2_50k_r2`          | **무효.** 10/9 13:50 `act_stage2_pick_50k` 재평가 시도 1 에피소드(1321 프레임) 뒤 중단. 이미 top 카메라가 움직인 상태. 집계 제외                                                                                             |
| `duplo/stage2_press`             | `~/.cache/huggingface/lerobot/duplo/stage2_press`                   | 누르기만 시연 (2026-10-09) 100 에피소드 60737 프레임, 99 성공. **top 카메라가 움직인 상태로 녹화**, 놓기를 막는 부작용 → 학습에서 뺀다(보관). 배치·결과 `duplo/data_meta/stage2_press/`                                      |
| `duplo/stage2_press_accepted`    | `~/.cache/huggingface/lerobot/duplo/stage2_press_accepted`          | `stage2_press` 에서 0·3(20 s 잘림)·57(실패)·44·91·92(시작 정지 9–13 s) 뺀 94 에피소드 56498 프레임. 합치기용 중간 산출물                                                                                                     |
| `duplo/stage2_pick_press`        | `~/.cache/huggingface/lerobot/duplo/stage2_pick_press`              | `stage2_pick` 95 + `stage2_press_accepted` 94 = 189 에피소드 137179 프레임 (`lerobot-edit-dataset merge`, action 원본과 일치 확인)                                                                                           |
| `duplo/rollout_stage2_pp_50k`    | `~/.cache/huggingface/lerobot/duplo/rollout_stage2_pp_50k`          | `act_stage2_pick_press_50k` 평가 32 회 (1 회차와 같은 배치·순서), 42987 프레임. 성공 1. **카메라 이동·ep4–10 조명 꺼짐** → 비교 무효. 결과 `duplo/data_meta/rollout_stage2_pp_50k/` (이어 실행 때 한 줄 밀림 정정 기록 포함) |
| `duplo/rollout_stage2_50k_r3`    | `~/.cache/huggingface/lerobot/duplo/rollout_stage2_50k_r3`          | 카메라 되돌린 뒤 `act_stage2_pick_50k` 확인 8 회 (2026-10-09 밤, 1 회차 앞 8 개와 같은 배치), 10751 프레임. 성공 1 (G 2, A 1, B 2, I 2). 결과 `duplo/data_meta/rollout_stage2_50k_r3/`                                       |
| `duplo/rollout_dagger_stage2_r1` | `~/.cache/huggingface/lerobot/duplo/rollout_dagger_stage2_r1`       | DAgger 교정만 녹화 (2026-10-30, 패치 8, `act_stage2_pick_50k`), 40 에피소드 18195 프레임, `intervention` 피처. ep0 은 판 밝기 132 → 학습 제외, ep1–39 밝기 95–106. 순서표 `duplo/data_meta/rollout_dagger_stage2_r1/`        |
| `duplo/stage2_pick_dagger1`      | `~/.cache/huggingface/lerobot/duplo/stage2_pick_dagger1`            | `stage2_pick` 95 (`teleop_action` 뺌) + DAgger ep1–39 (`intervention` 뺌) = 134 에피소드 98157 프레임 (2026-10-30, `lerobot-edit-dataset`, action·state 전체와 경계 영상 프레임 원본과 일치 확인)                            |
| `duplo/stage1_trial`             | `~/.cache/huggingface/lerobot/duplo/stage1_trial`                   | 100 에피소드 68326 프레임, 패치 6·7 스키마 (`teleop_action` 포함). Stage 1 게이트 녹화이자 첫 학습 데이터                                                                                                                    |
| `duplo/stage0_baseline`          | `~/.cache/huggingface/lerobot/duplo/stage0_baseline`                | 5 에피소드, Stage 0 게이트 녹화                                                                                                                                                                                              |
| `duplo/rollout_act100_50k`       | `~/.cache/huggingface/lerobot/duplo/rollout_act100_50k`             | 정책 rollout (청크 실행, ensembling 없음). 15 에피소드: 성공 11, 절반 1, 실패 3. action 은 가드 적용 **전** 정책 출력                                                                                                        |
| `duplo/rollout_act100_50k_te`    | `~/.cache/huggingface/lerobot/duplo/rollout_act100_50k_te`          | 같은 체크포인트 + temporal ensembling, 7 에피소드 (2026-10-03 A/B)                                                                                                                                                           |
| `duplo/rollout_act100_50k_r2`    | `~/.cache/huggingface/lerobot/duplo/rollout_act100_50k_r2`          | **무효 (시작 자세 오류)**. 같은 체크포인트 + ensembling, 5 회 전부 실패: 팔로워 wrist_roll 이 −94° 로 돌아간 채 시작 (학습 2.6 ± 3.9°). 성공률 집계 제외 (2026-10-03)                                                        |
| `duplo/rollout_act100_50k_r3`    | `~/.cache/huggingface/lerobot/duplo/rollout_act100_50k_r3`          | 같은 체크포인트 + ensembling, 시작 자세 점검 후 5 회: 성공 2, 절반 1, 실패 2 (둘 다 I) (2026-10-03 저녁)                                                                                                                     |
| `act_stage1_100ep_50k`           | `duplo/outputs/train/act_stage1_100ep_50k/checkpoints/last/`        | rollout 에 쓴 체크포인트 (2.9 GB). `act_stage1_50ep`·`act_stage1_100ep` 은 5k 스텝 기준선                                                                                                                                    |
| `act_stage2_pick_50k`            | `duplo/outputs/train/act_stage2_pick_50k/checkpoints/last/`         | Stage 2 ACT (2026-10-04): `stage2_pick` 95 에피소드, 50k 스텝 1 h 55 min, loss 0.443@5k → 0.229@10k → 0.158@20k → 0.129@30k → 0.112@40k → 0.102@50k (2.9 GB)                                                                 |
| `act_stage2_pick_press_50k`      | `duplo/outputs/train/act_stage2_pick_press_50k/checkpoints/last/`   | `stage2_pick_press` 189 에피소드, 같은 설정 50k 스텝 1 h 59 min (2026-10-09), loss 0.470@5k → 0.267@10k → 0.182@20k → 0.153@30k → 0.134@40k → 0.119@50k (2.9 GB)                                                             |
| `act_stage2_pick_dagger1_50k`    | `duplo/outputs/train/act_stage2_pick_dagger1_50k/checkpoints/last/` | `stage2_pick_dagger1` 134 에피소드, 같은 설정 50k 스텝. **학습 중** (2026-10-30 23:18 시작)                                                                                                                                  |
| 텔레옵·가드 로그                 | `duplo/logs/*.csv`                                                  | `teleop_log.py`, 가드 실험 CSV (trial2 = 실제 과부하 1 회)                                                                                                                                                                   |

`duplo/stage0_practice` 는 패치 7 이전 action 의미라 폐기했다. 데이터셋은 지우기 전에 이 표를 고친다.

## 인벤토리 (Stage 0 필수 산출물)

| 항목             | 값                                                                                                                                                                                                       |
| ---------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GPU              | NVIDIA GeForce RTX 3080, 10240 MiB, driver 595.99 (Ubuntu, 2026-10-30 업데이트). Vulkan/OpenGL NVIDIA → rerun 뷰어 GPU 렌더링                                                                            |
| OS               | **네이티브 Ubuntu 26.04.1 LTS** (듀얼부팅, 2026-09-23 설치; 24.04 가 아님). WSL2 24.04 배포판은 복귀용으로 유지                                                                                          |
| Python / 패키지  | Python 3.12.14 (uv 0.12.18 이 받음; 시스템은 3.14), `uv sync --locked --extra feetech --extra test --extra dev --extra dataset --extra viz --extra training`                                             |
| torch            | 2.11.0+cu128, torchvision 0.26.0+cu128, CUDA 사용 가능                                                                                                                                                   |
| lerobot          | v0.6.1 + 로컬 패치 8개 ([PATCHES.md](PATCHES.md)). 락: [notes/native-lock.txt](notes/native-lock.txt)                                                                                                    |
| 팔               | SO-101 × 4 (리더 2, 팔로워 2). 모터 24개 전부 STS3215 (model 777), 펌웨어 3.10                                                                                                                           |
| 팔 시리얼 / 링크 | `leader_right` 5B14115209 · `follower_right` 5B14115175 · `leader_left` 5B14115168 · `follower_left` 5B14031825 → udev [notes/99-duplo.rules](notes/99-duplo.rules)                                      |
| 베이스라인 쌍    | 오른쪽 리더 + 오른쪽 팔로워 (`tools/armconfig.py`)                                                                                                                                                       |
| 카메라           | JoyandAI JYU2C-2083 × 2, 640×480 MJPG 30 fps. top = `…2602051` (`/dev/cam_top`, 자동 WB: 수동 WB 결함), wrist = `…2602060` (`/dev/cam_wrist`, 수동 WB 4550). 노출·WB 는 `armconfig.CAMERA_CONTROLS` 고정 |
| USB 토폴로지     | 카메라 2대는 메인보드 직결 (1-7, 1-8; 허브 경유 시 2대 동시 불안정). 팔은 udev 시리얼 링크로 식별하므로 버스 위치 무관                                                                                   |
| 캘리브레이션     | 4개 모두 완료 (0.6.x 규약, wrist_roll은 full-turn 0~4095). [calibration/](calibration/) + 모터 EEPROM                                                                                                    |

## Stage 0 게이트 현황

| 항목                                               | 상태 | 비고                                                                                                                                                                                                                |
| -------------------------------------------------- | ---- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 환경 락파일                                        | ✅   | native-lock.txt (2026-09-23)                                                                                                                                                                                        |
| 캘리브레이션 파일 (Git)                            | ✅   | 4개                                                                                                                                                                                                                 |
| 장치 맵 + 시작 체크리스트                          | ✅   | udev 링크 6개 (팔 4 + 카메라 2), `identify_arms.py` 4개 OK                                                                                                                                                          |
| 관절 한계·비상정지·보수적 속도                     | ✅   | 텔레옵 OK, Ctrl+C 토크 해제 확인, P=24. 그리퍼 압착 보호는 결함 2 줄 참고                                                                                                                                           |
| 짧은 베이스라인 텔레옵 녹화                        | ✅   | `duplo/stage0_baseline` 5 에피소드 3841 프레임 (9/27 17:40, 패치 6·7 적용, `teleop_action` 포함). `stage0_practice` 는 action 의미가 달라 폐기                                                                      |
| 측정: 시작 성공률 / 카메라 드롭 / 명령·관측 주파수 | ✅   | 텔레옵 59.8 Hz, 모터 지연 p99 1.5 ms, 카메라 2대 30 fps 드롭 0 (30 s), 녹화 dt 33.3 ms 경고 0 (9/27)                                                                                                                |
| **리부트 테스트 (종료 게이트)**                    | ✅   | 9/27 17:32 장치 전원 사이클 → 텔레옵 + 카메라 2대 녹화 종료 **12 분**, 막힌 곳 0. PC 리부트는 udev 자동 링크 확인으로 대체 (전환 체크리스트 §3.4, archive)                                                          |
| 결함 1: 왼쪽 리더 전원 순단                        | 🟡   | 베이스라인 밖. 검증법(30분 연속 텔레옵)은 이번 주 가능                                                                                                                                                              |
| 결함 2: 그리퍼 압착 과부하                         | ✅   | 원인 실측 → 로컬 패치 6 가드 정식 통합. 게이트 녹화에서 ep1·ep4 개입(hold 5.0 / 7.9 s, 오차 ≤ 1.0 %), 경고 0. 20회 연속 무발동은 Stage 1 에서 재확인 → [notes/gripper-guard-trial.md](notes/gripper-guard-trial.md) |
| 결함 3: USB 패킷 손실                              | ✅   | 네이티브 30 s 벤치 통신 실패 0, 텔레옵 3분, 게이트 녹화 4 분(카메라 2대) dt 33.33 ms 균일·경고 0 (9/27)                                                                                                             |

## 2026-09-20 (WSL2, 이력)

- uv 환경 구축, CUDA torch 확인, 락파일. 쓰기 재시도 패치 + 회귀 테스트 (`tests/motors` 78 passed).
- WSL2 USB: usbipd attach, cdc_acm/uvcvideo, udev(수동 udevd), systemd 예약. (`archive/wsl2-to-native/wsl_attach_arms.sh`)
- 팔 4개 시리얼 식별 → `armconfig.ARMS`, udev 링크, `identify_arms.py` 재작성. 4개 캘리브레이션, 오른쪽 쌍 텔레옵 검증 (온도 35–39°C).
- 카메라 2대 인식·단독 29.7fps 확인. **동시 2대는 WSL2에서 불가** (vhci_hcd isochronous 미구현). → 네이티브 Ubuntu 결정.
- 커밋 `b7c5ad9`, `a489095` → origin/main.

## 파이프라인 드라이런 (2026-09-20 저녁) — 통과

record → train → rollout 을 이 머신에서 끝까지 돌렸다. 데이터는 버리는 용도.

| 단계                                         | 결과                                                                                                                                           |
| -------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `lerobot-record` 20 에피소드 (탑 카메라 1대) | 키 조작(→/←/Esc) 정상, 에피소드당 ~11 MB/카메라/30초 (계획 추정의 절반)                                                                        |
| 데이터 검사                                  | v3 포맷, 프레임 타이밍·추종 오차·그리퍼·비디오 무결성 확인 가능                                                                                |
| `lerobot-train` ACT 3000 스텝                | 4분, 12 step/s, VRAM 5.6 GB, loss 6.0 → ~2.2                                                                                                   |
| `lerobot-rollout` episodic 3 에피소드        | CUDA 추론, 팔 자율 구동, 녹화, 시작 자세 복귀. ACT 동기 추론 ≈ 85 ms/호출 (WSL2 값. 네이티브 2026-10-03 실측은 8.7 ms, 전·후처리 포함 10.9 ms) |

배운 것: (1) WSL 에서 `--display_data` 금지 (팔이 토크 켠 채 얼음), (2) 조명 바꾸면 고정 노출이 깨짐 — 20 에피소드가 하얗게 날아간 뒤 발견, (3) `video_encoding_batch_size>1` 은 0.6.1 에서 버그, (4) 정책 실행은 `lerobot-rollout`, 이름은 `rollout_*`. 전부 DESKTOP-SETUP.md §8 에 반영.

데이터 품질 교훈(드라이런 1차 vs 2차): 실패 에피소드는 ←로 즉시 폐기, →로 완료 직후 종료, 손은 프레임 밖, 리셋 중 두 팔을 맞춰 두기(2차에서 ep6 만 시작 점프 71°). 2차 20 에피소드는 조작 자체는 깨끗했다.

## 2026-09-27 (네이티브 Ubuntu)

- 체크리스트 §3.1~3.3 전부 ✅ (수치는 [archive/wsl2-to-native/native-ubuntu-checklist.md](archive/wsl2-to-native/native-ubuntu-checklist.md)). 카메라 노출·WB 고정값 실측(패치 5), top 유닛 수동 WB 결함 확정 → 자동 WB. rerun 뷰어 0.33.1 JPEG 디코드 멈춤 확정 → raw 만 사용.
- 연습 녹화 `duplo/stage0_practice` 5 에피소드 (Git 밖). 그리퍼 압착 프레임 0~3 개/에피소드.
- 결함 2 원인 실측과 가드 실험 (5 회 완화 확인). 상세는 [notes/hardware-notes.md](notes/hardware-notes.md) §6.2, [notes/gripper-guard-trial.md](notes/gripper-guard-trial.md).
- 남은 것: `.private_notes/` 복원 (WSL 쪽 복사본), 아래 순서.

## 작업 기록 (2026-09-27 결정 순서)

1. ~~다른 폭 재파지 실측~~ → trial4 통과 (2×4 → 2×2 → 2×4, 오검출 0). trial2 에서 이전 설정이 과부하를 놓친 것도 기록됨.
2. ~~그리퍼 보호 정식 통합~~ → 2026-09-27 밤 완료 (로컬 패치 6·7, [notes/gripper-guard-trial.md](notes/gripper-guard-trial.md) §정식 통합). `gripper.current` 는 관측에 넣지 않기로 결정. 실기 확인은 3 번에서.
3. ~~리부트 게이트~~ → 9/27 17:32~17:44 **12 분 통과**. 베이스라인 `duplo/stage0_baseline` 저장. **Stage 0 종료.**
4. ~~Stage 1 게이트 트라이얼~~ → **2026-09-27 17:47~19:39 통과: 100/100 삽입 성공** (게이트 95/100). 과제: 2×4 노랑 브릭을 집어 고정된 2×4 파랑 브릭 위에 끼우기, top + wrist 카메라. `duplo/stage1_trial` 100 에피소드 68326 프레임(38 분), 25 회씩 4 세션 `--resume`, 세션 사이 5 분 이상 휴식·온도 38~44°C. 프레임 간격 전 구간 33.33 ms, 경고 0. 그리퍼 가드 87/100 에피소드 개입, 과부하 발동 0. 에피소드 평균 길이 23.8 → 26.0 → 21.5 → 19.9 s. 중간 학습: ACT 5000 스텝 50 에피소드 loss 0.374 (`duplo/outputs/train/act_stage1_50ep`), 100 에피소드는 `act_stage1_100ep`.
5. **첫 정책 실측 (2026-09-27 밤)** — ACT, `stage1_trial` 100 에피소드, 50k 스텝(2 h 8 min, loss 0.405@5k → 0.242@10k → 0.169@20k → 0.132@30k → 0.114@40k → 0.100@50k). 학습 프레임 120 개에서 첫 스텝 예측 오차(평균): shoulder_pan 0.9°, shoulder_lift 3.0°, elbow 2.5°, wrist_flex 1.4°, wrist_roll 1.8°, 그리퍼 0.9 % (5k 스텝 모델의 절반 이하). **rollout 10 회 (`duplo/rollout_act100_50k`, episodic 30 s, 텔레옵 없음, 카메라 2 대): 확실한 삽입 성공 7, 절반 삽입 1 (ep9), 실패 2 (세션 1 에서 1, ep8).** 이후 5 회를 같은 데이터셋에 더 돌려 4 성공 1 실패 → **15 회 합계 성공 11, 절반 1, 실패 3** (2026-10-03 사용자 확인, 추가 실패 1 회의 실패 코드는 미기록). 실패 3 회(ep8, ep9 절반, 세션 1 의 1 회)는 모두 **I(삽입 미완)**: 잡기는 10/10 성공, 정렬·삽입에서 실패. 계획서 C7(끝단 오차 4~9 mm vs 두플로 허용 1~2 mm)이 예측한 그대로이고, C12 프레스 프리미티브와 손목 카메라 활용이 다음 병목. 사용자 구두 보고라 다음 rollout 부터 C14 사이드카에 기록한다. 정책이 그리퍼를 실제 위치보다 5~10 % 더 닫으라고 명령한 프레임이 매 에피소드에 있었고(rollout 데이터셋은 가드 적용 전 정책 출력을 저장), 과부하 발동 0 → 가드가 정책 경로에서도 작동한 것으로 추정(전송 목표는 미저장이라 확정 불가). 체크포인트 `duplo/outputs/train/act_stage1_100ep_50k/checkpoints/{010000..050000,last}` (2.9 GB, Git 밖).
6. 병렬(하드웨어 불필요): C14 `episodes_meta.csv` 사이드카 스키마·기록 툴(rollout 결과 G/I/B 기록용으로 먼저 필요), C12 프레스 프리미티브 골격(`Present_Current` 로깅 포함).
7. 결함 1 검증 (베이스라인 밖): `DUPLO_LEADER=leader_left` 30 분 연속 텔레옵.
8. **쌓는 순간 떨림 분석 (2026-10-03, 하드웨어 없음)** — 학습 설정 `chunk_size = n_action_steps = 100`, ensembling 없음 → 정책이 3.3 s 마다 새 청크로 갈아타며 목표가 튄다. rollout 녹화에서 경계 프레임의 팔 `|Δaction|` 이 평소의 6.7 배, 300 프레임 경계가 10 회 중 9 회 놓기 직전 2 s 안에 걸림 (튐 1.7~4.6°). 시점 겹침이지 인과는 아직 모름. 추론 8.7 ms(전·후처리 포함 10.9 ms, p95 16.2 ms)라 매 프레임 질의가 30 Hz 안에 들어감. 과제 뒤(700~800 프레임) 분포 밖 튐 30~68° → rollout 은 과제가 끝나면 → 로 종료. RTC 는 ACT 미지원. 상세·A/B 절차·"패드 어디서든" 선행 조건: [notes/act-chunk-boundary-analysis.md](notes/act-chunk-boundary-analysis.md), 재현: `duplo/tools/chunk_boundary_report.py`.
9. **temporal ensembling A/B (2026-10-03 오후)** — `duplo/rollout_act100_50k_te`, 같은 체크포인트에 `--policy.n_action_steps=1 --policy.temporal_ensemble_coeff=0.01` 만 추가. 경계 배율 6.6 → 0.8 배, 놓기 직전 경계 튐 1.7~6.9° → 0.5~1.0°, 사용자 체감 떨림 크게 줄어듦, 놓기 약 2 s 늦어짐. 7 회 중 성공 6, 실패 1 (ep5: 30 s 내내 브릭을 쥔 채 놓지 않음, 2026-10-03 사용자 확인). 8 번째 에피소드 중 사용자가 top 카메라 케이블을 건드려 중단, 다시 꽂은 뒤 두 카메라 29.8 fps·밝기 이전과 같음. → ensembling 을 rollout 기본값으로.
10. **rollout 시작 자세 (2026-10-03 저녁)** — `rollout_act100_50k_r2` 5/5 실패. 첫 프레임 관절값을 비교하니 wrist_roll 만 −94.0° (학습 시작 100 개: 2.6 ± 3.9°, −9 ~ 17°; 이전 rollout 1.7~3.0°). `lerobot-rollout` 은 리더가 없어 리셋 때 시작 순간 자세로 돌아가므로(`src/lerobot/rollout/configs.py`) 5 회 모두 같은 자세에서 시작했고, 정책이 첫 프레임에 팔꿈치 87°·손목 92° 떨어진 목표를 냈다. 캘리브레이션 파일·카메라 타이밍·밝기는 정상. 손목이 왜 돌아가 있었는지는 아직 모름(토크 꺼진 상태에서 손으로 돌렸을 가능성). → `duplo/tools/start_pose_check.py` (읽기만) 를 rollout 전 필수 점검으로 추가.
11. **ensembling 재측정 (2026-10-03 저녁, `rollout_act100_50k_r3`)** — `start_pose_check.py` OK(wrist_roll 4.0~4.5°) 뒤 5 회: ep1 I, ep2 I, ep3 성공, ep4 성공, ep5 절반 삽입(코드 미확인) (사용자 확인). 5 회 모두 잡기·운반·놓기까지 진행(놓은 시점 11.6~12.9 s), 프레임 간격 33.3 ms 균일, 경계 배율 1.0 배, 최대 |action−state| 11~22°. ep1 중간 top 카메라 밝기 56 → 34 → 45 (다른 에피소드 47~49): 시야 가림 추정, 원인 미확인. **ensembling 누적 12 회: 성공 8, 절반 1, 실패 3 (실패는 기록된 것 전부 I)**; 청크 실행 15 회: 성공 11, 절반 1, 실패 3. 표본이 작아 두 방식의 성공률 차이는 아직 판단 못 함. 실패가 계속 I(삽입 미완)에 몰려 있다 → C12 프레스 프리미티브·손목 카메라가 다음 병목이라는 판단 유지.

12. **Stage 2 rc 측정 1차 (2026-10-03 오후, `duplo/tools/press_test.py`)** — 노랑 2×4 를 파랑 위에 정렬해 얹고(0 mm) 닫은 그리퍼로 **정중앙 한 점**을 수직으로 눌렀다. 명령 깊이 4 → 64 mm (점마다 3 회), **52 회 모두 안 끼워짐**. 누르는 동안 어깨 전류 2 → 234 (최대 242, 중단 기준 250·모터 Protection_Current 310 근처), 어깨 모터는 접촉 자세보다 최대 +4.4° 더 돌았는데(단단하면 끝단 약 17 mm) 브릭은 들어가지 않았고 손목은 −1.5° 밀려났다 → 힘이 팔 휨·유격·손목에서 새는 것으로 추정, C7 의 힘 한계(뻗은 자세 약 7.6 N) 근처. 64 mm 보다 깊게는 하지 않는다. 사람 시연(100 회)은 양 끝을 한 번씩 눌렀다 → **두 점 누르기(양 끝 빈 바닥)로 전환**, `press_test.py` 기본 `--points 2`.

13. **C11 rc 측정 생략 (2026-10-03 사용자 결정).** 이유: rc 는 ACT 학습에 쓰이지 않고, 학습 정책으로 가는 지금 방향에서는 진단용이다. 대가: Stage 2 ACT 가 삽입에서 실패하면 "정밀도 부족(하드웨어)" 과 "데이터·동작 문제" 를 가를 기준값이 없다 — 그때 다시 잰다. 이미 얻은 것: 정중앙 한 점 누르기로는 정렬 상태도 안 끼워진다(52/52 실패, 작업 기록 12), 사람 시연의 양 끝 두 번 누르기가 필요한 동작이다. `press_test.py`(teach·check·press·report, 2 점)와 2 점 자세 `duplo/logs/press_poses_2pt.json` 은 다시 잴 때 쓴다.

14. **Stage 2 녹화 (2026-10-03 밤)** — `duplo/stage2_pick` 96 회 녹화, 사용자 집계 96/96 성공. 검토(하드웨어 없음): 프레임·영상 길이 일치, 카메라 정지 구간 없음, 관절값 이상 없음. 원래 ep86 은 시작 1~2 s 사람 손이 보이고 10.5 s 정지 → 사용자 결정으로 데이터셋에서 삭제(`lerobot-edit-dataset delete_episodes`, 번호 당김, 사이드카도 같이). ep85·ep88 은 45 s 제한에 닿음(85 는 팔을 접는 중에 잘림, 쓰기로 함). → 95 에피소드.

15. **Stage 2 ACT 실기 평가 (2026-10-04 오전, `rollout_stage2_50k`)** — `act_stage2_pick_50k` last, temporal ensembling, 에피소드 45 s, 시작 자세 점검 OK. 32 회 중 **성공 2** (둘 다 f3: 45°·0°). 학습 위치 0/24, 처음 보는 위치 2/8 (표본이 작아 위치 차이는 판단 못 함). 실패 코드 I 14, A 7, R 3, B 2, G 2, T 1, V 1 → 잡기·운반은 대체로 되고 정렬·삽입이 병목. 사용자 메모: 반쪽(로봇 쪽 4 스터드)만 삽입, 정렬하느라 시간을 다 씀, 누르다가 틀어짐. 원인 추정(아직 확인 안 함): 삽입 직전 상태가 위치·방향마다 달라 조합당 시연 ~4 개로는 부족, 두 번째 누르기 누락·약함. 진행 중 Ctrl+Z 로 롤아웃이 일시정지돼 카메라를 붙잡은 일이 있었다 (`fg` → Ctrl+C 로 복구, ep0 저장됨).

16. **누르기 녹화 (2026-10-09, `stage2_press`)** — 배치표 `episodes_meta.py make-press` (정렬 25, 로봇쪽/조작자쪽 13/12, 화면왼쪽/오른쪽 13/12, 시계/반시계 13/12). 100 회, 99 성공(ep57 B). 계획(그리퍼를 노랑 위에 둔 채 시작)과 달리 **100 회 모두 접힌 자세에서 시작**. 그리퍼는 내내 닫힘(0–1)이고 한 번도 열지 않는다. 첫 세션은 `episode_time_s=20` 이 짧아 ep0–4 가 599 프레임에서 잘렸고, → 를 두 번 눌러 0 프레임 에피소드가 `save_episode` ValueError 로 종료 → 40 s 로 올려 이어 녹화.
17. **`act_stage2_pick_press_50k` 학습과 오프라인 확인 (2026-10-09)** — 설정은 `act_stage2_pick_50k` 와 같고 데이터만 다름. 학습 프레임을 넣어 본 결과, 끼워진 장면(pick 끝·press 끝)은 멈춤(예측 이동 중앙값 2.8°·2.7°), 얹힌 장면(press 시작)은 94 중 86 이 움직임, 8 이 거의 멈춤. press 시작과 끝의 관절값 차 0.2° → 정책은 영상으로 구분한다.
18. **`rollout_stage2_pp_50k` 평가와 분석 (2026-10-09 저녁, 하드웨어 없는 분석)** — 성공 1/32 (G 13, R 8, A 4, I 3, T 2, B 1). 두 정책에 **같은 화면**을 넣어 비교: 접근 0–3 s 목표는 같음(누르기 쪽 끌림 −0.06 vs −0.01), 잡기 단계 목표 차 1–3°, **노랑을 쥔 채 파랑 위에 멈춘 R 장면에서 그리퍼를 열려는 비율 19/32 → 5/32** → 누르기 데이터(그리퍼를 안 여는 시연)가 놓기를 막는다(확인). G 13 중 5 는 조명 꺼진 ep4–10. 나머지 G 의 손목 영상: 그리퍼 회전 불일치(ep0·27·29, 1 회차에도 있던 roll −9~−10°), 노랑·파랑 사이를 향함(ep1·26). 이어 실행(`--resume`) 때 ep3 결과를 넣지 않고 시작해 결과 기록이 한 줄씩 밀렸다 → 녹화 종료 시각·영상 배치로 정정 (README). f3 135° 두 번, c3 135° 안 돌림.
19. **top 카메라 이동·조명 (2026-10-09)** — 판 테두리·팔 받침 위상 상관으로 `stage2_pick`·1 회차(10/4) 대비 10/9 데이터 전부가 (+7~8, −3~−4) px 이동, 판 테두리 왼+8 아래−12 (카메라 기울기 포함). 10/9 13:50 이미 이동 상태. 원인: 책상 사용 중 거치대가 밀린 것으로 추정. 영상 (+8, −4) px 이동은 접근 단계 목표를 4–8° 바꿨다(1 px 대조 2–2.5°), 잡기 직전에는 영향 작음. ep4–10 판 밝기 56–62 (학습 80–124): **조명 배터리 방전** (사용자 확인). 배터리 조명은 세션 중에도 서서히 어두워진다(press ep52→78 에서 123→119). → `duplo/tools/camera_align.py` (ref·check·live·replay, 카메라만) 추가, 기준 `duplo/data_meta/stage2_pick/ref_top.jpg`. 녹화 데이터 판정: `stage2_pick`·1 회차 전부 OK, 10/9 데이터 전부 다시 맞춤, ep4–10 조명 확인. 같은 날 21 시대에 사용자가 카메라를 되돌려 `check` 위치 OK (판 이동 (+0.5, −0.5), 테두리 차 ≤ 2 px), 밝기 114.
20. **카메라 되돌린 뒤 확인 평가 (2026-10-09 밤, `rollout_stage2_50k_r3`)** — `act_stage2_pick_50k`, 1 회차 앞 8 개와 같은 배치·순서. 성공 1 (c3 0°), G 2 (g3 0°, f3 135°), A 1, B 2, I 2. 1 회차 앞 8 개: 성공 1, I 4, A 2, B 1, G 0. 판 밝기 109–112, 위치 OK. 성공 수는 같고, 잡기가 1 회차 수준으로 완전히 돌아왔는지는 8 회 표본으로 판단 못 함. 약점은 그대로 정렬(그리퍼 roll 불일치)·삽입.
21. **정책 루프 지연 = CPU 전원 모드 (2026-10-30, 하드웨어 없이 재현)** — DAgger 첫 시도에서 정책 구간이 17–29 Hz. 카메라 2 대 + ensembling 정책을 팔 없이 30 Hz 로 20 s 씩 A/B/A/B: `balanced` 틱당 중앙값 21.0–22.7 ms, 33 ms 초과 15–18 % / `performance` 10.8–10.9 ms, 0 %. rerun 표시는 0.1 ms 로 무관. 같은 날 20:32 GPU 드라이버 595.91.07 → 595.99.02·커널 7.0.0-42 업데이트가 있었지만 모델만 연속 실행 8.7 ms 로 10/3 과 같아 무관. 쉬는 동안 CPU 클럭이 내려가는 것이 원인 (한 코어를 바쁘게 두면 15.0 → 10.2 ms). → `powerprofilesctl set performance` (재부팅 뒤에도 유지), 세션 훅이 아니면 경고. 이후 DAgger 정책 구간 지연 틱 약 0.4 %. 상세 [notes/hardware-notes.md](notes/hardware-notes.md).
22. **DAgger 교정 1 회차 (2026-10-30 밤, `rollout_dagger_stage2_r1`)** — 로컬 패치 8 (`--strategy.record_sent_action=true`: 교정 구간 action = 가드 적용 뒤 실제 보낸 목표, 패치 7 과 같은 의미). corrections-only, 정책 `act_stage2_pick_50k`. 21:47 첫 세션 교정 1 개 뒤 Ctrl+Z 로 멈춤 (데이터셋은 teardown 에서 정상 마감) → 전원 모드 수정 → 22:32–23:07 이어서 39 개. 점검(하드웨어 없음): 프레임 간격 끊김 0, 노랑을 쥔 동안 action − state = −0.1 ~ −1.3 (가드 적용 뒤 값), 최대 |action − state| 14–31° (`stage2_pick` 중앙값 17°, 상위 10 % 24°). 판 밝기(팔 접은 마지막 프레임): ep0 132, ep1–39 95–106 → ep0 제외. 교정 종류(첫 프레임·관절값·영상): **누르기만 19** (정책이 노랑을 파랑 위에 올리고 그리퍼를 닫은 채 멈춤 → 닫은 그리퍼로 약 4 s 누르고 접기, 8–12 s, 끝 장면은 사람 시연 끝과 같음) / **다시 잡아 맞춤 20** (돌아간 채 쥐었거나 어긋나게 놓음 → 다시 잡고 놓고 누르고 접기, 17–26 s). 누르기만 한 교정은 `stage2_press` 와 같은 동작이라 놓기를 막을 위험이 있다 (추정, 평가에서 그리퍼 여는 비율로 확인). → `stage2_pick_dagger1` (134) 로 `act_stage2_pick_dagger1_50k` 학습, 교정에 가중치는 주지 않음 (데이터 한 가지만 바꾼 비교).

### 결정된 것

- 카메라 역할: top = `…2602051`, wrist = `…2602060` (2026-09-20 임시 → 9/27 마운트 기준 유지). 해상도 640×480@30, 두 스트림 동일 (C9).
- 조명·카메라 컨트롤은 9/27 값으로 고정. 바꾸면 이전 데이터와 못 섞는다.
- top 카메라 자리는 `stage2_pick` 기준 (2026-10-09). 녹화·평가 세션 전에 `uv run python duplo/tools/camera_align.py check duplo/stage2_pick` 가 위치 OK·밝기 OK 여야 한다. 어긋나면 `live` 로 맞춘다.
- 베이스라인 쌍 오른쪽. `use_degrees=True`, P=24.
- 데이터셋 action = 팔로워에 실제 보낸 목표 (패치 7). `teleop_action` 진단 피처 저장. 관측에 `gripper.current` 없음. 리더 재매핑은 정식 경로에 넣지 않음.
- DAgger 교정 녹화는 `armconfig.dagger_command()` 로 만들고 `--strategy.record_sent_action=true` (패치 8, 2026-10-30) → action 의미가 `lerobot-record` 데이터와 같다. 합칠 때는 `teleop_action`(record)·`intervention`(DAgger) 피처를 빼서 스키마를 맞춘다.
- 정책을 돌리는 세션은 CPU 전원 모드 `performance` (2026-10-30, 작업 기록 21).
- ACT rollout 은 temporal ensembling (`n_action_steps=1`, `temporal_ensemble_coeff=0.01`) 이 기본 (2026-10-03, A/B 결과). `armconfig.rollout_command(temporal_ensemble=True)` 기본값. 청크 실행과 비교할 때만 `False`.
- 계획서 기준은 v1.2 PDF 하나다 (2026-10-03). 구성: v1.2 추가분 C9~C17 (1~5 쪽) → v1.1 추가분 C1~C8 → v1.0 본문 (13~31 쪽, 스캔 이미지라 텍스트 검색이 안 된다. Stage 정의·게이트는 16~ 쪽 §4). 추가분이 본문을 덮어쓴다: 예) Stage 1·2 게이트는 카메라 화면만 보고(C10), Stage 2 는 수용 범위 측정부터(C11), Stage 4 게이트는 재시도 2 회 이내 ≥ 90/100(C13), Dataset C 는 두 라운드(C17).
- 각 Stage 에서 ACT 학습과 실기 평가를 한다 (2026-10-03). 단계별 실제 시험과 학습 데이터를 함께 보고 다음 단계로 간다. C9: 손목 카메라는 녹화하되 Stage 4 기준선은 고정 카메라만으로 학습하고, Stage 5 에서 손목 영상을 가린 정책과 비교한다.
- **우리 Stage 1 = 계획서 Stage 1 의 변형 (2026-10-03 확정).** 계획서: 2×2 브릭을 베이스플레이트 칸에 끼우기, 고정 카메라 1 대. 우리: **2×4 노랑을 2×4 파랑 위에 쌓기** (최종 목표 "노랑을 파랑 위에" 와 같은 과제), top + wrist 카메라 2 대 녹화 (v1.2 C9 와 일치). 그리고 계획서보다 앞서 Stage 1 데이터로 ACT 를 학습·평가했다 (Stage 4 성격). 이후 Stage 의 "칸" 은 파랑 브릭이 놓인 위치, "끼우기" 는 노랑을 파랑 위에 누르기로 읽는다. 2×4 는 180° 대칭이라 방향(가로/세로)이 의미가 있고, 2×2 보다 맞물리는 스터드가 많아 누르는 힘이 더 든다(C7, 2×4 수치는 System 브릭 기준 추정).
- 녹화 규칙 (2026-10-03 부터, 다음 데이터셋부터 적용): 성공 후 팔을 접힌 자세로 돌리고 **약 2 초 정지한 뒤 →**. 근거: `stage1_trial` 시연 끝 정지 구간 평균 0.28 s (88 % 가 0.5 s 미만) → ensembling rollout 이 놓은 뒤에도 18 s 이후 팔 이동 합 457~748° 로 계속 움직였고, ep2 는 그리퍼를 다시 30.7 % 까지 닫았다 (끝 장면이 시작 장면과 비슷해 다시 집으려 한 것으로 추정).

### 결정 필요

- 그리퍼 가드 전류 보조 기준(15): 100 회 중 오차 1.6~2.3 % 가 2~7 s 지속되는데 개입 안 한 구간이 세션마다 1~4 회 (전류 < 15 인 살짝 쥔 상태). 발동은 0 이었지만 trial2 발동 조건(2.67 % × 2 s)과 여유가 0.4 %p. 다음 데이터셋(Stage 2 게이트 녹화) 전에 10 으로 낮추거나 빼는지 결정 (바꾸면 그 뒤 데이터와 action 의미가 미세하게 달라지므로 데이터셋 경계에서만).
- C10: Stage 1 게이트는 조작자가 팔을 직접 보며 했다 (2026-10-03 사용자 확인). 그래서 "녹화 영상에 과제를 할 정보가 충분한가" 는 아직 모름. Stage 2 게이트부터 모니터의 녹화 화면만 보고 하고 시행 기록에 남긴다. 화면만으로 안 되면 그것이 관측(카메라 배치·조명) 문제의 조기 진단이다.
- Stage 2 스크립트 동작(C11 의 0~4 mm 오프셋 명령)에는 끝단 좌표 제어가 필요하다. lerobot `src/lerobot/model/kinematics.py` 는 있으나 `placo` 미설치, SO-101 URDF 없음 (2026-10-03 확인).
- Stage 3 데이터셋 규모: 계획서 Dataset A ~50 (`stage1_trial` 100 이 사실상 이 역할), B 100~150 (집는 곳 무작위, 목표 고정), C 150~300 두 라운드 (둘 다 무작위, Stage 6).
- rollout 데이터셋에 실제 전송 목표를 남길지 (지금은 정책 출력만 저장 → 가드 개입을 사후 확정 못 함). 패치 7 을 rollout 전략(sentry/dagger/episodic)까지 확장하는 문제.

- 패드 여러 위치에서 집기(Stage 3 Dataset B·C, Stage 6)의 선행 조건: 고정 위치 기준선(ensembling, 2026-10-03), C14 사이드카, 평가용으로 학습에서 빼 둘 격자 칸, top 카메라 시야·팔 도달 범위 확인.

- top 카메라 유닛 교체 여부 (수동 WB 결함). 교체하면 `camera_tune.py --repeat 4` 로 재현성 확인 후 수동 WB 전환.
