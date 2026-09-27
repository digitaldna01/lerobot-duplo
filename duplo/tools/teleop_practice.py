"""
텔레옵 연습용: 리더→팔로워 + 카메라 미리보기(브라우저).

    python duplo/tools/teleop_practice.py                 # top 카메라, http://localhost:8081 에서 보기
    python duplo/tools/teleop_practice.py --no-camera     # 카메라 없이 (50Hz+)
    python duplo/tools/teleop_practice.py --cameras top wrist
    python duplo/tools/teleop_practice.py --camera-only     # 팔 없이 카메라 미리보기만
    python duplo/tools/teleop_practice.py --pairs right left # 양쪽 쌍 동시 (리더_left->팔로워_left, 리더_right->팔로워_right)

rerun 뷰어(--display_data)는 WSL2 에서 CPU 렌더링으로만 떠서 코어 하나를 차지한다 (GPU Vulkan 없음).
뷰어가 없을 때 SDK 가 루프를 막던 문제는 로컬 패치 4 로 막았지만, 여기서는 가볍게 OpenCV(headless) 로
JPEG 만 만들어 HTTP 로 흘린다. 자세한 건 duplo/DESKTOP-SETUP.md §5.
Ctrl+C 로 종료하면 양쪽 토크가 풀리고 팔로워 온도를 찍는다.
"""

import argparse
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).parent))
import armconfig as cfg  # noqa: E402

from lerobot.cameras.opencv import OpenCVCameraConfig  # noqa: E402
from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig  # noqa: E402
from lerobot.teleoperators.so_leader import SO101Leader, SO101LeaderConfig  # noqa: E402

_latest: dict[str, bytes] = {}
_lock = threading.Lock()


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):  # 조용히
        pass

    def do_GET(self):
        name = self.path.strip("/") or "index"
        if name == "index":
            body = "".join(f'<h3>{n}</h3><img src="/{n}">' for n in _latest)
            if not body:  # 카메라 연결 전: 2초 뒤 자동 새로고침
                body = "<meta http-equiv='refresh' content='2'>카메라 연결 중... (자동 새로고침)"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(f"<html><body style='background:#222;color:#eee'>{body}</body></html>".encode())
            return
        if name not in _latest:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.end_headers()
        try:
            while True:
                with _lock:
                    jpg = _latest[name]
                self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n")
                time.sleep(1 / 30)
        except (BrokenPipeError, ConnectionResetError):
            pass


def _camera_config(name: str) -> OpenCVCameraConfig:
    c = cfg.CAMERAS[name]
    return OpenCVCameraConfig(
        index_or_path=Path(str(c["index_or_path"])),
        width=int(c["width"]),
        height=int(c["height"]),
        fps=int(c["fps"]),
        fourcc=str(c["fourcc"]),
        v4l2_controls=dict(c["v4l2_controls"]),  # 로컬 패치 5: 첫 프레임 뒤에 노출 고정
    )


def _publish(name: str, frame) -> None:
    ok, jpg = cv2.imencode(".jpg", cv2.cvtColor(frame, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 80])
    if ok:
        with _lock:
            _latest[name] = jpg.tobytes()


def _serve(port: int) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), _Handler)  # WSL2 는 localhost 포워딩으로 충분
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"카메라 미리보기: http://localhost:{port}  (Windows 브라우저에서 열기)")
    return server


def camera_only(cameras: dict, port: int) -> int:
    from lerobot.cameras.opencv import OpenCVCamera

    cams = {n: OpenCVCamera(c) for n, c in cameras.items()}
    server = _serve(port)
    for c in cams.values():
        c.connect()
    print("카메라만 실행 중 (팔은 연결하지 않음). Ctrl+C 로 종료.")
    try:
        while True:
            for n, c in cams.items():
                _publish(n, c.async_read(timeout_ms=500))
            time.sleep(1 / 30)
    except KeyboardInterrupt:
        pass
    finally:
        for c in cams.values():
            c.disconnect()
        server.shutdown()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cameras", nargs="*", default=["top"], help="armconfig.CAMERAS 의 이름들")
    ap.add_argument("--no-camera", action="store_true")
    ap.add_argument("--camera-only", action="store_true", help="팔은 건드리지 않고 카메라만 띄운다")
    ap.add_argument("--port", type=int, default=8081)
    ap.add_argument("--fps", type=float, default=30)
    ap.add_argument(
        "--pairs",
        nargs="+",
        default=None,
        choices=["left", "right"],
        help="같은 쪽 리더->팔로워 쌍. 기본은 armconfig 의 베이스라인 쌍 하나. 카메라는 첫 쌍의 팔로워에 붙는다",
    )
    args = ap.parse_args()
    cam_names = [] if args.no_camera else args.cameras

    cameras = {n: _camera_config(n) for n in cam_names}
    if args.camera_only:
        return camera_only(cameras, args.port)
    if args.pairs:
        pairs_cfg = [(cfg.ARMS_BY_NAME[f"leader_{s}"], cfg.ARMS_BY_NAME[f"follower_{s}"]) for s in args.pairs]
    else:
        pairs_cfg = [(cfg.BASELINE_LEADER, cfg.BASELINE_FOLLOWER)]
    pairs = []
    for i, (la, fa) in enumerate(pairs_cfg):
        follower = SO101Follower(
            SO101FollowerConfig(
                id=fa.name,
                port=fa.port,
                position_p_coefficient=cfg.POSITION_P_COEFFICIENT,
                gripper_guard=cfg.gripper_guard_config(),
                cameras=cameras if i == 0 else {},
            )
        )
        leader = SO101Leader(SO101LeaderConfig(id=la.name, port=la.port))
        pairs.append((leader, follower))

    server = _serve(args.port) if cam_names else None

    for leader, follower in pairs:
        leader.connect()
        follower.connect()
        print(f"텔레옵 시작 {leader.id} -> {follower.id}", flush=True)
    print("Ctrl+C 로 종료.", flush=True)
    follower = pairs[0][1]  # 카메라가 붙은 팔로워
    period = 1 / args.fps
    n = 0
    t_start = time.perf_counter()
    try:
        while True:
            t0 = time.perf_counter()
            obs = None
            for leader, fol in pairs:
                o = fol.get_observation()
                fol.send_action(leader.get_action())
                if obs is None:
                    obs = o
            for name in cam_names:
                if obs is not None and obs.get(name) is not None:
                    _publish(name, obs[name])
            n += 1
            if n % 300 == 0:
                print(f"  {n / (time.perf_counter() - t_start):.1f} Hz", flush=True)
            dt = time.perf_counter() - t0
            if dt < period:
                time.sleep(period - dt)
    except KeyboardInterrupt:
        print("\n종료 중...")
    finally:
        hz = n / max(time.perf_counter() - t_start, 1e-6)
        try:
            temps = follower.bus.sync_read("Present_Temperature", normalize=False)
        except Exception:
            temps = {}
        for leader, fol in pairs:
            fol.disconnect()
            leader.disconnect()
        if server:
            server.shutdown()
        print(f"평균 {hz:.1f} Hz, {n} 스텝. 팔로워 온도: {temps}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
