"""
모터 통신 지연 벤치마크 — 읽기만 하고 토크를 켜지 않으므로 팔이 움직이지 않는다.

녹화 루프의 패킷 패턴(팔로워 위치 읽기 + 리더 위치 읽기)을 30 Hz로 반복하며 sync_read 한 번의
지연 분포와 통신 실패(타임아웃 → 재시도) 횟수를 찍는다. "Record loop slower than 30 Hz" 경고의
원인이 모터 통신인지 가리는 용도.

    uv run python duplo/tools/motor_latency_bench.py                 # 베이스라인 쌍, 30초
    uv run python duplo/tools/motor_latency_bench.py --seconds 60

2026-09-20 WSL2(usbipd 경유) 기준값: 두 팔 읽기 합계 p50 2.6 / p95 16 / p99 33 / max 113 ms,
30 ms 초과 11/892, 통신 실패 0 → 패킷 유실이 아니라 USB/IP 왕복 지연의 흔들림.
네이티브 리눅스 기대값: p99 < 5 ms, max < 10 ms.
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import armconfig  # noqa: E402

from lerobot.motors import Motor, MotorNormMode  # noqa: E402
from lerobot.motors.feetech import FeetechMotorsBus  # noqa: E402
from lerobot.utils.robot_utils import precise_sleep  # noqa: E402


def make_bus(port: str) -> FeetechMotorsBus:
    motors = {n: Motor(i + 1, "sts3215", MotorNormMode.DEGREES) for i, n in enumerate(armconfig.MOTORS)}
    bus = FeetechMotorsBus(port=port, motors=motors)
    bus.connect(handshake=True)
    return bus


def stats(ms: list[float]) -> str:
    ms = sorted(ms)

    def p(q: float) -> float:
        return ms[min(len(ms) - 1, int(q * len(ms)))]

    return (
        f"n={len(ms)} p50 {p(0.5):5.2f} p95 {p(0.95):5.2f} p99 {p(0.99):5.2f} max {ms[-1]:6.1f} ms"
        f" | >10ms {sum(m > 10 for m in ms)} | >30ms {sum(m > 30 for m in ms)}"
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seconds", type=float, default=30)
    ap.add_argument("--fps", type=float, default=30)
    args = ap.parse_args()

    buses = {"follower": make_bus(armconfig.FOLLOWER_PORT), "leader": make_bus(armconfig.LEADER_PORT)}
    for name, bus in buses.items():
        torque = bus.sync_read("Torque_Enable", normalize=False)
        print(f"{name:8s} {bus.port}: torque {list(torque.values())}")

    # 통신 실패(= 타임아웃 후 재시도)를 버스별로 센다.
    fails = dict.fromkeys(buses, 0)
    for name, bus in buses.items():
        orig = bus._is_comm_success

        def wrapped(comm, _orig=orig, _name=name):
            ok = _orig(comm)
            if not ok:
                fails[_name] += 1
            return ok

        bus._is_comm_success = wrapped

    lat: dict[str, list[float]] = {k: [] for k in buses}
    iters: list[float] = []
    t_end = time.perf_counter() + args.seconds
    while time.perf_counter() < t_end:
        t0 = time.perf_counter()
        for name, bus in buses.items():
            s = time.perf_counter()
            bus.sync_read("Present_Position", num_retry=2, normalize=False)
            lat[name].append((time.perf_counter() - s) * 1e3)
        dt = time.perf_counter() - t0
        iters.append(dt * 1e3)
        precise_sleep(max(1 / args.fps - dt, 0))

    for bus in buses.values():
        bus.disconnect(disable_torque=False)

    for name in lat:
        print(f"sync_read {name:8s}: {stats(lat[name])}")
    print(f"both reads/iter  : {stats(iters)}")
    print("comm failures (timeout -> retry):", fails)
    worst = sorted(enumerate(iters), key=lambda x: -x[1])[:5]
    print("largest iterations (idx, ms):", [(i, round(m, 1)) for i, m in worst])


if __name__ == "__main__":
    main()
