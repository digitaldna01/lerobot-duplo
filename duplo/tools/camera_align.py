"""top 카메라가 학습 데이터를 찍을 때와 같은 자리·같은 밝기인지 확인한다. 카메라만 쓴다 (팔은 움직이지 않는다).

2026-10-09 발견: 10/4 와 10/9 사이에 top 카메라가 화면 기준 약 (+8, -4) px 움직였고 (팔 받침까지 같이 이동),
같은 날 조명 배터리가 나가 판 밝기가 절반(56~62, 학습 80~124)으로 떨어졌다. 둘 다 녹화 중에는 눈치채지 못했다.

    uv run python duplo/tools/camera_align.py ref duplo/stage2_pick          # 기준 만들기 (데이터셋 첫 프레임 중간값)
    uv run python duplo/tools/camera_align.py check duplo/stage2_pick        # 지금 카메라 1 회 판정 (세션 시작 전)
    uv run python duplo/tools/camera_align.py live duplo/stage2_pick         # 카메라를 손으로 맞추는 동안 계속 표시
    uv run python duplo/tools/camera_align.py replay duplo/stage2_pick duplo/rollout_stage2_pp_50k  # 녹화된 데이터 판정

기준(`duplo/data_meta/<dataset>/ref_top.jpg`, `ref_top.json`)은 그 데이터셋 에피소드 첫 프레임(팔 접힘)의 중간값이다.
비교 항목:
  - 이동: 위상 상관(phase correlation)으로 잰 화면 이동 px. "고정부"는 화면 위 띠(팔 받침·클램프, 탁자에 고정),
    "판"은 판 영역. 둘 다 움직이면 카메라가, 판만 움직이면 판이 움직인 것.
  - 판 테두리: 초록 판의 왼/오/위/아래 px. 기울기·높이 변화는 이동보다 테두리 차이로 드러난다.
  - 판 밝기: 판 영역 평균(0~255). 기준 데이터셋 에피소드들의 범위와 비교한다.
판정: 이동·테두리 모두 2 px 이내 = OK, 4 px 이내 = 주의, 그 밖 = 다시 맞춤. 밝기는 기준 범위 ±10 % 밖이면 조명 확인.
live 는 기준(자홍)과 지금(초록)을 겹친 창을 띄운다: 맞으면 회색, 어긋나면 색 테두리가 생긴다. q 또는 Ctrl+C 로 끝.
녹화·rollout 중에는 카메라를 잡고 있으므로 실행하지 않는다.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import armconfig as cfg  # noqa: E402

ROOT = Path.home() / ".cache/huggingface/lerobot"
META = Path(__file__).resolve().parent.parent / "data_meta"
FIXED_BAND = (
    slice(0, 120),
    slice(0, 640),
)  # 팔 받침·클램프 (2026-10-09: 이 띠로 카메라 이동 (+7.7, -3.5) 검출, 신뢰 0.54)
OK_PX, WARN_PX = 2.0, 4.0
BRIGHT_MARGIN = 0.10


def board_edges(rgb: np.ndarray) -> tuple[int, int, int, int]:
    """초록 판의 (왼, 오, 위, 아래) px. rgb 는 HxWx3 uint8."""
    f = rgb.astype(np.int16)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    m = (g > r + 25) & (g > b + 20) & (g > 50)
    cols = np.nonzero(m.sum(0) > 60)[0]
    rows = np.nonzero(m.sum(1) > 60)[0]
    if len(cols) == 0 or len(rows) == 0:
        return (-1, -1, -1, -1)
    return int(cols.min()), int(cols.max()), int(rows.min()), int(rows.max())


def board_brightness(rgb: np.ndarray, edges: tuple[int, int, int, int]) -> float:
    left, right, top, bottom = edges
    if left < 0:
        return float("nan")
    return float(rgb[top:bottom, left:right].mean())


def shift(ref: np.ndarray, img: np.ndarray, region: tuple[slice, slice]) -> tuple[float, float, float]:
    """ref 대비 img 의 (dx, dy, 신뢰). 양수 dx = 화면 내용이 오른쪽으로 이동."""
    a = cv2.cvtColor(ref, cv2.COLOR_RGB2GRAY).astype(np.float32)[region]
    b = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32)[region]
    win = cv2.createHanningWindow((a.shape[1], a.shape[0]), cv2.CV_32F)
    (dx, dy), resp = cv2.phaseCorrelate(a, b, win)
    return float(dx), float(dy), float(resp)


def compare(ref: np.ndarray, info: dict, img: np.ndarray) -> dict:
    """기준(ref 이미지 + info)과 img 를 비교해 측정값과 판정을 돌려준다."""
    e = board_edges(img)
    re_ = info["edges"]
    left, right, top, bottom = re_
    board_region = (slice(max(top - 20, 0), bottom + 20), slice(max(left - 20, 0), right + 20))
    fdx, fdy, fr = shift(ref, img, FIXED_BAND)
    bdx, bdy, br = shift(ref, img, board_region)
    edge_diff = [e[i] - re_[i] for i in range(4)] if e[0] >= 0 else [999] * 4
    bright = board_brightness(img, e)
    lo, hi = info["brightness_range"]
    worst = max(abs(bdx), abs(bdy), *(abs(d) for d in edge_diff))
    pos = "OK" if worst <= OK_PX else "주의" if worst <= WARN_PX else "다시 맞춤"
    light = "OK" if lo * (1 - BRIGHT_MARGIN) <= bright <= hi * (1 + BRIGHT_MARGIN) else "조명 확인"
    return {
        "fixed": (fdx, fdy, fr),
        "board": (bdx, bdy, br),
        "edges": e,
        "edge_diff": edge_diff,
        "brightness": bright,
        "position": pos,
        "light": light,
    }


def fmt(r: dict, info: dict) -> str:
    fdx, fdy, fr = r["fixed"]
    bdx, bdy, br = r["board"]
    d = r["edge_diff"]
    lo, hi = info["brightness_range"]
    return (
        f"위치 {r['position']:5s} | 고정부 이동 ({fdx:+.1f}, {fdy:+.1f}) 신뢰 {fr:.2f} | 판 이동 ({bdx:+.1f}, {bdy:+.1f}) | "
        f"판 테두리 차 왼{d[0]:+d} 오{d[1]:+d} 위{d[2]:+d} 아래{d[3]:+d} || "
        f"밝기 {r['light']} {r['brightness']:.0f} (기준 {lo:.0f}~{hi:.0f})"
    )


def _ref_paths(dataset: str, cam: str) -> tuple[Path, Path]:
    d = META / dataset.split("/")[-1]
    return d / f"ref_{cam}.jpg", d / f"ref_{cam}.json"


def _first_frames(dataset: str, cam: str) -> list[np.ndarray]:
    from lerobot.datasets import LeRobotDataset

    ds = LeRobotDataset(dataset, root=ROOT / dataset)
    starts = ds.meta.episodes["dataset_from_index"]
    out = []
    for a in starts:
        t = ds[int(a)][f"observation.images.{cam}"].numpy()  # C,H,W 0..1
        out.append((t.transpose(1, 2, 0) * 255).round().astype(np.uint8))
    return out


def load_ref(dataset: str, cam: str) -> tuple[np.ndarray, dict]:
    jpg, js = _ref_paths(dataset, cam)
    if not jpg.exists():
        sys.exit(f"기준 없음: {jpg}. 먼저: camera_align.py ref {dataset}")
    ref = cv2.cvtColor(cv2.imread(str(jpg)), cv2.COLOR_BGR2RGB)
    return ref, json.loads(js.read_text())


def cmd_ref(args: argparse.Namespace) -> int:
    frames = _first_frames(args.dataset, args.cam)
    ref = np.median(np.stack(frames), axis=0).round().astype(np.uint8)
    edges = board_edges(ref)
    per_ep = [board_brightness(f, board_edges(f)) for f in frames]
    info = {
        "dataset": args.dataset,
        "camera": args.cam,
        "episodes": len(frames),
        "edges": list(edges),
        "brightness_range": [float(np.nanmin(per_ep)), float(np.nanmax(per_ep))],
        "brightness_median": float(np.nanmedian(per_ep)),
        "made": time.strftime("%Y-%m-%d"),
    }
    jpg, js = _ref_paths(args.dataset, args.cam)
    jpg.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(jpg), cv2.cvtColor(ref, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 95])
    js.write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n")
    print(
        f"{jpg}: 에피소드 {len(frames)}개 첫 프레임 중간값. 판 테두리 {edges}, 밝기 {info['brightness_range']}"
    )
    return 0


def cmd_replay(args: argparse.Namespace) -> int:
    ref, info = load_ref(args.dataset, args.cam)
    for target in args.targets:
        print(f"== {target}")
        for ep, f in enumerate(_first_frames(target, args.cam)):
            print(f"  ep{ep:3d} {fmt(compare(ref, info, f), info)}")
    return 0


def _open_camera(cam: str) -> cv2.VideoCapture:
    dev = str(cfg.CAMERAS[cam]["index_or_path"])
    cap = cv2.VideoCapture(dev, cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter.fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 30)
    if not cap.read()[0]:
        sys.exit(f"{dev}: 프레임 없음. 녹화·rollout·미리보기가 카메라를 잡고 있으면 끈다.")
    cfg.apply_camera_controls(cam)  # JYU2C 는 스트리밍 시작 전에 건 값을 무시한다 (패치 5)
    for _ in range(45):  # 노출·자동 WB 가 자리 잡을 시간 (1.5 s)
        cap.read()
    return cap


def _grab(cap: cv2.VideoCapture, n: int = 5) -> np.ndarray:
    frames = [cap.read()[1] for _ in range(n)]
    bgr = np.median(np.stack([f for f in frames if f is not None]), axis=0).astype(np.uint8)
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def overlay(ref: np.ndarray, img: np.ndarray) -> np.ndarray:
    """기준 = 자홍(R+B), 지금 = 초록. 겹치면 회색. 반환은 BGR (imshow 용)."""
    a = cv2.cvtColor(ref, cv2.COLOR_RGB2GRAY)
    b = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    return np.dstack([a, b, a])


def cmd_check(args: argparse.Namespace) -> int:
    ref, info = load_ref(args.dataset, args.cam)
    cap = _open_camera(args.cam)
    img = _grab(cap)
    cap.release()
    r = compare(ref, info, img)
    print(fmt(r, info))
    out = Path(args.out) if args.out else None
    if out:
        cv2.imwrite(str(out), overlay(ref, img))
        print(f"겹친 그림: {out}")
    return 0 if r["position"] == "OK" and r["light"] == "OK" else 1


def cmd_live(args: argparse.Namespace) -> int:
    ref, info = load_ref(args.dataset, args.cam)
    cap = _open_camera(args.cam)
    show = True
    try:
        while True:
            img = _grab(cap, 3)
            r = compare(ref, info, img)
            print(fmt(r, info), flush=True)
            if show:
                try:
                    view = overlay(ref, img)
                    cv2.putText(
                        view, f"{r['position']} / light {r['light']}", (10, 470), 0, 0.7, (255, 255, 255), 2
                    )
                    cv2.imshow("camera_align (magenta=ref, green=now)", view)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break
                except cv2.error:
                    show = False
                    print("창을 띄울 수 없어 터미널 출력만 한다.")
            time.sleep(0.3)
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        cv2.destroyAllWindows()
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("ref", "check", "live", "replay"):
        s = sub.add_parser(name)
        s.add_argument("dataset", help="기준 데이터셋 repo id (예: duplo/stage2_pick)")
        s.add_argument("--cam", default="top", choices=("top", "wrist"))
        if name == "replay":
            s.add_argument("targets", nargs="+", help="판정할 데이터셋 repo id")
        if name == "check":
            s.add_argument("--out", help="기준·지금 겹친 그림 저장 경로")
    args = p.parse_args()
    return {"ref": cmd_ref, "check": cmd_check, "live": cmd_live, "replay": cmd_replay}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
