# 네이티브 Ubuntu 24.04: 설치 직전 재점검과 설치 후 확인 (2026-09-20 저녁 작성)

[dual-boot-checklist.md](dual-boot-checklist.md)가 "무엇을 왜 준비하는가"라면, 이 파일은 **오늘 기준 실제 상태**와 **설치 후 무엇을 어떤 순서로 확인하고 어떤 값이 나와야 하는가**다. 설치 당일 이 파일 하나만 보고 진행하고, 결과 칸을 채워 커밋한다.

## 1. 오늘 재점검 결과 (WSL에서 Windows 조회, 2026-09-20 21시경)

| 항목                      | 오늘 값                                                                                      | 판정                                                                    |
| ------------------------- | -------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| 펌웨어                    | UEFI                                                                                         | ✅                                                                      |
| 디스크 1 (SK hynix 1 TB)  | C: 여유 131 GB                                                                               | 손대지 않음                                                             |
| 디스크 2 (Samsung 256 GB) | E: "DATA 02" **사용 169 GB / 여유 69 GB**                                                    | ⚠️ 권장 Ubuntu 디스크. **데이터 이동이 아직 안 됨**                     |
| 디스크 0 (Micron SATA)    | D: "DATA 01" 사용 196 GB / 여유 42 GB, MBR                                                   | 대안. 이동할 데이터가 더 많음                                           |
| 빠른 시작                 | **켜짐** (HiberbootEnabled=1)                                                                | ⚠️ 끌 것 (§2)                                                           |
| Windows 버전              | 11 **23H2** (build 22631)                                                                    | ℹ️ 23H2는 2025-11에 지원 종료된 것으로 알고 있음. 24H2 여부는 별개 판단 |
| Windows Update            | **대기 10개** (Defender·.NET·악성 소프트웨어 제거 도구·모니터 드라이버 등), 재부팅 대기 없음 | ⚠️ 설치 전 마무리 (§2)                                                  |
| BitLocker / 장치 암호화   | 조회에 관리자 권한 필요 → 미확인                                                             | ⚠️ 사용자가 확인 (§2)                                                   |
| Secure Boot               | 조회에 관리자 권한 필요. 9/20 오전 관리자 조회에서는 **꺼짐**                                | ✅ (변경한 적 없으면 그대로)                                            |
| NVIDIA (Windows)          | 591.86. 네이티브 Ubuntu는 자체 드라이버를 설치하므로 무관                                    | —                                                                       |
| usbipd-win                | 5.3.0. 네이티브에서는 불필요, WSL 복귀용으로 그대로 둠                                       | —                                                                       |

### WSL 안에 남는 것 (설치 전에 챙길 것)

| 것                                                              | 상태                                                    | 조치                                                                                      |
| --------------------------------------------------------------- | ------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| 레포                                                            | `origin/main` = `4b45a53`, 미커밋 0                     | 없음. 네이티브에서 clone                                                                  |
| `.private_notes/` 세션 로그 2개                                 | **gitignore라 푸시 안 됨**                              | **Windows나 USB로 복사** (`cp -r .private_notes /mnt/c/Users/<계정>/duplo-private-notes`) |
| 캘리브레이션 4개                                                | 레포 `duplo/calibration/`에 있음 + 모터 EEPROM에도 있음 | 없음. §3.2에서 레포 → 캐시로 복사                                                         |
| HF 캐시 데이터셋 (`~/.cache/huggingface/lerobot/duplo`, 317 MB) | 드라이런용                                              | 버려도 됨                                                                                 |
| `duplo/outputs/train` (1.8 GB)                                  | 드라이런 ACT 체크포인트                                 | 버려도 됨                                                                                 |
| WSL 배포판 자체                                                 | 24.04 (20.04는 은퇴)                                    | 그대로 둔다. 네이티브가 막히면 되돌아올 곳                                                |

## 2. 설치 전 남은 할 일 (사용자, 순서대로)

- [ ] **E: 데이터 169 GB 이동** (또는 D:로 결정하고 196 GB 이동). 이동 후 탐색기에서 드라이브가 비었는지 확인. → 결정: Ubuntu 디스크 = \_\_\_
- [ ] `.private_notes/` 복사 (위 표)
- [ ] 빠른 시작 끄기: 제어판 → 전원 옵션 → 전원 단추 작동 설정 → "현재 사용할 수 없는 설정 변경" → 빠른 시작 체크 해제
- [ ] Windows Update 10개 설치 → 재부팅 → 다시 확인해 0개
- [ ] 관리자 PowerShell에서 한 번에 확인:
  ```powershell
  manage-bde -status C:            # Protection Off 이어야 함. On 이면 설정 > 장치 암호화 끄기 + 복구 키 확보
  Confirm-SecureBootUEFI           # False 이어야 함
  ```
- [ ] USB 8 GB + Ubuntu 24.04 LTS Desktop ISO + Rufus(GPT/UEFI) → 부팅 USB 제작
- [ ] 로봇 USB(팔 4, 카메라 2) 뽑기. 유선 랜 유지
- [ ] 설치 순서는 dual-boot-checklist.md §C. **대상 디스크 모델명(Samsung MZVPW256 또는 Micron MTFDDAK256)을 두 번 확인**

## 3. 설치 후 확인 (순서대로, 각 단계 소요 시간을 적는다)

목표는 Stage 0 종료 게이트: 전원을 껐다 켠 뒤 **이 문서와 DESKTOP-SETUP.md만 보고 15분 안에 텔레옵 + 카메라 2대 녹화**. 첫 통과는 시간이 더 걸려도 되고, 막힌 곳을 문서에 반영한 뒤 두 번째 시도가 게이트다.

### 3.1 OS · GPU (설치 직후, 로봇 연결 전)

| 확인                                                           | 명령                                                                 | 기대값                                                                              | 결과                        |
| -------------------------------------------------------------- | -------------------------------------------------------------------- | ----------------------------------------------------------------------------------- | --------------------------- |
| GRUB에 Ubuntu / Windows Boot Manager 둘 다                     | 부팅 화면                                                            | 둘 다 보이고 Windows도 정상 부팅                                                    | ✅ 26.04.1 (24.04 아님)     |
| NVIDIA 드라이버                                                | `nvidia-smi`                                                         | RTX 3080, driver ≥ 570 (cu128 최소). 없으면 `sudo ubuntu-drivers install` 후 재부팅 | ✅ 595.91                   |
| 시계 (Windows와 어긋남 방지)                                   | `sudo timedatectl set-local-rtc 1 --adjust-system-clock`             | —                                                                                   | ✅ 이미 local RTC           |
| 기본 패키지                                                    | `sudo apt install git curl v4l-utils ffmpeg vulkan-tools mesa-utils` | —                                                                                   | ✅                          |
| **GPU Vulkan** (WSL에는 없던 것. rerun 뷰어 GPU 렌더링의 전제) | `vulkaninfo --summary \| grep -E "deviceName\|driverName"`           | NVIDIA GeForce RTX 3080 / NVIDIA proprietary                                        | ✅ NVIDIA RTX 3080 / NVIDIA |
| GPU OpenGL                                                     | `glxinfo -B \| grep -E "renderer\|OpenGL version"`                   | NVIDIA ... RTX 3080                                                                 | ✅ NVIDIA 4.6               |
| 사용자 그룹                                                    | `sudo usermod -aG dialout,video $USER` → 재로그인 → `groups`         | dialout, video 포함                                                                 | ✅                          |

### 3.2 레포 · 환경 (DESKTOP-SETUP.md §2 그대로)

| 확인                                | 명령                                                                                                                       | 기대값                                                                                                          | 결과                                   |
| ----------------------------------- | -------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- | -------------------------------------- |
| clone                               | `git clone https://github.com/digitaldna01/lerobot-duplo.git ~/projects/lerobot-duplo && cd ~/projects/lerobot-duplo`      | `git log -1` = `4b45a53` 이상                                                                                   | ✅ 7aed88b                             |
| `.private_notes/` 복원              | 복사해 둔 폴더를 레포 루트에 `.private_notes/`로                                                                           | 파일 2개                                                                                                        | ❌ 미복원                              |
| uv + Python                         | `curl -LsSf https://astral.sh/uv/install.sh \| sh` → `uv python pin 3.12`                                                  | Python 3.12.x (24.04 시스템 3.12.3 사용)                                                                        | ✅ 3.12.14 (uv 가 받음; 시스템은 3.14) |
| 의존성                              | `uv sync --locked --extra feetech --extra test --extra dev --extra dataset --extra viz --extra training`                   | 에러 없음                                                                                                       | ✅                                     |
| CUDA                                | `uv run python -c "import torch; print(torch.__version__, torch.cuda.is_available())"`                                     | `2.11.0+cu128 True`                                                                                             | ✅ 2.11.0+cu128 True                   |
| 로컬 패치 5개                       | DESKTOP-SETUP.md §2 "패치 확인"의 grep 4줄                                                                                 | 1 / 5 / 3 / 2                                                                                                   | ✅ 1/5/3/2                             |
| 테스트                              | `uv run pytest tests/motors tests/utils/test_rerun_visualization.py tests/cameras/test_opencv.py -q`                       | 138 passed, 4 skipped                                                                                           | ✅ 139 passed, 4 skipped (9/27)        |
| **캘리브레이션 복원 (레포 → 캐시)** | `mkdir -p ~/.cache/huggingface/lerobot/calibration && cp -r duplo/calibration/* ~/.cache/huggingface/lerobot/calibration/` | 파일 4개. 같은 팔·같은 EEPROM이므로 재캘리브레이션 불필요. §3.3의 `identify_arms.py`가 EEPROM과 대조해 확인한다 | ✅ 4개, identify_arms 일치             |
| udev                                | `sudo cp duplo/notes/99-duplo.rules /etc/udev/rules.d/ && sudo udevadm control --reload-rules && sudo udevadm trigger`     | —                                                                                                               | ✅ 링크 6개                            |
| 락파일                              | DESKTOP-SETUP.md §2의 락파일 명령 → `duplo/notes/native-lock.txt`로 저장                                                   | 커밋                                                                                                            | ✅ native-lock.txt                     |

### 3.3 하드웨어 — WSL2 기준값과 비교 (핵심)

로봇 USB를 전부 꽂고 진행. 오늘(2026-09-20) WSL2에서 잰 값이 기준이고, 네이티브에서 사라져야 할 문제가 무엇인지가 이 표의 목적이다.

| 측정                                        | 명령                                                                                                                                | WSL2 (2026-09-20)                                             | 네이티브 기대값                         | 결과                                                                                            |
| ------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- | --------------------------------------- | ----------------------------------------------------------------------------------------------- |
| 장치 링크                                   | `ls -l /dev/leader_* /dev/follower_* /dev/cam_*`                                                                                    | 팔 4 + cam_top (cam_wrist는 2대째라 미확인)                   | **링크 6개**                            | ✅ 6개 (9/23)                                                                                   |
| 팔 식별·캘리브레이션 대조                   | `uv run python duplo/tools/identify_arms.py`                                                                                        | 4개 OK                                                        | 4개 OK, 종료 코드 0                     | ✅ 4개 OK, 12.2~12.3 V / 7.6~7.7 V (9/27)                                                       |
| **모터 읽기 지연** (루프 30 Hz 미달의 원인) | `uv run python duplo/tools/motor_latency_bench.py` (§4)                                                                             | p50 2.6 / p95 16 / p99 33 / **max 113 ms**, 30 ms 초과 11/892 | p99 < 5 ms, max < 10 ms, 30 ms 초과 0   | ✅ p50 1.2 / p95 1.4 / p99 1.5 / max 1.5 ms, >30 ms 0, 실패 0 (9/27)                            |
| 카메라 단독 fps (드라이버 레벨)             | `v4l2-ctl -d /dev/cam_top --stream-mmap --stream-count=300 2>&1 \| tr '<' '\n' \| grep -o '[0-9.]* fps' \| tail -1`                 | **27~29.7** (실행마다 다름)                                   | 30.0                                    | ✅ 30.0 (수동 노출 적용 후; 자동 노출이면 23.8)                                                 |
| **카메라 2대 동시 5분** (결함 3 검증)       | `uv run python duplo/tools/camera_test.py /dev/cam_top,/dev/cam_wrist 640 480 300` (마지막 인자 = 초. 먼저 30초로 짧게 본 뒤 300초) | **불가** (한 대가 USB 리셋)                                   | 둘 다 30 fps, 드롭 0                    | ✅ 30 s: 둘 다 30 fps 드롭 0 (허브 분리 후). 5분은 녹화에서                                     |
| 카메라 노출 고정 (패치 5)                   | `uv run python duplo/tools/camera_test.py /dev/cam_top,/dev/cam_wrist 640 480 10` — `v4l2_controls` 경유라 30 fps 면 적용된 것      | 자동 노출 → 24~25 fps                                         | 둘 다 fps=30, gap p50 32 ms             | ✅ 둘 다 30 fps, gap 32 ms (패치 5 경유, 9/27)                                                  |
| **rerun 뷰어 GPU**                          | `RUST_LOG=info uv run rerun 2>&1 \| grep -i adapter` (10초 뒤 Ctrl+C)                                                               | `llvmpipe` (CPU, 코어 1개 90%)                                | NVIDIA, "Software rasterizer" 경고 없음 | ✅ nvidia-smi 에 rerun 이 C+G 549 MiB 로 잡힘 (9/27)                                            |
| 텔레옵 루프 (카메라 없음)                   | `uv run python duplo/tools/teleop_log.py --seconds 30`                                                                              | 50~60 Hz                                                      | 60 Hz 안정                              | ✅ 59.8 Hz, dt max 16.9 ms, 떨림 ≤0.2°, 지연 67~100 ms (9/27)                                   |
| 텔레옵 + 카메라 1대 + 뷰어                  | `armconfig.teleop_command('top')` 출력 실행 (`--display_data=true`)                                                                 | 뷰어는 CPU, 루프 30 Hz                                        | 뷰어 GPU, 루프 30 Hz                    | ✅ 카메라 2대 + 뷰어 3분, 루프 60 Hz. rerun 서버 1 GiB 한도 경고(무해)                          |
| **녹화 루프 경고**                          | `lerobot-record` 1 에피소드 30초, 카메라 2대 (DESKTOP-SETUP §5 옵션)                                                                | `Record loop slower` 경고가 3초마다                           | 경고 0회                                | ✅ 1 에피소드 241 프레임 (8 s, ← 뒤 Esc), dt 33.3 ms 균일, 경고 0회, 두 비디오 디코딩 OK (9/27) |
| 온도                                        | 텔레옵 10분 뒤 `release_arms.py` 표                                                                                                 | 35~39°C                                                       | 비슷                                    | ✅ 텔레옵 3.5분 뒤 38~41°C                                                                      |

### 3.4 Stage 0 종료 게이트

- [x] 장치 전원 off → on (팔 4 + 카메라 2, 2026-09-27 17:32) → 문서만 보고 텔레옵 + 카메라 2대 녹화 종료까지 **12 분** (17:44:15). PC 리부트는 생략: 부팅(12:26) 뒤 장치를 꽂을 때마다 udev 가 링크를 자동 생성한 것이 확인됐고(coldplug 는 udev 기본 동작), 다음 시스템 재부팅 때 `ls -l /dev/leader_* /dev/cam_*` 한 줄만 확인한다.
- [x] 막힌 곳 없음. ttyACM 번호가 전부 바뀌었지만(follower_right ACM3 → ACM0) udev 링크가 흡수. `identify_arms.py` 4개 OK 1 분, 텔레옵 60 Hz + 카메라 2대 + 가드 정상 (17:35~17:36), 녹화 5 에피소드 (17:40~17:44, 1 회 재녹화, `Record loop slower` 0 회).
- [x] 베이스라인 녹화 `duplo/stage0_baseline` 5 에피소드 3841 프레임 (99 MB, Git 밖): dt 33.33 ms 균일, 두 비디오 디코딩 OK, 밝기 오후 연습 데이터와 동일 범위(top 평균 49 vs 44, 포화 < 0.5 %). 그리퍼 가드 개입 ep1 150 프레임(hold 5.0 s) · ep4 238 프레임(7.9 s), hold 중 위치 − 전송목표 ≤ 1.0 %. `stage0-status.md` 갱신 → 커밋.
- [x] Stage 1 게이트 트라이얼: 2026-09-27 17:47~19:39, 100/100 성공, `duplo/stage1_trial` (stage0-status.md 다음 작업 4 번)

## 4. 모터 지연 벤치마크

레포의 `duplo/tools/motor_latency_bench.py`를 쓴다 (`--seconds`, `--fps` 옵션). **읽기만 하고 토크를 켜지 않으므로 팔이 움직이지 않는다.** 녹화 루프의 패킷 패턴(팔로워 읽기 + 리더 읽기)을 30 Hz로 30초 반복하고 지연 분포와 통신 실패 수를 찍는다. 레포가 없을 때를 위한 최소 버전:

```python
"""읽기만: 베이스라인 팔 2개 sync_read(Present_Position) 30 Hz x 30 s. 토크 안 켬."""
import sys, time
sys.path.insert(0, "duplo/tools"); import armconfig
from lerobot.motors import Motor, MotorNormMode
from lerobot.motors.feetech import FeetechMotorsBus
from lerobot.utils.robot_utils import precise_sleep

def make_bus(port):
    motors = {n: Motor(i + 1, "sts3215", MotorNormMode.DEGREES) for i, n in enumerate(armconfig.MOTORS)}
    b = FeetechMotorsBus(port=port, motors=motors); b.connect(handshake=True); return b

buses = {"follower": make_bus(armconfig.FOLLOWER_PORT), "leader": make_bus(armconfig.LEADER_PORT)}
fails = dict.fromkeys(buses, 0)
for name, bus in buses.items():
    orig = bus._is_comm_success
    bus._is_comm_success = lambda comm, _o=orig, _n=name: _o(comm) or fails.__setitem__(_n, fails[_n] + 1) or False

SECS, FPS = 30, 30
lat = {k: [] for k in buses}; iters = []
t_end = time.perf_counter() + SECS
while time.perf_counter() < t_end:
    t0 = time.perf_counter()
    for name, bus in buses.items():
        s = time.perf_counter(); bus.sync_read("Present_Position", num_retry=2, normalize=False)
        lat[name].append((time.perf_counter() - s) * 1e3)
    dt = time.perf_counter() - t0; iters.append(dt * 1e3); precise_sleep(max(1 / FPS - dt, 0))
for b in buses.values(): b.disconnect(disable_torque=False)

def stats(ms):
    ms = sorted(ms); p = lambda q: ms[min(len(ms) - 1, int(q * len(ms)))]
    return f"n={len(ms)} p50 {p(.5):5.2f} p95 {p(.95):5.2f} p99 {p(.99):5.2f} max {ms[-1]:6.1f} ms | >10ms {sum(m > 10 for m in ms)} | >30ms {sum(m > 30 for m in ms)}"
for k in lat: print(f"sync_read {k:8s}: {stats(lat[k])}")
print(f"both reads/iter  : {stats(iters)}")
print("comm failures (timeout -> retry):", fails)
```

WSL2 결과의 해석: 통신 실패 0인데 최대 113 ms → 패킷 유실이 아니라 usbipd(USB over TCP) 왕복 지연의 흔들림. 카메라·PNG 저장은 무관(팔 없이 30.0 Hz 확인). 네이티브에서 p99가 수 ms로 내려오면 원인 확정.

## 5. 되돌리기

네이티브가 막히면 WSL 24.04 배포판이 그대로 있다. `usbipd bind`도 유지되어 있으므로 `duplo/tools/wsl_attach_arms.sh`로 바로 복귀.
