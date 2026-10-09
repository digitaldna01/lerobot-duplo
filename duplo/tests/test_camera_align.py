"""camera_align 의 계산 부분 (카메라 없이)."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import camera_align as ca  # noqa: E402


def _scene(dx: int = 0, dy: int = 0, light: float = 1.0) -> np.ndarray:
    """카메라가 (dx, dy) 움직이면 화면 전체가 같이 밀린다."""
    rng = np.random.default_rng(0)
    img = (rng.random((480, 640, 3)) * 60).astype(np.float32)  # 질감 있는 어두운 탁자
    img[150:360, 190:430] = (40, 160, 60)  # 초록 판
    img[150:360:15, 190:430] += 40  # 스터드 줄무늬 (위상 상관이 잡을 질감)
    img[0:100, 100:160] = (60, 200, 200)  # 팔 받침
    img = np.roll(img, (dy, dx), axis=(0, 1))
    return np.clip(img * light, 0, 255).astype(np.uint8)


def _info(ref: np.ndarray) -> dict:
    e = ca.board_edges(ref)
    b = ca.board_brightness(ref, e)
    return {"edges": list(e), "brightness_range": [b * 0.95, b * 1.05]}


def test_aligned_is_ok():
    ref = _scene()
    r = ca.compare(ref, _info(ref), _scene())
    assert r["position"] == "OK" and r["light"] == "OK"


def test_camera_shift_detected():
    ref = _scene()
    r = ca.compare(ref, _info(ref), _scene(dx=8, dy=-4))
    assert r["position"] == "다시 맞춤"
    assert abs(r["board"][0] - 8) < 1 and abs(r["board"][1] + 4) < 1
    assert r["edge_diff"][0] == 8


def test_dim_light_detected():
    ref = _scene()
    r = ca.compare(ref, _info(ref), _scene(light=0.55))
    assert r["position"] == "OK" and r["light"] == "조명 확인"
