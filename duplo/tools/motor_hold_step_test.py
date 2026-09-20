"""
모터 한 개의 위치 제어가 정상인지 안전하게 확인하는 테스트.

토크를 켠 뒤 (1) 현재 위치 유지 → (2) +20틱 이동 → 복귀 → (3) -20틱 이동 → 복귀 순서로 명령하고
0.1초마다 위치/속도/부하를 찍는다. 목표와 40틱 이상 벌어지면(폭주) 즉시 토크를 끈다.
정상 모터는 err가 ±10 안에서 수렴하고, 고장 모터는 첫 단계에서 RUNAWAY가 뜬다.

사용 예:
  source .venv/bin/activate
  python duplo/tools/motor_hold_step_test.py \
      --port /dev/follower_right --id follower_right --motor wrist_roll
리더 팔은 --leader 를 붙인다 (예: --port /dev/leader_right --id leader_right --leader).
"""

import argparse
import time

parser = argparse.ArgumentParser()
parser.add_argument("--port", required=True)
parser.add_argument("--id", required=True, help="캘리브레이션 id (예: follower_left)")
parser.add_argument("--motor", default="wrist_roll")
parser.add_argument(
    "--leader", action="store_true", help="리더 팔 사용 (캘리브레이션 폴더 teleoperators/so_leader)"
)
parser.add_argument("--step", type=int, default=20)
args = parser.parse_args()

from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig  # noqa: E402
from lerobot.teleoperators.so_leader import SO101Leader, SO101LeaderConfig  # noqa: E402

dev: SO101Leader | SO101Follower
if args.leader:
    dev = SO101Leader(SO101LeaderConfig(id=args.id, port=args.port))
else:
    dev = SO101Follower(SO101FollowerConfig(id=args.id, port=args.port))

F, m = dev.bus, args.motor
F.connect()


def watch(goal, seconds, tag):
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < seconds:
        time.sleep(0.1)
        pos = F.read("Present_Position", m, normalize=False)
        vel = F.read("Present_Velocity", m, normalize=False)
        load = F.read("Present_Load", m, normalize=False)
        print(
            f"  {tag:9s} t={time.perf_counter() - t0:4.1f}s pos={pos:5d} err={goal - pos:+5d} vel={vel:6d} load={load:5d}"
        )
        if abs(goal - pos) > 40:
            F.write("Torque_Enable", m, 0)
            print("  >>> RUNAWAY: 목표와 반대로/멀리 움직임 -> 토크 차단. 이 모터는 비정상.")
            return True
    return False


try:
    p0 = F.read("Present_Position", m, normalize=False)
    print(f"[{m}] start pos={p0} temp={F.read('Present_Temperature', m, normalize=False)}C")
    F.write("Goal_Position", m, p0, normalize=False)
    F.write("Torque_Enable", m, 1)
    ok = not watch(p0, 1.0, "hold")
    for d in (args.step, -args.step) if ok else ():
        F.write("Goal_Position", m, p0 + d, normalize=False)
        print(f"  step {d:+d}")
        if watch(p0 + d, 0.8, f"step{d:+d}"):
            ok = False
            break
        F.write("Goal_Position", m, p0, normalize=False)
        print("  back")
        if watch(p0, 0.6, "back"):
            ok = False
            break
    print(f"\nRESULT: {'OK - 정상' if ok else 'FAIL - 비정상'}")
finally:
    F.disconnect(disable_torque=True)
    print("torque disabled")
