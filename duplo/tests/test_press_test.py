"""press_test.py 의 하드웨어 없는 부분: 보간, 누르기 목표, 입력 파싱, rc 집계."""

import pytest

from duplo.tools.press_test import capture_radius, parse_trial_input, press_target, segment_steps, summarize

ABOVE = {
    "shoulder_pan": 0.0,
    "shoulder_lift": 10.0,
    "elbow_flex": 20.0,
    "wrist_flex": 30.0,
    "wrist_roll": 0.0,
    "gripper": 5.0,
}
CONTACT = {
    "shoulder_pan": 0.0,
    "shoulder_lift": 14.0,
    "elbow_flex": 16.0,
    "wrist_flex": 30.0,
    "wrist_roll": 0.0,
    "gripper": 2.0,
}


def test_press_target_extends_past_contact_and_keeps_gripper():
    t = press_target(ABOVE, CONTACT, approach_mm=40, depth_mm=4)
    assert t["shoulder_lift"] == pytest.approx(14.4)  # 접촉 + 10 % 더
    assert t["elbow_flex"] == pytest.approx(15.6)
    assert t["gripper"] == 2.0


def test_segment_steps():
    assert segment_steps(40, 15, hz=50) == 133
    assert segment_steps(0.01, 15) == 1


@pytest.mark.parametrize(
    "line, expected",
    [
        ("+X 1.1", ("+X", 1.1, "")),
        ("-y 3 살짝 기울어짐", ("-Y", 3.0, "살짝 기울어짐")),
        ("0 0", ("0", 0.0, "")),
    ],
)
def test_parse_trial_input(line, expected):
    assert parse_trial_input(line) == expected


@pytest.mark.parametrize("line", ["+X", "+Z 1", "0 2", "+X -1", "+X abc"])
def test_parse_trial_input_rejects(line):
    with pytest.raises(ValueError):
        parse_trial_input(line)


def _rows(direction, offset, seated, n, aborted="n"):
    return [{"direction": direction, "offset_mm": str(offset), "seated": seated, "aborted": aborted}] * n


def test_capture_radius_stops_at_first_failing_bin():
    rows = (
        _rows("0", 0, "y", 10)
        + _rows("+X", 1.1, "y", 10)
        + _rows("+X", 2.0, "y", 9)
        + _rows("+X", 1.9, "n", 1)
        + _rows("+X", 3.0, "y", 5)
        + _rows("+X", 3.0, "n", 5)
        + _rows("+X", 4.0, "y", 10)  # 3 mm 에서 무너졌으므로 4 mm 통과는 rc 에 들지 않는다
    )
    bins = summarize(rows)["+X"]
    assert bins[0] == (0.0, 10, 10)
    assert capture_radius(bins) == 2.0


def test_aborted_counts_as_failure_and_small_bins_are_pending():
    rows = _rows("0", 0, "y", 10) + _rows("-Y", 1, "y", 8, aborted="y") + _rows("-Y", 1, "y", 2)
    assert capture_radius(summarize(rows)["-Y"]) == 0.0
    assert capture_radius(summarize(_rows("0", 0, "y", 4))["+Y"]) is None


def test_load_points_accepts_legacy_single_point_file():
    from duplo.tools.press_test import load_points

    legacy = {"above": ABOVE, "contact": CONTACT, "approach_mm": 39.0, "saved": "2026-10-03"}
    assert load_points(legacy) == [{"above": ABOVE, "contact": CONTACT, "approach_mm": 39.0}]
    two = {"points": [{"above": ABOVE, "contact": CONTACT, "approach_mm": 35.0}] * 2}
    assert len(load_points(two)) == 2


def test_press_peaks_ignores_retreat_lifting_current():
    from duplo.tools.press_test import press_peaks

    def row(phase, lift_cur):
        return [0.0, phase] + [0.0] * 12 + [1, lift_cur, 1, 1, 1, 1]

    trace = [row("approach1", 5), row("press1", 120), row("hold2", 90), row("retreat1", 300)]
    assert press_peaks(trace)["shoulder_lift"] == 120
