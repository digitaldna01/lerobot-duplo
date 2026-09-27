# 데스크톱 셋업 (clone → 바로 작업)

이 레포는 **lerobot v0.6.1 + 로컬 패치 7개 + `duplo/` 프로젝트 폴더**다. 계획서 C3이 지정한 대로 최신 버전으로 시작한다.

## 안 따라오는 것 두 가지

1. **`.venv`** — macOS arm64 바이너리라 리눅스에서 못 쓴다. 아래 2번에서 새로 만든다.
2. **캘리브레이션** — lerobot 0.5.0에서 규약이 바뀌었고 저장 폴더 이름도 달라졌다. 맥에서 쓰던 파일은 `duplo/archive/mac-0.4.0-calibration/`에 참고용으로만 두었다. **불러다 쓰지 말고 4번에서 새로 잡는다.**

나머지(소스, 패치, 스크립트, 문서)는 전부 그대로 들어 있다.

## 1. 클론

```bash
git clone <this repo> ~/duplo && cd ~/duplo
```

## 2. 가상환경 (uv, Python 3.12)

lerobot 0.6.1은 `requires-python = ">=3.12"`다. 맥에서 쓰던 3.10으로는 설치되지 않는다. 패키지 관리는 `uv`로 한다 — Ubuntu 24.04는 시스템 파이썬이 3.12.3이라 uv가 그대로 쓰고(2026-09-20 확인), 20.04처럼 apt에 3.12가 없으면 uv가 직접 받아온다. 어느 쪽이든 apt/conda가 필요 없고 sudo도 안 쓴다. `uv.lock`이 리눅스에서 torch를 `cu128` 인덱스로 고정하고 있어 CUDA 빌드가 바로 설치된다 (드라이버 ≥ 570 필요; 2026-09-20 기준 591.86).

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh && export PATH="$HOME/.local/bin:$PATH"   # ~/.bashrc 에도 추가
uv python pin 3.12          # .python-version 은 gitignore 라 클론마다 한 번. 안 하면 시스템의 다른 파이썬을 집을 수 있다
uv sync --locked --extra feetech --extra test --extra dev --extra dataset --extra viz --extra training   # dataset = 녹화·재생, viz = rerun, training = accelerate 등

uv run python -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
```

이후 모든 명령은 `uv run <명령>` 으로 실행한다 (`lerobot-calibrate`, `lerobot-teleoperate`, `python duplo/tools/...`). `source .venv/bin/activate` 도 된다. 위 두 출력을 Stage 0 인벤토리에 그대로 붙여 넣는다.

설치 직후 **커밋 해시까지 고정**한다. 계획서 Stage 0이 요구하는 락파일이다.

```bash
{ echo "# desktop lock — $(date -I) — uv $(uv --version | cut -d' ' -f2), $(uv run python --version)"; uv pip freeze; echo "# git HEAD"; git rev-parse HEAD; } > duplo/notes/desktop-lock.txt
```

### 패치 확인

로컬 패치 일곱 개가 적용되어 있어야 한다 (3~7번은 §5 참고).

1. 종료 시 토크 해제: 한 모터가 에러 플래그를 달고 있어도 나머지 모터의 토크를 계속 끈다.
2. 쓰기 재시도: 모든 쓰기에 최소 2회 재시도(`default_num_write_retries`). 상태 패킷 하나가 유실되면(usbipd 경유에서 캘리브레이션 중 2회 관찰) 재시도 0회인 쓰기 경로가 그대로 중단되던 문제.

```bash
grep -c "could not disable torque" src/lerobot/motors/motors_bus.py     # 1 이어야 함
grep -c "default_num_write_retries" src/lerobot/motors/motors_bus.py    # 5 이어야 함
grep -c "_RerunLogWorker" src/lerobot/utils/rerun_visualization.py       # 3 이어야 함 (패치 4)
grep -c "_apply_v4l2_controls" src/lerobot/cameras/opencv/camera_opencv.py # 2 이어야 함 (패치 5)
grep -c "gripper_guard" src/lerobot/robots/so_follower/so_follower.py        # 9 이어야 함 (패치 6)
grep -c "TELEOP_ACTION" src/lerobot/scripts/lerobot_record.py                # 4 이어야 함 (패치 7)
uv run pytest tests/motors tests/utils/test_rerun_visualization.py tests/cameras/test_opencv.py tests/robots/test_so_follower_gripper_guard.py tests/test_control_robot.py -q   # 회귀 테스트 포함 (161 passed, 4 skipped)
```

## 3. 시리얼 / 카메라 경로 고정 (계획서 C15)

리눅스에서 팔은 `/dev/ttyACM*`, 카메라는 `/dev/video*`로 잡히고 **재부팅과 재연결마다 번호가 바뀐다.** 고정 이름을 만들어야 Stage 0 종료 게이트(체크리스트만 보고 15분 안에 텔레옵)가 성립한다.

```bash
udevadm info -a -n /dev/ttyACM0 | grep -m1 -E 'ATTRS\{serial\}|ATTRS\{idVendor\}'
v4l2-ctl --list-devices
```

규칙 파일은 레포에 있다: [notes/99-duplo.rules](notes/99-duplo.rules). 팔 4개의 CH343 시리얼이 들어 있고, 출처는 [tools/armconfig.py](tools/armconfig.py)의 `ARMS` 표다.

```bash
sudo cp duplo/notes/99-duplo.rules /etc/udev/rules.d/99-duplo.rules
sudo udevadm control --reload-rules && sudo udevadm trigger
ls -l /dev/leader_* /dev/follower_*
sudo usermod -aG dialout,video $USER      # 재로그인 필요
```

```
/dev/leader_right   -> 오른쪽 리더   (5B14115209)  ┐ 베이스라인 쌍
/dev/follower_right -> 오른쪽 팔로워 (5B14115175)  ┘
/dev/leader_left    -> 왼쪽 리더     (5B14115168)
/dev/follower_left  -> 왼쪽 팔로워   (5B14031825)
```

카메라 줄은 카메라를 붙인 뒤 시리얼을 채운다(`v4l2-ctl --list-devices`, `udevadm info -a -n /dev/video0 | grep serial`).

```bash
uv run python duplo/tools/identify_arms.py       # USB 시리얼로 4개 팔을 식별하고 전압(리더 7.4V / 팔로워 12V)으로 교차 검증
```

### WSL2 (Windows 위 우분투)인 경우

USB 장치는 Windows에서 **usbipd-win**으로 넘겨줘야 보인다. 리눅스 네이티브면 이 절은 건너뛴다.

1. Windows 관리자 PowerShell, 팔마다 한 번: `usbipd list` → `usbipd bind --busid <id>` (CH343 = `1a86:55d3`)
2. WSL 부팅/재연결마다: `duplo/tools/wsl_attach_arms.sh` (공유된 CH343을 전부 attach)
3. 최초 1회 (배포판별로 다름):
   - **Ubuntu-24.04 배포판**: systemd가 기본으로 켜져 있어 udevd가 이미 돈다. 위 §3의 udev 규칙만 넣으면 링크와 `dialout` 권한이 자동으로 잡히고, `cdc_acm`/`uvcvideo`도 udev가 장치 attach 때 자동 로드한다 (`/etc/modules-load.d/duplo.conf`에 `cdc_acm`, `uvcvideo`를 넣어 두면 보험). 대신 **Windows 실행 파일 interop이 깨져 있을 수 있다** — `cmd.exe`가 `Exec format error`면 부팅 시 `systemd-binfmt`가 WSLInterop 항목을 지운 것이다 (2026-09-20 발생). `wsl_attach_arms.sh`가 `cmd.exe`를 쓰므로 먼저 고친다:
     `echo ':WSLInterop:M::MZ::/init:PF' | sudo tee /usr/lib/binfmt.d/WSLInterop.conf && sudo systemctl restart systemd-binfmt`, 확인은 `cmd.exe /c ver`.
   - **Ubuntu 20.04 배포판** (구): `/etc/wsl.conf`에 `[boot]\nsystemd=true`, `/etc/modules-load.d/duplo.conf`에 `cdc_acm` → `wsl --shutdown` 후 재시작. 재시작 전에 당장 쓰려면 `sudo modprobe cdc_acm && sudo /lib/systemd/systemd-udevd --daemon && sudo udevadm trigger`.
4. `sudo usermod -aG dialout,video $USER` 뒤 재로그인 전이라도 `sg dialout -c "uv run python duplo/tools/identify_arms.py"`, `sg video -c "..."` 로 바로 쓸 수 있다.

**usbipd attach는 attach를 실행한 배포판에 묶인다.** 장치는 모든 WSL2 배포판에 보이지만, 그 배포판이 멈추면(`wsl --terminate`, 유휴 종료) 장치가 전부 detach된다 (2026-09-20: 20.04에서 attach한 상태로 20.04를 끄자 24.04에서 팔·카메라가 사라짐). attach는 항상 기본 배포판(24.04)에서 한다. 또 `/dev`(devtmpfs)는 배포판끼리 공유되므로, 다른 배포판의 udevd가 만든 `/dev/leader_*` 링크가 보일 수 있다 — 링크가 있어도 이 배포판에 규칙이 들어갔는지는 `ls /etc/udev/rules.d/`로 따로 확인한다.

WSL 커널 6.6.87에는 `cdc_acm`, `uvcvideo`(카메라) 모듈이 들어 있다. usbipd 경유 시리얼 통신 지연은 실측 0.5 ms/패킷으로 문제 없다.

**카메라 두 대는 WSL2에서 안 된다 (2026-09-20 실측, 20.04·24.04 공통 — 커널 한계라 배포판을 바꿔도 같다).** 한 대는 640x480 MJPEG 29.7fps로 안정적이지만, 두 번째 스트림을 여는 순간 둘 중 하나가 USB 리셋으로 떨어져 usbipd에서 detach된다. Windows 컨트롤러를 분리해도(bus 4 / bus 7), 352x288로 낮춰도, `uvcvideo quirks=0x80`을 줘도 동일. 원인은 WSL의 가상 USB 컨트롤러(`vhci_hcd: vhci_get_frame_number: Not yet implemented`)가 isochronous 스트림 스케줄링을 구현하지 않은 것이라 우리 쪽에서 고칠 수 없다. 측정 도구는 [tools/camera_test.py](tools/camera_test.py). 단독 카메라는 24.04에서도 640x480 MJPG 기준 실행마다 26~33 fps로 편차가 있으니(같은 설정으로 25.9와 33.0이 모두 나옴), 녹화 전에 한 번 재고 `Record loop slower` 경고가 잦으면 다시 잰다. 탑뷰+손목 두 카메라가 필요한 Stage 1부터는 네이티브 리눅스가 필요하다.

## 4. 캘리브레이션 (새로)

**팔 4개를 전부 잡는다.** 캘리브레이션은 팔마다 독립(홈 오프셋 + 범위를 그 팔의 파일에 저장)이라 리더-팔로워를 쌍으로 맞추는 게 아니고, 어떤 리더든 어떤 팔로워든 조합할 수 있다. Stage 0~7의 베이스라인 쌍은 **오른쪽 리더 + 오른쪽 팔로워**다(2026-09-20 결정. 오른쪽 팔로워의 9/12 wrist_roll 이력은 재캘리브레이션·점검으로 정상 확인. 왼쪽 리더는 전원 단절 원인 미확인이라 보류. 이력은 [notes/hardware-notes.md](notes/hardware-notes.md)). 나머지 둘은 예비이자 Stage 8 양팔용.

```bash
uv run lerobot-calibrate --teleop.type=so101_leader  --teleop.port=/dev/leader_right  --teleop.id=leader_right
uv run lerobot-calibrate --robot.type=so101_follower --robot.port=/dev/follower_left  --robot.id=follower_left
uv run lerobot-calibrate --teleop.type=so101_leader  --teleop.port=/dev/leader_left   --teleop.id=leader_left
uv run lerobot-calibrate --robot.type=so101_follower --robot.port=/dev/follower_right --robot.id=follower_right
```

`identify_arms.py`가 아직 없는 팔의 명령을 그대로 출력해 준다. 저장 위치는 0.6.x 기준으로 아래와 같다. 0.4.x의 `so100_follower` / `so100_leader`가 아니다.

```
~/.cache/huggingface/lerobot/calibration/robots/so_follower/follower_{left,right}.json
~/.cache/huggingface/lerobot/calibration/teleoperators/so_leader/leader_{left,right}.json
```

끝나면 Stage 0 산출물로 레포에 넣는다.

```bash
mkdir -p duplo/calibration
cp -r ~/.cache/huggingface/lerobot/calibration/* duplo/calibration/
```

캘리브레이션 요령: "middle position" 프롬프트에서 손목 회전을 회전 범위의 **정중앙**에 두고, 리더와 팔로워를 같은 자세로 맞춘다. 범위 기록 단계에서는 케이블 스톱까지만 부드럽게 돌리고 억지로 넘기지 않는다. 맥에서 이걸 놓쳐서 손목 범위가 엔코더 wrap을 걸쳐 기록됐고, 결국 모터가 하드스톱을 밀며 51°C까지 가열된 적이 있다. 0.6.x는 wrist_roll을 full-turn 관절로 보고 범위를 기록하지 않고 0~4095로 고정하므로(`so_follower.py` `full_turn_motor`), wrist_roll에서 캘리브레이션이 정하는 건 middle position의 홈 오프셋뿐이다. 정중앙에서 300틱 이상 어긋나면 가동 범위 한쪽 끝이 wrap을 넘어 튀므로 재캘리브레이션한다.

`Failed to write ... There is no status packet!`로 중단되면 응답 패킷 하나가 유실된 것이다(2026-09-20 두 팔에서 각 1회; 정상 상태에서 14,400패킷 무실패). 쓰기 재시도 패치(2번 항목)가 이걸 흡수하므로 패치가 적용됐는지 확인하고 다시 실행한다.

## 5. 검증

```bash
uv run python duplo/tools/identify_arms.py      # 4개 팔: 시리얼·전압·캘리브레이션 파일·udev 링크를 모두 대조. 문제 있으면 종료 코드 1
```

출력 마지막의 베이스라인 텔레옵 명령을 그대로 실행한다. 형태는 이렇다.

```bash
uv run lerobot-teleoperate \
  --robot.type=so101_follower --robot.port=/dev/follower_right --robot.id=follower_right \
  --robot.position_p_coefficient=24 \
  --teleop.type=so101_leader --teleop.port=/dev/leader_right --teleop.id=leader_right
```

베이스라인 쌍을 바꾸려면 [tools/armconfig.py](tools/armconfig.py)의 `BASELINE_LEADER` / `BASELINE_FOLLOWER`(또는 환경변수 `DUPLO_LEADER=leader_left` 식)만 고치면 모든 툴에 반영된다.

카메라까지 붙이려면 `--robot.cameras='{"top": {"type": "opencv", "index_or_path": "/dev/cam_top", "width": 640, "height": 480, "fps": 30, "fourcc": "MJPG"}}' --display_data=true`를 더한다 (`python -c "import sys; sys.path.insert(0,'duplo/tools'); import armconfig; print(armconfig.teleop_command('top'))"` 가 전체 명령을 출력한다). **`fourcc: MJPG` 는 필수** — 기본값(YUYV)으로는 JYU2C 모듈이 프레임을 내놓지 않아 1초 warmup 에서 타임아웃 난다. 카메라를 붙이면 루프가 카메라 fps(30Hz)에 묶인다. 연습만 할 때는 카메라를 빼면 50Hz 이상으로 돈다.

**WSL2 의 rerun 뷰어는 CPU 렌더링으로만 뜬다 (2026-09-20 Ubuntu-24.04 실측).** WSL 에는 NVIDIA 가 CUDA·nvidia-smi·NVENC 만 넣어주고 Vulkan/OpenGL 드라이버는 넣어주지 않는다 (드라이버 버전 문제가 아님). 그래픽 GPU 가속은 Mesa 의 D3D12 위 OpenGL(`GALLIUM_DRIVER=d3d12`, 렌더러 `D3D12 (NVIDIA GeForce RTX 3080)`)뿐이고 Vulkan 은 CPU 구현(lavapipe)만 있다. rerun 은 wgpu 로 Vulkan 을 먼저 고르므로 24.04 에서는 **lavapipe 로 뷰어가 뜬다** — Wayland 창, 카메라 1대 스트리밍 시 코어 1개 90%, 470 MB. GL 백엔드로 GPU 를 잡아도 wgpu 가 `Adapter does not support drawing to texture format R32Float` 로 종료한다 (`WGPU_BACKEND=gl` 이 소용없던 이유). 20.04 는 Mesa 가 오래돼 이 Vulkan CPU 경로가 없거나 부족해 GL 로 떨어지면서 같은 R32Float 에러로 뷰어가 아예 안 떴다(추정. 20.04 는 은퇴해서 재현 불가).

패치 4 이전에는 뷰어가 없으면 rerun SDK 의 내부 채널이 약 5초 만에 차서 `rr.log()` 가 제어 루프 안에서 영원히 블로킹됐고, 그 결과 **팔로워가 토크 켠 채 얼고 Ctrl+C 도 안 먹었다** (2026-09-20 실제 발생, 같은 날 하드웨어 없이 재현 확인). 패치 4 (`rerun_visualization.py`, 아래 참고) 이후에는 얼지 않는다 — 루프는 계속 돌고 3초 뒤 `Rerun viewer is not consuming data` 경고 한 줄이 뜨며 화면 프레임만 버려진다. 그래도 팔로워 12V 를 뽑는 비상정지 절차는 그대로 둔다. 24.04 에서 `--display_data=true` 는 써도 되지만 뷰어가 코어 하나를 차지하므로, 녹화 때는 끄거나 대안을 쓴다: `duplo/tools/teleop_practice.py` (브라우저 MJPEG 미리보기), 또는 웹 뷰어 `uv run rerun --serve-web --port 9876 --web-viewer-port 9090 &` 를 먼저 띄우고 `--display_data=true --display_ip=127.0.0.1 --display_port=9876` 로 연결 (브라우저 http://localhost:9090). 세션 로그의 "뷰어 켜면 녹화 루프 17Hz" 는 20.04 조건이라 24.04 에서 다시 재야 한다.

**녹화 시 노출·화이트밸런스 고정.** 카메라 자동 노출은 팔이 들어올 때마다 밝기를 바꾸고, 어두우면 노출을 40 ms 까지 늘려 **fps 가 24~25 로 떨어진다** (2026-09-23 실측: 자동 = 40~44 ms 간격, 수동 12 ms = 32 ms 간격). `armconfig.CAMERA_CONTROLS` (카메라별: top 노출 250 / 자동 WB, wrist 노출 200 / 수동 WB 4550, 60 Hz; 2026-09-27 조명 기준) 는 `cameras_json()` 이 `v4l2_controls` 로 카메라 JSON 에 넣고, 로컬 패치 5 가 첫 프레임 직후에 카메라에 보낸다 — **열기 전에 v4l2-ctl 로 걸면 이 모듈은 스트림 시작 때 자동 노출로 되돌아가므로 소용없다** (드라이버는 '수동/120' 이라고 답하지만 센서는 자동으로 돈다). 조명을 바꿨으면 `uv run python duplo/tools/camera_tune.py top wrist` 로 값을 다시 잡아 `CAMERA_CONTROLS` 에 옮긴다. top 유닛은 수동 WB 가 열 때마다 밀리는 고장이라 자동 WB 로 둔다 (hardware-notes "카메라" 참고; 미리보기에서 청록/자주색이면 그 증상). 카메라를 뺐다 꽂으면 초기화된다. **조명을 바꾸면 값을 다시 잡아야 한다** — 2026-09-20 조명이 바뀐 뒤 고정 노출로 20 에피소드가 전부 하얗게 날아간 적 있음. 조명(위치·밝기·색온도)은 캘리브레이션 이후 고정.

**녹화 옵션 주의 (0.6.1).** `--dataset.video_encoding_batch_size` 를 1 보다 크게 주면 Esc 나 종료 시 `_meta.episodes` 가 None 이라 죽는다(에피소드 메타를 메모리에 모아 두는데 배치 인코더는 디스크에 있다고 가정). 기본값 1 을 쓰고, 인코더가 루프를 느리게 하면 `--dataset.encoder_threads=2`. `--dataset.no_stamp=true` 로 이름에 타임스탬프가 붙지 않게 한다. 같은 이름 폴더가 있으면 `FileExistsError` — 이어 녹화는 `--resume=true`, 새로 하려면 `rm -rf ~/.cache/huggingface/lerobot/<repo_id>`. **`--resume=true` 는 `--dataset.root` 가 없으면 거부된다** (0.6.1 `resume()`; 2026-09-27 발생). `armconfig.record_command()` 는 항상 root(기본 캐시 경로와 동일)를 붙이므로 그 명령에 `--resume=true` 만 덧붙이면 된다. `num_episodes` 는 세션당 추가분이다. 정책 실행·평가 녹화는 `lerobot-record` 가 아니라 **`lerobot-rollout --strategy.type=episodic --policy.path=...`** 이고 데이터셋 이름은 `rollout_` 로 시작해야 한다. 정식 녹화 명령은 `python -c "import sys; sys.path.insert(0,'duplo/tools'); import armconfig; print(armconfig.record_command('duplo/<이름>'))"` 가 출력한다 (그리퍼 가드 + `save_teleop_action` 포함, 패치 6·7 참고).

**로컬 패치 3 (`lerobot_record.py`)**: "Record loop is running slower" 경고를 3초에 한 줄로 제한. 원래는 느린 루프마다 찍혀서 에피소드/리셋 안내가 안 보였다. 2026-09-27 추가: 리셋 구간의 `record_loop` 호출이 `display_compressed_images` 를 빠뜨리던 것을 고침 (옵션이 켜져 있으면 리셋 구간만 원본으로 가던 불일치).

**`--display_compressed_images=true` 는 쓰지 않는다 (2026-09-27 확정, rerun-sdk 0.33.1).** rerun 뷰어 0.32 이상은 SDK 가 보낸 JPEG(`rr.Image.compress()`)를 디코드하는 rayon 스레드가 100% 로 돌며 멈춘다 — 메인 스레드가 렌더링을 안 해 GNOME "응답 없음" 창이 뜨고, SDK 버퍼가 차면 `Sender has been blocked` 경고가 나온다. 이미지 내용·카메라 수·Wayland/X11·리셋 구간·음성·키 입력 전부 무관하고, 같은 데이터를 뷰어 0.31.1 로 받으면 정상. 원본(raw)은 정상(테스트 90 s, 텔레옵 3 분; 1 GiB 넘으면 `Dropping the oldest log messages` 안내가 나오지만 무해). 진단 도구: `uv run python duplo/tools/rerun_viewer_check.py` (raw / jpeg 각각 30 s 돌려 뷰어 스레드 상태로 판정). rerun 을 0.31.x 로 내리면 JPEG 도 되지만 락파일을 바꿔야 하므로 보류. 뷰어가 멈춰도 패치 4 덕에 팔은 얼지 않는다.

**로컬 패치 5 (`camera_opencv.py`, `configuration_opencv.py`)**: `OpenCVCameraConfig.v4l2_controls` (dict) 를 받아 `connect()` 가 읽기 스레드의 첫 프레임을 확인한 뒤 `v4l2-ctl --set-ctrl=...` 로 컨트롤 하나씩 dict 순서대로 보낸다 (한 번에 보내면 카메라가 받는 순서가 정해지지 않아 자동 WB 를 끄기 전에 색온도가 적용되는 식으로 무시된다). 값이 list 면 순차 전송 (`{"white_balance_temperature": [4000, 4100]}`). JYU2C 는 스트림 시작 때 노출을 자동으로 되돌리므로 그 뒤에 보내야 센서에 적용된다. 리눅스 전용, v4l2-ctl 없거나 실패하면 경고만. 회귀 테스트: `tests/cameras/test_opencv.py` 의 "Local patch" 절.

**로컬 패치 6 (`so_follower/gripper_guard.py`, `config_so_follower.py`, `so_follower.py`) — 그리퍼 접촉 가드.** 팔로워 그리퍼가 브릭에 막힌 채 리더가 계속 닫으라고 하면 위치 오차 × P 게인만큼 밀다가 약 2 초 뒤 서보 과부하 보호가 걸린다 (2026-09-27 실측: 오차 2.7 % 가 2.0 s → 발동, 1.5 % 는 5.7 s 도 무사; hardware-notes §6.2). `SOFollowerConfig.gripper_guard` (기본 `enabled=False`, 업스트림 동작 불변) 를 켜면 `send_action` 이 매 호출 그리퍼의 `Present_Position`·`Present_Current` 를 읽고(단일 읽기 2 회, 약 2.4 ms), "목표보다 `min_error` 1.5 % 이상 덜 닫힌 위치가 `contact_seconds` 0.15 s 동안 `stall_tolerance` 0.5 % 이내로 정체 + 전류 ≥ `contact_current` 15" 를 접촉으로 판정한 뒤 목표를 접촉 위치 − `hold_margin` 0.8 % 아래로 내리지 않는다. 리더가 접촉 위치 위로 열리면 즉시 해제. 다른 관절은 손대지 않고, 그리퍼를 읽을 수 없으면(에러 플래그 등) 3 초에 한 번 경고만 내고 그 프레임은 그대로 통과시킨다. 값은 `armconfig.GRIPPER_GUARD` 한 곳에서 관리하고 `teleop_command()`·`record_command()`·`teleop_log.py`·`teleop_practice.py` 가 전부 이걸 쓴다. rollout 도 같은 `send_action` 을 타므로 정책 실행에도 적용된다. 회귀 테스트: `tests/robots/test_so_follower_gripper_guard.py`.

**로컬 패치 7 (`lerobot_record.py`, `configs/dataset.py`, `utils/constants.py`) — 녹화 action = 실제 전송 목표.** 업스트림은 주석과 달리 로봇이 바꾸기 전의 텔레옵 값을 `action` 으로 저장했다. 패치 7 은 `send_action()` 반환값(가드·`max_relative_target` 적용 후)을 저장한다. 데이터셋 action 의 의미가 "리더 위치" 에서 "팔로워에 보낸 목표" 로 바뀌므로 **패치 7 이전 데이터셋(`duplo/stage0_practice`)과 섞지 않는다.** `--dataset.save_teleop_action=true` 를 주면 텔레옵 원입력이 `teleop_action` 피처(action 과 같은 이름 목록)로 따로 남는다. 이름이 `observation`/`action` 으로 시작하지 않아 정책은 무시하고 진단에만 쓴다. `record_command()` 가 기본으로 붙인다. 회귀 테스트: `tests/test_control_robot.py` 의 patch 7 테스트 2 개.

**로컬 패치 4 (`rerun_visualization.py`, `lerobot_teleoperate.py`)**: rerun 로깅이 제어 루프를 절대 막지 못하게 함. `init_rerun` 이 백그라운드 스레드를 띄우고 `log_rerun_data` 는 최신 프레임 하나만 넘기고 즉시 반환한다(밀리면 이전 프레임 폐기). `shutdown_rerun` 은 SDK 의 최종 flush 를 3초 타임아웃으로 감싸고, 막혀 있으면 rerun 이 등록한 atexit flush 도 해제해 프로세스가 종료되게 한다. `lerobot-teleoperate` 의 종료 순서도 팔 토크 해제 → 시각화 종료로 바꿨다(원래는 반대라 flush 가 막히면 토크가 안 풀렸다). 회귀 테스트: `tests/utils/test_rerun_visualization.py` 의 "Local patch" 절. 동기 로깅으로 되돌리려면 `init_rerun(background=False)`.

## 6. Stage 0 종료 게이트

전원을 내렸다 켜고, 이 문서만 보고 텔레옵과 카메라 녹화까지 15분 안에 도달하면 통과다. 도달 시간과 막힌 지점을 기록해 이 문서를 고친다.

**2026-09-27 통과: 12 분** (장치 전원 사이클 17:32 → 팔 식별 1 분 → 텔레옵 + 카메라 2 대 17:35 → 녹화 5 에피소드 종료 17:44:15, 막힌 곳 없음). 기록은 [notes/native-ubuntu-checklist.md](notes/native-ubuntu-checklist.md) §3.4. 시작 절차 요약: 전원 on → `identify_arms.py` → `armconfig.teleop_command('top','wrist')` → `armconfig.record_command('duplo/<이름>')`.

---

## 0.4.0에서 바뀐 것 (맥에서 하던 것과 다른 점)

| 항목              | 맥 / 0.4.0                      | 데스크톱 / 0.6.1                                                  |
| ----------------- | ------------------------------- | ----------------------------------------------------------------- |
| Python            | 3.10                            | **3.12 이상**                                                     |
| 모듈 경로         | `lerobot.robots.so100_follower` | `lerobot.robots.so_follower` (클래스는 `SO101Follower` 별칭 유지) |
| 캘리브레이션 폴더 | `robots/so100_follower/`        | `robots/so_follower/`, `teleoperators/so_leader/`                 |
| 캘리브레이션 규약 | 구 규약                         | 0.5.0에서 변경 → **파일 재사용 불가**                             |
| `use_degrees`     | 기본 `False` (-100..100)        | **기본 `True` (도 단위)**                                         |
| P 게인            | 코드 패치 필요                  | 설정 필드 `position_p_coefficient` (기본 16, 우리는 24)           |
| 로봇 타입 이름    | `so101_follower`                | 동일                                                              |
| 종료 시 토크 해제 | 취약                            | **여전히 취약 → 패치 적용됨**                                     |
| 양팔 타입         | `bi_so100_follower`             | `bi_so_follower` (Stage 8까지는 안 씀)                            |

**`use_degrees`는 Stage 0에서 정하고 Stage 9까지 바꾸지 않는다.** 관측과 액션의 단위가 달라지므로, 중간에 바꾸면 그 전에 모은 데이터셋이 무효가 된다. 기본값 `True`를 그대로 쓰기를 권한다.

**P 게인 근거.** 오른쪽 팔로워에서 사인 궤적 스윕으로 측정한 결과, 16에서 24로 올리면 추종 RMS 오차가 절반이 되고 지연이 100 ms에서 60 ms로 줄며 정지 시 떨림은 40까지도 증가하지 않았다. 단 그 측정은 카메라 없는 52 Hz 조건이었다. 카메라를 붙여 30 Hz로 명령이 갱신되면 각 스텝이 더 또렷하게 느껴질 수 있으니, 부하 걸린 관절이 떨리면 16으로 되돌린다.

## 맥에 남겨둔 것

맥의 `~/Documents/lerobot`은 0.4.0 체크아웃으로 그대로 있다. 그 환경의 스냅샷은 이 레포의 `archive/mac-0.4.0` 브랜치에 있다.

```bash
git log --oneline archive/mac-0.4.0 -1
```

업스트림 커밋 이력은 포함되지 않았다. 필요하면 붙인다.

```bash
git remote add upstream https://github.com/huggingface/lerobot.git && git fetch upstream
```
