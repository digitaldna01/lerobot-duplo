# 양팔 SO-101 셋업 메모 (2026-09-12)

**프로젝트 목표와 로드맵:** 레고 설명서를 읽고 조립하는 로봇. 타당성 판정(정품 LEGO 불가, DUPLO 가능)과 단계별 계획은 `_private_notes/brick-builder-roadmap.html` 참고. 현재 단계: 0단계(파이프라인 완주). **2026-09-20: 사용자가 작성한 `Duplo_Robot_Project_Plan_v1.2.pdf`(레포 루트, 31p = v1.2 부록 8p + v1.1 문서 23p)가 상위 문서. v1.2 부록 원본 HTML은 `_private_notes/plan_v12_addendum_source.html`. RTX 3080 데스크톱 + lerobot 0.6.x로 이전 예정이라 이 README의 포트/캘리브레이션은 맥 기준으로만 유효.**

**2026-09-20: 프로젝트 작업은 https://github.com/digitaldna01/duplo-robot (로컬 ~/Documents/duplo-robot) 로 이전. 이 lerobot 체크아웃은 맥 전용 기록으로만 남는다.**

Claude가 매 세션 참고하는 파일. 포트나 id가 바뀌면 여기부터 고칠 것.
`_private_notes/`는 `.git/info/exclude`로 로컬에서만 git 무시 처리됨 (레포에 안 올라감).

## 포트 매핑

| 팔            | 출처                          | 포트                           | 전압 | 캘리브레이션 파일 (`~/.cache/huggingface/lerobot/calibration/`) |
| ------------- | ----------------------------- | ------------------------------ | ---- | --------------------------------------------------------------- |
| 오른쪽 팔로워 | 기존 팔 (구 id `my_follower`) | `/dev/tty.usbmodem5B141151751` | 12V  | `robots/so100_follower/my_bi_follower_right.json`               |
| 오른쪽 리더   | 기존 팔 (구 id `my_leader`)   | `/dev/tty.usbmodem5B141152091` | 7.4V | `teleoperators/so100_leader/my_bi_leader_right.json`            |
| 왼쪽 팔로워   | 새 팔                         | `/dev/tty.usbmodem5B140318251` | 12V  | `robots/so100_follower/my_bi_follower_left.json`                |
| 왼쪽 리더     | 새 팔                         | `/dev/tty.usbmodem5B141151681` | 7.4V | `teleoperators/so100_leader/my_bi_leader_left.json`             |

- macOS의 `usbmodem` 이름은 USB 허브 슬롯에 따라 정해짐. 꽂는 자리를 바꾸면 이름이 바뀔 수 있음.
- 리더는 7.4V 모터(약 7.7V로 읽힘), 팔로워는 12V 모터(약 12.2V) → 전압으로 리더/팔로워 구분 가능.
- 포트가 헷갈리면: `python outputs/bimanual/identify_arms.py` (모터 EEPROM을 위 JSON과 대조해서 어느 팔인지 출력, 4개 다 있으면 텔레옵 명령도 출력)

## lerobot 타입 / id

- 로봇: `--robot.type=bi_so100_follower --robot.id=my_bi_follower`
- 텔레옵: `--teleop.type=bi_so100_leader --teleop.id=my_bi_leader`
- SO-101 팔이지만 내장 `bi_so100_*` 타입을 그대로 씀 (런타임 동작 동일, 코드 수정 없음).
- 내부적으로 팔별 id는 `my_bi_follower_left/right`, `my_bi_leader_left/right`. 좌우를 바꾸려면 포트 인자와 JSON 파일 이름을 **둘 다** 맞바꿔야 함.

## 양팔 텔레옵 명령

```bash
source .venv/bin/activate
lerobot-teleoperate \
  --robot.type=bi_so100_follower \
  --robot.left_arm_port=/dev/tty.usbmodem5B140318251 \
  --robot.right_arm_port=/dev/tty.usbmodem5B141151751 \
  --robot.id=my_bi_follower \
  --teleop.type=bi_so100_leader \
  --teleop.left_arm_port=/dev/tty.usbmodem5B141151681 \
  --teleop.right_arm_port=/dev/tty.usbmodem5B141152091 \
  --teleop.id=my_bi_leader
```

- 멈출 때는 Ctrl+C (Ctrl+Z는 포트를 쥔 채 멈춰서 다음 실행이 막힘). 남은 프로세스 확인: `pgrep -fl lerobot-teleoperate`

### 안전 종료 / 비정상 종료 뒤 처리

Ctrl+C 뒤에 `RuntimeError: ... 'Torque_Enable' on id_=6 ... Overload error!` 같은 traceback이 뜨면 팔로워 일부(특히 두 번째 팔 전체)가 **토크를 쥔 채** 남는다. 그럴 땐 바로:

```bash
python outputs/bimanual/release_arms.py
```

팔로워 두 팔의 토크를 에러 플래그와 상관없이 끄고, 모터별 토크/온도/과부하 플래그를 표로 보여주며 플래그도 지운다.

**로컬 패치 (2026-09-12):** `src/lerobot/motors/motors_bus.py`의 `disconnect()`를 모터 하나씩 토크를 끄고 실패해도 경고만 남기고 계속 진행하도록 수정함(회귀 테스트 `tests/motors/test_feetech.py::test_disconnect_disables_torque_on_remaining_motors_despite_error`). 이제 Ctrl+C 종료 시 그리퍼 과부하 플래그가 있어도 두 팔 모두 토크가 풀리고 traceback 대신 WARNING 한 줄이 뜬다. 레포 파일을 직접 고친 것이라 `git pull`이나 lerobot 업그레이드 시 충돌/소실될 수 있음. 업스트림에 푸시할 권한이 없으므로 커밋하지 않고 작업 트리 수정으로 둠. 백업은 `_private_notes/local-patches.patch`. 사라졌으면 `git apply _private_notes/local-patches.patch`로 재적용(적용 여부는 `git diff --stat`). 테스트용 의존성 `mock-serial`, `pytest-timeout`도 venv에 추가 설치함.

**로컬 패치 2 (2026-09-12): 팔로워 P 게인.** `so100_follower.py`의 `configure()`에서 `P_Coefficient`를 16→24로 올림. 근거: 오른쪽 팔로워 사인 궤적 스윕에서 P=16→32로 갈수록 추종 RMS 오차가 절반(예: 팔꿈치 19→9틱), 지연 100→60ms로 줄고 정지 시 떨림은 P=40까지 0. 24는 안전한 중간값. **주의:** 이 테스트는 클린 사인 52Hz 기준이라, 카메라를 붙여 30Hz로 명령이 갱신되면 오히려 각 스텝이 더 또렷하게 느껴질 수 있음(P 높을수록 각 목표에 빨리 도달) → 부하 걸린 관절이 떨리면 16으로 되돌릴 것. `local-patches.patch`에 disconnect 패치와 함께 묶여 있음. 값은 매 연결 시 RAM에 다시 쓰이므로 코드가 곧 설정.

원인: 리더 그리퍼를 꽉 쥔 채 2초 이상 있으면 팔로워 그리퍼가 닫힘 한계에서 계속 밀다가 과부하 보호(lerobot이 그리퍼에 일부러 낮게 설정한 25% 한계)가 걸리고, 그 뒤 모터의 모든 응답 패킷에 에러 플래그가 붙는다. lerobot 0.4.0의 disconnect는 이 플래그를 실패로 보고 중간에 멈춘다(왼쪽 팔에서 실패하면 오른쪽 팔은 토크 해제를 시도조차 안 함). 예방: 리더 그리퍼를 끝까지 꽉 쥐고 오래 있지 말 것. 2026-09-12 첫 양팔 텔레옵에서 양쪽 그리퍼 모두 과부하 플래그가 떴었음(온도 43~46°C).

## 카메라 (2026-09-12 확인)

| OpenCV index | 장치                                                                                              | 용도       | 설정                                                                                                                                       |
| ------------ | ------------------------------------------------------------------------------------------------- | ---------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| 0            | USB 웹캠 (2026-09-12 저녁 교체: 로지텍 VID 046d/PID 0825 = C270으로 추정. 이전 JYU2C-2083은 분리) | `top`      | 640x480 @ 30fps. **이 카메라도 모든 해상도 최대 30fps** (최대 해상도 1280x960@30). 60 요청 시 lerobot이 `failed to set fps=60` 에러로 거부 |
| 1            | 맥북 내장 FaceTime HD                                                                             | 사용 안 함 | 640x480 요청 시 실측 23fps                                                                                                                 |

- **이 웹캠은 모든 해상도에서 최대 30fps** (ffmpeg@7 avfoundation 프로브로 확인: 352x288~1920x1080 전부 30fps, 그 이상 모드 없음). 텔레옵/녹화 루프는 카메라 프레임을 기다리므로 카메라를 붙이면 30Hz가 상한. 60Hz 제어를 원하면 720p60 또는 1080p60(MJPEG) 지원 웹캠이 필요하고, 그때는 `fps: 60` + `--fps=60`(텔레옵) / `--dataset.fps=60`(녹화)으로 사용. 지원 모드 확인 명령: `/opt/homebrew/opt/ffmpeg@7/bin/ffmpeg -f avfoundation -framerate 999 -i "0:none" -t 0.1 -f null -` (에러 메시지에 지원 모드가 나열됨).
- 시스템 `ffmpeg`(8.x) 바이너리는 x265 라이브러리 불일치로 실행이 안 됨(`brew reinstall ffmpeg`로 고칠 수 있음). lerobot은 PyAV 내장 ffmpeg과 ffmpeg@7 라이브러리를 쓰므로 영향 없음.
- 인덱스는 연결 순서에 따라 바뀔 수 있음. 확인: `lerobot-find-cameras opencv --record-time-s 2` → `outputs/captured_images/opencv_N.png` 열어보기.
- macOS 카메라 권한: 터미널(또는 VS Code)이 카메라 권한을 받아야 함. 거부 상태면 `camera failed to properly initialize` 가 인덱스마다 뜨고 카메라가 하나도 안 잡힘 → 시스템 설정 > 개인정보 보호 및 보안 > 카메라에서 허용.
- 카메라 배치 팁: 팔로워 두 팔과 작업 공간이 다 들어오고, 리더암과 조작자는 프레임에 안 들어오게. 조작자가 보이면 정책이 사람 손을 보고 배울 수 있음.

양팔 텔레옵 + 카메라 + 시각화(rerun 창):

```bash
lerobot-teleoperate \
  --robot.type=bi_so100_follower \
  --robot.left_arm_port=/dev/tty.usbmodem5B140318251 \
  --robot.right_arm_port=/dev/tty.usbmodem5B141151751 \
  --robot.id=my_bi_follower \
  --robot.cameras='{"top": {"type": "opencv", "index_or_path": 0, "width": 640, "height": 480, "fps": 30}}' \
  --teleop.type=bi_so100_leader \
  --teleop.left_arm_port=/dev/tty.usbmodem5B141151681 \
  --teleop.right_arm_port=/dev/tty.usbmodem5B141152091 \
  --teleop.id=my_bi_leader \
  --display_data=true
```

카메라를 추가하면 `cameras` JSON에 항목을 더 넣으면 됨 (예: `"front": {"type": "opencv", "index_or_path": 2, ...}`).

## 동작이 불안정할 때 진단 도구

- `python outputs/bimanual/teleop_log.py --side right --seconds 30` : 한 쌍만 텔레옵하며 관절별 명령/위치를 기록하고 추종 오차, 리더 읽기 튐, 역방향 이동(reversal), 못 따라감(stall) 통계를 출력. CSV는 `outputs/bimanual/logs/`.
- lerobot 0.4.0 `lerobot-teleoperate`는 display_data 여부와 상관없이 매 루프 `robot.get_observation()`을 부르고, OpenCV 카메라의 `async_read`는 새 프레임이 올 때까지 기다리므로 **카메라를 붙이면 텔레옵 루프가 카메라 fps(30Hz)에 묶임**. 카메라 없이 돌리면 52~60Hz. 30Hz 명령 갱신은 움직임이 살짝 계단식으로 느껴질 수 있음(녹화 시에는 어차피 30fps라 동일 조건).
- 2026-09-12 정적 비교(제자리 유지 떨림, ±80틱 스텝 응답, 레지스터, 통신 지연): 오른쪽/왼쪽 팔로워 동일하게 정상. 팔꿈치는 중력 때문에 P=16에서 정상 상태 오차 약 3(정규화 단위)이 남는데 양쪽 동일.

## 팔 하나만 재캘리브레이션

`so101_*` 타입으로 손목 회전 범위까지 실측하되, 파일은 `bi_so100_*`가 읽는 폴더에 저장하도록 `calibration_dir`를 지정한다.

```bash
# 오른쪽 팔로워
lerobot-calibrate --robot.type=so101_follower --robot.port=/dev/tty.usbmodem5B141151751 \
  --robot.id=my_bi_follower_right \
  --robot.calibration_dir=$HOME/.cache/huggingface/lerobot/calibration/robots/so100_follower
# 오른쪽 리더
lerobot-calibrate --teleop.type=so101_leader --teleop.port=/dev/tty.usbmodem5B141152091 \
  --teleop.id=my_bi_leader_right \
  --teleop.calibration_dir=$HOME/.cache/huggingface/lerobot/calibration/teleoperators/so100_leader
```

왼쪽은 포트와 id의 `right`를 `left`로 바꾸면 됨.

캘리브레이션 요령: "middle position" 프롬프트에서 **손목 회전(wrist_roll)을 회전 범위의 정중앙**에 두고, 리더와 팔로워를 같은 자세로 맞출 것. 범위 기록 단계에서는 케이블 스톱까지만 부드럽게 돌리고 억지로 넘기지 말 것.

## 현재 이슈 (2026-09-12 저녁 기준)

**[해결됨, 관찰 중] 오른쪽 팔로워 wrist_roll 모터(ID 5) 폭주 → 전원 재투입 후 정상.**
전원(12V+USB)을 뽑았다 다시 꽂은 뒤 `motor_hold_step_test.py` 정상, 이어서 147~3997 전 범위를 150틱 단계로 왕복(400↔3800)시켜도 폭주 없음(최대 부하 3.6%, 38°C 유지). 과부하/과열 후 서보 펌웨어 상태가 꼬였던 것으로 추정. **재발하면 즉시 Ctrl+C → 전원 재투입 → 그래도 반복되면 아래 교체 절차.** 아래는 당시 진단 기록.

- 증상: 토크를 켜면 목표 = 현재 위치여도 즉시 음(-) 방향으로 전속 폭주(속도 -900~-1050, 부하 50~95%), +20틱 명령에도 -27틱 이동. 위치 에러 부호와 반대로 구동됨(양의 피드백).
- 소프트웨어 원인은 배제됨: Operating_Mode 0, Phase 12, 펌웨어 3.10 모두 다른 모터와 동일. Homing_Offset을 0으로 두고 테스트해도 동일하게 폭주. 같은 팔의 wrist_flex와 왼쪽 팔로워의 wrist_roll(같은 조건의 음수 오프셋)은 완벽히 정상.
- 한 시간 전(18:3x)에는 같은 모터가 정상 추종했음 → 하드스톱을 밀며 51°C까지 가열된 뒤 열화된 것으로 추정.
- 조치: Feetech STS3215 12V(팔로워용, 1/345 기어비) 모터로 교체. 교체 후 `python outputs/bimanual/motor_hold_step_test.py --port /dev/tty.usbmodem5B141151751 --id my_bi_follower_right --motor wrist_roll`로 검증(폭주 시 0.1초 내 토크 차단). 교체 후 오른쪽 팔로워 재캘리브레이션 필요(새 모터는 오프셋이 다름).
- 손으로 확인 결과(사용자): 기어 걸림/헛돎 없음, 혼 나사 정상, 내부 덜걱거림 없음.
- 설정 레지스터 57개 전부를 같은 팔의 wrist_flex, 왼쪽 팔의 wrist_roll과 비교 → 모두 동일. 설정 문제 아님.
- 증상이 같은 위치에서 시간에 따라 변함(18:3x 정상 → 18:5x 반전/폭주) → 진행성 전기 고장(엔코더 또는 드라이버)으로 판단.

### 교체 절차

1. 먼저 팔로워 전원(12V)과 USB를 10초 이상 뽑았다 다시 꽂고 `motor_hold_step_test.py`로 재확인 (펌웨어 상태 꼬임이면 이걸로 풀림. 안 풀리면 교체).
2. 새 모터: Feetech STS3215 **12V** (SO-101 팔로워용, 기어비 1/345). 리더용 7.4V 모터는 12V 버스에 못 씀.
3. 새 모터는 기본 ID가 1이라 shoulder_pan과 충돌함. **새 모터만 단독으로** 컨트롤러 보드에 꽂고(나머지 체인은 분리) 아래 실행 → ID 5, 1Mbps로 설정됨:
   ```bash
   source .venv/bin/activate
   python -c "
   from lerobot.robots.so101_follower import SO101Follower, SO101FollowerConfig
   r = SO101Follower(SO101FollowerConfig(port='/dev/tty.usbmodem5B141151751', id='my_bi_follower_right'))
   r.bus.setup_motor('wrist_roll'); print('done: wrist_roll -> id 5')"
   ```
4. 체인 원상 복구 → `identify_arms.py`로 6개 모터 응답 확인 → 오른쪽 팔로워 재캘리브레이션(위 명령) → `motor_hold_step_test.py --motor wrist_roll`로 최종 확인.

## 이력

- 2026-09-12: 새 팔 2개 추가. 새 팔은 EEPROM에 캘리브레이션이 이미 있어서 그걸 JSON으로 덤프해 사용(대화형 캘리브레이션 안 함). 기존 팔은 `my_follower`/`my_leader` JSON을 복사.
- 2026-09-12: 오른쪽 팔로워 wrist_roll 캘리브레이션 범위가 0~4094로 엔코더 wrap 지점을 걸쳐 기록됨 → 텔레옵 중 손목이 하드스톱에 걸려 안 돌고 모터 51°C까지 가열.
- 2026-09-12 18:49~18:50: 오른쪽 팔로워/리더 재캘리브레이션 완료. 새 wrist_roll 범위 147~3997(정상). 팔로워 파일은 `calibration_dir` 오타(`so100_followe`)로 엉뚱한 폴더에 저장됐던 것을 올바른 폴더로 옮김. 4개 팔 모두 EEPROM과 JSON 일치 확인.
- 2026-09-12: 15:35부터 Ctrl+Z로 멈춰 있던 `lerobot-setup-motors`(오른쪽 팔로워 포트 점유)를 종료함. 모터 ID는 이미 1~6으로 설정돼 있으므로 setup-motors는 실행할 필요 없음. 모터 6개가 다 연결된 상태에서 실행하면 ID가 꼬일 수 있으니 주의.
- 2026-09-12: 재캘리브레이션 후 검증 중 오른쪽 팔로워 wrist_roll 폭주 확인 → 위 "현재 이슈" 참고.
- 2026-09-12 19:45: 카메라 포함 양팔 텔레옵 첫 성공(루프 31Hz, 카메라 30fps에 묶임). 77초 뒤 **왼쪽 리더(5B141151681) 모터 6개가 한꺼번에 무응답** → 텔레옵 종료. 진단: USB 포트는 유지됐고(시스템 로그에 USB 이벤트 없음), 모터 RAM 레지스터(Acceleration)가 lerobot이 넣은 254에서 0으로 초기화됨 = **왼쪽 리더 모터 전원이 순간 끊겼다 돌아옴**. 의심 지점: 왼쪽 리더 보드의 DC 잭/어댑터/전원선, 또는 보드→shoulder_pan 첫 3핀 케이블(여기가 빠지면 뒤쪽 모터 전원도 전부 끊김). 패치된 disconnect 덕분에 나머지 팔은 정상 해제됨.
