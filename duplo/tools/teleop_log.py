"""
한 쌍(리더→팔로워)만 텔레옵하면서 관절별 명령/위치를 전부 기록하고, 끝나면 통계를 출력한다.
움직임이 불안정한 원인을 찾을 때 사용. 카메라 없음, 60Hz.

실행 (오른쪽 30초):
  source .venv/bin/activate
  python outputs/bimanual/teleop_log.py --side right --seconds 30
왼쪽 비교:  --side left
CSV는 outputs/bimanual/logs/ 에 저장됨. Ctrl+C로 조기 종료 가능.
"""
import argparse, csv, time, statistics as st
from pathlib import Path
from lerobot.robots.so100_follower import SO100Follower, SO100FollowerConfig
from lerobot.teleoperators.so100_leader import SO100Leader, SO100LeaderConfig

PAIRS = {
    "right": ("/dev/tty.usbmodem5B141152091", "my_bi_leader_right", "/dev/tty.usbmodem5B141151751", "my_bi_follower_right"),
    "left": ("/dev/tty.usbmodem5B141151681", "my_bi_leader_left", "/dev/tty.usbmodem5B140318251", "my_bi_follower_left"),
}
ap = argparse.ArgumentParser()
ap.add_argument("--side", choices=PAIRS, default="right")
ap.add_argument("--seconds", type=float, default=30)
ap.add_argument("--fps", type=float, default=60)
args = ap.parse_args()
lport, lid, fport, fid = PAIRS[args.side]

leader = SO100Leader(SO100LeaderConfig(id=lid, port=lport))
follower = SO100Follower(SO100FollowerConfig(id=fid, port=fport))
leader.connect(); follower.connect()
joints = list(follower.bus.motors)
out_dir = Path("outputs/bimanual/logs"); out_dir.mkdir(parents=True, exist_ok=True)
csv_path = out_dir / f"teleop_{args.side}_{time.strftime('%Y%m%d_%H%M%S')}.csv"
rows = []
print(f"[{args.side}] 기록 시작: {args.seconds:.0f}초 동안 리더를 평소처럼(문제가 재현되도록) 움직이세요. Ctrl+C로 조기 종료.")
t_start = time.perf_counter()
try:
    while time.perf_counter() - t_start < args.seconds:
        t0 = time.perf_counter()
        act = leader.get_action()                       # normalized -100..100 (gripper 0..100)
        obs = follower.get_observation()
        follower.send_action(act)
        # raw ticks too (calibration-independent view)
        raw_l = leader.bus.sync_read("Present_Position", normalize=False)
        raw_f = follower.bus.sync_read("Present_Position", normalize=False)
        volt = follower.bus.sync_read("Present_Voltage", normalize=False)
        cur = follower.bus.sync_read("Present_Current", normalize=False)
        rows.append([t0 - t_start] + [act[f"{j}.pos"] for j in joints] + [obs[f"{j}.pos"] for j in joints]
                    + [raw_l[j] for j in joints] + [raw_f[j] for j in joints]
                    + [min(volt.values()) / 10] + [cur[j] for j in joints])
        dt = time.perf_counter() - t0
        time.sleep(max(0, 1 / args.fps - dt))
except KeyboardInterrupt:
    print("조기 종료")
finally:
    follower.disconnect(); leader.disconnect()

with open(csv_path, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["t"] + [f"cmd_{j}" for j in joints] + [f"pos_{j}" for j in joints]
               + [f"rawL_{j}" for j in joints] + [f"rawF_{j}" for j in joints]
               + ["volt_min"] + [f"cur_{j}" for j in joints])
    w.writerows(rows)

n = len(rows); dur = rows[-1][0] - rows[0][0] if n > 1 else 0
dts = [rows[i + 1][0] - rows[i][0] for i in range(n - 1)]
vi = 1 + 4 * len(joints)
volts = [r[vi] for r in rows]
print(f"\n샘플 {n}개, {dur:.1f}s, 루프 {n / dur if dur else 0:.1f}Hz, 루프 간격 max {max(dts) * 1000 if dts else 0:.0f}ms")
print(f"팔로워 버스 전압: min {min(volts):.1f}V / mean {st.mean(volts):.2f}V   관절별 최대 전류(raw): "
      + ", ".join(f"{j}={max(r[vi + 1 + k] for r in rows)}" for k, j in enumerate(joints)))
print(f"{'joint':14s}{'cmd range':>12s}{'|err| mean':>11s}{'|err| p95':>10s}{'|err| max':>10s}{'cmd step max':>13s}{'pos step max':>13s}{'reversals':>10s}{'stalls':>7s}")
for k, j in enumerate(joints):
    cmd = [r[1 + k] for r in rows]; pos = [r[1 + len(joints) + k] for r in rows]
    err = [abs(c - p) for c, p in zip(cmd, pos)]
    err_sorted = sorted(err)
    cmd_step = max(abs(cmd[i + 1] - cmd[i]) for i in range(n - 1))
    pos_step = max(abs(pos[i + 1] - pos[i]) for i in range(n - 1))
    reversals = sum(1 for i in range(n - 1)
                    if abs(cmd[i] - pos[i]) > 3 and (pos[i + 1] - pos[i]) * (cmd[i] - pos[i]) < 0 and abs(pos[i + 1] - pos[i]) > 1.5)
    stalls = sum(1 for i in range(n - 1) if abs(cmd[i] - pos[i]) > 15 and abs(cmd[i + 1] - cmd[i]) < 0.5 and abs(pos[i + 1] - pos[i]) < 0.3)
    print(f"{j:14s}{min(cmd):5.0f}..{max(cmd):4.0f}{st.mean(err):11.1f}{err_sorted[int(0.95 * (n - 1))]:10.1f}{max(err):10.1f}{cmd_step:13.1f}{pos_step:13.1f}{reversals:10d}{stalls:7d}")
print("\n단위: 정규화 값(-100..100). reversals = 팔로워가 목표 반대 방향으로 움직인 프레임 수(정상은 0~수 개), "
      "stalls = 목표가 멈춰 있는데 15 이상 못 따라간 프레임 수. cmd step max가 크면 리더 읽기가 튄 것.")
print(f"CSV: {csv_path}")
