"""
연결된 SO-101 팔을 식별한다. 캘리브레이션 전에도 쓸 수 있다.

식별 순서:
  1. USB 시리얼 (sysfs) -> armconfig.ARMS 표와 대조. 가장 확실하다.
  2. 캘리브레이션 파일이 있으면 모터 EEPROM(홈 오프셋/범위)과 일치하는지 확인.
  3. 전압으로 리더(7.4V)/팔로워(12V) 교차 검증.

같은 장치가 /dev/leader_*, /dev/follower_* 링크와 /dev/ttyACM* 로 두 번 잡히면 한 번만 검사한다.

    python duplo/tools/identify_arms.py
"""

import glob
import json
import os
import sys
from pathlib import Path

from lerobot.motors import Motor, MotorNormMode
from lerobot.motors.feetech import FeetechMotorsBus
from lerobot.utils.constants import HF_LEROBOT_CALIBRATION

sys.path.insert(0, str(Path(__file__).parent))
import armconfig as cfg  # noqa: E402


def calibration_path(arm: cfg.Arm) -> Path:
    return HF_LEROBOT_CALIBRATION / arm.calibration_subdir / f"{arm.name}.json"


def signature_from_json(path: Path):
    data = json.loads(path.read_text())
    return tuple((data[m]["homing_offset"], data[m]["range_min"], data[m]["range_max"]) for m in cfg.MOTORS)


def usb_serial(port: str) -> str | None:
    """/dev/ttyACMn -> USB 장치의 serial 속성. udev 없이 sysfs 로 읽는다."""
    tty = os.path.basename(os.path.realpath(port))
    dev = Path(f"/sys/class/tty/{tty}/device")
    for _ in range(4):  # interface -> usb device 로 올라간다
        f = dev / "serial"
        if f.is_file():
            return f.read_text().strip()
        dev = dev / ".."
    return None


def probe(port: str):
    motors = {m: Motor(i + 1, "sts3215", MotorNormMode.RANGE_M100_100) for i, m in enumerate(cfg.MOTORS)}
    bus = FeetechMotorsBus(port=port, motors=motors)
    bus.connect(handshake=False)
    try:
        found = bus.broadcast_ping() or {}
        if len(found) != len(cfg.MOTORS):
            return None, None, sorted(found)
        sig = tuple(
            (
                bus.read("Homing_Offset", m, normalize=False),
                bus.read("Min_Position_Limit", m, normalize=False),
                bus.read("Max_Position_Limit", m, normalize=False),
            )
            for m in cfg.MOTORS
        )
        volt = bus.read("Present_Voltage", cfg.MOTORS[0], normalize=False) / 10
        return sig, volt, sorted(found)
    finally:
        bus.disconnect(disable_torque=False)


def main() -> int:
    # 같은 장치는 한 번만: 링크 이름을 우선한다
    by_real: dict[str, str] = {}
    for pattern in cfg.PORT_GLOBS:
        for p in sorted(glob.glob(pattern)):
            by_real.setdefault(os.path.realpath(p), p)
    if not by_real:
        print(f"포트를 찾지 못했다. 검색 패턴: {cfg.PORT_GLOBS}")
        print("udev 규칙을 만들었는지, dialout 그룹에 속해 있는지 확인할 것.")
        return 1

    print(f"장치 {len(by_real)}개 발견\n")
    seen: dict[str, str] = {}  # arm.name -> port
    problems = 0
    for real, port in sorted(by_real.items(), key=lambda kv: kv[1]):
        serial = usb_serial(real)
        arm = cfg.ARMS_BY_SERIAL.get(serial or "")
        try:
            sig, volt, ids = probe(port)
        except Exception as e:
            print(f"{port}: 열기 실패 ({type(e).__name__}: {e})")
            problems += 1
            continue
        if sig is None:
            print(f"{port}: 모터 6개 중 {len(ids)}개만 응답 {ids} (케이블/전원 확인)")
            problems += 1
            continue

        kind = "leader" if volt < 10 else "follower"
        if arm is None:
            print(f"{port}: serial={serial} {volt:.1f}V {kind} -> armconfig.ARMS 에 없는 팔")
            problems += 1
            continue

        notes = []
        if kind != arm.role:
            notes.append(f"전압이 {kind} 인데 표에는 {arm.role} (시리얼/케이블 확인!)")
            problems += 1
        cal = calibration_path(arm)
        if not cal.is_file():
            notes.append("캘리브레이션 없음")
        elif signature_from_json(cal) != sig:
            notes.append("캘리브레이션 파일과 EEPROM 불일치 (재캘리브레이션 필요)")
            problems += 1
        else:
            notes.append("캘리브레이션 일치")
        if os.path.realpath(arm.port) != real:
            notes.append(f"udev 링크 {arm.port} 가 이 장치를 가리키지 않는다")
            problems += 1
        seen[arm.name] = port
        print(f"{port}: {arm.name:22s} {volt:.1f}V  {'; '.join(notes)}")

    print("\n--- 팔 4개 ---")
    for arm in cfg.ARMS:
        mark = "OK " if arm.name in seen else "없음"
        print(f"  {mark} {arm.name:22s} serial={arm.serial}  {arm.note}")

    print("\n--- 캘리브레이션 (아직 없는 팔) ---")
    todo = [a for a in cfg.ARMS if not calibration_path(a).is_file()]
    for a in todo:
        print(cfg.calibrate_command(a))
    if not todo:
        print("(4개 모두 있음)")

    print(f"\n--- 베이스라인 텔레옵: {cfg.BASELINE_LEADER.name} -> {cfg.BASELINE_FOLLOWER.name} ---")
    print(cfg.teleop_command())
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
