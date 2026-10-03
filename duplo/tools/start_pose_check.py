"""
rollout 시작 자세 점검 — 팔로워의 현재 관절값을 읽기만 해서(토크 안 켬, 팔이 움직이지 않는다)
학습 데이터셋 에피소드 첫 프레임들의 범위와 비교한다.

    uv run python duplo/tools/start_pose_check.py                         # 기준: duplo/stage1_trial
    uv run python duplo/tools/start_pose_check.py --dataset duplo/<학습 데이터셋> --margin 5
    uv run python duplo/tools/start_pose_check.py --watch          # 손으로 맞추면서 실시간으로 보기

왜 필요한가: lerobot-rollout(episodic)은 리더 없이 돌기 때문에 에피소드 사이 리셋 때 팔로워를
**프로그램을 켠 순간의 자세**로 되돌린다 (src/lerobot/rollout/configs.py "held at its initial joint
positions captured at startup"). 그 자세가 학습 때 시작 자세 밖이면 모든 에피소드가 처음 보는 입력으로
시작한다. 2026-10-03 rollout_act100_50k_r2: wrist_roll 이 −94° 로 돌아간 채 시작해 5/5 실패
(학습 시작 2.6 ± 3.9°, 범위 −9~17°). 같은 체크포인트가 정상 자세에서는 6/7 성공.

범위 밖 관절이 있으면 종료 코드 1. 팔로워를 손으로 학습 시작 자세로 맞춘 뒤 다시 실행한다.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import armconfig as cfg  # noqa: E402

from lerobot.motors import Motor, MotorCalibration, MotorNormMode  # noqa: E402
from lerobot.motors.feetech import FeetechMotorsBus  # noqa: E402

# 범위 끝에서 이만큼까지는 허용 (도, 그리퍼는 %). 학습 시작 자세 자체가 손으로 맞춘 것이라 편차가 있다.
DEFAULT_MARGIN = 5.0


def training_start_poses(repo_id: str) -> tuple[list[str], np.ndarray]:
    """데이터셋 각 에피소드의 첫 observation.state (영상은 읽지 않는다)."""
    from lerobot.datasets.lerobot_dataset import LeRobotDataset

    ds = LeRobotDataset(repo_id, root=cfg.dataset_root(repo_id))
    h = ds.hf_dataset
    ep = np.asarray(h["episode_index"])
    st = np.asarray(h["observation.state"], dtype=float)
    firsts = np.array([st[np.flatnonzero(ep == e)[0]] for e in sorted(set(ep.tolist()))])
    names = [n.removesuffix(".pos") for n in ds.meta.features["observation.state"]["names"]]
    return names, firsts


def open_follower() -> FeetechMotorsBus:
    """팔로워 버스를 데이터셋과 같은 단위(관절 도, 그리퍼 0~100 %)로 연다. 토크는 건드리지 않는다."""
    arm = cfg.BASELINE_FOLLOWER
    cal_file = (
        Path(os.getenv("HF_LEROBOT_CALIBRATION", Path.home() / ".cache/huggingface/lerobot/calibration"))
        / arm.calibration_subdir
        / f"{cfg.FOLLOWER_ID}.json"
    )
    calibration = {k: MotorCalibration(**v) for k, v in json.loads(cal_file.read_text()).items()}
    motors = {
        n: Motor(i + 1, "sts3215", MotorNormMode.RANGE_0_100 if n == "gripper" else MotorNormMode.DEGREES)
        for i, n in enumerate(cfg.MOTORS)
    }
    bus = FeetechMotorsBus(port=cfg.FOLLOWER_PORT, motors=motors, calibration=calibration)
    bus.connect(handshake=True)
    return bus


def judge(now: dict[str, float], names: list[str], starts: np.ndarray, margin: float) -> list[str]:
    """범위 밖 관절 이름 목록."""
    return [
        n
        for j, n in enumerate(names)
        if not (starts[:, j].min() - margin <= now[n] <= starts[:, j].max() + margin)
    ]


def watch(bus: FeetechMotorsBus, names: list[str], starts: np.ndarray, margin: float) -> int:
    """손으로 자세를 맞추는 동안 0.3 s 마다 한 줄로 보여 준다. Ctrl+C 로 끝내면 마지막 판정으로 종료."""
    mean = starts.mean(axis=0)
    print(
        "팔로워를 손으로 움직이세요 (토크 꺼진 상태). 값이 '학습 평균' 쪽으로 가면 맞는 방향. Ctrl+C 로 끝."
    )
    print("  ".join(f"{n[:11]:>11s}" for n in names) + "   (현재 / 평균과의 차이)")
    bad: list[str] = []
    try:
        while True:
            pos = bus.sync_read("Present_Position", num_retry=2)
            now = {n: float(pos[n]) for n in names}
            bad = judge(now, names, starts, margin)
            cells = []
            for j, n in enumerate(names):
                flag = "!" if n in bad else " "
                cells.append(f"{flag}{now[n]:6.1f}/{now[n] - mean[j]:+4.0f}")
            print(
                "\r" + "  ".join(f"{c:>11s}" for c in cells) + ("   OK  " if not bad else "   맞추는 중"),
                end="",
                flush=True,
            )
            time.sleep(0.3)
    except KeyboardInterrupt:
        print()
    print("최종: " + ("시작 자세 OK" if not bad else f"범위 밖 {', '.join(bad)}"))
    return 0 if not bad else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", default="duplo/stage1_trial", help="정책을 학습한 데이터셋")
    ap.add_argument("--margin", type=float, default=DEFAULT_MARGIN, help="학습 범위 바깥 허용치 (도 / %%)")
    ap.add_argument("--watch", action="store_true", help="손으로 맞추는 동안 실시간 표시 (Ctrl+C 로 끝)")
    args = ap.parse_args()

    names, starts = training_start_poses(args.dataset)
    bus = open_follower()
    try:
        if args.watch:
            return watch(bus, names, starts, args.margin)
        pos = bus.sync_read("Present_Position", num_retry=2)
    finally:
        bus.disconnect(disable_torque=False)
    now = {n: float(pos[n]) for n in names}
    bad = judge(now, names, starts, args.margin)

    print(
        f"팔로워 {cfg.FOLLOWER_PORT} 현재 자세 vs {args.dataset} 에피소드 시작 {len(starts)}개 (허용 ±{args.margin:g})"
    )
    print(f"{'관절':14s} {'현재':>8s} {'학습 평균':>9s} {'학습 범위':>17s}  판정")
    for j, n in enumerate(names):
        mark = "OK" if n not in bad else f"벗어남 ({now[n] - starts[:, j].mean():+.0f} vs 평균)"
        print(
            f"{n:14s} {now[n]:8.1f} {starts[:, j].mean():9.1f} {starts[:, j].min():7.1f} ~ {starts[:, j].max():6.1f}  {mark}"
        )
    if bad:
        print(
            f"\n시작 자세가 학습 범위 밖: {', '.join(bad)}. `--watch` 로 보면서 손으로 맞춘 뒤 다시 확인한다."
        )
        return 1
    print("\n시작 자세 OK. 이 상태로 lerobot-rollout 을 시작하면 리셋 때도 이 자세로 돌아온다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
