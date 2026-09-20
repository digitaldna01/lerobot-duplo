"""
기계마다 여기만 고친다. 나머지 툴은 전부 이 파일에서 포트와 id를 읽는다.

리눅스에서는 `/dev/ttyACM*` 번호가 재부팅마다 바뀌므로, udev 규칙으로 만든
고정 심볼릭 링크를 쓴다. 만드는 법은 duplo/DESKTOP-SETUP.md 3번 참고.

환경변수로 일시적으로 덮어쓸 수도 있다:
    DUPLO_FOLLOWER_PORT=/dev/ttyACM1 python duplo/tools/identify_arms.py
"""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Arm:
    role: str  # "leader" | "follower"
    side: str  # "left" | "right"
    serial: str  # CH343 USB 시리얼 (udev ATTRS{serial}). identify_arms.py 가 이걸로 팔을 식별한다.
    note: str = ""

    @property
    def name(self) -> str:  # udev 링크 이름 = 캘리브레이션 id
        return f"{self.role}_{self.side}"

    @property
    def port(self) -> str:
        return f"/dev/{self.name}"

    @property
    def calibration_subdir(self) -> str:  # lerobot 0.6.x 저장 폴더
        return "robots/so_follower" if self.role == "follower" else "teleoperators/so_leader"


# --- 팔 4개 ------------------------------------------------------------
# 시리얼과 이력의 출처는 notes/hardware-notes.md. 네 팔 모두 캘리브레이션한다.
ARMS = [
    Arm("leader", "right", "5B14115209", "기존 팔. 이력 없음"),
    Arm("follower", "left", "5B14031825", "새 팔. 이력 없음"),
    Arm("leader", "left", "5B14115168", "새 팔. 2026-09-12 텔레옵 중 전원 순간 단절 의심"),
    Arm("follower", "right", "5B14115175", "기존 팔. 2026-09-12 wrist_roll 과열/폭주 -> 전원 재투입 후 정상"),
]
ARMS_BY_NAME = {a.name: a for a in ARMS}
ARMS_BY_SERIAL = {a.serial: a for a in ARMS}

# --- 베이스라인 쌍 -------------------------------------------------------
# 2026-09-20 결정: 같은 쪽(오른쪽) 쌍. 오른쪽 팔로워는 9/12 wrist_roll 이력이 있으나 재캘리브레이션·점검 정상.
# 왼쪽 리더는 전원 순간 단절 원인이 미확인이라 왼쪽 쌍은 보류. 바꾸려면 아래 두 줄 또는 DUPLO_LEADER/DUPLO_FOLLOWER.
# 단일 팔 툴(teleop_log, release_arms, motor_hold_step_test)은 이 쌍을 쓴다.
BASELINE_LEADER = ARMS_BY_NAME[os.getenv("DUPLO_LEADER", "leader_right")]
BASELINE_FOLLOWER = ARMS_BY_NAME[os.getenv("DUPLO_FOLLOWER", "follower_right")]

# --- 포트 ---------------------------------------------------------------
FOLLOWER_PORT = os.getenv("DUPLO_FOLLOWER_PORT", BASELINE_FOLLOWER.port)
LEADER_PORT = os.getenv("DUPLO_LEADER_PORT", BASELINE_LEADER.port)

# 스캔할 후보 경로. identify_arms.py 가 쓴다.
PORT_GLOBS = os.getenv("DUPLO_PORT_GLOBS", "/dev/leader_*:/dev/follower_*:/dev/ttyACM*").split(":")

# --- 캘리브레이션 id ----------------------------------------------------
# lerobot 0.6.x 의 저장 위치:
#   ~/.cache/huggingface/lerobot/calibration/robots/so_follower/<FOLLOWER_ID>.json
#   ~/.cache/huggingface/lerobot/calibration/teleoperators/so_leader/<LEADER_ID>.json
FOLLOWER_ID = os.getenv("DUPLO_FOLLOWER_ID", BASELINE_FOLLOWER.name)
LEADER_ID = os.getenv("DUPLO_LEADER_ID", BASELINE_LEADER.name)

# --- 고정값 -------------------------------------------------------------
ROBOT_TYPE = "so101_follower"
TELEOP_TYPE = "so101_leader"

# 팔로워 P 게인. 0.6.x 에서는 설정 필드라 코드 패치가 필요 없다.
# 근거: 사인 궤적 스윕에서 16 -> 24 로 올리면 추종 RMS 오차 절반, 지연 100 -> 60 ms,
# 정지 시 떨림 증가 없음. 부하 걸린 관절이 떨리면 16 으로 되돌릴 것.
POSITION_P_COEFFICIENT = int(os.getenv("DUPLO_P_GAIN", "24"))

# 모터 이름은 SO-101 표준 순서 (ID 1..6)
MOTORS = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]


def teleop_command() -> str:
    """검증용 단일 팔 텔레옵 명령을 문자열로 만든다."""
    return (
        "lerobot-teleoperate \\\n"
        f"  --robot.type={ROBOT_TYPE} --robot.port={FOLLOWER_PORT} --robot.id={FOLLOWER_ID} \\\n"
        f"  --robot.position_p_coefficient={POSITION_P_COEFFICIENT} \\\n"
        f"  --teleop.type={TELEOP_TYPE} --teleop.port={LEADER_PORT} --teleop.id={LEADER_ID}"
    )


def calibrate_command(arm: Arm) -> str:
    """팔 하나의 캘리브레이션 명령."""
    if arm.role == "follower":
        return f"lerobot-calibrate --robot.type={ROBOT_TYPE} --robot.port={arm.port} --robot.id={arm.name}"
    return f"lerobot-calibrate --teleop.type={TELEOP_TYPE} --teleop.port={arm.port} --teleop.id={arm.name}"
