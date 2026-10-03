# 프로젝트 현황 (Stage, 데이터, 결정 사항)

계획서 v1.2 ([docs/Duplo_Robot_Project_Plan_v1.2.pdf](docs/Duplo_Robot_Project_Plan_v1.2.pdf)) 의 Stage 기준. 셋업과 세션 절차는 [DESKTOP-SETUP.md](DESKTOP-SETUP.md), 패치는 [PATCHES.md](PATCHES.md), 하드웨어 이력은 [notes/hardware-notes.md](notes/hardware-notes.md). 이 파일은 **단계가 바뀌거나 결정이 생길 때마다** 고친다 (아래 "지금" 절은 Claude Code 세션 시작 훅이 그대로 보여 준다).

## 지금

- **Stage 0 종료 (2026-09-27), Stage 1 게이트 통과 (100/100 삽입, 2026-09-27).** 다음은 **Stage 2 본 데이터셋**.
- 첫 정책: ACT 50k 스텝 / `stage1_trial` 100 에피소드 → 청크 실행 rollout 15 회 중 성공 11, 절반 1, 실패 3. 잡기 실패 없음, 확인된 실패는 삽입 미완(I).
- Stage 2 전에 정할 것: 데이터셋 규모(150 vs 300), 그리퍼 가드 전류 기준(15 → 10?), rollout 에 실제 전송 목표 저장(패치 7 확장), C14 결과 사이드카 (아래 "결정 필요").
- **ACT rollout 은 temporal ensembling 이 기본 (2026-10-03 A/B).** 청크 경계 튐 배율 6.6 → 0.8 배, 쌓는 순간 떨림 크게 줄어듦, 7 회 중 6 성공 → [notes/act-chunk-boundary-analysis.md](notes/act-chunk-boundary-analysis.md). rollout 은 놓고 팔이 돌아오면 → 로 끝낸다.
- 병렬 작업: C14 `episodes_meta.csv` 사이드카(패드 여러 위치로 넓히기 전 필수), C12 프레스 프리미티브 골격, 결함 1(왼쪽 리더) 30 분 검증, top 카메라 교체 여부.

## 데이터셋·체크포인트 (Git 밖)

| 이름                          | 위치                                                         | 내용                                                                                                                  |
| ----------------------------- | ------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------- |
| `duplo/stage1_trial`          | `~/.cache/huggingface/lerobot/duplo/stage1_trial`            | 100 에피소드 68326 프레임, 패치 6·7 스키마 (`teleop_action` 포함). Stage 1 게이트 녹화이자 첫 학습 데이터             |
| `duplo/stage0_baseline`       | `~/.cache/huggingface/lerobot/duplo/stage0_baseline`         | 5 에피소드, Stage 0 게이트 녹화                                                                                       |
| `duplo/rollout_act100_50k`    | `~/.cache/huggingface/lerobot/duplo/rollout_act100_50k`      | 정책 rollout (청크 실행, ensembling 없음). 15 에피소드: 성공 11, 절반 1, 실패 3. action 은 가드 적용 **전** 정책 출력 |
| `duplo/rollout_act100_50k_te` | `~/.cache/huggingface/lerobot/duplo/rollout_act100_50k_te`   | 같은 체크포인트 + temporal ensembling, 7 에피소드 (2026-10-03 A/B)                                                    |
| `act_stage1_100ep_50k`        | `duplo/outputs/train/act_stage1_100ep_50k/checkpoints/last/` | rollout 에 쓴 체크포인트 (2.9 GB). `act_stage1_50ep`·`act_stage1_100ep` 은 5k 스텝 기준선                             |
| 텔레옵·가드 로그              | `duplo/logs/*.csv`                                           | `teleop_log.py`, 가드 실험 CSV (trial2 = 실제 과부하 1 회)                                                            |

`duplo/stage0_practice` 는 패치 7 이전 action 의미라 폐기했다. 데이터셋은 지우기 전에 이 표를 고친다.

## 인벤토리 (Stage 0 필수 산출물)

| 항목             | 값                                                                                                                                                                                                       |
| ---------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GPU              | NVIDIA GeForce RTX 3080, 10240 MiB, driver 595.91 (Ubuntu). Vulkan/OpenGL NVIDIA → rerun 뷰어 GPU 렌더링                                                                                                 |
| OS               | **네이티브 Ubuntu 26.04.1 LTS** (듀얼부팅, 2026-09-23 설치; 24.04 가 아님). WSL2 24.04 배포판은 복귀용으로 유지                                                                                          |
| Python / 패키지  | Python 3.12.14 (uv 0.12.18 이 받음; 시스템은 3.14), `uv sync --locked --extra feetech --extra test --extra dev --extra dataset --extra viz --extra training`                                             |
| torch            | 2.11.0+cu128, torchvision 0.26.0+cu128, CUDA 사용 가능                                                                                                                                                   |
| lerobot          | v0.6.1 + 로컬 패치 7개 ([PATCHES.md](PATCHES.md)). 락: [notes/native-lock.txt](notes/native-lock.txt)                                                                                                    |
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
4. ~~Stage 1 게이트 트라이얼~~ → **2026-09-27 17:47~19:39 통과: 100/100 삽입 성공** (게이트 95/100). `duplo/stage1_trial` 100 에피소드 68326 프레임(38 분), 25 회씩 4 세션 `--resume`, 세션 사이 5 분 이상 휴식·온도 38~44°C. 프레임 간격 전 구간 33.33 ms, 경고 0. 그리퍼 가드 87/100 에피소드 개입, 과부하 발동 0. 에피소드 평균 길이 23.8 → 26.0 → 21.5 → 19.9 s. 중간 학습: ACT 5000 스텝 50 에피소드 loss 0.374 (`duplo/outputs/train/act_stage1_50ep`), 100 에피소드는 `act_stage1_100ep`.
5. **첫 정책 실측 (2026-09-27 밤)** — ACT, `stage1_trial` 100 에피소드, 50k 스텝(2 h 8 min, loss 0.405@5k → 0.242@10k → 0.169@20k → 0.132@30k → 0.114@40k → 0.100@50k). 학습 프레임 120 개에서 첫 스텝 예측 오차(평균): shoulder_pan 0.9°, shoulder_lift 3.0°, elbow 2.5°, wrist_flex 1.4°, wrist_roll 1.8°, 그리퍼 0.9 % (5k 스텝 모델의 절반 이하). **rollout 10 회 (`duplo/rollout_act100_50k`, episodic 30 s, 텔레옵 없음, 카메라 2 대): 확실한 삽입 성공 7, 절반 삽입 1 (ep9), 실패 2 (세션 1 에서 1, ep8).** 이후 5 회를 같은 데이터셋에 더 돌려 4 성공 1 실패 → **15 회 합계 성공 11, 절반 1, 실패 3** (2026-10-03 사용자 확인, 추가 실패 1 회의 실패 코드는 미기록). 실패 3 회(ep8, ep9 절반, 세션 1 의 1 회)는 모두 **I(삽입 미완)**: 잡기는 10/10 성공, 정렬·삽입에서 실패. 계획서 C7(끝단 오차 4~9 mm vs 두플로 허용 1~2 mm)이 예측한 그대로이고, C12 프레스 프리미티브와 손목 카메라 활용이 다음 병목. 사용자 구두 보고라 다음 rollout 부터 C14 사이드카에 기록한다. 정책이 그리퍼를 실제 위치보다 5~10 % 더 닫으라고 명령한 프레임이 매 에피소드에 있었고(rollout 데이터셋은 가드 적용 전 정책 출력을 저장), 과부하 발동 0 → 가드가 정책 경로에서도 작동한 것으로 추정(전송 목표는 미저장이라 확정 불가). 체크포인트 `duplo/outputs/train/act_stage1_100ep_50k/checkpoints/{010000..050000,last}` (2.9 GB, Git 밖).
6. 병렬(하드웨어 불필요): C14 `episodes_meta.csv` 사이드카 스키마·기록 툴(rollout 결과 G/I/B 기록용으로 먼저 필요), C12 프레스 프리미티브 골격(`Present_Current` 로깅 포함).
7. 결함 1 검증 (베이스라인 밖): `DUPLO_LEADER=leader_left` 30 분 연속 텔레옵.
8. **쌓는 순간 떨림 분석 (2026-10-03, 하드웨어 없음)** — 학습 설정 `chunk_size = n_action_steps = 100`, ensembling 없음 → 정책이 3.3 s 마다 새 청크로 갈아타며 목표가 튄다. rollout 녹화에서 경계 프레임의 팔 `|Δaction|` 이 평소의 6.7 배, 300 프레임 경계가 10 회 중 9 회 놓기 직전 2 s 안에 걸림 (튐 1.7~4.6°). 시점 겹침이지 인과는 아직 모름. 추론 8.7 ms(전·후처리 포함 10.9 ms, p95 16.2 ms)라 매 프레임 질의가 30 Hz 안에 들어감. 과제 뒤(700~800 프레임) 분포 밖 튐 30~68° → rollout 은 과제가 끝나면 → 로 종료. RTC 는 ACT 미지원. 상세·A/B 절차·"패드 어디서든" 선행 조건: [notes/act-chunk-boundary-analysis.md](notes/act-chunk-boundary-analysis.md), 재현: `duplo/tools/chunk_boundary_report.py`.
9. **temporal ensembling A/B (2026-10-03 오후)** — `duplo/rollout_act100_50k_te`, 같은 체크포인트에 `--policy.n_action_steps=1 --policy.temporal_ensemble_coeff=0.01` 만 추가. 경계 배율 6.6 → 0.8 배, 놓기 직전 경계 튐 1.7~6.9° → 0.5~1.0°, 사용자 체감 떨림 크게 줄어듦, 놓기 약 2 s 늦어짐. 7 회 중 성공 6, 실패 1 (ep5: 30 s 내내 브릭을 쥔 채 놓지 않음, 2026-10-03 사용자 확인). 8 번째 에피소드 중 사용자가 top 카메라 케이블을 건드려 중단, 다시 꽂은 뒤 두 카메라 29.8 fps·밝기 이전과 같음. → ensembling 을 rollout 기본값으로.

### 결정된 것

- 카메라 역할: top = `…2602051`, wrist = `…2602060` (2026-09-20 임시 → 9/27 마운트 기준 유지). 해상도 640×480@30, 두 스트림 동일 (C9).
- 조명·카메라 컨트롤은 9/27 값으로 고정. 바꾸면 이전 데이터와 못 섞는다.
- 베이스라인 쌍 오른쪽. `use_degrees=True`, P=24.
- 데이터셋 action = 팔로워에 실제 보낸 목표 (패치 7). `teleop_action` 진단 피처 저장. 관측에 `gripper.current` 없음. 리더 재매핑은 정식 경로에 넣지 않음.
- ACT rollout 은 temporal ensembling (`n_action_steps=1`, `temporal_ensemble_coeff=0.01`) 이 기본 (2026-10-03, A/B 결과). `armconfig.rollout_command(temporal_ensemble=True)` 기본값. 청크 실행과 비교할 때만 `False`.

### 결정 필요

- 그리퍼 가드 전류 보조 기준(15): 100 회 중 오차 1.6~2.3 % 가 2~7 s 지속되는데 개입 안 한 구간이 세션마다 1~4 회 (전류 < 15 인 살짝 쥔 상태). 발동은 0 이었지만 trial2 발동 조건(2.67 % × 2 s)과 여유가 0.4 %p. Stage 2 본 데이터셋 전에 10 으로 낮추거나 빼는지 결정 (바꾸면 그 뒤 데이터와 action 의미가 미세하게 달라지므로 데이터셋 경계에서만).
- Stage 2 본 데이터셋 이름·규모(계획서 Dataset C 150~300). 기준선: 청크 실행 11/15, ensembling 6/7. 100 → 150~300 에피소드에서 성공률이 오르는지가 Stage 2 의 질문.
- rollout 데이터셋에 실제 전송 목표를 남길지 (지금은 정책 출력만 저장 → 가드 개입을 사후 확정 못 함). 패치 7 을 rollout 전략(sentry/dagger/episodic)까지 확장하는 문제.

- 패드 여러 위치에서 집기(Stage 2 방향)의 선행 조건: 고정 위치 기준선(ensembling, 2026-10-03), C14 사이드카, 평가용으로 학습에서 빼 둘 격자 칸, top 카메라 시야·팔 도달 범위 확인.

- top 카메라 유닛 교체 여부 (수동 WB 결함). 교체하면 `camera_tune.py --repeat 4` 로 재현성 확인 후 수동 WB 전환.
