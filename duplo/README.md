# DUPLO Robot

SO-101 + LeRobot로 DUPLO 구조물을 조립하는 프로젝트. 게이트 기반 로드맵으로 "한 브릭 자율 삽입"에서 "설명서를 읽고 조립"까지 단계적으로 올라간다.

**지배 문서: [docs/Duplo_Robot_Project_Plan_v1.2.pdf](docs/Duplo_Robot_Project_Plan_v1.2.pdf)** (31p). 이 폴더의 문서와 충돌하면 그 PDF가 이긴다.

## 어디부터 읽나

| 하려는 것                         | 문서                                                         |
| --------------------------------- | ------------------------------------------------------------ |
| 지금 어느 단계이고 다음에 뭘 하나 | [STATUS.md](STATUS.md) (맨 위 "지금" 절)                     |
| 새 머신 셋업 / 매 세션 절차       | [DESKTOP-SETUP.md](DESKTOP-SETUP.md) (§7 세션 절차)          |
| 업스트림 lerobot 을 고친 부분     | [PATCHES.md](PATCHES.md)                                     |
| 팔·모터·카메라의 사실과 결함 이력 | [notes/hardware-notes.md](notes/hardware-notes.md)           |
| 그리퍼 가드 실험 기록             | [notes/gripper-guard-trial.md](notes/gripper-guard-trial.md) |
| Claude Code 로 작업할 때          | 레포 루트 `CLAUDE.md` 와 `.claude/` (규칙·스킬·에이전트·훅)  |

## 현재 위치 (2026-10-03)

Stage 0 종료, **Stage 1 게이트 통과(100/100)**, 탐색용 ACT 정책(ensembling) rollout 6/7. 지금은 **Stage 2 (사용자 정의): 파랑 고정, 노랑 위치 6 곳 × 4 방향** — `stage2_pick` 95 에피소드 녹화, ACT 학습 중. 자세한 것은 [STATUS.md](STATUS.md).

## 이 레포의 구성

레포 루트는 **lerobot v0.6.1 소스 + 로컬 패치 7개**([PATCHES.md](PATCHES.md))이고, 우리 것은 전부 `duplo/` 아래에 있다. 루트 `AGENTS.md` 는 업스트림 파일이라 손대지 않는다.

| 경로           | 내용                                                                                           |
| -------------- | ---------------------------------------------------------------------------------------------- |
| `docs/`        | 계획서 v1.2와 v1.1, 최초 타당성 검토, v1.2 부록의 편집 가능한 원본 HTML                        |
| `tools/`       | 하드웨어·데이터 보조 스크립트 (아래). **설정은 `tools/armconfig.py` 한 파일**                  |
| `tests/`       | duplo 도구 테스트 (`PYTHONPATH=. uv run pytest duplo/tests`)                                   |
| `notes/`       | 하드웨어 이력, 실험 기록, udev 규칙(`99-duplo.rules`), 락파일(`native-lock.txt`)               |
| `calibration/` | 팔 4개 캘리브레이션 (0.6.x 규약). `~/.cache/huggingface/lerobot/calibration/` 으로 복사해 쓴다 |
| `archive/`     | 맥 0.4.0 캘리브레이션, WSL2 → 네이티브 전환 기록. **불러다 쓰지 말 것**                        |
| `logs/`        | 텔레옵·가드 실험 CSV (Git 밖)                                                                  |
| `outputs/`     | 학습 체크포인트 (Git 밖)                                                                       |

데이터셋은 `~/.cache/huggingface/lerobot/duplo/` 에 있고 Git 에 넣지 않는다. 목록은 [STATUS.md](STATUS.md) "데이터셋·체크포인트".

## 베이스라인 팔

계획서 C4에 따라 한 쌍만 쓴다. 2026-09-20 결정: 같은 쪽(오른쪽) 쌍. 이력은 [notes/hardware-notes.md](notes/hardware-notes.md).

| 역할   | 선택          | 비고                                                                                  |
| ------ | ------------- | ------------------------------------------------------------------------------------- |
| 리더   | 오른쪽 리더   | 결함 이력 없음                                                                        |
| 팔로워 | 오른쪽 팔로워 | wrist_roll 폭주 이력(9/12). 전원 재투입으로 회복, 재캘리브레이션·점검 정상. 온도 관찰 |
| 보류   | 왼쪽 리더     | 전원 순단 이력. DC 잭과 케이블 점검 필요                                              |
| 보류   | 왼쪽 팔로워   | 결함 이력 없음. Stage 8 양팔용                                                        |

## tools/

포트·id·카메라·가드·명령 생성은 **[tools/armconfig.py](tools/armconfig.py) 한 파일**에만 있다. 기계가 바뀌면 여기만 고친다 (환경변수 `DUPLO_LEADER`, `DUPLO_FOLLOWER`, `DUPLO_P_GAIN` 등으로 일시 덮어쓰기 가능).

| 파일                                         | 하는 일                                                                                                              | 팔이 움직이나  |
| -------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- | -------------- |
| `armconfig.py`                               | 설정 단일 출처 + `teleop_command`, `record_command`, `train_command`, `rollout_command`, `cameras_json`              | —              |
| `identify_arms.py`                           | 팔 4개 시리얼·전압·캘리브레이션·udev 링크 대조, 빠진 팔의 캘리브레이션 명령 출력                                     | 아니오         |
| `release_arms.py`                            | 팔로워 토크 강제 해제 + 에러 플래그 클리어 + 모터 온도표                                                             | 아니오 (풀림)  |
| `motor_latency_bench.py`                     | 모터 통신 지연 분포 (읽기만). 기준값 p99 1.5 ms                                                                      | 아니오         |
| `start_pose_check.py`                        | 팔로워 현재 자세(읽기만)를 학습 데이터 시작 자세 범위와 비교. **rollout 전 필수** (2026-10-03 손목 −94° 로 5/5 실패) | 아니오         |
| `camera_test.py`                             | 카메라 fps·드롭·프레임 간격 (1~2대 동시)                                                                             | 아니오         |
| `camera_tune.py`                             | 스트리밍 중 노출·WB 스윕 → `CAMERA_CONTROLS` 제안값. `--repeat N` 재현성 검사. 조명 바뀌었을 때만                    | 아니오         |
| `rerun_viewer_check.py`                      | rerun 뷰어가 raw / JPEG 를 소화하는지 판정 (하드웨어 불필요)                                                         | 아니오         |
| `chunk_boundary_report.py`                   | rollout 데이터셋에서 ACT 청크 경계의 목표 튐과 쌓기 시점의 겹침 측정. 여러 데이터셋 비교 가능                        | 아니오         |
| `press_test.py`                              | Stage 2 수용 범위 rc 측정(C11)과 누르기(C12): `teach` 자세 기록, `press` 시행·전류 기록, `report` rc 집계            | teach·press 예 |
| `teleop_log.py`                              | 베이스라인 쌍 텔레옵 30 초를 60 Hz 로 기록 → 추종 오차·지연·전류 통계. CSV 는 `logs/`                                | **예**         |
| `teleop_practice.py`                         | 연습 텔레옵 + 브라우저 MJPEG 미리보기 (`--camera-only` 는 팔 없이 카메라만)                                          | **예**         |
| `motor_hold_step_test.py`                    | 모터 1개 위치 제어 검증 (유지 → ±20틱), 폭주 시 즉시 토크 차단                                                       | **예**         |
| `gripper_guard.py`, `gripper_guard_trial.py` | 그리퍼 가드 실험판 (정식은 패치 6). `--replay CSV` 는 장치 없음, `--teleop` 은 팔 구동                               | `--teleop` 만  |

## 운영 규칙

- 팔이 움직이는 명령(텔레옵·녹화·rollout·캘리브레이션)은 **사람이 터미널에서 직접** 실행한다. 비상정지 = 팔로워 12V 뽑기, 종료는 항상 Ctrl+C.
- 리더 그리퍼를 끝까지 꽉 쥔 채 버티지 않는다 (가드는 안전망이고, 정책도 접촉 위치 근처의 리더를 배우는 게 낫다). 과부하가 걸렸으면 `release_arms.py`.
- 수집 세션에서는 50에피소드마다 5분 쉬고 서보 온도를 확인한다 (계획서 C16).
- 게이트 100회 시행은 조작자가 **녹화되는 카메라 화면만** 보고 수행한다 (계획서 C10).
- 조명·카메라 값·가드 값·`use_degrees`·P 게인은 데이터셋 경계에서만 바꾼다 ([DESKTOP-SETUP.md](DESKTOP-SETUP.md) §9).
- 하드웨어를 사기 전에 병목 이름, 기준 지표, 개선 기대 메커니즘, 평가 설계, 최대 지출을 먼저 적는다 (계획서 §11).
