"""Opt-in gripper experiment: offline CSV replay or user-run, camera-free teleop.

No hardware is imported/opened by --help or --replay. Replay is counterfactual:
recorded positions/current do not respond to the newly computed targets.
"""

import argparse
import csv
import json
import logging
import math
import time
from dataclasses import asdict
from pathlib import Path

try:  # imported as duplo.tools.gripper_guard_trial (tests)
    from duplo.tools import armconfig
    from duplo.tools.gripper_guard import GripperGuard, GuardConfig
except ImportError:  # run as a script: `python duplo/tools/gripper_guard_trial.py`
    import armconfig
    from gripper_guard import GripperGuard, GuardConfig


FIELDS = ["t", "leader_gripper", "position_gripper", "current_raw", "target_gripper", "state", "contact"]


def replay(source: Path, destination: Path, config: GuardConfig):
    guard = GripperGuard(config)
    with source.open(newline="") as src, destination.open("x", newline="") as dst:
        reader = csv.DictReader(src)
        writer = csv.writer(dst)
        writer.writerow(FIELDS)
        for row in reader:
            t, leader, position, current = (
                float(row[key]) for key in ("t", "cmd_gripper", "pos_gripper", "cur_gripper")
            )
            result = guard.step(t, leader, position, current)
            writer.writerow(
                [t, leader, position, current, result.target, result.state, result.contact_position]
            )
    print(f"Offline replay: {destination}; 실제 힘·안전성 검증 결과가 아닙니다.")


def control_loop(leader, follower, guard, writer, stream, seconds, fps):
    start = time.monotonic()
    while time.monotonic() - start < seconds:
        read_start = time.monotonic()
        action = leader.get_action()
        obs = follower.get_observation()
        current = follower.bus.read("Present_Current", "gripper", normalize=False, num_retry=2)
        now = time.monotonic()
        if now - read_start > guard.config.max_sample_gap:
            raise RuntimeError("Sensor reads took too long; no new command sent")
        result = guard.step(now - start, action["gripper.pos"], obs["gripper.pos"], current)
        commanded = {**action, "gripper.pos": result.target}
        sent = follower.send_action(commanded)
        # Only successful writes are logged as sent commands. Keep original input separately.
        writer.writerow(
            [
                now - start,
                action["gripper.pos"],
                obs["gripper.pos"],
                current,
                sent["gripper.pos"],
                result.state,
                result.contact_position,
            ]
        )
        stream.flush()
        time.sleep(max(0.0, 1 / fps - (time.monotonic() - read_start)))


def teleoperate(destination: Path, config: GuardConfig, seconds: float, fps: float):
    # Hardware dependencies are deliberately loaded only for explicit --teleop.
    from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig
    from lerobot.teleoperators.so_leader import SO101Leader, SO101LeaderConfig

    leader = SO101Leader(SO101LeaderConfig(id=armconfig.LEADER_ID, port=armconfig.LEADER_PORT))
    follower = SO101Follower(
        SO101FollowerConfig(
            id=armconfig.FOLLOWER_ID,
            port=armconfig.FOLLOWER_PORT,
            position_p_coefficient=armconfig.POSITION_P_COEFFICIENT,
        )
    )
    # Open output before touching hardware. Existing files are never overwritten.
    with destination.open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(FIELDS)
        try:
            leader.bus.connect()
            follower.bus.connect()
            if not leader.is_calibrated or not follower.is_calibrated:
                raise RuntimeError("Calibration mismatch; no automatic recalibration in this tool")
            leader.configure()
            follower.configure()
            print("실험 텔레옵 시작 (카메라 없음). Ctrl+C 종료. 그리퍼 위치 단위는 0..100.")
            control_loop(leader, follower, GripperGuard(config), writer, stream, seconds, fps)
        finally:
            # Includes partial connection/configuration failures. Try both buses even if one fails.
            cleanup_failed = False
            for device in (follower, leader):
                if device.bus.is_connected:
                    try:
                        device.bus.disconnect()
                    except Exception:
                        cleanup_failed = True
                        logging.exception("토크 해제/연결 종료 실패: %s", device)
            if cleanup_failed:
                raise RuntimeError("Torque release/port cleanup failed; inspect the logged device errors")
    print(f"실험 CSV: {destination} (학습 데이터셋 아님)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--replay", type=Path, help="teleop_log.py CSV를 장치 없이 재계산")
    mode.add_argument("--teleop", action="store_true", help="실제 팔 구동: 사용자 터미널에서만 실행")
    parser.add_argument("--config", required=True, type=Path, help="GuardConfig JSON; 검증된 기본값 없음")
    parser.add_argument("--output", required=True, type=Path, help="새 CSV 경로 (덮어쓰기 금지)")
    parser.add_argument("--seconds", type=float, default=15)
    parser.add_argument("--fps", type=float, default=30)
    args = parser.parse_args()
    config = GuardConfig(**json.loads(args.config.read_text()))
    if not all(math.isfinite(v) and v > 0 for v in (args.seconds, args.fps)):
        parser.error("seconds/fps must be finite and positive")
    if 1 / args.fps >= config.max_sample_gap:
        parser.error("max_sample_gap must exceed the requested loop interval")
    print("Explicit experimental configuration:", asdict(config))
    try:
        if args.replay:
            replay(args.replay, args.output, config)
        else:
            teleoperate(args.output, config, args.seconds, args.fps)
    except KeyboardInterrupt:
        print("사용자 중단; 연결된 팔의 토크 해제 및 종료를 시도했습니다.")


if __name__ == "__main__":
    main()
