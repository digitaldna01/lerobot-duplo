"""
카메라 캡처 안정성 측정. Stage 0 "camera frame drops" 측정에 쓴다.

    python duplo/tools/camera_test.py /dev/video0,/dev/video2 640 480 30     # 두 대 동시 30초
    STAGGER=3 python duplo/tools/camera_test.py ...                          # 열기를 3초 간격으로

출력: 실제 fps, read 실패 수, 프레임 간격 p50/p99/max(ms), 50ms 넘는 간격 수(=드롭).
MJPEG 로 강제한다. YUYV 는 640x480 을 넘으면 30fps 가 안 나온다.

2026-09-20 WSL2 결과: 한 대는 29.7fps 안정, 두 대 동시는 항상 한 대가 USB 리셋으로 떨어짐
(vhci_hcd 가 isochronous 프레임 스케줄링을 구현하지 않음). 컨트롤러 분리, 해상도 축소,
uvcvideo quirks=0x80 모두 효과 없음. DESKTOP-SETUP.md 참고.
"""

import os
import sys
import threading
import time

import cv2

MAX_READ_FAILS = 30
DROP_GAP_S = 0.05


def run(dev: str, width: int, height: int, secs: float, out: dict[str, str]) -> None:
    cap = cv2.VideoCapture(dev, cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    cap.set(cv2.CAP_PROP_FPS, 30)
    if not cap.isOpened():
        out[dev] = "open failed"
        return
    for _ in range(10):  # warm-up
        cap.read()

    n = fails = 0
    gaps: list[float] = []
    shape = None
    t0 = t_prev = time.perf_counter()
    while time.perf_counter() - t0 < secs:
        ok, frame = cap.read()
        t = time.perf_counter()
        if ok:
            n += 1
            gaps.append(t - t_prev)
            t_prev = t
            shape = frame.shape
        else:
            fails += 1
            if fails > MAX_READ_FAILS:
                break
    cap.release()

    if not gaps:
        out[dev] = f"no frames (fails={fails})"
        return
    gaps.sort()
    p50 = gaps[len(gaps) // 2] * 1000
    p99 = gaps[int(len(gaps) * 0.99)] * 1000
    drops = sum(g > DROP_GAP_S for g in gaps)
    out[dev] = (
        f"{shape} fps={n / secs:.1f} read_fail={fails} "
        f"gap_ms p50={p50:.0f} p99={p99:.0f} max={gaps[-1] * 1000:.0f} gaps>50ms={drops}"
    )


def main() -> None:
    devs = sys.argv[1].split(",")
    width, height, secs = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    stagger = float(os.environ.get("STAGGER", "0"))

    out: dict[str, str] = {}
    threads = [threading.Thread(target=run, args=(d, width, height, secs, out)) for d in devs]
    for t in threads:
        t.start()
        time.sleep(stagger)
    for t in threads:
        t.join()
    for d in devs:
        print(f"{width}x{height} {d}: {out.get(d)}")


if __name__ == "__main__":
    main()
