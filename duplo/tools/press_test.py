"""
Stage 2 수용 범위(rc) 측정과 누르기(C12) 시험. 계획서 v1.2 C11·C12.

노랑 2×4 를 파랑 2×4 위에 일부러 어긋나게 얹어 두고(사람이 놓고 자·캘리퍼로 잰다), 팔은 매번 같은 수직 누르기만 한다.
그래서 결과는 팔의 반복 오차(±2~4 mm, C7)가 아니라 브릭 모따기가 어긋남을 얼마나 흡수하는지(rc)를 잰다.
파랑 위치가 고정이라 역기구학 없이 관절 공간에서 두 자세(위 / 접촉) 사이를 보간한다.

모드 (teach·press 는 팔이 움직인다 → 조작자가 직접 실행. report 는 하드웨어 없음):

  1) 자세 기록 — 리더로 팔로워를 움직여 누르는 점마다 두 자세(접촉 / 위)를 저장한다.
       uv run python duplo/tools/press_test.py teach            # 기본 --points 2
     · 먼저 노랑을 손으로 파랑 위에 끝까지 끼워 둔다 (기준 0 mm).
     · 누르는 점 (2026-10-03 결정, 사람 시연과 같은 방식): 2×4 의 **양쪽 끝 쪽 빈 바닥** 두 곳
       (스터드 4 개 사이 빈 곳 세 군데 중 가운데가 아닌 양 끝, 브릭 중심에서 긴 축으로 ±16 mm). 점 1 → 점 2 순서로 누른다.
       정중앙 한 점(--points 1)은 2026-10-03 에 깊이 64 mm·어깨 전류 242 까지 올려도 0/52 였다 (힘이 모자람).
     · 점마다: 그리퍼를 닫고 손가락 끝을 그 빈 바닥에 살짝 닿게 → `c` + Enter (접촉),
       수직으로 30 mm 이상 들어 올림 → `a` + Enter (위), **그 자세 그대로** 그 바닥 ~ 그리퍼 끝 높이(mm)를 자로 재서 기억한다.
       두 자세가 저장되면 다음 점으로 넘어간다.
     · 리더로 팔을 접힌 자세(쉬는 자세)로 내린 뒤 `q` + Enter, 점마다 잰 높이를 순서대로 입력한다.
       끝나면 팔로워 토크가 꺼진다 (접혀 있어야 처지지 않는다).

  2) 누르기 — 팔로워만 쓴다 (리더 불필요).
       uv run python duplo/tools/press_test.py press --depth 24 --hold 1.0
     · 시작 자세(접힌 자세)를 기억하고 점 1 의 위 자세로 천천히 간다.
     · 매 시행: 노랑을 어긋나게 얹고 잰 뒤 `방향 mm [메모]` 입력 (예: `+X 1.1`, `-Y 3`, `0 0`).
       방향: X = 브릭 긴 축, Y = 짧은 축, 부호는 시작 전에 정해 둔 쪽. 입력하면 바로 누른다.
     · 점마다: 위 → 접촉 (--speed mm/s) → 접촉보다 --depth mm 아래 → --hold s 유지 (C12: ≤ 1.0 s, 최대 1.5) → 위로 복귀.
       팔 관절 Present_Current 가 --abort-current 를 넘으면 즉시 복귀하고 남은 점은 누르지 않는다 (중단으로 기록).
       --depth 는 명령상 깊이다: 팔이 휘고 유격이 있어 실제로 그만큼 내려가지 않는다 (2026-10-03: 64 mm 명령에 어깨 모터 +4.4°).
     · 복귀하면 `y`(끼워짐: 틈 없음, 들어도 붙어 있음) / `n` [메모] 입력.
     · `q` 로 끝내면 시작 자세로 돌아가서 토크를 끈다. 비상시에는 팔로워 12 V 플러그.

     · 접촉은 맞는데 위 자세가 비껴 있으면 (check 로 확인): teach --above-only 로 위 자세만 다시 잡는다.

  2b) 점검 — 누르지 않고 점마다 위 자세 3 s → 접촉 자세(10 mm/s 하강) 3 s → 복귀. 노랑을 끝까지 끼워 두고 본다.
       uv run python duplo/tools/press_test.py check

  3) 집계 — 하드웨어 없음.
       uv run python duplo/tools/press_test.py report [--points 2] [--depth 24] [--bin 0.5]

기록:
  duplo/logs/press_poses_2pt.json         teach 결과 (점 수별 파일. 1 점은 press_poses.json, 2026-10-03 정중앙 기록)
  duplo/logs/rc_trials_2pt.csv            시행당 한 줄 (방향, 실측 오프셋, 끼워짐, 누르기·유지 중 관절별 최대 전류, 중단, 메모).
                                          1 점은 rc_trials.csv (그 파일의 최대 전류는 복귀 구간까지 포함한 값)
  duplo/logs/press_traces/<시각>.csv      시행마다 제어 주기별 명령·위치·전류 (C12 "항상 기록")

mm 환산은 근사다: 관절 공간 직선 보간이라 끝단 경로가 정확한 수직선이 아니고, 깊이는 위→접촉 거리 비율로 늘린 값이다.
Present_Current 는 raw 값 (STS3215 1 단위 ≈ 6.5 mA). 기본 중단 기준 250 은 모터 Protection_Current 310 아래로 잡은 임시값이다
(첫 시행들의 최대 전류를 보고 다시 정한다).
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import json
import queue
import sys
import threading
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import armconfig as cfg  # noqa: E402

LOG_DIR = Path("duplo/logs")


def poses_path(points: int) -> Path:
    return LOG_DIR / ("press_poses.json" if points == 1 else f"press_poses_{points}pt.json")


def trials_path(points: int) -> Path:
    return LOG_DIR / ("rc_trials.csv" if points == 1 else f"rc_trials_{points}pt.csv")


TRACE_DIR = LOG_DIR / "press_traces"
ARM_JOINTS = cfg.MOTORS[:5]
DIRECTIONS = ("0", "+X", "-X", "+Y", "-Y")
HOLD_CAP_S = 1.5  # C12 hard cap
CONTROL_HZ = 50
MOVE_DEG_PER_S = 30.0  # 시작 자세 ↔ 위 자세 이동 속도 (관절 최대 변화량 기준)
TRIAL_FIELDS = [
    "time",
    "trial",
    "direction",
    "offset_mm",
    "seated",
    "aborted",
    "depth_mm",
    "hold_s",
    "speed_mm_s",
    *[f"peak_cur_{j}" for j in ARM_JOINTS],
    "trace",
    "note",
]


# --- 순수 함수 (duplo/tests 에서 시험) ----------------------------------------------------------


def lerp(a: dict[str, float], b: dict[str, float], s: float) -> dict[str, float]:
    """관절별 선형 보간. s=0 → a, s=1 → b, s>1 은 b 너머로 연장."""
    return {k: a[k] + (b[k] - a[k]) * s for k in a}


def press_target(above: dict[str, float], contact: dict[str, float], approach_mm: float, depth_mm: float):
    """위→접촉 방향으로 접촉보다 depth_mm 더 내려간 관절 목표 (그리퍼는 접촉 자세 값 유지)."""
    target = lerp(above, contact, 1.0 + depth_mm / approach_mm)
    target["gripper"] = contact["gripper"]
    return target


def segment_steps(distance: float, speed: float, hz: float = CONTROL_HZ) -> int:
    """distance 를 speed 로 움직이는 데 필요한 제어 스텝 수 (최소 1)."""
    return max(1, round(distance / speed * hz))


def parse_trial_input(line: str) -> tuple[str, float, str]:
    """'+X 1.1 메모' → ('+X', 1.1, '메모'). '0 0' 은 정렬 상태. 잘못된 입력은 ValueError."""
    parts = line.split(maxsplit=2)
    if len(parts) < 2:
        raise ValueError("형식: 방향 mm [메모]  (예: +X 1.1)")
    direction = parts[0].upper()
    if direction not in DIRECTIONS:
        raise ValueError(f"방향은 {', '.join(DIRECTIONS)} 중 하나")
    offset = float(parts[1])
    if offset < 0 or offset > 10:
        raise ValueError("오프셋은 0~10 mm (부호는 방향에 넣는다)")
    if direction == "0" and offset != 0:
        raise ValueError("방향 0 은 오프셋 0 이어야 한다")
    return direction, offset, parts[2] if len(parts) == 3 else ""


def press_peaks(trace: list[list]) -> dict[str, int]:
    """누르기·유지 구간(phase 가 press/hold 로 시작)의 팔 관절별 |전류| 최대. 복귀 때 들어 올리는 전류는 뺀다."""
    n = 2 + len(cfg.MOTORS) * 2
    rows = [r for r in trace if str(r[1]).startswith(("press", "hold"))] or trace
    return {j: max(abs(r[n + cfg.MOTORS.index(j)]) for r in rows) for j in ARM_JOINTS}


def summarize(rows: list[dict[str, str]], bin_mm: float = 0.5) -> dict[str, list[tuple[float, int, int]]]:
    """방향별 [(오프셋 구간, 끼워짐 수, 시행 수)] 오름차순. 중단된 시행은 실패로 센다. '0' 은 모든 방향의 0 구간에 넣는다."""
    counts: dict[str, dict[float, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for r in rows:
        b = round(float(r["offset_mm"]) / bin_mm) * bin_mm
        ok = r["seated"] == "y" and r["aborted"] != "y"
        for d in ("+X", "-X", "+Y", "-Y") if r["direction"] == "0" else (r["direction"],):
            counts[d][b][0] += ok
            counts[d][b][1] += 1
    return {d: sorted((b, s, n) for b, (s, n) in bins.items()) for d, bins in counts.items()}


def capture_radius(
    bins: list[tuple[float, int, int]], min_trials: int = 10, rate: float = 0.9
) -> float | None:
    """C11: 9/10 이상 끼워지는 가장 큰 오프셋. 그보다 작은 구간도 모두 통과해야 한다 (중간에 무너지면 거기서 끝).
    시행이 min_trials 보다 적은 구간이 나오면 그 앞에서 멈춘다 (판정 보류)."""
    rc = None
    for b, s, n in bins:
        if n < min_trials or s / n < rate:
            break
        rc = b
    return rc


# --- 하드웨어 --------------------------------------------------------------------------------


def _follower():
    from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig

    return SO101Follower(
        SO101FollowerConfig(
            id=cfg.FOLLOWER_ID,
            port=cfg.FOLLOWER_PORT,
            position_p_coefficient=cfg.POSITION_P_COEFFICIENT,
            gripper_guard=cfg.gripper_guard_config(),
        )
    )


def _stdin_lines() -> queue.Queue[str]:
    q: queue.Queue[str] = queue.Queue()

    def reader() -> None:
        for line in sys.stdin:
            q.put(line.strip())

    threading.Thread(target=reader, daemon=True).start()
    return q


def _pose(follower) -> dict[str, float]:
    return {
        k.removesuffix(".pos"): float(v) for k, v in follower.get_observation().items() if k.endswith(".pos")
    }


def teach(args: argparse.Namespace) -> None:
    from lerobot.teleoperators.so_leader import SO101Leader, SO101LeaderConfig

    n = args.points
    points: list[dict[str, dict[str, float]]] = [{} for _ in range(n)]
    if args.above_only:  # 접촉 자세는 그대로 두고 위 자세만 다시 잡는다
        if not poses_path(n).exists():
            sys.exit(f"{poses_path(n)} 없음. --above-only 없이 teach 한다.")
        points = [{"contact": pt["contact"]} for pt in load_points(json.loads(poses_path(n).read_text()))]
    what = "위(a)를" if args.above_only else "접촉(c)과 위(a)를"
    leader = SO101Leader(SO101LeaderConfig(id=cfg.LEADER_ID, port=cfg.LEADER_PORT))
    follower = _follower()
    leader.connect()
    follower.connect()
    k = 0
    lines = _stdin_lines()
    print(
        f"텔레옵 중. 누르는 점 {n} 개. c+Enter = 접촉 자세, a+Enter = 위 자세, q+Enter = 끝 (팔을 접힌 자세에 두고)."
    )
    if args.above_only:
        print(
            "--above-only: 접촉 자세는 기존 값을 쓴다. 점마다 그 빈 바닥 바로 위로 수직으로 올린 자세에서 a 만 누른다."
        )
    print(f"점 1/{n}: {what} 저장한다.")
    try:
        while True:
            t0 = time.perf_counter()
            follower.send_action(leader.get_action())
            try:
                cmd = lines.get_nowait().lower()
            except queue.Empty:
                cmd = ""
            if cmd == "c" and args.above_only:
                print("--above-only 에서는 c 를 쓰지 않는다 (접촉 자세 유지).")
            elif cmd in ("c", "a") and k < n:
                name = "contact" if cmd == "c" else "above"
                points[k][name] = _pose(follower)
                print(
                    f"점 {k + 1} {name} 저장: "
                    + ", ".join(f"{m}={v:.1f}" for m, v in points[k][name].items())
                )
                if set(points[k]) == {"contact", "above"}:
                    print(f"점 {k + 1} 완료. 지금 높이를 재서 기억한다.")
                    k += 1
                    print(f"점 {k + 1}/{n}: {what} 저장한다." if k < n else "모든 점 완료. 팔을 접고 q.")
            elif cmd == "q":
                break
            time.sleep(max(0.0, 1 / 60 - (time.perf_counter() - t0)))
    finally:
        follower.disconnect()
        leader.disconnect()
    if k < n:
        sys.exit(f"점 {n} 개 중 {k} 개만 완성됐다. 다시 실행한다.")
    for i, pt in enumerate(points):
        print(f"점 {i + 1}: 위 자세와 접촉 자세의 수직 거리(mm, 자로 잰 값): ", end="", flush=True)
        approach_mm = float(lines.get())  # stdin 은 읽기 스레드가 잡고 있으므로 input() 대신 큐에서 받는다
        if approach_mm < 20:
            sys.exit("20 mm 미만이면 마지막 20 mm 하강 구간(C12)을 만들 수 없다. 더 높게 다시 기록한다.")
        pt["approach_mm"] = approach_mm  # type: ignore[assignment]
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    path = poses_path(n)
    path.write_text(
        json.dumps(
            {
                "points": points,
                "saved": time.strftime("%Y-%m-%d %H:%M:%S"),
                "follower_id": cfg.FOLLOWER_ID,
                "p_gain": cfg.POSITION_P_COEFFICIENT,
            },
            indent=2,
        )
    )
    print(f"저장: {path}")


def load_points(data: dict) -> list[dict]:
    """teach 결과 → 점 목록. 2026-10-03 첫 기록(정중앙 1 점)은 points 없이 above/contact/approach_mm 만 있다."""
    if "points" in data:
        return data["points"]
    return [{"above": data["above"], "contact": data["contact"], "approach_mm": data["approach_mm"]}]


class Mover:
    """팔로워에 관절 목표를 CONTROL_HZ 로 보내고 위치·전류를 기록한다."""

    def __init__(self, follower, abort_current: int | None):
        self.f = follower
        self.abort_current = abort_current
        self.trace: list[list] = []
        self.t0 = time.perf_counter()

    def step(self, goal: dict[str, float], phase: str) -> bool:
        """한 주기. 팔 관절 전류가 중단 기준을 넘으면 False."""
        t = time.perf_counter()
        self.f.send_action({f"{k}.pos": v for k, v in goal.items()})
        pos = self.f.bus.sync_read("Present_Position")
        cur = self.f.bus.sync_read("Present_Current", normalize=False)
        self.trace.append(
            [round(t - self.t0, 4), phase]
            + [round(goal[j], 3) for j in cfg.MOTORS]
            + [round(float(pos[j]), 3) for j in cfg.MOTORS]
            + [int(cur[j]) for j in cfg.MOTORS]
        )
        time.sleep(max(0.0, 1 / CONTROL_HZ - (time.perf_counter() - t)))
        return self.abort_current is None or all(abs(int(cur[j])) <= self.abort_current for j in ARM_JOINTS)

    def move(
        self, a: dict[str, float], b: dict[str, float], steps: int, phase: str, check: bool = True
    ) -> bool:
        for i in range(1, steps + 1):
            ok = self.step(lerp(a, b, i / steps), phase)
            if check and not ok:
                return False
        return True

    def hold(self, goal: dict[str, float], seconds: float, phase: str) -> bool:
        return all(self.step(goal, phase) for _ in range(max(1, round(seconds * CONTROL_HZ))))


def _travel(mover: Mover, a: dict[str, float], b: dict[str, float]) -> None:
    span = max(abs(b[k] - a[k]) for k in ARM_JOINTS)
    mover.move(a, b, segment_steps(span, MOVE_DEG_PER_S), "travel", check=False)


def _write_trace(rows: list[list], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(
            ["t", "phase"]
            + [f"cmd_{j}" for j in cfg.MOTORS]
            + [f"pos_{j}" for j in cfg.MOTORS]
            + [f"cur_{j}" for j in cfg.MOTORS]
        )
        w.writerows(rows)


def press(args: argparse.Namespace) -> None:
    if args.hold > HOLD_CAP_S:
        sys.exit(f"--hold 는 최대 {HOLD_CAP_S} s (C12: 관절 과부하 보호는 토크 80 % 이상 2 s 에서 걸린다)")
    pp = poses_path(args.points)
    if not pp.exists():
        sys.exit(f"{pp} 없음. 먼저 teach --points {args.points} 를 실행한다.")
    data = json.loads(pp.read_text())
    points = load_points(data)
    for pt in points:
        pt["target"] = press_target(pt["above"], pt["contact"], float(pt["approach_mm"]), args.depth)
    print(
        f"자세 {data['saved']} 기록분, 점 {len(points)} 개 (위→접촉 "
        + "/".join(f"{float(pt['approach_mm']):.0f}" for pt in points)
        + f" mm), 깊이 {args.depth} mm, 유지 {args.hold} s, 하강 {args.speed} mm/s, 중단 전류 {args.abort_current}"
    )

    follower = _follower()
    follower.connect()
    home = _pose(follower)
    lines = _stdin_lines()
    tp = trials_path(args.points)
    new_file = not tp.exists() or tp.stat().st_size == 0  # 첫 시행 전에 끈 실행은 빈 파일을 남긴다
    trial = 0
    if not new_file:
        with tp.open() as fh:
            trial = sum(1 for _ in fh) - 1
    mover = Mover(follower, args.abort_current)
    start = points[0]["above"]
    try:
        _travel(mover, home, start)
        with tp.open("a", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=TRIAL_FIELDS)
            if new_file:
                w.writeheader()
                fh.flush()
            while True:
                print("\n노랑을 얹고 잰 뒤: 방향 mm [메모]  (예: +X 1.1 / 0 0 / q = 끝)")
                line = ""
                while not line:  # 기다리는 동안에도 위 자세를 계속 명령한다
                    mover.step(start, "wait")
                    with contextlib.suppress(queue.Empty):
                        line = lines.get_nowait()
                if line.lower() == "q":
                    break
                try:
                    direction, offset, note = parse_trial_input(line)
                except ValueError as e:
                    print(f"입력 오류: {e}")
                    continue

                trial += 1
                mover.trace, mover.t0 = [], time.perf_counter()
                ok, here = True, start
                for k, pt in enumerate(points, 1):
                    if pt["above"] != here:
                        _travel(mover, here, pt["above"])
                    above, contact, target = pt["above"], pt["contact"], pt["target"]
                    approach_mm = float(pt["approach_mm"])
                    ok = mover.move(above, contact, segment_steps(approach_mm, args.speed), f"approach{k}")
                    ok = ok and mover.move(
                        contact, target, segment_steps(args.depth, args.speed), f"press{k}"
                    )
                    ok = ok and mover.hold(target, args.hold, f"hold{k}")
                    last_goal = target if ok else _pose(follower)  # 중단 시에는 지금 위치에서 바로 올라간다
                    steps = segment_steps(approach_mm + args.depth, 2 * args.speed)
                    mover.move(last_goal, above, steps, f"retreat{k}", False)
                    here = above
                    if not ok:
                        break
                if here != start:
                    _travel(mover, here, start)

                trace_path = TRACE_DIR / f"{time.strftime('%Y%m%d_%H%M%S')}_t{trial:03d}.csv"
                _write_trace(mover.trace, trace_path)
                peaks = press_peaks(mover.trace)
                print(
                    ("중단: 전류 기준 초과. " if not ok else "")
                    + "누르기·유지 중 최대 전류 "
                    + ", ".join(f"{j}={v}" for j, v in peaks.items())
                )
                print("끼워졌나? y / n [메모]")
                answer = ""
                while not answer:
                    mover.step(start, "wait")
                    with contextlib.suppress(queue.Empty):
                        answer = lines.get_nowait()
                seated, _, extra = answer.partition(" ")
                w.writerow(
                    {
                        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "trial": trial,
                        "direction": direction,
                        "offset_mm": offset,
                        "seated": "y" if seated.lower() == "y" else "n",
                        "aborted": "n" if ok else "y",
                        "depth_mm": args.depth,
                        "hold_s": args.hold,
                        "speed_mm_s": args.speed,
                        **{f"peak_cur_{j}": v for j, v in peaks.items()},
                        "trace": trace_path.name,
                        "note": " ".join(x for x in (note, extra) if x),
                    }
                )
                fh.flush()
                print(
                    f"시행 {trial} 기록: {direction} {offset} mm → {'끼워짐' if seated.lower() == 'y' else '안 끼워짐'}"
                )
    finally:
        try:
            _travel(mover, _pose(follower), start)
            _travel(mover, start, home)
        finally:
            follower.disconnect()


def check(args: argparse.Namespace) -> None:
    """누르지 않고 점마다 위 → 접촉 자세로 천천히 내려가 3 s 멈췄다 올라온다. teach 가 맞는지 눈으로 본다.
    노랑을 teach 때처럼 끝까지 끼워 두고 실행한다 (접촉 자세 = 그 윗면에 살짝 닿는 자세)."""
    pp = poses_path(args.points)
    if not pp.exists():
        sys.exit(f"{pp} 없음. 먼저 teach --points {args.points} 를 실행한다.")
    points = load_points(json.loads(pp.read_text()))
    follower = _follower()
    follower.connect()
    home = _pose(follower)
    mover = Mover(follower, 250)
    here = home
    try:
        for k, pt in enumerate(points, 1):
            _travel(mover, here, pt["above"])
            print(f"점 {k}: 위 자세. 3 s 동안 위치를 본다.")
            mover.hold(pt["above"], 3.0, "check")
            if not mover.move(
                pt["above"], pt["contact"], segment_steps(float(pt["approach_mm"]), 10.0), "check"
            ):
                print("전류 기준 초과: 접촉 자세가 이미 브릭을 누르는 높이다.")
            else:
                print(f"점 {k}: 접촉 자세. 3 s 동안 그리퍼 끝이 그 빈 바닥에 살짝 닿아 있는지 본다.")
                mover.hold(pt["contact"], 3.0, "check")
            _travel(mover, _pose(follower), pt["above"])
            here = pt["above"]
    finally:
        try:
            _travel(mover, _pose(follower), home)
        finally:
            follower.disconnect()


def report(args: argparse.Namespace) -> None:
    with open(args.csv or trials_path(args.points)) as fh:
        rows = list(csv.DictReader(fh))
    if args.depth is not None:  # 깊이를 바꿔 가며 잰 시행이 섞여 있으면 한 조건만 집계한다
        rows = [r for r in rows if float(r["depth_mm"]) == args.depth]
    if not rows:
        sys.exit("시행 기록 없음")
    table = summarize(rows, args.bin)
    print(f"{len(rows)} 시행, 구간 {args.bin} mm (중단된 시행은 실패로 셈)")
    rcs = {}
    for d in ("+X", "-X", "+Y", "-Y"):
        bins = table.get(d, [])
        rcs[d] = capture_radius(bins)
        cells = "  ".join(f"{b:.1f}mm {s}/{n}" for b, s, n in bins)
        print(f"{d:>3}: rc={'판정 보류' if rcs[d] is None else f'{rcs[d]:.1f} mm':<10} {cells}")
    known = [v for v in rcs.values() if v is not None]
    if len(known) < 4:
        print("\n4 방향 모두 0 mm 부터 10 회 이상씩 있어야 rc 를 낸다.")
        return
    rc = min(known)
    if rc >= 3:
        verdict = "≥ 3 mm: 기구가 팔 오차 대부분을 흡수. 고정 카메라 정책 가능, XY 탐색 폭 = rc/2"
    elif rc >= 1.5:
        verdict = "1.5~3 mm: 좁다. 손목 카메라가 결정적일 가능성, TPU 손가락 검토"
    else:
        verdict = (
            "< 1.5 mm: 멈추고 기구부터 고친다 (고정 강성, 그리퍼 중심, TPU 손가락). Stage 3 로 가지 않는다"
        )
    print(f"\nrc = {rc:.1f} mm (가장 작은 방향) → {verdict}  (C11)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)
    tp = sub.add_parser("teach", help="리더로 점마다 위·접촉 자세 기록 (팔 움직임)")
    tp.add_argument("--points", type=int, default=2, help="누르는 점 수 (2 = 양 끝, 1 = 정중앙)")
    tp.add_argument("--above-only", action="store_true", help="기존 접촉 자세는 두고 위 자세만 다시 기록")
    pp = sub.add_parser("press", help="누르기 시행 (팔 움직임)")
    pp.add_argument("--points", type=int, default=2, help="teach 와 같은 점 수")
    pp.add_argument("--depth", type=float, default=4.0, help="접촉보다 더 내려 누를 깊이 mm (C12: 3~5)")
    pp.add_argument("--hold", type=float, default=0.8, help="누른 채 유지 s (C12: ≤ 1.0, 최대 1.5)")
    pp.add_argument("--speed", type=float, default=15.0, help="하강 속도 mm/s (C12: 10~20)")
    pp.add_argument("--abort-current", type=int, default=250, help="팔 관절 Present_Current raw 중단 기준")
    cp = sub.add_parser("check", help="누르지 않고 점마다 위·접촉 자세를 보여 준다 (팔 움직임)")
    cp.add_argument("--points", type=int, default=2)
    rp = sub.add_parser("report", help="rc 집계 (하드웨어 없음)")
    rp.add_argument("--points", type=int, default=2, help="집계할 점 수 (파일 선택)")
    rp.add_argument("--csv", default=None, help="직접 지정할 시행 CSV")
    rp.add_argument("--bin", type=float, default=0.5, help="오프셋 구간 폭 mm")
    rp.add_argument("--depth", type=float, default=None, help="이 누르기 깊이(mm)로 한 시행만 집계")
    args = ap.parse_args()
    {"teach": teach, "press": press, "check": check, "report": report}[args.mode](args)


if __name__ == "__main__":
    main()
