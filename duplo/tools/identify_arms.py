"""
연결된 SO-101 팔 4개가 각각 어느 포트인지 자동으로 식별하고,
양팔 텔레옵 명령어를 출력한다.

식별 원리: 각 포트의 모터 EEPROM(Homing_Offset / Min / Max)을 읽어서
~/.cache/huggingface/lerobot/calibration/ 아래의 캘리브레이션 JSON과 대조.
(캘리브레이션 JSON은 팔마다 고유하므로 포트 이름이 바뀌어도 식별 가능)

실행:  source .venv/bin/activate && python outputs/bimanual/identify_arms.py
"""
import glob, json, sys
from pathlib import Path
from lerobot.utils.constants import HF_LEROBOT_CALIBRATION
from lerobot.motors import Motor, MotorNormMode
from lerobot.motors.feetech import FeetechMotorsBus

ROBOT_ID, TELEOP_ID = "my_bi_follower", "my_bi_leader"
ARMS = {  # label -> calibration json
    "follower_left":  HF_LEROBOT_CALIBRATION / f"robots/so100_follower/{ROBOT_ID}_left.json",
    "follower_right": HF_LEROBOT_CALIBRATION / f"robots/so100_follower/{ROBOT_ID}_right.json",
    "leader_left":    HF_LEROBOT_CALIBRATION / f"teleoperators/so100_leader/{TELEOP_ID}_left.json",
    "leader_right":   HF_LEROBOT_CALIBRATION / f"teleoperators/so100_leader/{TELEOP_ID}_right.json",
}
MOTORS = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]

def signature_from_json(p: Path):
    d = json.loads(p.read_text())
    return tuple((d[m]["homing_offset"], d[m]["range_min"], d[m]["range_max"]) for m in MOTORS)

def signature_from_port(port: str):
    motors = {m: Motor(i + 1, "sts3215", MotorNormMode.RANGE_M100_100) for i, m in enumerate(MOTORS)}
    bus = FeetechMotorsBus(port=port, motors=motors)
    bus.connect(handshake=False)
    try:
        if len(bus.broadcast_ping()) != 6:
            return None, None
        sig = tuple(
            (bus.read("Homing_Offset", m, normalize=False),
             bus.read("Min_Position_Limit", m, normalize=False),
             bus.read("Max_Position_Limit", m, normalize=False))
            for m in MOTORS
        )
        volt = bus.read("Present_Voltage", MOTORS[0], normalize=False) / 10
        return sig, volt
    finally:
        bus.disconnect(disable_torque=False)

known = {label: signature_from_json(p) for label, p in ARMS.items() if p.is_file()}
found: dict[str, str] = {}
ports = sorted(glob.glob("/dev/tty.usbmodem*"))
print(f"포트 {len(ports)}개 발견: {ports}\n")
for port in ports:
    try:
        sig, volt = signature_from_port(port)
    except Exception as e:
        print(f"{port}: 읽기 실패 ({e})")
        continue
    if sig is None:
        print(f"{port}: 모터 6개가 모두 응답하지 않음 (케이블/전원 확인)")
        continue
    match = next((label for label, s in known.items() if s == sig), None)
    kind = "leader(7.4V)" if volt < 10 else "follower(12V)"
    print(f"{port}: {volt:.1f}V {kind:14s} -> {match or '?? (캘리브레이션 파일과 불일치: 새 팔이거나 재캘리브레이션 필요)'}")
    if match:
        found[match] = port

missing = [a for a in ARMS if a not in found]
print()
if missing:
    print("아직 연결 안 된 팔:", ", ".join(missing))
    print("해당 팔의 USB/전원을 연결한 뒤 다시 실행하세요.")
    sys.exit(1)

print("모든 팔 확인됨. 양팔 텔레옵 명령:\n")
print(f"""lerobot-teleoperate \\
  --robot.type=bi_so100_follower \\
  --robot.left_arm_port={found['follower_left']} \\
  --robot.right_arm_port={found['follower_right']} \\
  --robot.id={ROBOT_ID} \\
  --teleop.type=bi_so100_leader \\
  --teleop.left_arm_port={found['leader_left']} \\
  --teleop.right_arm_port={found['leader_right']} \\
  --teleop.id={TELEOP_ID}""")
