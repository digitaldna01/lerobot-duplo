"""조명을 바꿨을 때 카메라 노출·화이트밸런스 값을 다시 잡는다 (armconfig.CAMERA_CONTROLS 갱신용).

    uv run python duplo/tools/camera_tune.py top wrist          # 두 카메라 순서대로
    uv run python duplo/tools/camera_tune.py wrist --out /tmp/x # 전/후 JPG 저장 위치
    uv run python duplo/tools/camera_tune.py wrist --repeat 3   # 새로 열기를 3회 반복해 WB 가 재현되는지 본다

스트리밍 중에 v4l2-ctl 로 값을 바꿔 가며 (JYU2C 는 열기 전에 건 값을 무시한다, 패치 5 참고):
  - white_balance_temperature: CAMERA_CONTROLS 에서 수동 WB 인 카메라만. 화면 중앙의 B 평균 ≈ R 평균이 되는 값.
    화면 중앙에 무채색(초록 판도 B≈R 이라 괜찮다)이 오게 두고 실행한다.
  - exposure_time_absolute: 평균 밝기 ~90, 250 이상 픽셀 < 5 %. 60 Hz 플리커 방지 때문에 8.3 ms 단위로 반올림되고
    250 을 넘으면 30 fps 가 깨진다.
결과는 제안일 뿐이다 — 전/후 JPG 를 눈으로 보고 armconfig.CAMERA_CONTROLS 에 옮긴다.
--repeat 로 새로 열 때마다 B/R 이 같은지 본다. top 유닛처럼 열 때마다 밀리면 그 카메라는 자동 WB 로 둔다
(notes/hardware-notes.md "카메라"). 미리보기(teleop_practice)는 먼저 끈다.
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import armconfig as cfg  # noqa: E402

WB_RANGE = range(2800, 6501, 250)
EXPOSURES = (80, 100, 120, 140, 160, 180, 200, 220, 250)
TARGET_MEAN = 90.0  # 0~255. 작업 영역이 잘 보이되 흰 부품이 날아가지 않는 근처
MAX_SAT_PCT = 5.0  # 250 이상 픽셀 비율 상한 (조명 반사점은 어쩔 수 없다)
V4L2_CTL = shutil.which("v4l2-ctl") or sys.exit("v4l2-ctl 없음: sudo apt install v4l-utils")


def _ctl(dev: str, **kv: int) -> None:
    for k, v in kv.items():  # 하나씩, 순서대로 (패치 5 와 같은 방식)
        r = subprocess.run([V4L2_CTL, "-d", dev, f"--set-ctrl={k}={v}"], capture_output=True, text=True)
        if r.returncode or r.stderr.strip():
            print(f"  v4l2-ctl {k}={v}: {r.stderr.strip()}")


def _open(dev: str) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(dev, cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter.fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 30)
    ok, _ = cap.read()
    if not ok:
        sys.exit(f"{dev}: 프레임 없음. 미리보기가 켜져 있으면 끈다.")
    return cap


def _grab(cap: cv2.VideoCapture, n: int = 3, settle: int = 15) -> np.ndarray:
    for _ in range(settle):
        cap.read()
    return np.mean([cap.read()[1].astype(np.float32) for _ in range(n)], axis=0)


def _stats(img: np.ndarray) -> tuple[float, float, float, float, float]:
    h, w, _ = img.shape
    c = img[h // 4 : 3 * h // 4, w // 4 : 3 * w // 4]
    sat = float((img.max(axis=2) >= 250).mean() * 100)
    return float(c[..., 0].mean()), float(c[..., 1].mean()), float(c[..., 2].mean()), float(img.mean()), sat


def _fmt(b: float, g: float, r: float, m: float, sat: float) -> str:
    return f"B={b:.0f} G={g:.0f} R={r:.0f} B/R={b / max(r, 1):.2f} mean={m:.0f} sat={sat:.1f}%"


def tune(name: str, out: Path) -> dict[str, int]:
    dev = str(cfg.CAMERAS[name]["index_or_path"])
    cur = dict(cfg.CAMERA_CONTROLS[name])
    manual_wb = cur.get("white_balance_automatic") == 0
    cap = _open(dev)
    _ctl(dev, **cur)
    before = _grab(cap)
    cv2.imwrite(str(out / f"{name}_before.jpg"), before.astype(np.uint8))
    print(
        f"{name} 현재  {cur.get('white_balance_temperature', 'auto')=} {cur['exposure_time_absolute']=}: {_fmt(*_stats(before))}"
    )

    result = {"exposure_time_absolute": cur["exposure_time_absolute"]}
    if manual_wb:
        best_wb, best_err = cur["white_balance_temperature"], float("inf")
        for wb in WB_RANGE:
            _ctl(dev, white_balance_temperature=wb)
            b, g, r, m, sat = _stats(_grab(cap))
            err = abs(np.log(max(b, 1) / max(r, 1)))
            print(f"  wb={wb}: {_fmt(b, g, r, m, sat)}")
            if err < best_err:
                best_wb, best_err = wb, err
        _ctl(dev, white_balance_temperature=best_wb)
        result["white_balance_temperature"] = best_wb

    rows = []
    for exp in EXPOSURES:
        _ctl(dev, exposure_time_absolute=exp)
        b, g, r, m, sat = _stats(_grab(cap))
        rows.append((exp, m, sat))
        print(f"  exp={exp:3d} ({exp / 10:4.1f} ms): mean={m:5.1f} sat={sat:.1f}%")
    ok_rows = [t for t in rows if t[2] <= MAX_SAT_PCT] or rows
    result["exposure_time_absolute"] = min(ok_rows, key=lambda t: abs(t[1] - TARGET_MEAN))[0]
    _ctl(dev, exposure_time_absolute=result["exposure_time_absolute"])

    after = _grab(cap)
    cv2.imwrite(str(out / f"{name}_after.jpg"), after.astype(np.uint8))
    print(f"{name} 제안  {result}: {_fmt(*_stats(after))}")
    cap.release()
    return result


def repeat(name: str, times: int) -> None:
    """새로 열 때마다 CAMERA_CONTROLS 를 적용하고 B/R 을 찍는다. 값이 밀리면 그 유닛의 수동 WB 는 못 쓴다."""
    dev = str(cfg.CAMERAS[name]["index_or_path"])
    vals = []
    for _ in range(times):
        cap = _open(dev)
        _ctl(dev, **cfg.CAMERA_CONTROLS[name])
        b, g, r, m, sat = _stats(_grab(cap, settle=45))
        cap.release()
        vals.append(b / max(r, 1))
    spread = max(vals) - min(vals)
    print(
        f"{name} 새로 열기 {times}회 B/R: "
        + "  ".join(f"{v:.2f}" for v in vals)
        + f"  (편차 {spread:.2f}, 0.1 이하면 재현됨)"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cameras", nargs="*", default=["top"], help="armconfig.CAMERAS 의 이름들")
    ap.add_argument("--out", type=Path, default=Path("."), help="전/후 JPG 저장 폴더")
    ap.add_argument("--repeat", type=int, default=0, help="스윕 대신 새로 열기 N회 재현성 검사")
    args = ap.parse_args()
    if args.repeat:
        for n in args.cameras:
            repeat(n, args.repeat)
        return 0
    args.out.mkdir(parents=True, exist_ok=True)
    results = {n: tune(n, args.out) for n in args.cameras}
    print("\narmconfig.CAMERA_CONTROLS 에 넣을 값 (전/후 JPG 를 보고 결정):")
    for n, r in results.items():
        print(f'    "{n}": {{..., {", ".join(f"{k!r}: {v}" for k, v in r.items())}}},')
    return 0


if __name__ == "__main__":
    sys.exit(main())
