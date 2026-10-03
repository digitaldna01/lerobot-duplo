"""
rollout 데이터셋에서 ACT 청크 경계의 목표 튐을 측정한다. 하드웨어 없음 (데이터셋만 읽는다).

왜: chunk_size = n_action_steps = 100 이면 정책은 100 프레임(30 Hz 에서 3.3 s)마다 한 번 새 계획을 세우고
그 사이는 열린 루프로 실행한다. 새 계획으로 갈아타는 프레임에서 목표가 튀고, rollout 은 매번 비슷한 속도로
진행되므로 이 경계가 매번 같은 작업 단계(2026-09-27 에는 쌓기 직전)에 떨어진다.
notes/act-chunk-boundary-analysis.md 참고.

출력:
  1. 팔 5 관절 |Δaction| 합의 평균: 100 프레임 경계 vs 그 밖 (temporal ensembling 이 켜져 있으면 비율 ≈ 1 이어야 한다)
  2. 에피소드별 브릭 운반(hold) 구간, 놓은 프레임, 놓기 직전 2 s 안에 든 경계

실행:
  uv run python duplo/tools/chunk_boundary_report.py duplo/rollout_act100_50k
  uv run python duplo/tools/chunk_boundary_report.py duplo/rollout_act100_50k duplo/rollout_act100_50k_te   # 비교
"""

import argparse
import glob
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import armconfig  # noqa: E402

ARM = slice(0, 5)
GRIPPER = 5
CHUNK = 100  # 학습 때 chunk_size. 다른 값으로 학습했으면 --chunk 로 준다
HOLD_RANGE = (12.0, 24.0)  # 그리퍼가 브릭을 쥔 상태 (2026-09-27 실측 접촉 16~18 %)


def load(repo_id: str) -> pd.DataFrame:
    root = armconfig.dataset_root(repo_id)
    files = sorted(glob.glob(os.path.join(root, "data", "**", "*.parquet"), recursive=True))
    if not files:
        sys.exit(f"데이터 없음: {root}")
    return pd.concat([pd.read_parquet(f) for f in files]).sort_values("index").reset_index(drop=True)


def longest_hold(gripper: np.ndarray) -> tuple[int, int]:
    """그리퍼가 HOLD_RANGE 안에 머문 가장 긴 구간 [start, end). 운반 구간으로 본다."""
    inside = (gripper > HOLD_RANGE[0]) & (gripper < HOLD_RANGE[1])
    best, i = (0, 0), 0
    while i < len(inside):
        if inside[i]:
            j = i
            while j < len(inside) and inside[j]:
                j += 1
            if j - i > best[1] - best[0]:
                best = (i, j)
            i = j
        else:
            i += 1
    return best


def report(repo_id: str, chunk: int) -> None:
    df = load(repo_id)
    action = np.stack(df["action"].values)
    state = np.stack(df["observation.state"].values)
    ep = df["episode_index"].to_numpy()
    fi = df["frame_index"].to_numpy()

    step = np.zeros(len(df))
    for e in np.unique(ep):
        m = np.where(ep == e)[0]
        step[m[1:]] = np.abs(np.diff(action[m, ARM], axis=0)).sum(1)
    at_boundary = (fi % chunk == 0) & (fi > 0)
    elsewhere = (fi % chunk != 0) & (fi > 0)
    b, o = step[at_boundary].mean(), step[elsewhere].mean()

    print(f"\n=== {repo_id}: {len(np.unique(ep))} 에피소드, {len(df)} 프레임 (청크 {chunk})")
    print(f"팔 |Δaction| 합 (deg/frame): 경계 {b:.2f}  그 밖 {o:.2f}  비율 {b / o:.1f}x")
    print("ep  길이(s)  운반 구간      놓은 프레임  놓기 전 2 s 안의 경계(점프 deg)")
    for e in np.unique(ep):
        m = np.where(ep == e)[0]
        h0, h1 = longest_hold(state[m, GRIPPER])
        release = int(fi[m][min(h1, len(m) - 1)])
        window = [
            (int(f), round(float(step[m][k]), 1))
            for k, f in enumerate(fi[m])
            if f % chunk == 0 and release - 60 <= f < release
        ]
        print(
            f"{e:2d}  {len(m) / armconfig.CAMERA_KW['fps']:6.1f}  {int(fi[m][h0]):4d}-{int(fi[m][max(h1 - 1, 0)]):4d}"
            f"     {release:5d}        {window}"
        )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo_ids", nargs="+", help="rollout 데이터셋 repo_id (예: duplo/rollout_act100_50k)")
    ap.add_argument("--chunk", type=int, default=CHUNK, help="학습 때 chunk_size (기본 100)")
    args = ap.parse_args()
    for r in args.repo_ids:
        report(r, args.chunk)


if __name__ == "__main__":
    main()
