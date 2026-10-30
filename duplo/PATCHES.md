# 로컬 패치 (lerobot v0.6.1 대비)

레포 루트는 lerobot v0.6.1 소스이고, 업스트림 대비 소스 변경은 아래 8개뿐이다. 나머지 우리 코드는 전부 `duplo/` 아래에 있다.
업스트림 파일을 고칠 때는 이 표에 줄을 추가하고, 코드에 `Local patch` 주석과 회귀 테스트를 함께 넣는다.

| #   | 이름                 | 파일                                                                                | 한 줄 요약                                                                                    | 회귀 테스트                                                  |
| --- | -------------------- | ----------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------- | ------------------------------------------------------------ |
| 1   | 종료 시 토크 해제    | `src/lerobot/motors/motors_bus.py`                                                  | 모터 하나가 에러를 내도 나머지 모터 토크를 끝까지 해제, 예외 대신 경고                        | `tests/motors/test_feetech.py`                               |
| 2   | 쓰기 재시도          | `src/lerobot/motors/motors_bus.py`                                                  | 모든 쓰기 최소 2회 재시도 (`default_num_write_retries`)                                       | `tests/motors/test_feetech.py`                               |
| 3   | 녹화 경고 제한       | `src/lerobot/scripts/lerobot_record.py`                                             | "Record loop slower" 경고를 3초에 한 줄로. 리셋 구간 표시 옵션 전달                           | —                                                            |
| 4   | rerun 비차단         | `src/lerobot/utils/rerun_visualization.py`, `scripts/lerobot_teleoperate.py`        | 뷰어가 멈춰도 제어 루프·토크 해제가 막히지 않음                                               | `tests/utils/test_rerun_visualization.py` ("Local patch" 절) |
| 5   | 카메라 v4l2 컨트롤   | `src/lerobot/cameras/opencv/camera_opencv.py`, `configuration_opencv.py`            | `v4l2_controls` 를 첫 프레임 뒤에 하나씩 순서대로 전송                                        | `tests/cameras/test_opencv.py` ("Local patch" 절)            |
| 6   | 그리퍼 접촉 가드     | `src/lerobot/robots/so_follower/{gripper_guard,config_so_follower,so_follower}.py`  | 그리퍼가 막힌 채 계속 닫으라는 목표를 접촉 위치에서 고정 (기본 꺼짐)                          | `tests/robots/test_so_follower_gripper_guard.py`             |
| 7   | 녹화 action = 전송   | `src/lerobot/scripts/lerobot_record.py`, `configs/dataset.py`, `utils/constants.py` | `action` 에 팔로워에 실제 보낸 목표 저장, 옵션으로 `teleop_action` 별도 저장                  | `tests/test_control_robot.py` (patch 7 테스트 2개)           |
| 8   | DAgger action = 전송 | `src/lerobot/rollout/configs.py`, `rollout/strategies/dagger.py`                    | `--strategy.record_sent_action=true` 면 교정 구간 `action` 에 실제 보낸 목표 저장 (기본 꺼짐) | `tests/test_rollout.py` (patch 8 테스트 2개)                 |

P 게인은 0.6.x 에서 설정 필드라 패치가 아니다: `--robot.position_p_coefficient=24` (`armconfig.POSITION_P_COEFFICIENT`).

## 적용 확인

```bash
grep -c "could not disable torque"  src/lerobot/motors/motors_bus.py              # 1  (패치 1)
grep -c "default_num_write_retries" src/lerobot/motors/motors_bus.py              # 5  (패치 2)
grep -c "_RerunLogWorker"           src/lerobot/utils/rerun_visualization.py      # 3  (패치 4)
grep -c "_apply_v4l2_controls"      src/lerobot/cameras/opencv/camera_opencv.py   # 2  (패치 5)
grep -c "gripper_guard"             src/lerobot/robots/so_follower/so_follower.py # 9  (패치 6)
grep -c "TELEOP_ACTION"             src/lerobot/scripts/lerobot_record.py         # 4  (패치 7)
grep -c "_recorded_action"          src/lerobot/rollout/strategies/dagger.py      # 3  (패치 8)

uv run pytest tests/motors tests/utils/test_rerun_visualization.py tests/cameras/test_opencv.py \
  tests/robots/test_so_follower_gripper_guard.py tests/test_control_robot.py -q   # 161 passed, 4 skipped (2026-09-27)
```

카메라 테스트는 LFS 아티팩트가 필요하다 (`git lfs pull`). 포인터 상태면 `tests/cameras` 가 32개 실패한다.

## 상세

### 1. 종료 시 토크 해제 (`motors_bus.py` `disconnect()`)

업스트림은 토크 해제 중 첫 모터가 에러 플래그를 내면 거기서 멈춰 나머지 모터가 토크를 쥔 채 남았다 (0.4.0~0.6.1 공통). 패치 후에는 모든 모터를 끝까지 시도하고 실패는 경고로만 남긴다.

### 2. 쓰기 재시도 (`motors_bus.py`)

업스트림은 읽기만 재시도(2회)하고 쓰기는 0회라, 상태 패킷 하나가 유실되면 캘리브레이션이 `Failed to write ... There is no status packet!` 으로 중단됐다 (2026-09-20 WSL2/usbipd 경유에서 두 팔 각 1회; 정상 상태 14,400 패킷 무실패). 모든 쓰기에 최소 2회 재시도.

### 3. 녹화 경고 제한 (`lerobot_record.py`)

"Record loop is running slower" 경고를 3초에 한 줄로 제한. 원래는 느린 루프마다 찍혀서 에피소드/리셋 안내가 안 보였다. 2026-09-27 추가: 리셋 구간의 `record_loop` 호출이 `display_compressed_images` 를 빠뜨리던 것을 고침.

### 4. rerun 비차단 (`rerun_visualization.py`, `lerobot_teleoperate.py`)

패치 전에는 뷰어가 데이터를 받지 않으면 rerun SDK 채널이 약 5초 만에 차서 `rr.log()` 가 제어 루프 안에서 영원히 블로킹됐고, **팔로워가 토크 켠 채 얼고 Ctrl+C 도 안 먹었다** (2026-09-20 실제 발생). 지금은 `init_rerun` 이 백그라운드 스레드를 띄우고 `log_rerun_data` 는 최신 프레임 하나만 넘기고 즉시 반환한다(밀리면 이전 프레임 폐기). `shutdown_rerun` 은 최종 flush 를 3초 타임아웃으로 감싸고, 막혀 있으면 rerun 의 atexit flush 도 해제해 프로세스가 종료되게 한다. `lerobot-teleoperate` 종료 순서도 토크 해제 → 시각화 종료로 바꿨다. 뷰어가 멈추면 `Rerun viewer is not consuming data` 경고 한 줄이 뜨고 화면 프레임만 버려진다. 동기 로깅으로 되돌리려면 `init_rerun(background=False)`.

### 5. 카메라 v4l2 컨트롤 (`camera_opencv.py`, `configuration_opencv.py`)

JYU2C 카메라는 스트림이 시작될 때 노출을 자동으로 되돌린다. 열기 전에 v4l2-ctl 로 건 값은 드라이버가 "수동/120" 이라고 답해도 센서에는 적용되지 않고, 어두우면 자동 노출이 40 ms 까지 늘어나 24 fps 로 떨어진다 (2026-09-23 실측). `OpenCVCameraConfig.v4l2_controls` (dict) 를 받아 `connect()` 가 읽기 스레드의 첫 프레임을 확인한 뒤 `v4l2-ctl --set-ctrl=...` 로 **컨트롤 하나씩 dict 순서대로** 보낸다 (한 번에 보내면 카메라가 받는 순서가 정해지지 않아 자동 WB 를 끄기 전에 색온도가 적용되는 식으로 무시된다). 값이 list 면 순차 전송 (`{"white_balance_temperature": [4000, 4100]}`). 리눅스 전용이고 v4l2-ctl 이 없거나 실패하면 경고만 낸다. 값은 `armconfig.CAMERA_CONTROLS` 에 있다.

### 6. 그리퍼 접촉 가드 (`so_follower/gripper_guard.py` 외)

팔로워 그리퍼가 브릭에 막힌 채 리더가 계속 닫으라고 하면 위치 오차 × P 게인만큼 밀다가 약 2초 뒤 서보 과부하 보호가 걸린다 (2026-09-27 실측: 오차 2.7 % 가 2.0 s → 발동, 1.5 % 는 5.7 s 도 무사; [notes/hardware-notes.md](notes/hardware-notes.md) §6.2). `SOFollowerConfig.gripper_guard` (기본 `enabled=False`, 업스트림 동작 불변) 를 켜면 `send_action` 이 매 호출 그리퍼의 `Present_Position`·`Present_Current` 를 읽고(약 2.4 ms), "목표보다 `min_error` 1.5 % 이상 덜 닫힌 위치가 `contact_seconds` 0.15 s 동안 `stall_tolerance` 0.5 % 이내로 정체 + 전류 ≥ `contact_current` 15" 를 접촉으로 판정한 뒤 목표를 접촉 위치 − `hold_margin` 0.8 % 아래로 내리지 않는다. 리더가 접촉 위치 위로 열리면 즉시 해제. 다른 관절은 손대지 않고, 그리퍼를 읽을 수 없으면 3초에 한 번 경고만 내고 그 프레임은 그대로 통과시킨다. 값은 `armconfig.GRIPPER_GUARD` 한 곳에서 관리하고 `teleop_command()`·`record_command()`·`teleop_log.py`·`teleop_practice.py` 가 전부 이걸 쓴다. rollout 도 같은 `send_action` 을 타므로 정책 실행에도 적용된다. 실험 기록: [notes/gripper-guard-trial.md](notes/gripper-guard-trial.md).

### 7. 녹화 action = 실제 전송 목표 (`lerobot_record.py`, `configs/dataset.py`, `utils/constants.py`)

업스트림은 주석과 달리 로봇이 바꾸기 전의 텔레옵 값을 `action` 으로 저장했다. 패치 7 은 `send_action()` 반환값(가드·`max_relative_target` 적용 후)을 저장한다. action 의 의미가 "리더 위치" 에서 "팔로워에 보낸 목표" 로 바뀌므로 **패치 7 이전 데이터셋(`duplo/stage0_practice`)과 섞지 않는다.** `--dataset.save_teleop_action=true` 를 주면 텔레옵 원입력이 `teleop_action` 피처로 따로 남는다 (이름이 `observation`/`action` 으로 시작하지 않아 정책은 무시, 진단 전용). `record_command()` 가 기본으로 붙인다. rollout 데이터셋은 아직 가드 적용 전 정책 출력을 저장한다 (패치 7 을 rollout 전략까지 확장할지는 [STATUS.md](STATUS.md) "결정 필요").

### 8. DAgger action = 실제 전송 목표 (`rollout/configs.py`, `rollout/strategies/dagger.py`)

업스트림 DAgger 는 교정 구간에 가드 적용 **전** 리더 값을 `action` 으로 저장한다 (`processed_teleop`). 패치 7 데이터셋(`stage2_pick` 등)은 가드 적용 **후** 목표를 저장하므로, 노랑을 쥔 구간에서 그리퍼 값이 갈라져 두 데이터를 섞을 수 없었다. `DAggerStrategyConfig.record_sent_action` (기본 `False`, 업스트림 동작 불변) 를 켜면 교정 구간(연속·교정만 두 모드 모두)에서 `robot.send_action()` 반환값을 저장한다 — SO 팔로워는 가드·`max_relative_target` 적용 후 `<모터>.pos` 를 돌려준다 (`so_follower.py` `send_action`). 반환값이 비면 업스트림처럼 텔레옵 값을 쓴다. 정책 구간(`intervention=False`, `record_autonomous=True` 일 때만 녹화)은 여전히 가드 전 정책 출력이다 — 교정만 녹화하는 기본 모드에서는 해당 없음. `armconfig.dagger_command()` 가 기본으로 켠다. (2026-10-30)

## 업스트림 동기화

업스트림 이력은 이 레포에 없다. 필요하면:

```bash
git remote add upstream https://github.com/huggingface/lerobot.git && git fetch upstream
```

업그레이드 시 위 패치 파일들이 충돌 후보다. 각 패치의 회귀 테스트가 통과하는지로 보존 여부를 확인한다. 루트의 `AGENTS.md` 는 업스트림 파일이라 손대지 않고, 우리 지침은 `CLAUDE.md` 와 `.claude/` 에 둔다.
