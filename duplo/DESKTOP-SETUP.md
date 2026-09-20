# 데스크톱 셋업 (clone → 바로 작업)

이 레포는 **lerobot v0.4.0 + 우리 패치 + `duplo/` 프로젝트 폴더**다. 클론하면 소스, 패치, 스크립트, 문서, 캘리브레이션이 전부 들어 있다.

## 하나만 안 따라온다: `.venv`

가상환경은 macOS arm64 바이너리(컴파일된 확장 333개, 1.3 GB)라 리눅스에서 못 쓴다. git에도 올리지 않았다. 아래 절차로 다시 만든다. 나머지는 전부 그대로다.

## 1. 클론

```bash
git clone <this repo> ~/duplo && cd ~/duplo
git switch duplo-baseline      # 패치와 duplo/ 가 있는 브랜치
```

## 2. 가상환경 (Python 3.10)

`pyproject.toml`이 `torch>=2.2.1,<2.8.0`을 요구하고, 이 레포는 3.10 기준으로 검증됐다.

```bash
sudo apt install python3.10 python3.10-venv     # 없으면
python3.10 -m venv .venv && source .venv/bin/activate

# torch는 CUDA 빌드로 먼저 설치한다 (기본 PyPI 버전은 CPU일 수 있음)
pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu126

pip install -e ".[feetech]" pytest
python -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

CUDA 버전이 다르면 `cu126` 대신 맞는 인덱스를 쓴다. 설치 후 `nvidia-smi`로 드라이버와 VRAM을 확인하고 그 출력을 Stage 0 인벤토리에 기록한다.

정확한 버전 고정이 필요하면 레포 루트의 `requirements-ubuntu.txt`(업스트림이 pip-compile로 만든 861줄 락파일, Python 3.10 기준)를 쓴다. `duplo/notes/mac-venv-freeze.txt`는 맥에서 실제로 동작하던 105개 패키지 목록이니 대조용으로만 본다. torch 계열은 플랫폼이 다르므로 그대로 쓰면 안 된다.

### torchcodec / ffmpeg

torchcodec 0.5는 ffmpeg 4~7만 지원한다. 맥에서는 시스템 ffmpeg이 8이라 `ffmpeg@7`을 따로 깔아 심볼릭 링크를 걸었다. 우분투 22.04의 apt ffmpeg은 4.4라 그대로 맞는다. 24.04는 6.1이라 역시 괜찮다. 확인:

```bash
ffmpeg -version | head -1
python -c "import torchcodec; print(torchcodec.__version__)"
```

## 3. 시리얼 / 카메라 경로 고정 (계획서 C15)

리눅스에서 팔은 `/dev/ttyACM*`, 카메라는 `/dev/video*`로 잡히고 **재부팅과 재연결마다 번호가 바뀐다.** 고정 이름을 만들어야 Stage 0 종료 게이트(체크리스트만 보고 15분 안에 텔레옵)가 성립한다.

```bash
# 각 장치의 고유값 확인
udevadm info -a -n /dev/ttyACM0 | grep -m1 -E 'ATTRS\{serial\}|KERNELS=='
v4l2-ctl --list-devices
```

`/etc/udev/rules.d/99-duplo.rules` 예시:

```
SUBSYSTEM=="tty", ATTRS{idVendor}=="1a86", ATTRS{serial}=="<리더 시리얼>",   SYMLINK+="duplo_leader"
SUBSYSTEM=="tty", ATTRS{idVendor}=="1a86", ATTRS{serial}=="<팔로워 시리얼>", SYMLINK+="duplo_follower"
SUBSYSTEM=="video4linux", ATTRS{serial}=="<카메라 시리얼>", ATTR{index}=="0", SYMLINK+="duplo_cam_top"
```

```bash
sudo udevadm control --reload-rules && sudo udevadm trigger
ls -l /dev/duplo_*
sudo usermod -aG dialout,video $USER     # 재로그인 필요
```

이후 명령에서는 `/dev/duplo_leader` 같은 고정 이름을 쓴다.

## 4. 캘리브레이션

`duplo/calibration/`에 맥에서 쓰던 파일 4개가 들어 있다. **0.4.0에 머무는 한 그대로 재사용할 수 있다.** 같은 물리 팔이고 캘리브레이션 규약이 같기 때문이다.

```bash
cp -r duplo/calibration/* ~/.cache/huggingface/lerobot/calibration/
```

단, 나중에 lerobot 0.5 이상으로 올리면 규약이 바뀌므로 그때는 반드시 다시 잡아야 한다(계획서 C3).

## 5. 검증

```bash
source .venv/bin/activate
python duplo/tools/identify_arms.py     # 포트를 리눅스 경로로 고쳐야 한다 (아래 참고)
```

`duplo/tools/*.py`는 전부 맥 포트 경로가 하드코딩되어 있다. 각 파일 상단의 포트 상수를 3번에서 만든 고정 이름으로 바꾼다.

| 파일 | 고칠 것 |
|---|---|
| `identify_arms.py` | `glob("/dev/tty.usbmodem*")` → `glob("/dev/duplo_*")` |
| `teleop_log.py` | `PAIRS` 딕셔너리의 포트 4개 |
| `release_arms.py` | `FOLLOWERS` 리스트의 포트 2개 |
| `motor_hold_step_test.py` | 없음 (포트를 인자로 받음) |

베이스라인 한 쌍(오른쪽 리더 + 왼쪽 팔로워)만 쓰므로, 단일 팔 텔레옵으로 확인한다.

```bash
lerobot-teleoperate \
  --robot.type=so101_follower --robot.port=/dev/duplo_follower --robot.id=my_bi_follower_left \
  --teleop.type=so101_leader  --teleop.port=/dev/duplo_leader  --teleop.id=my_bi_leader_right
```

캘리브레이션 파일은 `so100_follower` / `so100_leader` 폴더에 있으므로, `so101_*` 타입으로 실행하면 폴더가 달라 새 캘리브레이션을 요구한다. 둘 중 하나를 택한다.

- `--robot.type=so100_follower --teleop.type=so100_leader`로 실행해 기존 파일을 그대로 쓴다 (런타임 동작은 동일)
- 또는 `--robot.calibration_dir` / `--teleop.calibration_dir`로 폴더를 지정한다

## 6. Stage 0 종료 게이트

전원을 내렸다 켜고, 이 문서만 보고 텔레옵과 카메라 녹화까지 15분 안에 도달하면 통과다. 도달 시간과 막힌 지점을 기록해 이 문서를 고친다.

---

## 이 구성이 의미하는 결정

계획서 C3은 "데스크톱은 데이터셋이 없으니 지금이 최신 버전으로 갈 가장 싼 시점"이라며 lerobot 0.6.x를 지정했다. 이 레포를 그대로 쓰는 것은 **0.4.0에 머무는 선택**이고, C3을 대체한다. 득실은 다음과 같다.

**얻는 것.** 패치, 스크립트, 캘리브레이션, 검증된 텔레옵 명령이 전부 그대로 동작한다. Stage 0이 며칠 단축된다. Stage 0의 목적 자체가 "재현 가능한 베이스라인을 고정"하는 것이므로, 이미 검증된 것을 고정하는 선택은 그 취지에 부합한다.

**잃는 것.**

| 항목 | 0.4.0 | 0.6.1 |
|---|---|---|
| 정책 | ACT, Diffusion, VQ-BeT, TDMPC, SmolVLA, π0, π0.5, GR00T, SAC | 위 전부 + X-VLA, GR00T N1.7, MolmoAct2, EO-1, EVO1, 월드모델 계열 |
| Python | 3.10 고정 | 3.12 이상 |
| P 게인 | 코드 패치 필요 (적용됨) | 설정 필드 |
| `use_degrees` | 기본 False | 기본 True |
| 종료 시 토크 해제 | 취약 (패치 적용됨) | 취약 (미수정) |

Stage 8까지 필요한 정책은 ACT와 Diffusion Policy뿐이고 둘 다 0.4.0에 있다. Stage 10의 SmolVLA와 HIL-SERL(SAC)도 있다. 그러니 0.4.0으로 Stage 0부터 10까지 갈 수 있다.

**다시 검토할 시점.** Stage 10에서 최신 VLA를 비교하고 싶어질 때, 또는 0.4.0에 없는 기능이 병목으로 측정될 때. 그때는 데이터셋 변환과 재캘리브레이션 비용을 계산해서 옮긴다. 옮기기 전까지 버전은 건드리지 않는다.
