# 데스크톱 셋업과 세션 절차 (네이티브 Ubuntu)

이 레포는 **lerobot v0.6.1 + 로컬 패치 7개 + `duplo/` 프로젝트 폴더**다. 대상 머신은 네이티브 Ubuntu 26.04.1 LTS (24.04 도 같은 절차) + NVIDIA 드라이버 ≥ 570. 2026-09-23 설치, 2026-09-27 Stage 0 게이트 통과(장치 전원 사이클 → 녹화까지 12 분).

- 처음 클론: §1 → §6 순서대로.
- 매 세션: §7 만 보면 된다.
- 패치 내용: [PATCHES.md](PATCHES.md). 현재 단계와 결정 사항: [STATUS.md](STATUS.md). 하드웨어 사실·결함 이력: [notes/hardware-notes.md](notes/hardware-notes.md).
- WSL2 시절 절차(usbipd, 듀얼부팅 준비, 전환 체크리스트)는 [archive/wsl2-to-native/](archive/wsl2-to-native/)에만 남겨 두었다. 지금은 쓰지 않는다.

## 1. OS 준비 (sudo, 한 번)

```bash
sudo apt install git git-lfs curl v4l-utils ffmpeg vulkan-tools mesa-utils
sudo usermod -aG dialout,video $USER          # 재로그인 필요
sudo timedatectl set-local-rtc 1 --adjust-system-clock   # 듀얼부팅: Windows 와 시계 어긋남 방지
nvidia-smi                                    # driver ≥ 570 (cu128). 없으면 sudo ubuntu-drivers install 후 재부팅
vulkaninfo --summary | grep -E "deviceName|driverName"   # NVIDIA 여야 rerun 뷰어가 GPU 로 그린다
```

## 2. 클론과 가상환경 (sudo 없음)

```bash
git clone https://github.com/digitaldna01/lerobot-duplo.git ~/projects/lerobot-duplo && cd ~/projects/lerobot-duplo
git lfs install && git lfs pull      # 테스트 아티팩트. 안 하면 tests/cameras 가 32 개 실패한다

curl -LsSf https://astral.sh/uv/install.sh | sh   # ~/.local/bin 이 PATH 에 있는지 확인
uv python pin 3.12                    # .python-version 은 gitignore. 26.04 시스템 파이썬은 3.14 라 uv 가 3.12 를 받아온다
uv sync --locked --extra feetech --extra test --extra dev --extra dataset --extra viz --extra training --extra xvla

uv run python -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
# 기대: 2.11.0+cu128 True NVIDIA GeForce RTX 3080
```

`uv.lock` 이 리눅스에서 torch 를 `cu128` 인덱스로 고정한다. 첫 `uv sync` 는 CUDA 라이브러리 때문에 수 GB 를 받는다 (터미널에서 직접 돌리면 진행률이 보인다). 이후 모든 명령은 `uv run <명령>` 또는 `source .venv/bin/activate`.

환경을 바꿨으면 락파일을 다시 남긴다 (계획서 Stage 0 산출물):

```bash
{ echo "# native lock — $(date -I) — uv $(uv --version | cut -d' ' -f2), $(uv run python --version), $(. /etc/os-release; echo $PRETTY_NAME), NVIDIA $(nvidia-smi --query-gpu=driver_version --format=csv,noheader)"; uv pip freeze; echo "# git HEAD"; git rev-parse HEAD; } > duplo/notes/native-lock.txt
```

## 3. 로컬 패치 확인

[PATCHES.md](PATCHES.md) "적용 확인" 의 grep 6줄과 회귀 테스트 (161 passed, 4 skipped).

## 4. 장치 경로 고정 (udev, 계획서 C15)

팔은 `/dev/ttyACM*`, 카메라는 `/dev/video*` 로 잡히고 재연결마다 번호가 바뀐다. 규칙 파일 [notes/99-duplo.rules](notes/99-duplo.rules) 가 USB 시리얼로 고정 링크를 만든다 (출처: [tools/armconfig.py](tools/armconfig.py) `ARMS`).

```bash
sudo cp duplo/notes/99-duplo.rules /etc/udev/rules.d/99-duplo.rules
sudo udevadm control --reload-rules
sudo udevadm trigger
ls -l /dev/leader_* /dev/follower_* /dev/cam_*      # 링크 6개
```

```
/dev/leader_right   -> 오른쪽 리더   (5B14115209)  ┐ 베이스라인 쌍
/dev/follower_right -> 오른쪽 팔로워 (5B14115175)  ┘
/dev/leader_left    -> 왼쪽 리더     (5B14115168)   보류 (전원 순단 이력)
/dev/follower_left  -> 왼쪽 팔로워   (5B14031825)   예비 / Stage 8 양팔
/dev/cam_top        -> JYU2C-2083-2602051           자동 WB (수동 WB 결함)
/dev/cam_wrist      -> JYU2C-2083-2602060           수동 WB 4550
```

**카메라 두 대는 메인보드 USB 포트에 직결한다.** 팔 4개와 같은 USB 2.0 허브에 물리면 두 번째 스트림이 `Not enough bandwidth` 로 거부된다 (2026-09-23). 팔은 링크로 식별하므로 어느 포트든 상관없다.

## 5. 캘리브레이션 (레포에서 복원)

캘리브레이션 4개는 레포 `duplo/calibration/` 과 모터 EEPROM 에 있다. 같은 팔이면 다시 잡지 않고 복사만 한다.

```bash
mkdir -p ~/.cache/huggingface/lerobot/calibration && cp -r duplo/calibration/* ~/.cache/huggingface/lerobot/calibration/
uv run python duplo/tools/identify_arms.py     # 팔 전원 켠 뒤. 시리얼·전압(리더 7.4V / 팔로워 12V)·캘리브레이션·링크 대조, 문제 있으면 종료 코드 1
```

다시 잡아야 할 때만 (팔 교체, wrist*roll 이 튐): `identify_arms.py` 가 출력하는 `lerobot-calibrate` 명령을 쓰고, 끝나면 `cp -r ~/.cache/huggingface/lerobot/calibration/* duplo/calibration/`로 레포에 다시 넣는다. 0.6.x 저장 위치는`robots/so_follower/`, `teleoperators/so_leader/`이다 (0.4.x 의`so100\*\*` 아님, 맥 시절 파일은 [archive/](archive/) — **불러다 쓰지 말 것**).

요령: "middle position" 에서 손목 회전을 회전 범위의 **정중앙**에 두고 리더·팔로워를 같은 자세로. 범위 기록 때 케이블 스톱까지만 부드럽게 돌린다. 0.6.x 는 wrist_roll 을 full-turn(0~4095)으로 보므로 정하는 건 홈 오프셋뿐이고, 정중앙에서 300 틱 이상 어긋나면 한쪽 끝이 wrap 을 넘어 튄다 → 재캘리브레이션. `Failed to write ... There is no status packet!` 이면 패치 2 가 적용됐는지 확인하고 다시 실행.

## 6. 카메라 설정 (조명을 바꿨을 때만)

노출·화이트밸런스는 `armconfig.CAMERA_CONTROLS` 에 카메라별로 고정돼 있다 (2026-09-27 조명 기준: top 노출 250 = 25 ms / 자동 WB, wrist 노출 200 = 20 ms / 수동 WB 4550, 60 Hz). `cameras_json()` 이 이 값을 `v4l2_controls` 로 넣고 패치 5 가 첫 프레임 직후에 카메라에 보낸다. **열기 전에 v4l2-ctl 로 걸면 소용없다** (JYU2C 가 스트림 시작 때 자동 노출로 되돌아가고, 어두우면 노출 40 ms → 24 fps).

조명(위치·밝기·색온도)이 바뀌었으면:

```bash
uv run python duplo/tools/camera_tune.py top wrist --out /tmp/camtune   # 제안값 + 전/후 JPG
uv run python duplo/tools/camera_tune.py wrist --repeat 4               # 새로 열 때마다 색이 재현되는지
```

제안값을 보고 `CAMERA_CONTROLS` 에 옮긴다. **조명·카메라 값을 바꾸면 이전 데이터셋과 섞지 않는다** (2026-09-20 조명이 바뀐 뒤 고정 노출로 20 에피소드가 하얗게 날아갔다). top 유닛은 수동 WB 가 열 때마다 밀리는 결함이 있어 자동 WB 로 둔다 (미리보기가 청록/자주색이면 그 증상, [notes/hardware-notes.md](notes/hardware-notes.md) §5). `fourcc: MJPG` 는 필수다 (이 모듈의 USB 패킷이 1020 B 라 YUYV 640×480@30 이 안 들어간다).

## 7. 세션 절차 (매번)

모든 명령은 `armconfig` 가 만든다. 값을 손으로 치지 않는다.

```bash
# 0) 팔·카메라 전원, 조명 켜기. 리더 그리퍼는 끝까지 꽉 쥐고 버티지 않는다 (가드가 있어도 습관)
uv run python duplo/tools/identify_arms.py                         # 1) 4개 OK

uv run python -c "import sys; sys.path.insert(0,'duplo/tools'); import armconfig as a; print(a.teleop_command('top','wrist'))"
#   2) 출력된 lerobot-teleoperate 명령으로 1~2 분 확인 (60 Hz, 'applied v4l2 controls' 두 줄)

uv run python -c "import sys; sys.path.insert(0,'duplo/tools'); import armconfig as a; print(a.record_command('duplo/<이름>', num_episodes=25))"
#   3) 녹화. 같은 데이터셋에 이어 붙일 땐 출력 명령 끝에 --resume=true
```

녹화 중 키: `→` 에피소드 저장 후 다음, `←` 버리고 다시, `Esc` 저장 후 종료. 실패 에피소드는 즉시 `←`. 성공하면 팔을 접힌 자세로 돌려 **약 2 초 가만히 둔 뒤** `→` (2026-10-03 부터. 정책이 "끝난 장면에서는 멈춘다"를 배우게 한다; 이전 시연은 끝 정지 평균 0.28 s 라 rollout 이 과제 뒤 계속 움직였다, STATUS.md 결정된 것). 손은 프레임 밖, 리셋 때 리더·팔로워 자세를 맞춘다. **50 에피소드마다 5 분 쉬고 온도 확인** (계획서 C16, `release_arms.py` 표).

학습과 정책 실행:

```bash
uv run python -c "import sys; sys.path.insert(0,'duplo/tools'); import armconfig as a; print(a.train_command('duplo/<데이터셋>', 'act_<이름>', steps=50000))"
#   학습은 팔을 안 움직인다. 백그라운드로 돌리고 duplo/outputs/train/<이름>.log 를 본다 (50k 스텝 ≈ 2 h, RTX 3080)
uv run python -c "import sys; sys.path.insert(0,'duplo/tools'); import armconfig as a; print(a.rollout_command('duplo/outputs/train/<이름>/checkpoints/last/pretrained_model', 'duplo/rollout_<이름>'))"
#   정책 실행은 lerobot-record 가 아니라 lerobot-rollout, 데이터셋 이름은 rollout_ 로 시작
#   rollout 직전: uv run python duplo/tools/start_pose_check.py  (종료 코드 1 이면 팔로워를 손으로 학습 시작 자세로 맞추고 다시)
```

## 8. 주의와 문제 해결

| 증상 / 상황                                                  | 원인과 조치                                                                                                                                                                                                                                                    |
| ------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 비상 상황                                                    | **팔로워 12V 를 뽑는다.** 그다음 Ctrl+C                                                                                                                                                                                                                        |
| 종료                                                         | 항상 **Ctrl+C**. Ctrl+Z 는 포트를 쥔 채 멈춰 다음 실행을 막는다 (`pgrep -fl lerobot`)                                                                                                                                                                          |
| 종료 후 팔로워가 토크를 쥐고 있음 / `Overload error`         | `uv run python duplo/tools/release_arms.py` (토크 해제 + 에러 플래그 클리어 + 온도표)                                                                                                                                                                          |
| rerun 뷰어 "응답 없음", `Sender has been blocked`            | `--display_compressed_images=true` 를 쓴 것. **쓰지 않는다** — rerun 0.32+ 뷰어가 JPEG 디코드에서 멈춘다 (0.33.1 확정, 0.31.1 정상). raw 로 쓰고 `Exceeded gRPC proxy server memory limit ... Dropping` 안내는 무시. 진단: `duplo/tools/rerun_viewer_check.py` |
| 뷰어가 이상하게 안 받음                                      | 9876 포트에 이전 뷰어가 남아 있음: `pkill -f rerun_cli/rerun`. 뷰어가 멈춰도 패치 4 덕에 팔은 얼지 않는다                                                                                                                                                      |
| `FileExistsError` (녹화 시작)                                | 같은 이름 데이터셋이 있음 (`--dataset.no_stamp=true`). 이어 녹화는 `--resume=true`, 새로 하려면 이름을 바꾼다. 지우기 전에 [STATUS.md](STATUS.md) 데이터셋 목록 확인                                                                                           |
| `--resume=true` 가 거부됨                                    | 0.6.1 `resume()` 은 `--dataset.root` 가 필요하다. `record_command()` 는 항상 붙인다                                                                                                                                                                            |
| 종료 시 `_meta.episodes` 가 None 으로 죽음                   | `--dataset.video_encoding_batch_size` > 1 을 준 것 (0.6.1 버그). 기본값 1. 인코딩이 느리면 `--dataset.encoder_threads=2`                                                                                                                                       |
| `Record loop slower than 30 Hz`                              | 카메라가 자동 노출로 돌고 있음(조명·패치 5 확인) 또는 CPU 부족. `camera_test.py /dev/cam_top,/dev/cam_wrist 640 480 30` 로 30.0 fps 인지 본다                                                                                                                  |
| 카메라 warmup 타임아웃                                       | `fourcc` 가 MJPG 가 아님, 또는 다른 프로세스가 카메라를 잡고 있음                                                                                                                                                                                              |
| 두 번째 카메라 프레임 0 / `Not enough bandwidth` (커널 로그) | 카메라가 팔과 같은 허브에 있음 → 메인보드 직결                                                                                                                                                                                                                 |
| 화면이 청록/자주색                                           | top 유닛을 수동 WB 로 연 것. `CAMERA_CONTROLS["top"]` 은 자동 WB 여야 한다                                                                                                                                                                                     |
| 그리퍼가 브릭을 쥔 채 2 초 뒤 힘이 빠짐                      | 서보 과부하 보호. 가드(패치 6)가 켜져 있는지 (`armconfig` 명령은 기본 포함), 발동했으면 `release_arms.py`                                                                                                                                                      |
| `uv` 명령 없음 (새 터미널)                                   | `source ~/.bashrc` (uv 가 `~/.local/bin` 에 있다)                                                                                                                                                                                                              |

## 9. 바꾸면 데이터가 무효가 되는 것

`use_degrees=True`, P 게인 24, 베이스라인 쌍(오른쪽), 카메라 역할·해상도(640×480@30)·노출/WB, 조명, 그리퍼 가드 값, 패치 7 의 action 의미. 바꿔야 하면 **데이터셋 경계에서만** 바꾸고 [STATUS.md](STATUS.md) "결정된 것" 에 날짜와 함께 적는다.

---

## 부록: lerobot 0.4.0(맥) 에서 바뀐 것

| 항목              | 맥 / 0.4.0                      | 데스크톱 / 0.6.1                                                  |
| ----------------- | ------------------------------- | ----------------------------------------------------------------- |
| Python            | 3.10                            | **3.12 이상**                                                     |
| 모듈 경로         | `lerobot.robots.so100_follower` | `lerobot.robots.so_follower` (클래스는 `SO101Follower` 별칭 유지) |
| 캘리브레이션 폴더 | `robots/so100_follower/`        | `robots/so_follower/`, `teleoperators/so_leader/`                 |
| 캘리브레이션 규약 | 구 규약                         | 0.5.0에서 변경 → **파일 재사용 불가**                             |
| `use_degrees`     | 기본 `False` (-100..100)        | **기본 `True` (도 단위)**                                         |
| P 게인            | 코드 패치 필요                  | 설정 필드 `position_p_coefficient` (기본 16, 우리는 24)           |
| 종료 시 토크 해제 | 취약                            | **여전히 취약 → 패치 1**                                          |
| 양팔 타입         | `bi_so100_follower`             | `bi_so_follower` (Stage 8까지는 안 씀)                            |

**P 게인 근거.** 오른쪽 팔로워 사인 궤적 스윕에서 16 → 24 로 올리면 추종 RMS 오차 절반, 지연 100 → 60 ms, 정지 시 떨림은 40 까지도 증가 없음 (카메라 없는 52 Hz). 네이티브 텔레옵(60 Hz)에서 정지 떨림 ≤ 0.2°. 부하 걸린 관절이 떨리면 16 으로 (`DUPLO_P_GAIN=16`).

맥의 `~/Documents/lerobot` 은 0.4.0 체크아웃으로 남아 있고 스냅샷은 `archive/mac-0.4.0` 브랜치에 있다.
