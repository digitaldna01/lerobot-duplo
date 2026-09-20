"""
연결된 SO-101 팔들이 각각 어느 포트인지 식별하고, 텔레옵 명령을 출력한다.

식별 방법은 두 가지다.
1. 전압으로 리더/팔로워 구분: 리더는 7.4V 모터(약 7.7V), 팔로워는 12V 모터(약 12.2V).
2. 모터 EEPROM(Homing_Offset / Min / Max)을 캘리브레이션 JSON과 대조.
   캘리브레이션 값은 팔마다 고유해서 포트 이름이 바뀌어도 어느 팔인지 알 수 있다.

아직 캘리브레이션을 안 했다면 2번은 건너뛰고 1번만 나온다. 그래도 어느 포트가
리더이고 팔로워인지는 알 수 있으므로 첫 캘리브레이션 전에 쓰기 좋다.

실행:
    source .venv/bin/activate
    python duplo/tools/identify_arms.py
포트는 duplo/tools/armconfig.py 에서 읽는다.
"""

import glob
import json
import sys
from pathlib import Path

from lerobot.motors import Motor, MotorNormMode
from lerobot.motors.feetech import FeetechMotorsBus
from lerobot.utils.constants import HF_LEROBOT_CALIBRATION

sys.path.insert(0, str(Path(__file__).parent))
import armconfig as cfg  # noqa: E402

# lerobot 0.6.x 의 캘리브레이션 폴더 (0.4.x 의 so100_follower / so100_leader 가 아니다)
KNOWN = {
    "follower": HF_LEROBOT_CALIBRATION / "robots" / "so_follower" / f"{cfg.FOLLOWER_ID}.json",
    "leader": HF_LEROBOT_CALIBRATION / "teleoperators" / "so_leader" / f"{cfg.LEADER_ID}.json",
}


def signature_from_json(path: Path):
    data = json.loads(path.read_text())
    return tuple((data[m]["homing_offset"], data[m]["range_min"], data[m]["range_max"]) for m in cfg.MOTORS)


def probe(port: str):
    motors = {m: Motor(i + 1, "sts3215", MotorNormMode.RANGE_M100_100) for i, m in enumerate(cfg.MOTORS)}
    bus = FeetechMotorsBus(port=port, motors=motors)
    bus.connect(handshake=False)
    try:
        found = bus.broadcast_ping()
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
    known = {label: signature_from_json(p) for label, p in KNOWN.items() if p.is_file()}
    if not known:
        print("캘리브레이션 파일이 아직 없다. 전압으로만 구분한다.\n")

    ports = sorted({p for pattern in cfg.PORT_GLOBS for p in glob.glob(pattern)})
    if not ports:
        print(f"포트를 찾지 못했다. 검색 패턴: {cfg.PORT_GLOBS}")
        print("udev 규칙을 만들었는지, dialout 그룹에 속해 있는지 확인할 것.")
        return 1

    print(f"포트 {len(ports)}개 발견\n")
    found_ports: dict[str, str] = {}
    for port in ports:
        try:
            sig, volt, ids = probe(port)
        except Exception as e:
            print(f"{port}: 열기 실패 ({type(e).__name__}: {e})")
            continue
        if sig is None:
            print(f"{port}: 모터 6개 중 {len(ids)}개만 응답 {ids} (케이블/전원 확인)")
            continue
        kind = "leader(7.4V)" if volt < 10 else "follower(12V)"
        match = next((label for label, s in known.items() if s == sig), None)
        note = match if match else "캘리브레이션 미일치 (아직 안 했거나 다른 팔)"
        print(f"{port}: {volt:.1f}V {kind:15s} -> {note}")
        found_ports[match or kind.split("(")[0]] = port

    print("\n--- armconfig.py 설정값 ---")
    print(f"FOLLOWER_PORT = {cfg.FOLLOWER_PORT}")
    print(f"LEADER_PORT   = {cfg.LEADER_PORT}")
    for role in ("follower", "leader"):
        detected = found_ports.get(role)
        configured = cfg.FOLLOWER_PORT if role == "follower" else cfg.LEADER_PORT
        if detected and detected != configured:
            print(f"  경고: {role} 가 {detected} 에서 발견됐다. armconfig.py 를 고칠 것.")

    print("\n--- 텔레옵 명령 ---")
    print(cfg.teleop_command())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
