"""
π0.5 LeRobot 체크포인트를 RTX 3080 (10 GB) 에 올리는 로더. 팔을 움직이지 않는다.

왜 필요한가 (2026-11-21 실측): `PI05Policy.from_pretrained` 는 모델 전체(bf16 + float32 vision tower,
41.4 억 개, 가중치 8.71 GiB)를 만든 뒤 GPU 로 옮겨서 로드 전에 OOM 이 난다. 그 안에는 행동 예측에 쓰이지
않는 텍스트용 `lm_head` 가 두 개 (PaliGemma 5.27 억, action expert 2.63 억) 들어 있다.
이 로더는 CPU 에서 bf16 으로 만들고 (RAM 약 9 GB), 두 `lm_head` 를 떼고, vision tower 를 bf16 으로 바꾸고,
safetensors 를 텐서 하나씩 읽어 채운 뒤 6.47 GiB 만 GPU 로 옮긴다. 키 규칙은
`PI05Policy.from_pretrained` / `_fix_pytorch_state_dict_keys` 와 같다.
`paligemma_with_expert` 밖의 행동·시간 투영층은 LeRobot 처럼 float32 로 둔다 (bf16 이면 dtype 에러).

Project-IRA V4_Lego 030000 (계획서 §5 의 대안 2): 텐서 813 개 중 811 개 로드 (두 lm_head 만 뺌), 누락 0,
rollout 경로 161 ms / 50 행동, 최대 6.6 GiB. 처리기(토크나이저 google/paligemma-3b-pt-224)는 승인이 필요한
저장소라 `hf auth login` 이 되어 있어야 한다.

사용 (단독 실행은 로드 결과만 출력):
    uv run python duplo/tools/pi05_trimmed.py <checkpoint_dir>
지연 측정은 policy_latency.py --pi05-trim 으로.
"""

import json
import re
import sys
import time
from pathlib import Path
from typing import Any

import torch
from safetensors import safe_open
from torch import nn

from lerobot.configs.policies import PreTrainedConfig
from lerobot.policies.pi05.modeling_pi05 import PI05Policy

_EMBED = "model.paligemma_with_expert.paligemma.model.language_model.embed_tokens.weight"
_EXPERT_NORM = re.compile(
    r"model\.paligemma_with_expert\.gemma_expert\.model\."
    r"(layers\.\d+\.(input_layernorm|post_attention_layernorm)|norm)\.weight$"
)


def load_pi05_trimmed(checkpoint_dir: str | Path, device: str = "cuda") -> tuple[PI05Policy, dict[str, Any]]:
    """체크포인트를 불러 (policy, 로드 보고) 를 돌려준다. policy.config.device 는 device 로 바뀐다."""
    ckpt = Path(checkpoint_dir)
    report: dict[str, Any] = {}
    t0 = time.perf_counter()
    cfg = PreTrainedConfig.from_pretrained(ckpt)
    cfg.device = "cpu"
    torch.set_default_dtype(torch.bfloat16)
    try:
        policy = PI05Policy(cfg)
    finally:
        torch.set_default_dtype(torch.float32)
    for name, child in policy.model.named_children():
        if name != "paligemma_with_expert":
            child.to(torch.float32)
    pwe = policy.model.paligemma_with_expert
    pwe.paligemma.lm_head = nn.Identity()
    pwe.gemma_expert.lm_head = nn.Identity()
    pwe.paligemma.model.vision_tower.to(torch.bfloat16)
    pwe.paligemma.model.multi_modal_projector.to(torch.bfloat16)
    report["build_s"] = round(time.perf_counter() - t0, 1)

    params = dict(policy.named_parameters())
    bufs = dict(policy.named_buffers())
    adarms = getattr(pwe.gemma_expert.config, "use_adarms", False)
    loaded: set[str] = set()
    skipped: list[str] = []
    unexpected: list[str] = []
    mismatched: list[tuple[str, list[int], list[int]]] = []
    t0 = time.perf_counter()
    with safe_open(str(ckpt / "model.safetensors"), framework="pt", device="cpu") as f:
        keys = list(f.keys())
        has_embed = any(k.endswith("language_model.embed_tokens.weight") for k in keys)
        for k in keys:
            key = k if k.startswith("model.") else f"model.{k}"
            if key.endswith("paligemma.lm_head.weight"):
                if has_embed:
                    skipped.append(k)
                    continue
                key = _EMBED  # OpenPI 원본은 묶인 임베딩을 lm_head 에만 저장한다
            if key.endswith("gemma_expert.lm_head.weight") or (adarms and _EXPERT_NORM.match(key)):
                skipped.append(k)
                continue
            key = key.replace("model.action_time_mlp_in.", "model.time_mlp_in.")
            key = key.replace("model.action_time_mlp_out.", "model.time_mlp_out.")
            if key.startswith("model.state_proj."):
                skipped.append(k)
                continue
            target = params.get(key, bufs.get(key))
            if target is None:
                unexpected.append(k)
                continue
            tensor = f.get_tensor(k)
            if tuple(tensor.shape) != tuple(target.shape):
                mismatched.append((k, list(tensor.shape), list(target.shape)))
                continue
            with torch.no_grad():
                target.copy_(tensor)
            loaded.add(key)
    missing = [k for k in params if k not in loaded]
    report.update(
        load_s=round(time.perf_counter() - t0, 1),
        keys_in_file=len(keys),
        loaded=len(loaded),
        skipped=skipped,
        unexpected=unexpected,
        mismatched=mismatched,
        missing=missing,
    )
    if missing or unexpected or mismatched:
        raise RuntimeError(f"π0.5 체크포인트 로드 불일치: {json.dumps(report)[:2000]}")
    policy.to(device)
    policy.config.device = device
    policy.eval()
    report["weights_GiB"] = round(sum(p.numel() * p.element_size() for p in policy.parameters()) / 2**30, 2)
    return policy, report


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    _, rep = load_pi05_trimmed(sys.argv[1])
    print(json.dumps(rep, indent=1))
