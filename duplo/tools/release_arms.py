"""
팔로워 두 팔의 토크를 안전하게 끄고(모터 에러 플래그가 있어도 무시하고 진행), 각 모터 상태를 표로 보여준다.
텔레옵이 Ctrl+C 뒤에 'Overload error' 등으로 비정상 종료되어 팔로워가 토크를 쥔 채 남았을 때 실행.
에러 플래그(과부하 등)가 남은 모터는 '현재 위치 = 목표'로 한 번 명령해 플래그를 지운다 (움직이지 않음).

실행:  source .venv/bin/activate && python outputs/bimanual/release_arms.py
"""
import time
from lerobot.motors import Motor, MotorNormMode
from lerobot.motors.feetech import FeetechMotorsBus
from lerobot.motors.motors_bus import get_address

FOLLOWERS = [("follower_left", "/dev/tty.usbmodem5B140318251"),
             ("follower_right", "/dev/tty.usbmodem5B141151751")]
NAMES = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]
MODEL = "sts3215"


def rd(bus, reg, mid):
    addr, length = get_address(bus.model_ctrl_table, MODEL, reg)
    val, comm, err = bus._read(addr, length, mid, num_retry=3, raise_on_error=False)
    return (val if bus._is_comm_success(comm) else None), err


def wr(bus, reg, mid, value):
    addr, length = get_address(bus.model_ctrl_table, MODEL, reg)
    comm, err = bus._write(addr, length, mid, value, num_retry=3, raise_on_error=False)
    return bus._is_comm_success(comm), err


for label, port in FOLLOWERS:
    motors = {n: Motor(i + 1, MODEL, MotorNormMode.RANGE_M100_100) for i, n in enumerate(NAMES)}
    bus = FeetechMotorsBus(port=port, motors=motors)
    try:
        bus.connect(handshake=False)
    except Exception as e:
        print(f"[{label}] 포트 열기 실패: {e}")
        continue
    print(f"\n[{label}] {port}")
    try:
        for n in NAMES:
            mid = motors[n].id
            ok, err = wr(bus, "Torque_Enable", mid, 0)
            if err:
                # 플래그 지우기: 현재 위치를 목표로 한 번 명령(움직이지 않음), 토크 잠깐 켰다 끔
                pos, _ = rd(bus, "Present_Position", mid)
                if pos is not None:
                    wr(bus, "Torque_Enable", mid, 1)
                    wr(bus, "Goal_Position", mid, pos)
                    time.sleep(0.2)
                    wr(bus, "Torque_Enable", mid, 0)
            torque, err2 = rd(bus, "Torque_Enable", mid)
            load, _ = rd(bus, "Present_Load", mid)
            temp, _ = rd(bus, "Present_Temperature", mid)
            status, _ = rd(bus, "Status", mid)
            flag = bus.packet_handler.getRxPacketError(err2).strip() if err2 else "-"
            print(f"  {n:14s} id={mid} torque={torque} temp={temp}C load={load} status_reg={status} "
                  f"packet_error={'(처음 '+bus.packet_handler.getRxPacketError(err).strip()+' -> 지움)' if err and not err2 else flag}")
    finally:
        bus.port_handler.closePort()

print("\n완료: 팔로워 두 팔 토크 해제됨. torque=0 이 아닌 모터가 있으면 전원을 뽑았다 다시 꽂으세요.")
