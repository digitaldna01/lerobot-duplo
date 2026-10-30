# SO-101 하드웨어 메모 (2026-09-27 갱신, 네이티브 Ubuntu · lerobot 0.6.1 기준)

팔·모터·카메라의 **물리적 사실과 이력**을 모아 두는 파일. 셋업 절차는 [../DESKTOP-SETUP.md](../DESKTOP-SETUP.md), Stage 현황은 [../STATUS.md](../STATUS.md), 포트·id·카메라 설정의 **단일 출처는 [../tools/armconfig.py](../tools/armconfig.py)**. 포트나 id가 바뀌면 armconfig.py를 먼저 고치고 이 파일은 이력만 적는다.

맥(lerobot 0.4.0) 시절 내용은 맨 아래 §9로 옮겼다. 그 시절 포트 이름·타입 이름·캘리브레이션 파일은 지금 환경에서 쓰지 않는다.

## 1. 팔 4개

| 팔            | CH343 시리얼 | 장치 링크             | 캘리브레이션 id  | 전압 | 이력                                                            |
| ------------- | ------------ | --------------------- | ---------------- | ---- | --------------------------------------------------------------- |
| 오른쪽 리더   | 5B14115209   | `/dev/leader_right`   | `leader_right`   | 7.4V | 기존 팔. 이력 없음                                              |
| 오른쪽 팔로워 | 5B14115175   | `/dev/follower_right` | `follower_right` | 12V  | 기존 팔. 9/12 wrist_roll 과열·폭주 → 전원 재투입 후 정상 (§6.4) |
| 왼쪽 리더     | 5B14115168   | `/dev/leader_left`    | `leader_left`    | 7.4V | 새 팔. 9/12 텔레옵 중 전원 순간 단절 의심 (§6.1)                |
| 왼쪽 팔로워   | 5B14031825   | `/dev/follower_left`  | `follower_left`  | 12V  | 새 팔. 이력 없음                                                |

- 모터 24개 전부 Feetech STS3215 (model 777), 펌웨어 3.10. 리더는 7.4V 모터(약 7.7V로 읽힘), 팔로워는 12V 모터(약 12.2V) → 전압으로 리더/팔로워 구분 가능.
- 장치 링크는 udev 규칙 [99-duplo.rules](99-duplo.rules)가 USB 시리얼로 만든다. `/dev/ttyACM*` 번호는 재부팅·재연결마다 바뀌므로 직접 쓰지 않는다.
- 확인: `uv run python duplo/tools/identify_arms.py` — 시리얼·전압·캘리브레이션 파일·링크를 대조하고 문제 있으면 종료 코드 1.
- **베이스라인 쌍 = 오른쪽 리더 + 오른쪽 팔로워** (2026-09-20 결정). 왼쪽 리더는 전원 순단 원인이 미확인이라 보류. 바꾸려면 `armconfig.py`의 `BASELINE_*` 또는 환경변수 `DUPLO_LEADER=leader_left`.

## 2. 캘리브레이션 (0.6.1 규약)

4개 모두 2026-09-20 데스크톱에서 새로 잡았다. 파일은 [../calibration/](../calibration/)에 있고 모터 EEPROM과 일치한다 (`identify_arms.py`가 확인).

```
~/.cache/huggingface/lerobot/calibration/robots/so_follower/follower_{left,right}.json
~/.cache/huggingface/lerobot/calibration/teleoperators/so_leader/leader_{left,right}.json
```

- 0.6.x는 **wrist_roll을 full-turn 관절로 보고 범위를 0~4095로 고정**한다. 캘리브레이션이 정하는 건 middle position의 홈 오프셋뿐이다. 현재 값: `leader_right` −508, `follower_right` −312, `leader_left` −714, `follower_left` −875. 정중앙에서 300틱 이상 어긋나면 가동 범위 한쪽 끝이 엔코더 wrap을 넘어 튀므로 재캘리브레이션한다. 서보 쪽 범위 클램프는 추가하지 않기로 했다(2026-09-20).
- 요령: "middle position"에서 손목 회전을 회전 범위의 **정중앙**에 두고 리더·팔로워를 같은 자세로 맞춘다. 범위 기록 단계에서는 케이블 스톱까지만 부드럽게 돌린다. 맥 시절 이걸 놓쳐 범위가 wrap을 걸쳐 기록됐고 모터가 하드스톱을 밀며 51°C까지 가열된 적 있다.
- 팔 하나만 다시 잡을 때 (예: 오른쪽 팔로워):

  ```bash
  uv run lerobot-calibrate --robot.type=so101_follower --robot.port=/dev/follower_right --robot.id=follower_right
  cp ~/.cache/huggingface/lerobot/calibration/robots/so_follower/follower_right.json duplo/calibration/robots/so_follower/
  ```

- `Failed to write ... There is no status packet!`로 중단되면 상태 패킷 1개 유실이다. 쓰기 재시도 패치(로컬 패치 2)가 흡수하므로 패치 확인 후 재실행.

## 3. 텔레옵 · P 게인

검증용 명령은 `identify_arms.py` 출력 마지막에 나온다. 형태:

```bash
uv run lerobot-teleoperate \
  --robot.type=so101_follower --robot.port=/dev/follower_right --robot.id=follower_right \
  --robot.position_p_coefficient=24 \
  --teleop.type=so101_leader --teleop.port=/dev/leader_right --teleop.id=leader_right
```

- **P 게인 24** (`armconfig.POSITION_P_COEFFICIENT`, 기본 16). 0.6.x는 설정 필드라 코드 패치가 필요 없다. 근거: 오른쪽 팔로워 사인 궤적 스윕(카메라 없음, 52 Hz)에서 16→24로 올리면 추종 RMS 오차 절반(팔꿈치 19→9틱), 지연 100→60 ms, 정지 시 떨림은 40까지 0. 카메라를 붙여 30 Hz로 명령이 갱신되면 스텝이 더 또렷할 수 있으니 부하 걸린 관절이 떨리면 16으로.
- 카메라를 붙이면 루프가 카메라 fps(30 Hz)에 묶인다. 카메라 없이는 50 Hz 이상.
- 그리퍼 값은 도(°)가 아니라 0~100 % 다 (`RANGE_0_100`, `use_degrees` 무관). `teleop_log.py` CSV 와 rerun 의 `gripper.pos` 도 같다.
- 팔꿈치는 중력 때문에 P=16에서 정상 상태 오차 약 3(정규화 단위)이 남는데 양쪽 팔로워 동일 (9/12 정적 비교: 제자리 떨림, ±80틱 스텝 응답, 레지스터, 통신 지연 모두 동일).
- 텔레옵 후 온도 35~39°C (9/20). 계획서 C16: 50 에피소드마다 5분 휴식·온도 확인.

## 4. 안전 종료

- 멈출 때는 **Ctrl+C**. Ctrl+Z는 포트를 쥔 채 멈춰서 다음 실행이 막힌다. 남은 프로세스: `pgrep -fl lerobot`.
- 비상정지 = **팔로워 12V 뽑기**.
- 정상 Ctrl+C면 토크가 풀린다. 로컬 패치 1(`motors_bus.py` `disconnect()`)이 한 모터에 에러 플래그가 있어도 나머지 모터의 토크를 계속 끄기 때문이다 (원래 0.4.0~0.6.1은 첫 실패에서 멈춰 나머지 팔이 토크를 쥔 채 남았다). 회귀 테스트 `tests/motors/test_feetech.py::test_disconnect_disables_torque_on_remaining_motors_despite_error`.
- 그래도 팔로워가 토크를 쥔 채 남았으면: `uv run python duplo/tools/release_arms.py` — 에러 플래그와 상관없이 토크를 끄고 모터별 토크/온도/과부하 플래그를 표로 보여주며 플래그를 지운다.
- `--display_data=true`로 rerun 뷰어를 쓸 때의 주의는 DESKTOP-SETUP.md §8 (로컬 패치 4 이후 뷰어가 멈춰도 팔이 얼지 않는다. `--display_compressed_images` 는 쓰지 않는다).

## 5. 카메라

| 역할  | 모듈                | 시리얼             | 장치 링크        | 설정                                   |
| ----- | ------------------- | ------------------ | ---------------- | -------------------------------------- |
| top   | JoyandAI JYU2C-2083 | JYU2C-2083-2602051 | `/dev/cam_top`   | 640×480 MJPG 30 fps, 노출·WB 고정      |
| wrist | JoyandAI JYU2C-2083 | JYU2C-2083-2602060 | `/dev/cam_wrist` | 동일 (두 스트림은 같은 해상도·fps, C9) |

- UVC 1bcf:2281. MJPEG 640×480@30 ~ 1920×1080@30. **`fourcc: MJPG` 필수** — 기본 YUYV로는 프레임을 내놓지 않아 1초 warmup 타임아웃.
- udev가 시리얼로 링크를 만든다 (`index 0` = 캡처 노드, `index 1`은 메타데이터 노드라 제외). 역할 배정(top=…051, wrist=…060)은 9/27 마운트 기준으로 확정. 바꾸면 `99-duplo.rules`와 `armconfig.CAMERAS`를 같이 바꾸고 이전 데이터셋과 섞지 않는다.
- 노출·화이트밸런스 고정: `armconfig.CAMERA_CONTROLS` — 카메라별 (9/27 현재 조명에서 실측: top 노출 250 = 25 ms / **자동 WB**, wrist 노출 200 = 20 ms / 수동 WB 4550 K, 60 Hz). 이 모듈은 스트림 시작 때 자동 노출로 되돌아가므로 열기 전에 건 값은 무시된다 (9/23 실측; 자동 노출은 어두우면 40 ms 까지 늘어나 24~25 fps). 로컬 패치 5(`OpenCVCameraConfig.v4l2_controls`)가 첫 프레임 직후에 보낸다. `apply_camera_controls`는 스트리밍 중 재적용 용도. 카메라를 뺐다 꽂으면 초기화된다.
- **조명을 바꾸면 `uv run python duplo/tools/camera_tune.py top wrist`** 로 값을 다시 잡는다 (스트리밍 중 수동 WB 카메라는 2800~6500 스윕 → 중앙 B≈R, 노출 80~250 스윕 → 평균 밝기 ~90·포화 < 5%). 제안값과 전/후 JPG 를 보고 `CAMERA_CONTROLS` 에 옮긴다. 60 Hz 플리커 방지 때문에 실제 노출은 8.3 ms 단위로 반올림된다 (100~160 → 16.7 ms, 180~220 → 25 ms). 250 까지 30 fps. `--repeat 4` 로 새로 열 때마다 B/R 이 재현되는지 본다 (편차 0.1 이하).
- **top 유닛(JYU2C-2083-2602051)은 수동 WB 가 고장 (9/27 확정)**: 스트림을 열 때마다 WB 게인이 한 칸씩 밀려 누적된다 — 같은 값으로 새로 열 때마다 B/R 3.1 → 3.8 → 4.5 → 7 → 10 → 14 → 23 → 41 → 131 → 190(빨강 0, 화면 전체 청록) → 넘쳐서 0.00(파랑 0, 자주색) → 다시 증가. 세션 첫 화면이 청록이었던 이유. 자동 WB 토글, 같은 값 반복 쓰기, 다른 컨트롤(hue·gamma 등) 쓰기, 색온도 두 번 바꾸기 모두 드리프트를 못 막는다. 한 스트림 안에서 값을 바꾸는 건 결정적이라(2800→X 와 6500→X 가 동일) 스윕 자체는 되지만, 다음에 열면 다른 자리에서 시작한다. **자동 WB 는 열 때마다 B/R 1.30~1.41 로 재현**되므로 top 은 자동 WB 로 둔다 (약간 푸른 톤, 같은 조명·장면이면 일관). wrist 유닛(…2602060)은 수동 WB 4550 이 열 때마다 1.06 으로 정확히 재현된다. USB 경로 탓이 아니다: 두 카메라를 모두 메인보드 직결(1-7, 1-8)로 옮기고 재측정해도 top 만 밀린다 (1.42 → 1.49 → 1.75 → 2.37; wrist 2.33~2.36). 뽑았다 꽂으면(전원 리셋) 누적이 초기화되지만 곧 다시 밀린다. **top 유닛은 교체 후보** — 교체 시 고정 초점·수동 WB 유지·USB 패킷 3072 B 모델로, `camera_tune.py --repeat 4` 로 재현성 확인 후 수동 WB 로 전환. **조명을 바꾸면 다시 잡는다** — 9/20 조명이 바뀐 뒤 고정 노출로 20 에피소드가 하얗게 날아갔다. 조명은 캘리브레이션 후 고정.
- 네이티브 Ubuntu: 두 카메라 모두 **메인보드 USB 포트에 직결** (허브에 팔과 같이 물리면 두 번째 스트림이 `Not enough bandwidth` 로 거부된다, 9/23). 고정 노출이면 둘 다 30.0 fps, 드롭 0. 자동 노출이면 어두울 때 23.8 fps (패치 5 이유). WSL2 시절(2대 동시 불가)은 [../archive/wsl2-to-native/](../archive/wsl2-to-native/).
- Logitech C270(`/dev/video0`, 046d:0825)은 데스크톱용 웹캠이지 로봇 카메라가 아니다.
- 배치: 팔로워와 작업 공간이 다 들어오고 리더·조작자는 프레임 밖. 조작자가 보이면 정책이 사람 손을 보고 배울 수 있다.
- **top 카메라 자리 이동 (2026-10-09 발견)**: 10/4 평가 뒤 ~ 10/9 13:50 사이에 화면 기준 (+7~8, −3~−4) px 이동 (팔 받침·판이 같이 밀림, 판 테두리 왼+8 아래−12 → 기울기도 바뀜). 책상을 쓰다 거치대가 밀린 것으로 추정. 눈으로는 몰랐다. 정책 영향: 영상 (+8, −4) px 이동이 접근 단계 목표를 4–8° 바꿈 (1 px 대조 2–2.5°). `camera_align.py live duplo/stage2_pick` 으로 되돌림 (판 이동 (+0.5, −0.5), 테두리 차 ≤ 2 px). 세션마다 `camera_align.py check` 를 먼저 돌린다.
- **조명은 배터리식 (2026-10-09 확인)**: 평가 도중 방전돼 판 밝기 56–62 (학습 80–124) 로 7 에피소드가 돌았다. 켜져 있어도 세션 중 서서히 어두워진다 (누르기 녹화 ep52→78 에서 123→119, `stage2_pick` 안 81–108). 어댑터 전원 조명으로 바꾸는 것이 남은 일.

- **CPU 전력 모드 (2026-10-30 실측)**: 전원 모드가 `balanced`(intel_pstate `powersave` + EPP `balance_performance`)면 틱 사이에 CPU 클럭이 내려가 30 Hz 정책 루프가 느려진다. 실제 카메라 2 대 + `act_stage2_pick_50k` ensembling, 팔 상태는 고정값으로 20 s 측정 (A/B/A/B): balanced 틱 작업 중앙값 21.0–22.7 ms, p95 37–50 ms, 33 ms 초과 15–18 % → `performance` 10.8–10.9 ms, p95 11.3–11.5 ms, 초과 0 %. 화면 표시(rerun)는 0.1 ms 로 원인 아님. GPU 는 원인 아님: 모델만 연속 실행 8.7 ms 로 10/3 과 같다(드라이버 595.91.07 → 595.99.02·커널 7.0.0-42 업데이트 2026-10-30 20:32 뒤에도). 같은 날 DAgger 자율 구간에서 늦은 틱 경고가 초당 약 5 회 나와 발견했다. 업데이트 전 평가(10/4·10/9)는 에피소드당 1339–1345/1350 프레임이라 영향이 작았다(녹화 작업이 CPU 를 깨워 둔 것으로 추정). `powerprofilesctl set performance` 로 고정 (sudo 불필요, `/var/lib/power-profiles-daemon/state.ini` 에 저장돼 재부팅 후에도 유지). 세션 시작 훅이 다른 모드면 경고한다.

## 6. 알려진 결함과 상태

### 6.1 결함 1 — 왼쪽 리더 전원 순간 단절 (2026-09-12, 미해결·베이스라인 밖)

카메라 포함 양팔 텔레옵 77초 뒤 왼쪽 리더(5B14115168) 모터 6개가 한꺼번에 무응답. USB 포트는 유지됐고(시스템 로그에 USB 이벤트 없음) 모터 RAM 레지스터(Acceleration)가 lerobot이 넣은 254에서 0으로 초기화됨 = **모터 전원이 순간 끊겼다 돌아옴**. 의심 지점: 리더 보드의 DC 잭/어댑터/전원선, 또는 보드→shoulder_pan 첫 3핀 케이블(여기가 빠지면 뒤쪽 모터 전원도 전부 끊김). 데스크톱에서는 재현 안 됨(9/20 텔레옵은 짧았음).
**검증법**: `DUPLO_LEADER=leader_left` 로 30분 연속 텔레옵 → 드롭 없으면 해소로 기록, 있으면 DC 잭·첫 3핀 케이블 점검.

### 6.2 결함 2 — 그리퍼 압착 과부하 (2026-09-27 원인 실측 → 로컬 패치 6 으로 해결, Stage 1 100 회 발동 0)

**증상.** 브릭을 쥔 뒤 리더 그리퍼를 계속 꽉 쥐면 팔로워 그리퍼가 브릭에 막힌 채 닫힘 목표를 향해 계속 밀고, 약 2초 뒤 서보 과부하 보호가 걸려 그 뒤 모터의 모든 응답에 에러 플래그가 붙는다. 9/12 첫 양팔 텔레옵에서 양쪽 그리퍼 모두 발동(온도 43~46°C). 발동 후 정리는 §4의 `release_arms.py`.

**메커니즘 (코드 근거).** 그리퍼는 `use_degrees` 와 무관하게 0~100 % 단위다 (`so_follower.py` / `so_leader.py` 의 `RANGE_0_100`; 0 = 캘리브레이션 닫힘 위치, follower_right 는 raw 2035). 리더 0 % → 팔로워 목표 2035. 브릭이 raw ≈ 2275 (16 %) 에서 막으면 오차 240틱 × P 24 가 `configure()` 의 `Max_Torque_Limit` 500 (50 %) 에서 포화한다. `send_action` 은 `max_relative_target` 가 없으면 리더 값을 그대로 보낸다. 이전 문서의 "25 % 한계" 는 `Overload_Torque` 25 를 임계로 읽은 것인데, 이 레지스터가 발동 임계인지 발동 후 출력인지는 레포에 근거가 없어 **아직 모름**. `Present_Current` 의 단위(Feetech 자료상 6.5 mA/단위)도 미검증이라 아래 전류는 raw 로만 적는다.

**실측 (2026-09-27, `duplo/logs/teleop_20260927_142216.csv`, 60 Hz 30 s, 가드 없음).** 빈손 닫힘은 리더 0.4~1.0 % 에 팔로워 0.7~0.9 % (raw 2045~2048), 전류 0~1 → 하한 자체에는 문제 없음. 브릭을 쥔 두 구간(14.4 s, 26.9 s)에서 팔로워가 raw 2274~2277 (16.2~16.4 %) 에 정지한 채 리더 0~2 %, 전류 120~163 이 1.86 s / 1.93 s 유지된 뒤 한 프레임 안에 16~27 로 급락(위치·명령 불변). 급락은 보호 발동(9/12 읽은 `Protection_Time` 200 = 2 s)과 일치하지만 에러 플래그를 기록하지 않아 **발동 추정**. 연습 데이터셋 `duplo/stage0_practice` 5 에피소드에서는 "명령 < 2 % 인데 위치 > 8 %" 프레임이 에피소드당 0~3 개로, 녹화 중 압착은 없었다.

**완화 실험 (2026-09-27 저녁~밤, `tools/gripper_guard_trial.py`, CSV 는 `duplo/logs/gripper_guard_trial{1..4}.csv`).** 접촉(목표보다 닫힌 위치가 정체 + 전류 보조 조건)을 감지하면 목표를 접촉 위치 − 여유로 고정하는 실험 가드. trial1 설정(전류 60 / 오차 3 / 여유 1.0)은 2×2 5 회에서 완화를 보였지만 **trial2 에서 2×4 접촉(오차 2.67 %, 전류 26~36)을 놓쳐 2.0 s 뒤 과부하가 실제로 발동**했다 (플래그 확인, 모터는 `release_arms.py` 로 정상 복귀, 40°C). 위험의 본질은 전류가 아니라 **위치 오차의 지속**이고 경계는 오차 1.5~2.7 % 사이(정확한 값 아직 모름). trial4 설정(전류 15 / 오차 1.5 / 여유 0.8)으로 2×4 → 2×2 → 2×4 재파지 3 회 모두 판정, hold 중 오차 ≤ 1.4 %, 전류 중앙 6~8, 오검출 0. 상세는 [gripper-guard-trial.md](gripper-guard-trial.md).

**상태 (2026-09-27 밤).** trial4 기준값으로 접촉 보호를 팔로워 `send_action` 에 통합(로컬 패치 6, 리더 재매핑 제외), 녹화 action 을 실제 전송 목표로 저장(로컬 패치 7). `armconfig.GRIPPER_GUARD` 가 단일 출처이고 `teleop_command()`·`record_command()` 가 플래그를 붙인다. 통합 경로 실기 확인 완료: 게이트 텔레옵 경고 0, `stage0_baseline` 녹화에서 ep1·ep4 개입(hold 5.0 / 7.9 s, 위치 − 전송목표 ≤ 1.0 %). Stage 1 트라이얼 100 에피소드(38 분, 4 세션)에서 87 회 개입, hold 오차 ≤ 1.34 %, **과부하 발동 0, 에러 플래그 0** → "20 회 연속 무발동" 확인 항목 종료. 남은 관찰: 살짝 쥔 상태(전류 < 15)에서 오차 1.6~2.3 % 가 2~7 s 지속돼도 개입하지 않는 구간이 세션당 1~4 회 있었고 발동은 없었다. 전류 보조 기준을 낮출지는 Stage 2 전에 결정. 가드는 그리퍼 하나만 보호한다. 팔 관절의 하드스톱·물체 걸림 과부하는 그대로이고, 이미 발동한 뒤에는 `release_arms.py` 로 정리한다. 습관은 유지: **브릭을 쥔 뒤 리더를 끝까지 꽉 쥔 채 오래 버티지 않기** (가드는 실수를 흡수하는 안전망이고, 정책이 배우기에도 리더가 접촉 위치 근처에 머무는 쪽이 낫다).

### 6.3 결함 3 — 상태 패킷 유실 (2026-09-20, 패치로 흡수)

WSL2/usbipd 경유로 캘리브레이션 중 두 팔에서 각 1회 상태 패킷이 유실돼 `Failed to write ... no status packet`으로 중단됐다 (정상 상태에서는 14,400패킷 무실패). 원래 쓰기는 재시도 0회(읽기는 2회)라 한 번의 유실이 곧 중단이었다. 로컬 패치 2(모든 쓰기 최소 2회 재시도, `default_num_write_retries`)로 흡수. 네이티브 Ubuntu에서 5분 녹화 드롭 0으로 재검증한다.

### 6.4 오른쪽 팔로워 wrist_roll (ID 5) 폭주 (2026-09-12, 해결됨 · 관찰 중)

전원(12V+USB)을 뽑았다 다시 꽂은 뒤 정상. 이후 147~3997 전 범위를 150틱 단계로 왕복(400↔3800)해도 폭주 없음(최대 부하 3.6%, 38°C). 9/20 재캘리브레이션·텔레옵도 정상. 과부하/과열 후 서보 펌웨어 상태가 꼬였던 것으로 추정. **재발하면 즉시 Ctrl+C → 전원 재투입 → 그래도 반복되면 아래 교체 절차.**

당시 진단 기록 (참고):

- 증상: 토크를 켜면 목표 = 현재 위치여도 즉시 음(−) 방향으로 전속 폭주(속도 −900~−1050, 부하 50~95%), +20틱 명령에도 −27틱 이동. 위치 에러 부호와 반대로 구동(양의 피드백).
- 소프트웨어 원인 배제: Operating_Mode 0, Phase 12, 펌웨어 3.10 모두 다른 모터와 동일. Homing_Offset 0으로 둬도 폭주. 설정 레지스터 57개 전부가 같은 팔의 wrist_flex, 왼쪽 팔로워의 wrist_roll과 동일.
- 한 시간 전에는 정상 추종 → 하드스톱을 밀며 51°C까지 가열된 뒤 증상 시작. 손으로 확인(사용자): 기어 걸림/헛돎 없음, 혼 나사 정상, 내부 덜걱거림 없음.
- 검증 도구: `uv run python duplo/tools/motor_hold_step_test.py --port /dev/follower_right --id follower_right --motor wrist_roll` (목표와 40틱 이상 벌어지면 0.1초 내 토크 차단).

**교체 절차** (재발 시):

1. 팔로워 전원(12V)과 USB를 10초 이상 뽑았다 꽂고 `motor_hold_step_test.py`로 재확인. 펌웨어 상태 꼬임이면 이걸로 풀린다.
2. 새 모터: Feetech STS3215 **12V** (팔로워용, 기어비 1/345). 리더용 7.4V 모터는 12V 버스에 못 쓴다.
3. 새 모터는 기본 ID가 1이라 shoulder_pan과 충돌한다. **새 모터만 단독으로** 보드에 꽂고(나머지 체인 분리) 실행 → ID 5, 1 Mbps:

   ```bash
   uv run python -c "
   from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig
   r = SO101Follower(SO101FollowerConfig(port='/dev/follower_right', id='follower_right'))
   r.bus.setup_motor('wrist_roll'); print('done: wrist_roll -> id 5')"
   ```

   (`lerobot-setup-motors`도 있지만 모터 6개가 다 연결된 상태에서 실행하면 ID가 꼬일 수 있다. 기존 팔은 ID 1~6이 이미 설정돼 있으므로 새 모터 외에는 실행할 필요 없다.)

4. 체인 원상 복구 → `identify_arms.py`로 6개 모터 응답 확인 → 오른쪽 팔로워 재캘리브레이션(§2, 새 모터는 오프셋이 다름) → `motor_hold_step_test.py --motor wrist_roll`로 최종 확인.

## 7. 진단 도구 (`duplo/tools/`)

| 도구                      | 용도                                                                                                         |
| ------------------------- | ------------------------------------------------------------------------------------------------------------ |
| `identify_arms.py`        | 팔 4개 시리얼·전압·캘리브레이션·udev 링크 대조. 아직 없는 팔의 캘리브레이션 명령을 출력                      |
| `release_arms.py`         | 팔로워 토크 강제 해제 + 모터 상태표 + 에러 플래그 클리어                                                     |
| `teleop_log.py`           | 베이스라인 쌍 텔레옵 30초 기록 → 추종 오차·리더 튐·역방향·stall 통계. CSV는 `duplo/logs/`. 카메라 없음 60 Hz |
| `motor_hold_step_test.py` | 모터 1개 위치 제어 검증 (유지 → ±20틱). 폭주 시 즉시 토크 차단                                               |
| `camera_test.py`          | 카메라 fps·드롭·프레임 간격 측정. 2대 동시 가능                                                              |
| `teleop_practice.py`      | 연습 텔레옵 + 브라우저 MJPEG 미리보기 (localhost:8081). `--pairs right left`로 양쪽 동시                     |
| `motor_latency_bench.py`  | 읽기만으로 모터 통신 지연 분포 측정 (토크 안 켬). 네이티브 기준값 p99 1.5 ms                                 |
| `camera_tune.py`          | 스트리밍 중 노출·WB 스윕 → `CAMERA_CONTROLS` 제안값. 조명 바뀌었을 때만                                      |
| `camera_align.py`         | top 카메라 자리·판 밝기를 학습 데이터셋 기준과 비교 (`check`·`live`·`replay`). 세션 시작 전                  |
| `rerun_viewer_check.py`   | rerun 뷰어가 raw / JPEG 를 소화하는지 30 s 씩 판정                                                           |
| `gripper_guard_trial.py`  | 그리퍼 접촉 가드 실험: `--replay CSV` (장치 없음) / `--teleop` (카메라 없는 실험 텔레옵). 결함 2 완화 실측용 |

## 8. 이력 (시간순)

- 2026-09-12 (맥, 0.4.0): 새 팔 2개 추가. 새 팔은 EEPROM 캘리브레이션을 JSON으로 덤프해 사용. 오른쪽 팔로워 wrist_roll 범위가 wrap을 걸쳐 기록돼 하드스톱 가열(51°C) → 재캘리브레이션(147~3997) → 검증 중 wrist_roll 폭주(§6.4) → 전원 재투입 후 정상. 19:45 카메라 포함 양팔 텔레옵 첫 성공(31 Hz) → 77초 뒤 왼쪽 리더 전원 순단(§6.1). `disconnect()` 토크 해제 패치, P 게인 측정.
- 2026-09-20 (데스크톱, WSL2, 0.6.1): USB 시리얼로 팔 4개 식별 → udev 링크. 4개 전부 재캘리브레이션(0.6.x 규약, wrist_roll full-turn). 캘리브레이션 중 상태 패킷 유실 2회 → 쓰기 재시도 패치(§6.3). 오른쪽 쌍 텔레옵 검증(온도 35~39°C). 베이스라인 쌍을 같은 쪽(오른쪽)으로 확정. 카메라 2대 시리얼 확인, MJPG 필수·노출 고정값 측정, WSL2 2대 동시 불가 확인. record→train→rollout 드라이런 통과. rerun 뷰어 없을 때 팔이 토크 켠 채 얼던 문제 → 로컬 패치 4.
- 2026-09-27 (네이티브 Ubuntu 26.04.1, 0.6.1): 팔 4개·카메라 2대 정상, 모터 지연 p99 1.5 ms, 텔레옵 60 Hz, 카메라 2대 30 fps, 연습 녹화 5 에피소드. 카메라 노출·WB 고정값 실측(패치 5), top 유닛 수동 WB 결함 확정(§5). rerun 뷰어 0.33.1 JPEG 디코드 멈춤 확정 → raw 만 사용. 결함 2 원인 실측 + 가드 실험 5 회 완화 확인(§6.2).

## 9. 맥 시절 (lerobot 0.4.0, 2026-09-12) 참고

지금 환경에서는 쓰지 않는다. 맥의 `~/Documents/lerobot`은 0.4.0 체크아웃으로 남아 있고 그 스냅샷은 `archive/mac-0.4.0` 브랜치, 당시 캘리브레이션은 [../archive/mac-0.4.0-calibration/](../archive/mac-0.4.0-calibration/)에 있다 (0.5.0에서 규약이 바뀌어 **불러다 쓰면 관절이 조용히 잘못 매핑된다**).

| 팔            | 맥 포트                        | 0.4.0 id               | 0.4.0 캘리브레이션 폴더       |
| ------------- | ------------------------------ | ---------------------- | ----------------------------- |
| 오른쪽 팔로워 | `/dev/tty.usbmodem5B141151751` | `my_bi_follower_right` | `robots/so100_follower/`      |
| 오른쪽 리더   | `/dev/tty.usbmodem5B141152091` | `my_bi_leader_right`   | `teleoperators/so100_leader/` |
| 왼쪽 팔로워   | `/dev/tty.usbmodem5B140318251` | `my_bi_follower_left`  | `robots/so100_follower/`      |
| 왼쪽 리더     | `/dev/tty.usbmodem5B141151681` | `my_bi_leader_left`    | `teleoperators/so100_leader/` |

- 맥의 `usbmodem` 이름은 USB 허브 슬롯에 따라 정해졌다 (시리얼 + 슬롯 숫자). 지금은 시리얼 기반 udev 링크로 대체.
- 양팔 타입은 `bi_so100_follower`/`bi_so100_leader`였고, 0.6.1에서는 `bi_so_follower` (Stage 8까지 안 씀).
- 카메라는 로지텍 C270(모든 해상도 30 fps 상한)과 맥북 내장 카메라였다. 로봇 카메라는 JYU2C 2개로 교체.
- 맥 시절 로컬 패치(disconnect, P 게인 코드 패치)는 이 레포에 커밋되어 있거나(패치 1) 설정 필드로 대체됐다(P 게인). `_private_notes/local-patches.patch`는 더 이상 필요 없다.
