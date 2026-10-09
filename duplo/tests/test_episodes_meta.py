"""episodes_meta.py: 배치표가 고른지, 결과 입력이 C14 칸을 채우는지."""

from collections import Counter

from duplo.tools.episodes_meta import apply_result, make_schedule


def test_schedule_is_balanced_per_round_and_reproducible():
    zones, ori = ["a1", "c3", "d2"], [0, 45, 90, 135]
    order = make_schedule(zones, ori, repeats=2, seed=1)
    assert len(order) == 24
    assert set(Counter(order).values()) == {2}
    assert sorted(order[:12]) == sorted((z, o) for z in zones for o in ori)  # 첫 바퀴에 모든 조합
    assert order == make_schedule(zones, ori, repeats=2, seed=1)
    assert order != make_schedule(zones, ori, repeats=2, seed=2)


def test_apply_result():
    row = {}
    assert apply_result(row, "y 깔끔") is None
    assert (row["outcome"], row["accept"], row["operator_note"]) == ("success", "y", "깔끔")
    row = {}
    assert apply_result(row, "n i 한쪽만 끼움") is None
    assert (row["failure_code"], row["accept"], row["reject_reason"]) == ("I", "n", "실패 I")
    assert apply_result({}, "n") is not None
    assert apply_result({}, "n X") is not None
    assert apply_result({}, "maybe") is not None


def test_placement_geometry_two_by_four():
    from duplo.tools.episodes_meta import draw_board, placement_ok, stud_xy

    assert stud_xy("c5") == (5.5, 3.5)  # c5·c6·d5·d6 사이
    assert placement_ok("c5", [0, 45, 90, 135])
    assert not placement_ok("h6", [0])  # 파랑과 반 스터드: 2026-10-03 첫 배치표의 실수
    assert not placement_ok("a1", [90])  # 판 밖
    rows = [line for line in draw_board("c5", 0, color=False).splitlines() if "│" in line]  # 범례 줄 제외
    yellow = [(r, i) for r, line in enumerate(rows) for i, ch in enumerate(line) if ch == "Y"]
    assert len(yellow) == 8  # 2×4 = 8 칸
    assert sum(line.count("B") for line in rows) == 8  # 파랑도 2×4


def test_press_schedule_counts_and_drawing():
    from collections import Counter

    from duplo.tools.episodes_meta import PRESS_COUNTS, draw_press, press_schedule

    order = press_schedule(PRESS_COUNTS, seed=1)
    assert len(order) == 100 and Counter(order) == Counter(PRESS_COUNTS)
    assert set(order[:25]) >= {"정렬", "로봇쪽", "화면왼쪽", "시계"}  # 첫 25 회에도 상태가 섞여 있다
    aligned = draw_press("정렬", color=False)
    assert "B" not in aligned.split("시작 상태")[0]  # 정렬이면 파랑이 안 보인다
    shifted = draw_press("화면오른쪽", color=False).split("시작 상태")[0]
    assert shifted.count("B") > 0  # 어긋나면 파랑이 비쳐 보인다
