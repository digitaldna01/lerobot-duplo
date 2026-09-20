# 데스크톱 셋업 (clone → 바로 작업)

이 레포는 **lerobot v0.6.1 + 우리 패치 1개 + `duplo/` 프로젝트 폴더**다. 계획서 C3이 지정한 대로 최신 버전으로 시작한다.

## 안 따라오는 것 두 가지

1. **`.venv`** — macOS arm64 바이너리라 리눅스에서 못 쓴다. 아래 2번에서 새로 만든다.
2. **캘리브레이션** — lerobot 0.5.0에서 규약이 바뀌었고 저장 폴더 이름도 달라졌다. 맥에서 쓰던 파일은 `duplo/archive/mac-0.4.0-calibration/`에 참고용으로만 두었다. **불러다 쓰지 말고 4번에서 새로 잡는다.**

나머지(소스, 패치, 스크립트, 문서)는 전부 그대로 들어 있다.

## 1. 클론

```bash
git clone <this repo> ~/duplo && cd ~/duplo
```

## 2. 가상환경 (Python 3.12 이상)

lerobot 0.6.1은 `requires-python = ">=3.12"`다. 맥에서 쓰던 3.10으로는 설치되지 않는다.

```bash
sudo apt install python3.12 python3.12-venv     # 없으면
python3.12 -m venv .venv && source .venv/bin/activate

# torch를 CUDA 빌드로 먼저 (기본 PyPI 빌드는 CPU일 수 있다)
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126

pip install -e ".[feetech]" pytest
python -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
```

CUDA 버전이 다르면 `cu126` 대신 맞는 인덱스를 쓴다. 위 두 출력을 Stage 0 인벤토리에 그대로 붙여 넣는다.

설치 직후 **커밋 해시까지 고정**한다. 계획서 Stage 0이 요구하는 락파일이다.

```bash
pip freeze > duplo/notes/desktop-lock.txt
git rev-parse HEAD >> duplo/notes/desktop-lock.txt
```

### 패치 확인

종료 시 토크 해제 패치가 적용되어 있어야 한다.

```bash
grep -c "could not disable torque" src/lerobot/motors/motors_bus.py   # 1 이어야 함
pytest tests/motors -q                                                # 회귀 테스트 포함
```

## 3. 시리얼 / 카메라 경로 고정 (계획서 C15)

리눅스에서 팔은 `/dev/ttyACM*`, 카메라는 `/dev/video*`로 잡히고 **재부팅과 재연결마다 번호가 바뀐다.** 고정 이름을 만들어야 Stage 0 종료 게이트(체크리스트만 보고 15분 안에 텔레옵)가 성립한다.

```bash
udevadm info -a -n /dev/ttyACM0 | grep -m1 -E 'ATTRS\{serial\}|ATTRS\{idVendor\}'
v4l2-ctl --list-devices
```

`/etc/udev/rules.d/99-duplo.rules`:

```
SUBSYSTEM=="tty", ATTRS{serial}=="<리더 시리얼>",   SYMLINK+="duplo_leader"
SUBSYSTEM=="tty", ATTRS{serial}=="<팔로워 시리얼>", SYMLINK+="duplo_follower"
SUBSYSTEM=="video4linux", ATTRS{serial}=="<카메라 시리얼>", ATTR{index}=="0", SYMLINK+="duplo_cam_top"
```

```bash
sudo udevadm control --reload-rules && sudo udevadm trigger
ls -l /dev/duplo_*
sudo usermod -aG dialout,video $USER      # 재로그인 필요
```

어느 포트가 리더이고 팔로워인지는 전압으로 구분된다. 캘리브레이션 전에도 확인할 수 있다.

```bash
python duplo/tools/identify_arms.py       # 리더 7.4V, 팔로워 12V로 구분해 출력
```

## 4. 캘리브레이션 (새로)

베이스라인 한 쌍만 잡는다(계획서 C4). 결함 이력이 없는 조합은 **오른쪽 리더 + 왼쪽 팔로워**다. 근거는 [notes/hardware-notes.md](notes/hardware-notes.md).

```bash
lerobot-calibrate --robot.type=so101_follower --robot.port=/dev/duplo_follower --robot.id=duplo_follower
lerobot-calibrate --teleop.type=so101_leader  --teleop.port=/dev/duplo_leader  --teleop.id=duplo_leader
```

저장 위치는 0.6.x 기준으로 아래와 같다. 0.4.x의 `so100_follower` / `so100_leader`가 아니다.

```
~/.cache/huggingface/lerobot/calibration/robots/so_follower/duplo_follower.json
~/.cache/huggingface/lerobot/calibration/teleoperators/so_leader/duplo_leader.json
```

끝나면 Stage 0 산출물로 레포에 넣는다.

```bash
mkdir -p duplo/calibration
cp -r ~/.cache/huggingface/lerobot/calibration/* duplo/calibration/
```

캘리브레이션 요령: "middle position" 프롬프트에서 손목 회전을 회전 범위의 **정중앙**에 두고, 리더와 팔로워를 같은 자세로 맞춘다. 범위 기록 단계에서는 케이블 스톱까지만 부드럽게 돌리고 억지로 넘기지 않는다. 맥에서 이걸 놓쳐서 손목 범위가 엔코더 wrap을 걸쳐 기록됐고, 결국 모터가 하드스톱을 밀며 51°C까지 가열된 적이 있다.

## 5. 검증

```bash
python duplo/tools/identify_arms.py      # 이제 캘리브레이션까지 대조해 팔을 식별한다
```

출력 마지막의 텔레옵 명령을 그대로 실행한다. 형태는 이렇다.

```bash
lerobot-teleoperate \
  --robot.type=so101_follower --robot.port=/dev/duplo_follower --robot.id=duplo_follower \
  --robot.position_p_coefficient=24 \
  --teleop.type=so101_leader --teleop.port=/dev/duplo_leader --teleop.id=duplo_leader
```

포트나 id를 바꿨다면 [tools/armconfig.py](tools/armconfig.py) 한 파일만 고치면 모든 툴에 반영된다.

카메라까지 붙이려면 `--robot.cameras='{"top": {"type": "opencv", "index_or_path": "/dev/duplo_cam_top", "width": 640, "height": 480, "fps": 30}}'`를 더한다. 카메라를 붙이면 루프가 카메라 fps(30Hz)에 묶인다. 연습만 할 때는 카메라를 빼면 50Hz 이상으로 돈다.

## 6. Stage 0 종료 게이트

전원을 내렸다 켜고, 이 문서만 보고 텔레옵과 카메라 녹화까지 15분 안에 도달하면 통과다. 도달 시간과 막힌 지점을 기록해 이 문서를 고친다.

---

## 0.4.0에서 바뀐 것 (맥에서 하던 것과 다른 점)

| 항목 | 맥 / 0.4.0 | 데스크톱 / 0.6.1 |
|---|---|---|
| Python | 3.10 | **3.12 이상** |
| 모듈 경로 | `lerobot.robots.so100_follower` | `lerobot.robots.so_follower` (클래스는 `SO101Follower` 별칭 유지) |
| 캘리브레이션 폴더 | `robots/so100_follower/` | `robots/so_follower/`, `teleoperators/so_leader/` |
| 캘리브레이션 규약 | 구 규약 | 0.5.0에서 변경 → **파일 재사용 불가** |
| `use_degrees` | 기본 `False` (-100..100) | **기본 `True` (도 단위)** |
| P 게인 | 코드 패치 필요 | 설정 필드 `position_p_coefficient` (기본 16, 우리는 24) |
| 로봇 타입 이름 | `so101_follower` | 동일 |
| 종료 시 토크 해제 | 취약 | **여전히 취약 → 패치 적용됨** |
| 양팔 타입 | `bi_so100_follower` | `bi_so_follower` (Stage 8까지는 안 씀) |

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
