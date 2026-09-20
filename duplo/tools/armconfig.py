"""
기계마다 여기만 고친다. 나머지 툴은 전부 이 파일에서 포트와 id를 읽는다.

리눅스에서는 `/dev/ttyACM*` 번호가 재부팅마다 바뀌므로, udev 규칙으로 만든
고정 심볼릭 링크를 쓴다. 만드는 법은 duplo/DESKTOP-SETUP.md 3번 참고.

환경변수로 일시적으로 덮어쓸 수도 있다:
    DUPLO_FOLLOWER_PORT=/dev/ttyACM1 python duplo/tools/identify_arms.py
"""

import os

# --- 포트 ---------------------------------------------------------------
FOLLOWER_PORT = os.getenv("DUPLO_FOLLOWER_PORT", "/dev/duplo_follower")
LEADER_PORT = os.getenv("DUPLO_LEADER_PORT", "/dev/duplo_leader")

# 스캔할 후보 경로. identify_arms.py 가 쓴다.
PORT_GLOBS = os.getenv("DUPLO_PORT_GLOBS", "/dev/duplo_*:/dev/ttyACM*").split(":")

# --- 캘리브레이션 id ----------------------------------------------------
# lerobot 0.6.x 의 저장 위치:
#   ~/.cache/huggingface/lerobot/calibration/robots/so_follower/<FOLLOWER_ID>.json
#   ~/.cache/huggingface/lerobot/calibration/teleoperators/so_leader/<LEADER_ID>.json
FOLLOWER_ID = os.getenv("DUPLO_FOLLOWER_ID", "duplo_follower")
LEADER_ID = os.getenv("DUPLO_LEADER_ID", "duplo_leader")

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
