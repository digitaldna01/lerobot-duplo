"""rerun 뷰어가 이 머신에서 멀쩡한지 하드웨어 없이 판정한다 (2026-09-27 JPEG 디코드 멈춤 진단에서 나온 도구).

    uv run python duplo/tools/rerun_viewer_check.py              # raw 와 jpeg 를 각각 30 s
    uv run python duplo/tools/rerun_viewer_check.py jpeg --seconds 20
    uv run python duplo/tools/rerun_viewer_check.py raw --cameras   # 합성 이미지 대신 실제 카메라 (top, wrist)

lerobot 의 log_rerun_data 로 640x480 이미지 두 장 + 관절 스칼라 12 개를 30 Hz 로 보내면서, 뷰어 프로세스의
스레드별 CPU 와 메인 스레드 상태를 /proc 에서 1 초마다 읽는다. 판정:
  정상: 메인 스레드(rerun)가 R 이거나 drm_syncobj 대기(GPU vsync) 를 오가며 렌더링, 워커(rayon-N)는 분산.
  멈춤: rayon 스레드 하나가 100 % R 로 고정되고 메인 스레드는 futex 에서 잠듦 → 화면이 안 그려지고
        GNOME "응답 없음" 창, 몇십 초 뒤 SDK 의 `Sender has been blocked` 경고.
rerun-sdk 0.33.1: raw 정상, jpeg(--display_compressed_images) 멈춤. 뷰어 0.31.1 은 jpeg 도 정상.
"""

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import armconfig as cfg  # noqa: E402

from lerobot.utils.rerun_visualization import init_rerun, log_rerun_data, shutdown_rerun  # noqa: E402

CLK = os.sysconf("SC_CLK_TCK")
PGREP = shutil.which("pgrep") or "/usr/bin/pgrep"
PKILL = shutil.which("pkill") or "/usr/bin/pkill"


def _viewer_pid() -> int | None:
    out = subprocess.run([PGREP, "-f", "rerun_cli/rerun"], capture_output=True, text=True).stdout.split()
    return int(out[-1]) if out else None


def _thread_ticks(pid: int) -> dict[int, tuple[str, str, int]]:
    """tid -> (이름, 상태, utime+stime)"""
    out = {}
    for t in os.listdir(f"/proc/{pid}/task"):
        try:
            with open(f"/proc/{pid}/task/{t}/stat") as f:
                name, rest = f.read().split("(", 1)[1].rsplit(")", 1)
            parts = rest.split()
            out[int(t)] = (name, parts[0], int(parts[11]) + int(parts[12]))
        except OSError:
            pass
    return out


def _main_wchan(pid: int) -> str:
    try:
        with open(f"/proc/{pid}/wchan") as f:
            return f.read().strip() or "-"
    except OSError:
        return "gone"


def run(mode: str, seconds: float, cameras: bool) -> bool:
    init_rerun(session_name=f"viewer_check_{mode}")
    cams = {}
    if cameras:
        from lerobot.cameras.opencv import OpenCVCamera, OpenCVCameraConfig

        for cam_name in ("top", "wrist"):
            c = cfg.CAMERAS[cam_name]
            cam = OpenCVCamera(
                OpenCVCameraConfig(
                    index_or_path=Path(c["index_or_path"]),
                    width=640,
                    height=480,
                    fps=30,
                    fourcc="MJPG",
                    v4l2_controls=c["v4l2_controls"],
                )
            )
            cam.connect()
            cams[cam_name] = cam
    time.sleep(2)  # 뷰어가 뜰 시간
    pid = _viewer_pid()
    if pid is None:
        print("뷰어 프로세스를 못 찾음")
        return False
    prev = _thread_ticks(pid)
    t0 = time.perf_counter()
    n = 0
    last = t0
    pinned = 0  # rayon 스레드 하나가 ~100 % 인 초
    samples = 0
    while time.perf_counter() - t0 < seconds:
        t = time.perf_counter()
        img = np.zeros((480, 640, 3), dtype=np.uint8)
        img[:, : (n * 7) % 640] = (n % 255, 120, 200)
        img[::8, :] = 255
        obs: dict[str, Any] = {f"{j}.pos": float((n + i * 10) % 90) for i, j in enumerate(cfg.MOTORS)}
        obs["top"], obs["wrist"] = img, img[::-1].copy()
        for cn, cam in cams.items():
            obs[cn] = cam.async_read(timeout_ms=500)
        act = {f"{j}.pos": float((n + i * 10) % 90) for i, j in enumerate(cfg.MOTORS)}
        log_rerun_data(observation=obs, action=act, compress_images=(mode == "jpeg"))
        n += 1
        if t - last >= 1.0:
            cur = _thread_ticks(pid)
            hot = sorted(
                ((v[2] - prev.get(k, ("", "", v[2]))[2], v[0], v[1]) for k, v in cur.items()), reverse=True
            )[:3]
            top_ticks, top_name, top_state = hot[0]
            main = next((f"{v[1]}/{_main_wchan(pid)}" for k, v in cur.items() if k == pid), "?")
            if top_name.startswith("rayon") and top_ticks >= 0.9 * CLK:
                pinned += 1
            samples += 1
            print(
                f"  t={t - t0:4.0f}s main={main:38s} hot=" + " ".join(f"{nm}:{tk}{st}" for tk, nm, st in hot),
                flush=True,
            )
            prev, last = cur, t
        time.sleep(max(0, 1 / 30 - (time.perf_counter() - t)))
    for cam in cams.values():
        cam.disconnect()
    shutdown_rerun()
    subprocess.run([PKILL, "-f", "rerun_cli/rerun"], check=False)
    hung = samples > 0 and pinned >= 0.6 * samples
    print(
        f"{mode}: {'멈춤 (rayon 스레드 고정 ' + str(pinned) + '/' + str(samples) + ' s)' if hung else '정상'}"
    )
    return not hung


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("modes", nargs="*", default=["raw", "jpeg"], choices=["raw", "jpeg"])
    ap.add_argument("--seconds", type=float, default=30)
    ap.add_argument("--cameras", action="store_true", help="합성 이미지 대신 실제 카메라")
    args = ap.parse_args()
    ok = True
    for m in args.modes:
        print(f"== {m} ({args.seconds:.0f} s)")
        ok &= run(m, args.seconds, args.cameras)
        time.sleep(2)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
