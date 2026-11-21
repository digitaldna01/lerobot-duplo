"""
X-VLA 학습을 몇 스텝만 돌려 GPU 최대 메모리와 스텝 시간을 잰다. 팔을 움직이지 않는다 (하드웨어 없음).

학습 인자는 armconfig.xvla_train_args 에서 그대로 가져오고, 스텝 수·로그 간격·체크포인트 저장·출력 위치만 바꾼다.
출력은 duplo/outputs/probe/<이름>-<시각>/ 와 옆의 .log (git-ignored). 데이터셋은 읽기만 한다.
메모리는 nvidia-smi 의 프로세스 사용량 최댓값 (CUDA 컨텍스트 포함). 데스크톱 앱이 약 1.3 GiB 를 쓰므로
남은 여유는 nvidia-smi 로 같이 본다.

2026-11-21 실측 (RTX 3080, duplo/stage2_pick, bf16):
    frozen_vlm bs8: 6.1 GiB, 0.26 s/step (학습 311 M / 전체 879 M)
    full bs2: 8.4 GiB, 0.19 s/step;  full bs8: OOM

사용:
    uv run python duplo/tools/train_vram_probe.py --mode frozen_vlm
    uv run python duplo/tools/train_vram_probe.py --mode full --batch-size 2 --steps 20
"""

import argparse
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import armconfig  # noqa: E402

PROBE_ROOT = Path("duplo/outputs/probe")


def process_gpu_mib(nvidia_smi: str, pid: int) -> int:
    out = subprocess.run(
        [nvidia_smi, "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout
    for line in out.splitlines():
        p, _, mem = line.partition(",")
        if p.strip() == str(pid):
            return int(mem.strip())
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo-id", default="duplo/stage2_pick")
    ap.add_argument("--mode", choices=sorted(armconfig.XVLA_MODES), default="frozen_vlm")
    ap.add_argument("--batch-size", type=int, default=None, help="기본: 모드 기본값")
    ap.add_argument("--steps", type=int, default=20)
    ap.add_argument("--init", default=armconfig.XVLA_BASE)
    args = ap.parse_args()

    nvidia_smi = shutil.which("nvidia-smi") or sys.exit("nvidia-smi 없음")
    lerobot_train = shutil.which("lerobot-train") or str(Path(sys.executable).parent / "lerobot-train")
    name = f"xvla-{args.mode}-bs{args.batch_size or armconfig.XVLA_MODES[args.mode]['batch_size']}"
    out_dir = PROBE_ROOT / f"{name}-{time.strftime('%Y%m%d-%H%M%S')}"
    PROBE_ROOT.mkdir(parents=True, exist_ok=True)
    log_path = out_dir.with_suffix(".log")
    train_args = armconfig.xvla_train_args(
        args.repo_id,
        job_name=out_dir.name,
        steps=args.steps,
        mode=args.mode,
        init=args.init,
        output_dir=str(out_dir),
        batch_size=args.batch_size,
        log_freq=5,
        save_checkpoint=False,
    )
    print(f"{name}: {args.steps} 스텝, 로그 {log_path}")
    peak = 0
    with log_path.open("w") as log:
        proc = subprocess.Popen([lerobot_train, *train_args], stdout=log, stderr=subprocess.STDOUT)
        while proc.poll() is None:
            peak = max(peak, process_gpu_mib(nvidia_smi, proc.pid))
            time.sleep(0.5)
    text = log_path.read_text(errors="replace")
    steps = re.findall(r"updt_s:([0-9.]+)", text)
    learnable = re.search(r"num_learnable_params=(\d+)", text)
    total = re.search(r"num_total_params=(\d+)", text)
    oom = "OutOfMemoryError" in text or "out of memory" in text
    print(f"종료 코드 {proc.returncode}, OOM {oom}")
    print(f"GPU 최대 {peak} MiB ({peak / 1024:.1f} GiB)")
    if steps:
        print(f"스텝 시간 (마지막 3 회 로그) {', '.join(steps[-3:])} s")
    if learnable and total:
        print(f"학습 파라미터 {int(learnable.group(1)) / 1e6:.0f} M / 전체 {int(total.group(1)) / 1e6:.0f} M")
    if proc.returncode != 0 and not oom:
        print("\n".join(line for line in text.splitlines() if "Error" in line)[-1500:])


if __name__ == "__main__":
    main()
