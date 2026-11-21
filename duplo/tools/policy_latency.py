"""
학습된 LeRobot 정책 체크포인트의 청크 추론 지연과 GPU 메모리를 잰다. 팔을 움직이지 않는다 (하드웨어 없음).

lerobot-rollout 과 같은 경로로 잰다: 녹화된 데이터셋 프레임을 로봇이 주는 형태(HWC uint8 이미지, float32 관절값)로
만들고 → prepare_observation_for_inference → 저장된 전처리기 → predict_action_chunk → 저장된 후처리기.
매 측정 전에 policy.reset() 을 해서 청크 경계마다 실제로 치르는 비용을 잰다 (예열 3 회 뒤 N 회).

덤으로 "첫 예측 행동 − 녹화된 행동" 관절별 평균 |오차| 를 "현재 자세 유지 − 녹화된 행동" 과 나란히 낸다.
성공률이 아니라 대략적인 신호다 (2026-11-21: π0.5 Project-IRA 체크포인트 zero-shot 18.2 vs 유지 1.8, wrist_roll 83°).

시작 전에 GPU 사용률을 본다: 다른 프로그램이 GPU 를 쓰면 지연이 부풀려진다
(2026-11-21: 사용률 43 % 에서 π0.5 244 ms, 유휴 상태 다시 재니 165 ms).

2026-11-21 실측 (RTX 3080, duplo/stage2_pick, 유휴 GPU):
    X-VLA (VLM 고정 20 스텝 체크포인트): 93 ms / 30 행동 (p95 97), 최대 1.8 GiB
    π0.5 Project-IRA V4_Lego 030000 (--pi05-trim): 161 ms / 50 행동 (p95 164), 최대 6.6 GiB

사용:
    uv run python duplo/tools/policy_latency.py duplo/outputs/train/<job>/checkpoints/last/pretrained_model
    uv run python duplo/tools/policy_latency.py <π0.5 체크포인트> --pi05-trim \\
        --rename-map '{"observation.images.top": "observation.images.desk_view",
                       "observation.images.wrist": "observation.images.wrist_left"}'
--rename-map 을 주지 않으면 체크포인트에 저장된 맵을 쓴다 (우리가 학습한 X-VLA 는 저장돼 있다).
"""

import argparse
import json
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).parent))
import armconfig  # noqa: E402

from lerobot.configs.policies import PreTrainedConfig  # noqa: E402
from lerobot.datasets.lerobot_dataset import LeRobotDataset  # noqa: E402
from lerobot.policies.factory import get_policy_class, make_pre_post_processors  # noqa: E402
from lerobot.policies.utils import prepare_observation_for_inference  # noqa: E402

GPU_BUSY_PCT = 10  # 이보다 높으면 경고 (다른 프로그램이 GPU 를 쓰는 중)


def gpu_utilization() -> int | None:
    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi is None:
        return None
    out = subprocess.run(
        [nvidia_smi, "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    return int(out.splitlines()[0]) if out else None


def _ms(xs: list[float]) -> dict[str, float]:
    xs = sorted(xs)
    return {
        "median": round(1000 * statistics.median(xs), 1),
        "p95": round(1000 * xs[int(0.95 * (len(xs) - 1))], 1),
        "max": round(1000 * xs[-1], 1),
    }


def _sync() -> float:
    torch.cuda.synchronize()
    return time.perf_counter()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("checkpoint", help="pretrained_model 폴더")
    ap.add_argument("--dataset", default="duplo/stage2_pick", help="프레임을 가져올 데이터셋 (읽기만)")
    ap.add_argument("--episodes", default="0,10,20,30", help="프레임을 고를 에피소드")
    ap.add_argument("-n", type=int, default=30, help="측정 횟수 (예열 3 회 별도)")
    ap.add_argument("--task", default=None, help="지시문 (기본: 데이터셋 task)")
    ap.add_argument("--rename-map", default=None, help="카메라 이름 맵 JSON (기본: 체크포인트에 저장된 맵)")
    ap.add_argument("--pi05-trim", action="store_true", help="π0.5 를 pi05_trimmed 로더로 올린다 (10 GB GPU)")
    args = ap.parse_args()

    out: dict[str, Any] = {"checkpoint": args.checkpoint}
    util = gpu_utilization()
    out["gpu_util_at_start_pct"] = util
    if util is not None and util > GPU_BUSY_PCT:
        print(f"경고: GPU 사용률 {util} % — 다른 프로그램을 닫고 다시 재는 것이 좋다", file=sys.stderr)

    dev = torch.device("cuda")
    if args.pi05_trim:
        from pi05_trimmed import load_pi05_trimmed

        policy, out["load_report"] = load_pi05_trimmed(args.checkpoint)
    else:
        cfg = PreTrainedConfig.from_pretrained(args.checkpoint)
        policy = get_policy_class(cfg.type).from_pretrained(args.checkpoint)
        policy.to(dev).eval()
    overrides: dict[str, Any] = {"device_processor": {"device": "cuda"}}
    if args.rename_map:
        overrides["rename_observations_processor"] = {"rename_map": json.loads(args.rename_map)}
    pre, post = make_pre_post_processors(
        policy.config, pretrained_path=args.checkpoint, preprocessor_overrides=overrides
    )

    eps = [int(e) for e in args.episodes.split(",")]
    ds = LeRobotDataset(args.dataset, root=armconfig.dataset_root(args.dataset), episodes=eps)
    image_keys = [k for k in ds.meta.features if k.startswith("observation.images.")]
    idx = np.linspace(0, len(ds) - 1, args.n + 3).astype(int)

    torch.cuda.reset_peak_memory_stats()
    t_pre: list[float] = []
    t_model: list[float] = []
    t_post: list[float] = []
    t_total: list[float] = []
    err_pred: list[torch.Tensor] = []
    err_hold: list[torch.Tensor] = []
    chunk_shape: list[int] = []
    with torch.inference_mode():
        for j, i in enumerate(idx):
            item = ds[int(i)]
            obs = {k: (item[k].permute(1, 2, 0).numpy() * 255).round().astype(np.uint8) for k in image_keys}
            obs["observation.state"] = item["observation.state"].numpy().astype(np.float32)
            policy.reset()
            a0 = _sync()
            batch = pre(prepare_observation_for_inference(obs, dev, args.task or item["task"], "so_follower"))
            a1 = _sync()
            chunk = policy.predict_action_chunk(batch)
            a2 = _sync()
            actions = post(chunk)
            a3 = _sync()
            chunk_shape = list(chunk.shape)
            if j >= 3:
                t_pre.append(a1 - a0)
                t_model.append(a2 - a1)
                t_post.append(a3 - a2)
                t_total.append(a3 - a0)
            first = (actions[0, 0] if actions.ndim == 3 else actions[0]).float().cpu()
            rec = item["action"].float()
            err_pred.append((first - rec).abs())
            err_hold.append((item["observation.state"].float() - rec).abs())

    out.update(
        task=args.task or item["task"],
        chunk_shape=chunk_shape,
        pre_ms=_ms(t_pre),
        model_ms=_ms(t_model),
        post_ms=_ms(t_post),
        total_ms=_ms(t_total),
        peak_alloc_MiB=torch.cuda.max_memory_allocated() // 2**20,
        first_action_L1=round(torch.stack(err_pred).mean().item(), 2),
        first_action_L1_per_joint=[round(x, 1) for x in torch.stack(err_pred).mean(0).tolist()],
        hold_state_L1=round(torch.stack(err_hold).mean().item(), 2),
        hold_state_L1_per_joint=[round(x, 1) for x in torch.stack(err_hold).mean(0).tolist()],
        joints=armconfig.MOTORS,
    )
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
