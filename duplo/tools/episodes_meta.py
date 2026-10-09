"""
에피소드 배치표 + 결과 기록 (계획서 v1.2 C14 사이드카 `episodes_meta.csv`). 하드웨어 없음.

LeRobot 데이터셋에는 에피소드별 자유 메타데이터 칸이 없어서, 데이터셋 옆에 에피소드 번호로 묶인 CSV 를 둔다.
Git 에 넣는다: duplo/data_meta/<데이터셋 이름>/episodes_meta.csv

좌표 (2026-10-03 확정, top 카메라 화면 기준):
  16×16 스터드 판의 **화면 왼쪽 위 1/4** (8×8 스터드, 로봇 받침대 쪽, 화면 왼쪽 팔로워 바로 앞; 조작자 기준으로는
  조작자 쪽 오른쪽). 스터드 하나가 한 칸: 행 a~h = 로봇 쪽(화면 위)부터, 열 1~8 = 화면 왼쪽부터.
  파랑 2×4 는 판 정중앙(판 8~9 열, 7~10 줄, 긴 축이 로봇 쪽) → 이 영역에서는 g8·h8 만 차지한다.
  카메라가 비스듬해서 파랑 윗면은 화면에서 약 두 줄 로봇 쪽으로 보인다. 위치는 바닥(판에 닿은 면) 기준으로 센다.
  노랑도 2×4 (가로 2, 세로 4 스터드). 배치표는 노랑의 중심 위치와 방향을 정한다. 위치 'c5' = c5·c6·d5·d6 네 스터드
  사이 교차점 → 0° 노랑은 5~6 열 × b~e 줄, 90° 는 4~7 열 × c~d 줄을 정확히 덮는다.
  방향 0° = 노랑 긴 축이 로봇 쪽(a 행 방향, 파랑과 같은 방향), 위에서 볼 때 시계 방향으로 45° 씩.
  2×4 는 중심에서 어느 방향으로든 2 스터드 넘게 뻗으므로, make 는 네 방향 모두에서 노랑이 판 안에 있고
  파랑과 1 스터드 이상 떨어지는 중심만 받는다 (2026-10-03: c3 c5 d4 e3 g3 h3 학습, c4 f3 평가).
  run 은 매 에피소드 판 그림(파랑·노랑 둘 다 2×4)을 보여 준다. 따로 보려면: episodes_meta.py show c5 45

1) 배치표 만들기 — 학습 중심 × 방향 × 반복을 섞어서 에피소드 순서를 정한다.
     uv run python duplo/tools/episodes_meta.py make duplo/stage2_pick \\
         --centers c3 c5 d4 e3 g3 h3 c4 f3 --held-out c4 f3 --orientations 0 45 90 135 --repeats 4 --seed 1
   평가용(held-out) 중심은 배치표에 넣지 않는다 (학습에서 뺀다). 나중에 rollout 평가에만 쓴다.

2) 녹화하면서 — lerobot-record 옆 터미널에서 실행한다. 다음 배치를 보여 주고 결과를 받는다.
     uv run python duplo/tools/episodes_meta.py run duplo/stage2_pick
   에피소드마다: 화면의 중심 스터드·방향대로 노랑을 놓는다 → 녹화 → → 로 저장한 뒤 여기에 결과 입력:
     y [메모]            성공 (학습에 씀)
     n <코드> [메모]     실패. 저장은 했지만 학습에서 뺀다 (코드: G 잡기, T 운반, A 정렬, I 삽입 미완, R 놓기, B 미끄러짐, S 안전 정지 — 계획서 §7)
     r                   ← 로 버리고 다시 녹화했다 (같은 배치 유지, 에피소드 번호 그대로)
     q                   끝 (다음에 run 하면 이어서)
   lerobot 에피소드 번호와 이 파일의 episode 가 같아야 한다: → 로 저장할 때마다 정확히 한 번 y/n 을 입력한다.

3) 요약 — 중심·방향별 성공 수, 남은 배치.
     uv run python duplo/tools/episodes_meta.py summary duplo/stage2_pick
"""

from __future__ import annotations

import argparse
import csv
import itertools
import math
import random
import sys
import time
from collections import Counter
from pathlib import Path

META_ROOT = Path("duplo/data_meta")
ROWS, COLS = "abcdefgh", "12345678"
ALL_STUDS = [r + c for r in ROWS for c in COLS]
# 판 좌표: x = 열 번호(스터드 중심), y = 줄 번호(a=1 … h=8, 그 아래 판 9·10 줄). 스터드 간격 = 1.
BLUE = (7.5, 9.5, 6.5, 10.5)  # 파랑 2×4 바닥: 판 8~9 열, 7~10 줄 (x0, x1, y0, y1)
HALF_W, HALF_L = 1.0, 2.0  # 2×4 의 반폭·반길이 (스터드)
FIELDS = [
    "episode",
    "seed",
    "brick_color",
    "pickup_cell",
    "orientation_deg",
    "target_cell",
    "outcome",
    "failure_code",
    "retry_count",
    "accept",
    "reject_reason",
    "operator_note",
    "recorded_at",
    "start_state",  # 누르기만 녹화(make-press): 시작 때 노랑이 파랑 위에 얹힌 상태
]
# 계획서 v1.0 §7 실패 분류 (PDF 28 쪽) + v1.2 C12 의 B
# G 잡기 실패·불안정, T 운반 중 떨어뜨림·충돌, A 자세·정렬 오차, I 삽입 미완, R 놓기 실패, V 검증 오류, P 계획 오류, S 안전·시스템 정지, B 누르는 중 그리퍼 안에서 미끄러짐
FAILURE_CODES = {"G", "T", "A", "I", "R", "V", "P", "S", "B"}


def stud_xy(stud: str) -> tuple[float, float]:
    """위치 이름 → 노랑 중심 좌표. 'c5' = c5·c6·d5·d6 네 스터드 사이 교차점 (c5 의 오른쪽 아래 모서리).
    그래서 0° 노랑은 5~6 열 × b~e 줄, 90° 노랑은 4~7 열 × c~d 줄을 정확히 덮는다."""
    return COLS.index(stud[1]) + 1.5, ROWS.index(stud[0]) + 1.5


def in_yellow(px: float, py: float, cx: float, cy: float, deg: float) -> bool:
    """점이 노랑 2×4 바닥 안인가. 0° = 긴 축이 a 행(화면 위) 방향, 위에서 볼 때 시계 방향 회전."""
    t = math.radians(deg)
    lx, ly = math.sin(t), -math.cos(t)  # 긴 축 방향 (화면 y 는 아래로 증가)
    dx, dy = px - cx, py - cy
    return abs(dx * lx + dy * ly) <= HALF_L and abs(dx * -ly + dy * lx) <= HALF_W


def yellow_corners(cx: float, cy: float, deg: float) -> list[tuple[float, float]]:
    t = math.radians(deg)
    lx, ly = math.sin(t), -math.cos(t)
    wx, wy = -ly, lx
    return [
        (cx + sl * HALF_L * lx + sw * HALF_W * wx, cy + sl * HALF_L * ly + sw * HALF_W * wy)
        for sl in (-1, 1)
        for sw in (-1, 1)
    ]


def gap_to_blue(cx: float, cy: float, deg: float) -> float:
    """노랑 바닥과 파랑 바닥 사이 최소 거리(스터드). 겹치면 0. 테두리 샘플링 근사."""
    x0, x1, y0, y1 = BLUE
    c = yellow_corners(cx, cy, deg)
    ring = [c[0], c[1], c[3], c[2]]
    best = math.inf
    for i in range(4):
        (ax, ay), (bx, by) = ring[i], ring[(i + 1) % 4]
        for k in range(41):
            px, py = ax + (bx - ax) * k / 40, ay + (by - ay) * k / 40
            if x0 <= px <= x1 and y0 <= py <= y1:
                return 0.0
            best = min(best, math.hypot(max(x0 - px, 0, px - x1), max(y0 - py, 0, py - y1)))
    return best


def placement_ok(stud: str, orientations: list[int], min_gap: float = 1.0) -> bool:
    """모든 방향에서 노랑이 판(16×16) 안에 있고 파랑과 min_gap 스터드 이상 떨어지는가."""
    cx, cy = stud_xy(stud)
    for deg in orientations:
        if any(not (0.5 <= x <= 16.5 and 0.5 <= y <= 16.5) for x, y in yellow_corners(cx, cy, deg)):
            return False
        if gap_to_blue(cx, cy, deg) < min_gap:
            return False
    return True


def draw_board(stud: str, deg: int, color: bool | None = None) -> str:
    """판 그림 (top 카메라 화면 기준): 왼쪽 위 1/4 (a~h × 1~8) + 파랑 전체가 보이도록 9 열과 판 9·10 줄.
    칸 = 스터드 하나. 노랑이 칸 면적의 60 % 이상 덮으면 꽉 참, 20 % 이상이면 반쯤 (45°·135° 의 가장자리)."""
    if color is None:
        color = sys.stdout.isatty()
    cx, cy = stud_xy(stud)
    x0, x1, y0, y1 = BLUE
    if color:
        full, part, blue, empty = "\x1b[43m   \x1b[0m", "\x1b[33m ░ \x1b[0m", "\x1b[44m   \x1b[0m", " · "
    else:
        full, part, blue, empty = " Y ", " y ", " B ", " · "
    n = 6
    lines = ["     " + "".join(f"{c:^3}" for c in "12345678") + "│" + f"{'9':^3}"]
    for y in range(1, 11):
        row = []
        for x in range(1, 10):
            if x0 <= x <= x1 and y0 <= y <= y1:
                row.append(blue)
                continue
            cov = sum(
                in_yellow(x - 0.5 + (i + 0.5) / n, y - 0.5 + (j + 0.5) / n, cx, cy, deg)
                for i in range(n)
                for j in range(n)
            ) / (n * n)
            row.append(full if cov >= 0.6 else part if cov >= 0.2 else empty)
        label = ROWS[y - 1] if y <= 8 else str(y)
        lines.append(f"  {label:>2} " + "".join(row[:8]) + "│" + row[8])
        if y == 8:
            lines.append("     " + "─" * 24 + "┼─── 판 중앙선 (아래는 판 9·10 줄)")
    r, c = ROWS.index(stud[0]), COLS.index(stud[1])
    below = ROWS[r + 1] if r + 1 < 8 else f"판{r + 2}줄-"
    corner = f"{stud}·{ROWS[r]}{c + 2}·{below}{c + 1}·{below}{c + 2}"
    key = "" if color else "  (Y 노랑, y 노랑 가장자리, B 파랑)"
    lines.append(f"  노랑 2×4 중심 = {corner} 네 스터드 사이, {deg}°{key}")
    lines.append(
        "  a = 로봇 쪽(화면 위), 1 = 화면 왼쪽. 0° = 노랑 긴 축이 a 쪽(파랑과 같은 방향), 위에서 볼 때 시계 방향으로 돈다."
    )
    return "\n".join(lines)


# 누르기만 녹화 (2026-10-09): 노랑을 파랑 위에 얹기만 한 상태에서 시작. (dx, dy, 회전°), 스터드 단위.
# x = 화면 오른쪽 +, y = 조작자 쪽(화면 아래) +, 회전 + = 위에서 볼 때 시계 방향. 반 스터드 ≈ 8 mm.
PRESS_STATES: dict[str, tuple[float, float, float, str]] = {
    "정렬": (0.0, 0.0, 0.0, "파랑을 정확히 덮게 얹는다"),
    "로봇쪽": (0.0, -0.5, 0.0, "긴 축 방향으로 반 스터드(약 8 mm) 로봇 쪽(화면 위)으로 밀어 얹는다"),
    "조작자쪽": (0.0, 0.5, 0.0, "긴 축 방향으로 반 스터드 조작자 쪽(화면 아래)으로 밀어 얹는다"),
    "화면왼쪽": (-0.5, 0.0, 0.0, "짧은 축 방향으로 반 스터드 top 화면 왼쪽으로 밀어 얹는다"),
    "화면오른쪽": (0.5, 0.0, 0.0, "짧은 축 방향으로 반 스터드 top 화면 오른쪽으로 밀어 얹는다"),
    "시계": (0.0, 0.0, 8.0, "위에서 볼 때 시계 방향으로 5~10° 돌려 얹는다"),
    "반시계": (0.0, 0.0, -8.0, "위에서 볼 때 반시계 방향으로 5~10° 돌려 얹는다"),
}
# 100 회 = 정렬 25 + 앞뒤 25 + 좌우 25 + 회전 25 (2026-10-09 결정)
PRESS_COUNTS = {
    "정렬": 25,
    "로봇쪽": 13,
    "조작자쪽": 12,
    "화면왼쪽": 13,
    "화면오른쪽": 12,
    "시계": 13,
    "반시계": 12,
}


def press_schedule(counts: dict[str, int], seed: int, blocks: int = 4) -> list[str]:
    """상태별 횟수를 blocks 덩어리로 나눠 덩어리마다 섞는다. 중간에 멈춰도 상태가 고르다."""
    rng = random.Random(seed)
    pool = [k for k, n in counts.items() for _ in range(n)]
    per = [[k for i, k in enumerate(pool) if i % blocks == b] for b in range(blocks)]
    order: list[str] = []
    for chunk in per:
        rng.shuffle(chunk)
        order += chunk
    return order


def draw_press(state: str, color: bool | None = None) -> str:
    """파랑(판 8~9 열, 7~10 줄) 주변을 확대해서 그린다: 글자 하나 = 가로 1/4 × 세로 1/2 스터드.
    노랑이 덮은 곳은 노랑, 노랑 밖으로 보이는 파랑은 파랑. 반 스터드 어긋남과 5~10° 회전이 보이도록."""
    if color is None:
        color = sys.stdout.isatty()
    dx, dy, deg, _ = PRESS_STATES[state]
    cx, cy = 8.5 + dx, 8.5 + dy
    x0, x1, y0, y1 = BLUE
    yel, blu, emp = ("\x1b[43m \x1b[0m", "\x1b[44m \x1b[0m", "·") if color else ("Y", "B", ".")
    xs = [6.5 + (k + 0.5) * 0.25 for k in range(20)]  # 판 6.5 ~ 11.5 열
    ys = [5.5 + (k + 0.5) * 0.5 for k in range(14)]  # 판 5.5 ~ 12.5 줄
    head = [" "] * 20
    for col in range(7, 12):
        pos = int((col - 6.5) / 0.25) - 1
        for m, ch in enumerate(str(col)):
            head[pos + m] = ch
    lines = ["줄  " + "".join(head) + "   ← 판 열 (화면 왼쪽 → 오른쪽)"]
    for r, y in enumerate(ys):
        row = "".join(
            yel if in_yellow(x, y, cx, cy, deg) else blu if (x0 <= x <= x1 and y0 <= y <= y1) else emp
            for x in xs
        )
        label = (
            f"{int(y + 0.5):>3}" if r % 2 == 0 else "   "
        )  # 판 줄 번호 (한글은 터미널에서 두 칸이라 숫자만)
        side = "   ← 로봇 쪽" if r == 0 else "   ← 조작자 쪽" if r == len(ys) - 1 else ""
        lines.append(f"{label} {row}{side}")
    key = "" if color else "  (Y 노랑, B 노랑 밖으로 보이는 파랑)"
    lines.append(f"  시작 상태: {state} — {PRESS_STATES[state][3]}{key}")
    lines.append(
        "  파랑 2×4 (판 정중앙 8~9 열 × 7~10 줄) 위에 노랑 2×4 를 끼우지 말고 얹기만 한다. 글자 하나 = 가로 1/4, 세로 1/2 스터드."
    )
    return "\n".join(lines)


def meta_path(dataset: str) -> Path:
    return META_ROOT / dataset.split("/")[-1] / "episodes_meta.csv"


def make_schedule(
    zones: list[str], orientations: list[int], repeats: int, seed: int
) -> list[tuple[str, int]]:
    """중심 × 방향 조합을 repeats 번씩, 한 바퀴(모든 조합 한 번) 단위로 섞는다. 중간에 멈춰도 조합이 고르다."""
    rng = random.Random(seed)
    combos = list(itertools.product(zones, orientations))
    order: list[tuple[str, int]] = []
    for _ in range(repeats):
        block = combos[:]
        rng.shuffle(block)
        order += block
    return order


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open() as fh:
        return list(csv.DictReader(fh))


def write_rows(path: Path, rows: list[dict[str, str]]) -> None:
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)


def apply_result(row: dict[str, str], line: str) -> str | None:
    """'y 메모' / 'n I 메모' 를 row 에 적는다. 잘못된 입력이면 오류 문구를 돌려준다."""
    parts = line.split(maxsplit=2)
    if not parts or parts[0].lower() not in ("y", "n"):
        return "y [메모] / n <코드> [메모] / r / q"
    if parts[0].lower() == "y":
        row.update(outcome="success", failure_code="", accept="y", reject_reason="")
        row["operator_note"] = " ".join(parts[1:])
    else:
        if len(parts) < 2 or parts[1].upper() not in FAILURE_CODES:
            return f"실패 코드가 필요하다: {', '.join(sorted(FAILURE_CODES))}"
        code = parts[1].upper()
        row.update(outcome="fail", failure_code=code, accept="n", reject_reason=f"실패 {code}")
        row["operator_note"] = parts[2] if len(parts) == 3 else ""
    row["recorded_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    return None


def accepted_episodes(dataset: str) -> list[int]:
    """학습에 쓸 에피소드 번호 (accept == y). train_command(episodes=...) 에 넘긴다."""
    return [
        int(r["episode"]) for r in read_rows(meta_path(dataset)) if r["episode"] != "" and r["accept"] == "y"
    ]


def cmd_make(args: argparse.Namespace) -> None:
    path = meta_path(args.dataset)
    if path.exists():
        sys.exit(f"{path} 가 이미 있다. 배치표는 데이터셋마다 한 번만 만든다.")
    args.centers = [z.lower() for z in args.centers]
    args.held_out = [z.lower() for z in args.held_out]
    bad = [z for z in args.centers + args.held_out if z not in ALL_STUDS]
    if bad:
        sys.exit(f"스터드 이름은 a1~h8: {bad}")
    tight = [z for z in args.centers + args.held_out if not placement_ok(z, args.orientations)]
    if tight:
        sys.exit(
            f"이 중심은 어떤 방향에서 판 밖으로 나가거나 파랑과 1 스터드 안으로 붙는다: {tight} (show 로 확인)"
        )
    zones = [z for z in args.centers if z not in args.held_out]
    order = make_schedule(zones, args.orientations, args.repeats, args.seed)
    rows = [
        {
            "episode": "",
            "seed": str(args.seed),
            "brick_color": "yellow",
            "pickup_cell": z,
            "orientation_deg": str(o),
            "target_cell": args.target,
            **{
                k: ""
                for k in FIELDS
                if k
                not in ("episode", "seed", "brick_color", "pickup_cell", "orientation_deg", "target_cell")
            },
        }
        for z, o in order
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    write_rows(path, rows)
    (path.parent / "README.md").write_text(
        f"# {args.dataset} 배치표\n\n"
        f"- 만든 날: {time.strftime('%Y-%m-%d')}, seed {args.seed}\n"
        f"- 학습 중심 ({len(zones)}): {' '.join(zones)}\n"
        f"- 평가용 (학습에서 뺌): {' '.join(args.held_out) or '없음'}\n"
        f"- 방향: {' '.join(str(o) for o in args.orientations)} deg, 반복 {args.repeats} → {len(rows)} 에피소드\n"
        f"- 목표(파랑): {args.target}\n\n"
        "좌표: 판의 top 화면 왼쪽 위 1/4 (8×8 스터드), 행 a~h = 로봇 쪽부터, 열 1~8 = 화면 왼쪽부터. "
        "파랑 2×4 는 판 정중앙(판 8~9 열, 7~10 줄)이라 이 영역에서는 g8·h8. 노랑도 2×4. "
        "pickup_cell = 노랑 중심을 올릴 스터드. 그림: `episodes_meta.py show <스터드> <방향>`. "
        "방향 0 = 긴 축이 로봇 쪽을 향함(파랑과 같은 방향), 시계 방향(위에서 볼 때)으로 증가.\n"
        "`episode` 가 빈 줄은 아직 녹화하지 않은 배치. 도구: `duplo/tools/episodes_meta.py`.\n"
    )
    print(
        f"{path}: {len(rows)} 에피소드 배치 ({len(zones)} 중심 × {len(args.orientations)} 방향 × {args.repeats})"
    )


def cmd_make_press(args: argparse.Namespace) -> None:
    path = meta_path(args.dataset)
    if path.exists():
        sys.exit(f"{path} 가 이미 있다. 배치표는 데이터셋마다 한 번만 만든다.")
    order = press_schedule(PRESS_COUNTS, args.seed)
    base = dict.fromkeys(FIELDS, "")
    rows = [
        {
            **base,
            "seed": str(args.seed),
            "brick_color": "yellow",
            "pickup_cell": "-",
            "orientation_deg": "-",
            "target_cell": "center",
            "start_state": st,
        }
        for st in order
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    write_rows(path, rows)
    counts = " ".join(f"{k} {v}" for k, v in PRESS_COUNTS.items())
    (path.parent / "README.md").write_text(
        f"# {args.dataset} 배치표 (누르기만 녹화)\n\n"
        f"- 만든 날: {time.strftime('%Y-%m-%d')}, seed {args.seed}, {len(rows)} 에피소드\n"
        f"- 시작 상태 (start_state): {counts}\n"
        "- 파랑 2×4 는 판 정중앙 고정. 리셋 때 노랑 2×4 를 손으로 파랑 위에 **얹기만** 하고(끼우지 않음) 손을 화면 밖으로 뺀다. "
        "리더로 그리퍼(벌린 채)를 노랑 바로 위 몇 cm 에 둔 뒤 → 로 녹화 시작.\n"
        "- 녹화: 그리퍼 닫기 → (어긋났으면) 밀거나 돌려 바로잡기 → 한쪽 끝 누르기 → 반대쪽 끝 누르기 → 팔 접기 → 2 초 정지 → →.\n"
        "- 어긋남은 반 스터드(약 8 mm) 이내, 회전은 5~10°. 그림: `episodes_meta.py show-press <상태>`.\n"
        "- 왜: Stage 2 ACT 평가 2/32 (2026-10-04), 잡기·운반은 되고 정렬·삽입에서 실패 → 누르기 시연만 늘린다. "
        "`stage2_pick` 과 합쳐 재학습한다.\n"
    )
    print(f"{path}: {len(rows)} 에피소드 배치 ({counts})")


def cmd_run(args: argparse.Namespace) -> None:
    path = meta_path(args.dataset)
    if not path.exists():
        sys.exit(f"{path} 없음. 먼저 make.")
    rows = read_rows(path)
    while True:
        done = [r for r in rows if r["episode"] != ""]
        pending = [r for r in rows if r["episode"] == ""]
        if not pending:
            print("배치표 끝. summary 로 확인한다.")
            return
        row = pending[0]
        ep = len(done)
        if row.get("start_state"):
            print("\n" + draw_press(row["start_state"]))
            print(
                f"\n에피소드 {ep} (남은 {len(pending)}): 리셋 때 노랑을 위 그림처럼 손으로 얹고 손을 화면 밖으로 뺀다. "
                "리더로 그리퍼(벌린 채)를 노랑 바로 위 몇 cm 에 둔다. → 로 녹화 시작, 닫기 → 바로잡기 → 양 끝 누르기 → "
                "팔 접기 → 2 초 정지 → → 로 저장한 뒤 결과 입력 (y / n 코드 / r / q):"
            )
            line_done = False
        else:
            line_done = True
        if line_done:
            print("\n" + draw_board(row["pickup_cell"], int(row["orientation_deg"])))
            print(
                f"\n에피소드 {ep} (남은 {len(pending)}): 노랑 중심을 스터드 {row['pickup_cell']} 에, "
                f"방향 {row['orientation_deg']}° 로 놓는다. 녹화 후 → 로 저장하고 결과 입력 (y / n 코드 / r / q):"
            )
        while True:
            line = input("> ").strip()
            if line.lower() == "q":
                return
            if line.lower() == "r":
                row["retry_count"] = str(int(row["retry_count"] or 0) + 1)
                write_rows(path, rows)
                print("같은 배치로 다시 녹화한다 (← 로 버린 경우).")
                continue
            err = apply_result(row, line)
            if err:
                print(err)
                continue
            row["episode"] = str(ep)
            write_rows(path, rows)
            print(f"에피소드 {ep}: {row['outcome']} 기록")
            break


def cmd_summary(args: argparse.Namespace) -> None:
    rows = read_rows(meta_path(args.dataset))
    done = [r for r in rows if r["episode"] != ""]
    ok = [r for r in done if r["outcome"] == "success"]
    print(
        f"녹화 {len(done)} / 배치 {len(rows)}, 성공 {len(ok)}"
        + (f" ({100 * len(ok) / len(done):.0f} %)" if done else "")
    )
    rejected = [r for r in done if r["accept"] != "y"]
    print(f"학습에 씀 (accept=y) {len(done) - len(rejected)}")
    for r in rejected:
        print(f"  제외 ep{r['episode']}: {r['reject_reason']}")
    fails = Counter(r["failure_code"] for r in done if r["outcome"] == "fail")
    if fails:
        print("실패 코드: " + ", ".join(f"{k} {v}" for k, v in fails.most_common()))
    if any(r.get("start_state") for r in rows):
        by_state = Counter((r["start_state"], r["outcome"]) for r in done)
        states = [k for k in PRESS_STATES if any(r["start_state"] == k for r in rows)]
        print(
            "시작 상태별 성공/녹화: "
            + "  ".join(
                f"{k} {by_state[(k, 'success')]}/{by_state[(k, 'success')] + by_state[(k, 'fail')]}"
                for k in states
            )
        )
        return
    by_zone = Counter((r["pickup_cell"], r["outcome"]) for r in done)
    zones = sorted({r["pickup_cell"] for r in rows})
    print(
        "중심별 성공/녹화: "
        + "  ".join(
            f"{z} {by_zone[(z, 'success')]}/{by_zone[(z, 'success')] + by_zone[(z, 'fail')]}" for z in zones
        )
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    mk = sub.add_parser("make", help="배치표 만들기")
    mk.add_argument("dataset", help="데이터셋 repo id (예: duplo/stage2_pick)")
    mk.add_argument("--centers", nargs="+", required=True, help="노랑 중심 후보 스터드 (평가용 포함)")
    mk.add_argument("--held-out", nargs="*", default=[], help="평가용으로 학습에서 뺄 중심 스터드")
    mk.add_argument("--orientations", nargs="+", type=int, default=[0, 45, 90, 135])
    mk.add_argument("--repeats", type=int, default=2)
    mk.add_argument("--seed", type=int, default=1)
    mk.add_argument("--target", default="center", help="파랑 위치 (center = 판 정중앙 8~9 열, 7~10 줄)")
    mp = sub.add_parser("make-press", help="누르기만 녹화 배치표 (시작 상태 100 회)")
    mp.add_argument("dataset")
    mp.add_argument("--seed", type=int, default=1)
    sp = sub.add_parser("show-press", help="누르기 시작 상태 그림")
    sp.add_argument("state", choices=list(PRESS_STATES))
    sh = sub.add_parser("show", help="판 그림 보기")
    sh.add_argument("stud")
    sh.add_argument("deg", type=int)
    for name in ("run", "summary"):
        p = sub.add_parser(name)
        p.add_argument("dataset")
    args = ap.parse_args()
    if args.cmd == "show-press":
        print(draw_press(args.state))
        return
    if args.cmd == "make-press":
        cmd_make_press(args)
        return
    if args.cmd == "show":
        print(draw_board(args.stud.lower(), args.deg))
        return
    {"make": cmd_make, "run": cmd_run, "summary": cmd_summary}[args.cmd](args)


if __name__ == "__main__":
    main()
