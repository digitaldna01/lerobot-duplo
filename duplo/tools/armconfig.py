"""
기계마다 여기만 고친다. 나머지 툴은 전부 이 파일에서 포트와 id를 읽는다.

리눅스에서는 `/dev/ttyACM*` 번호가 재부팅마다 바뀌므로, udev 규칙으로 만든
고정 심볼릭 링크를 쓴다. 만드는 법은 duplo/DESKTOP-SETUP.md 3번 참고.

환경변수로 일시적으로 덮어쓸 수도 있다:
    DUPLO_FOLLOWER_PORT=/dev/ttyACM1 python duplo/tools/identify_arms.py
"""

import json
import os
import shlex
from dataclasses import dataclass
from typing import Any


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

# --- 그리퍼 접촉 가드 (로컬 패치 6, 2026-09-27) ---------------------------------------------
# 팔로워 그리퍼가 브릭에 막힌 채 리더가 계속 닫으라고 하면 위치 오차 × P 게인만큼 밀다가 약 2 초 뒤
# 서보 과부하 보호가 걸린다 (실측: 오차 2.7 % 가 2.0 s → 발동, 1.5 % 는 5.7 s 도 무사). 가드는 "목표보다
# 1.5 % 이상 덜 닫힌 위치가 0.15 s 동안 0.5 % 이내로 정체 + 전류 ≥ 15" 를 접촉으로 보고, 그 뒤로는 목표를
# 접촉 위치 − 0.8 % 아래로 내리지 않는다. 리더가 접촉 위치 위로 열리면 즉시 해제. 값은 trial4 실측
# (notes/gripper-guard-trial.md). 텔레옵·녹화·rollout 전부 같은 send_action 을 타므로 한 곳에서 켠다.
# 단위: 그리퍼는 0~100 % (RANGE_0_100), 전류는 Present_Current raw.
GRIPPER_GUARD: dict[str, Any] = {
    "enabled": True,
    "min_error": 1.5,
    "contact_seconds": 0.15,
    "stall_tolerance": 0.5,
    "contact_current": 15,
    "hold_margin": 0.8,
}


def gripper_guard_config():
    """SO101FollowerConfig(gripper_guard=...) 에 넣을 객체. lerobot import 는 호출 시점에만."""
    from lerobot.robots.so_follower import GripperContactGuardConfig

    return GripperContactGuardConfig(**GRIPPER_GUARD)


def gripper_guard_args() -> str:
    """lerobot-teleoperate / lerobot-record 의 --robot.gripper_guard.* 인자."""
    return " ".join(
        f"--robot.gripper_guard.{k}={str(v).lower() if isinstance(v, bool) else v}"
        for k, v in GRIPPER_GUARD.items()
    )


# --- 카메라 ---------------------------------------------------------------
# JoyandAI JYU2C-2083. udev 링크는 notes/99-duplo.rules (시리얼 기준).
# fourcc 는 반드시 MJPG: 이 모듈의 USB 전송 단위가 1020 B 라 YUYV 640x480 30 fps(18 MB/s)가 안 들어간다
# (2026-09-20 프레임 없음, 2026-09-23 원인 확인). 두 스트림은 같은 해상도·fps 여야 한다 (계획서 C9).
#
# 노출·화이트밸런스 고정 (2026-09-27, 현재 조명에서 실측). 자동 노출이면 팔이 들어올 때마다 밝기가 바뀌어
# 에피소드 간 일관성이 깨지고, 어두우면 노출이 40 ms 까지 늘어나 24~25 fps 로 떨어진다.
# 이 모듈은 스트림이 시작될 때 자동 노출로 되돌아가므로 (2026-09-23 실측) 열기 전에 건 값은 무시된다.
# 로컬 패치 5: OpenCVCameraConfig.v4l2_controls 로 넘기면 lerobot 이 첫 프레임 직후에 하나씩 순서대로 보낸다.
# 조명을 바꾸면 값을 다시 잡는다: `uv run python duplo/tools/camera_tune.py top wrist` (notes/hardware-notes.md "카메라").
#   exposure_time_absolute: 100 µs 단위. 60 Hz 플리커 방지 때문에 실제 노출은 8.3 ms 단위로 반올림된다
#     (100~160 → 16.7 ms, 180~220 → 25 ms). 250 까지는 30 fps, 300 부터 25 fps 이하.
#   white_balance_temperature: 화면 중앙(초록 판)의 B 평균 ≈ R 평균이 되는 값. 유닛마다 다르다.
#   power_line_frequency: 2 = 60 Hz (한국). LED 깜빡임 방지.
#   brightness..backlight_compensation: 카메라 기본값을 명시 (뺐다 꽂으면 어차피 기본값이지만 상태를 확정).
# **top 유닛(JYU2C-2083-2602051)은 수동 WB 가 고장**: 스트림을 열 때마다 게인이 한 칸씩 밀려 누적된다
# (2026-09-27 실측: 새로 열 때마다 B/R 3.1 → 3.8 → 4.5 → … → 190 → 넘쳐서 0.00). 자동 WB 토글, 값 반복 쓰기,
# 다른 컨트롤 쓰기 모두 소용없다. 자동 WB 는 열 때마다 B/R 1.30~1.41 로 재현되므로 top 은 자동 WB 로 둔다
# (같은 조명·같은 장면이면 일관됨, 약간 푸른 톤). wrist 유닛(…2602060)은 수동 WB 가 열 때마다 1.06 으로 정확히 재현된다.
# top 유닛은 교체 후보 — 바꾸면 camera_tune.py 로 수동 WB 값을 잡아 top 도 수동으로 전환한다.
_CAMERA_CONTROLS_COMMON: dict[str, int] = {
    "auto_exposure": 1,
    "power_line_frequency": 2,
    "brightness": 0,
    "contrast": 2,
    "saturation": 56,
    "hue": 0,
    "gamma": 100,
    "sharpness": 2,
    "backlight_compensation": 0,
}
CAMERA_CONTROLS: dict[str, dict[str, int]] = {
    "top": {**_CAMERA_CONTROLS_COMMON, "exposure_time_absolute": 250, "white_balance_automatic": 1},
    "wrist": {
        **_CAMERA_CONTROLS_COMMON,
        "exposure_time_absolute": 200,
        "white_balance_automatic": 0,
        "white_balance_temperature": 4550,
    },
}
CAMERA_KW: dict[str, Any] = {  # OpenCVCameraConfig 필드 이름 그대로 (cameras_json 이 JSON 으로 넘긴다)
    "type": "opencv",
    "width": 640,
    "height": 480,
    "fps": 30,
    "fourcc": "MJPG",
}
CAMERAS: dict[str, dict[str, Any]] = {
    n: {"index_or_path": f"/dev/cam_{n}", **CAMERA_KW, "v4l2_controls": CAMERA_CONTROLS[n]}
    for n in ("top", "wrist")
}


def apply_camera_controls(*names: str, reset_wb: bool = False) -> None:
    """v4l2-ctl 로 CAMERA_CONTROLS 를 다시 보낸다. **스트리밍 중인** 카메라에만 효과가 있다
    (녹화 중 조명이 바뀌어 값을 고칠 때). 평소에는 CAMERAS 의 v4l2_controls 로 lerobot 이 알아서 건다.
    reset_wb=True 면 자동 WB 를 한 번 켰다 끈 뒤 보낸다 (수동 WB 카메라가 청록/자주색으로 굳었을 때)."""
    import shutil
    import subprocess

    v4l2_ctl = shutil.which("v4l2-ctl")
    if not v4l2_ctl:
        print("경고: v4l2-ctl 없음 (sudo apt install v4l-utils). 카메라가 자동 노출로 돈다.")
        return
    for n in names or ("top",):
        dev = str(CAMERAS[n]["index_or_path"])
        if reset_wb:
            subprocess.run(
                [v4l2_ctl, "-d", dev, "--set-ctrl=white_balance_automatic=1"],
                check=False,
                capture_output=True,
            )
        ctrl_arg = ",".join(f"{k}={v}" for k, v in CAMERA_CONTROLS[n].items())
        subprocess.run([v4l2_ctl, "-d", dev, f"--set-ctrl={ctrl_arg}"], check=False, capture_output=True)


def cameras_json(*names: str) -> str:
    """--robot.cameras 에 넣을 JSON. 인자 없으면 top 만."""
    names = names or ("top",)
    return json.dumps({n: CAMERAS[n] for n in names})


def _robot_teleop_args() -> str:
    return (
        f"  --robot.type={ROBOT_TYPE} --robot.port={FOLLOWER_PORT} --robot.id={FOLLOWER_ID} \\\n"
        f"  --robot.position_p_coefficient={POSITION_P_COEFFICIENT} \\\n"
        f"  {gripper_guard_args()} \\\n"
        f"  --teleop.type={TELEOP_TYPE} --teleop.port={LEADER_PORT} --teleop.id={LEADER_ID}"
    )


def teleop_command(*cameras: str) -> str:
    """검증용 단일 팔 텔레옵 명령 (그리퍼 가드 포함). 카메라 이름을 주면 --robot.cameras 와 rerun 표시를 붙인다."""
    cmd = "lerobot-teleoperate \\\n" + _robot_teleop_args()
    if cameras:
        # --display_compressed_images 는 쓰지 않는다: rerun 뷰어 0.32+ 가 JPEG 디코드에서 멈춘다 (2026-09-27 실측,
        # 0.31.1 은 정상). 원본(raw)은 뷰어가 1 GiB 넘으면 "Dropping the oldest" 안내를 내지만 무해하다.
        cmd += f" \\\n  --robot.cameras='{cameras_json(*cameras)}' \\\n  --display_data=true"
    return cmd


def dataset_root(repo_id: str) -> str:
    """lerobot 이 root=None 일 때 쓰는 기본 위치와 같은 경로 (HF_LEROBOT_HOME 존중)."""
    home = os.getenv("HF_LEROBOT_HOME") or os.path.join(
        os.getenv("HF_HOME", os.path.expanduser("~/.cache/huggingface")), "lerobot"
    )
    return os.path.join(home, repo_id)


def record_command(
    repo_id: str,
    *cameras: str,
    task: str = "Pick up the Duplo brick and press it onto the baseplate.",
    num_episodes: int = 5,
    episode_time_s: int = 30,
    reset_time_s: int = 10,
    display: bool = True,
) -> str:
    """녹화 명령 (그리퍼 가드 + 로컬 패치 7 의 teleop_action 진단 피처). 기본은 카메라 2 대.

    데이터셋의 action 은 팔로워에 실제 보낸 목표 (패치 7). 리더 원입력은 teleop_action 에 따로 남는다.
    같은 이름 폴더가 있으면 FileExistsError — 이어 녹화는 --resume=true 를 덧붙인다.
    --dataset.root 를 항상 명시한다: 0.6.1 의 resume() 은 root=None 이면 거부한다 (2026-09-27 stage1_trial 2 회차에서 발생).
    기본 캐시 경로와 같은 값이라 create 때 줘도 저장 위치는 변하지 않는다."""
    cams = cameras or ("top", "wrist")
    cmd = (
        "lerobot-record \\\n" + _robot_teleop_args() + f" \\\n"
        f"  --robot.cameras='{cameras_json(*cams)}' \\\n"
        f"  --dataset.repo_id={repo_id} --dataset.root={dataset_root(repo_id)} \\\n"
        f"  --dataset.single_task='{task}' \\\n"
        f"  --dataset.fps={CAMERA_KW['fps']} --dataset.num_episodes={num_episodes} "
        f"--dataset.episode_time_s={episode_time_s} --dataset.reset_time_s={reset_time_s} \\\n"
        "  --dataset.no_stamp=true --dataset.push_to_hub=false --dataset.save_teleop_action=true"
    )
    if display:
        cmd += " \\\n  --display_data=true"
    return cmd


TRAIN_OUTPUT_ROOT = "duplo/outputs/train"  # git-ignored (outputs/). 체크포인트 2~3 GB/런


def train_command(
    repo_id: str, job_name: str, steps: int = 50000, policy: str = "act", episodes: list[int] | None = None
) -> str:
    """학습 명령 (2026-09-27 act_stage1_100ep_50k 와 같은 설정: batch 8, 10k 마다 저장, wandb 끔).
    학습은 팔을 움직이지 않으므로 백그라운드로 돌리고 로그는 출력 폴더 옆 .log 에 남긴다.
    episodes: 학습에 쓸 에피소드만 (C14 사이드카의 accept=y, `episodes_meta.accepted_episodes`). None 이면 전부."""
    out = f"{TRAIN_OUTPUT_ROOT}/{job_name}"
    eps = f"  --dataset.episodes='[{','.join(map(str, episodes))}]' \\\n" if episodes is not None else ""
    return (
        "lerobot-train \\\n"
        f"  --dataset.repo_id={repo_id} --dataset.root={dataset_root(repo_id)} \\\n"
        f"{eps}"
        f"  --policy.type={policy} --policy.device=cuda --policy.push_to_hub=false \\\n"
        f"  --output_dir={out} --job_name={job_name} \\\n"
        f"  --batch_size=8 --steps={steps} --save_freq={min(10000, steps)} --log_freq=500 \\\n"
        f"  --wandb.enable=false \\\n"
        f"  > {out}.log 2>&1"
    )


def rollout_command(
    policy_path: str,
    repo_id: str,
    num_episodes: int = 5,
    episode_time_s: int = 30,
    reset_time_s: int = 15,
    task: str = "Pick up the Duplo brick and press it onto the baseplate.",
    temporal_ensemble: bool = True,
    rename_map: dict[str, str] | None = None,
) -> str:
    """정책 실행·평가 녹화 (그리퍼 가드 포함, 카메라 2 대). repo_id 는 'duplo/rollout_*' 이어야 한다.
    rename_map: 카메라 이름을 정책 입력 이름으로 바꿀 때 (X-VLA 는 `xvla_rollout_command`). None 이면 줄을 넣지 않는다.
    rollout 데이터셋은 패치 7 밖이라 action 에 가드 적용 전 정책 출력이 남는다 (STATUS.md 결정 필요).

    temporal_ensemble=True (기본, 2026-10-03 결정): ACT 를 매 프레임 질의하고 겹치는 청크를 가중 평균한다
    (--policy.n_action_steps=1 --policy.temporal_ensemble_coeff=0.01, ACT 논문 기본값). 재학습 불필요.
    ACT 전용 플래그라 다른 정책이면 False 로 준다.
    False 면 학습 설정대로 100 프레임(3.3 s)마다 새 청크로 갈아타며 그 순간 목표가 튄다.
    2026-10-03 A/B 실측 (notes/act-chunk-boundary-analysis.md): 경계 |Δaction| 배율 6.6 배 → 0.8 배,
    쌓는 순간 떨림 체감 크게 줄어듦, 놓기는 약 2 s 늦어짐. 매 프레임 추론은 평균 10.9 ms, p95 16.2 ms 로 30 Hz 예산 안."""
    if not repo_id.split("/")[-1].startswith("rollout_"):
        raise ValueError(f"rollout 데이터셋 이름은 rollout_ 로 시작해야 한다: {repo_id}")
    ensemble = (
        "  --policy.n_action_steps=1 --policy.temporal_ensemble_coeff=0.01 \\\n" if temporal_ensemble else ""
    )
    rename = f"  --rename_map={shlex.quote(json.dumps(rename_map))} \\\n" if rename_map else ""
    return (
        "lerobot-rollout \\\n"
        f"  --robot.type={ROBOT_TYPE} --robot.port={FOLLOWER_PORT} --robot.id={FOLLOWER_ID} \\\n"
        f"  --robot.position_p_coefficient={POSITION_P_COEFFICIENT} \\\n"
        f"  {gripper_guard_args()} \\\n"
        f"  --robot.cameras='{cameras_json('top', 'wrist')}' \\\n"
        f"  --policy.path={policy_path} --policy.device=cuda \\\n"
        f"{ensemble}"
        f"{rename}"
        f"  --strategy.type=episodic --fps={CAMERA_KW['fps']} \\\n"
        f"  --dataset.repo_id={repo_id} --dataset.root={dataset_root(repo_id)} \\\n"
        f"  --dataset.num_episodes={num_episodes} --dataset.episode_time_s={episode_time_s} "
        f"--dataset.reset_time_s={reset_time_s} \\\n"
        "  --dataset.no_stamp=true --dataset.push_to_hub=false \\\n"
        f"  --task='{task}' --display_data=true"
    )


def dagger_command(
    policy_path: str,
    repo_id: str,
    num_episodes: int = 10,
    task: str = "Pick up the Duplo brick and press it onto the baseplate.",
    temporal_ensemble: bool = True,
) -> str:
    """DAgger 교정 녹화 (팔이 움직인다, 리더 필요). 정책이 돌다가 조작자가 넘겨받은 구간만 녹화한다:
    스페이스 = 정책 멈춤(리더가 2 s 동안 팔로워 자세로 끌려온다, 손을 뗀다) → Tab = 교정 시작(리더 토크 꺼짐)
    → 리더로 과제 끝까지 → 팔 접고 2 s 정지 → Tab = 교정 끝(에피소드 1 개 저장) → 다음 배치 → 스페이스 = 정책 재개.
    Esc = 종료. num_episodes = 교정 에피소드 수.
    --strategy.record_sent_action=true (로컬 패치 8): 교정 구간 action 에 가드 적용 후 실제 보낸 목표를 저장해
    record 데이터셋(패치 7)과 같은 의미로 맞춘다. 학습 때 합치려면 `intervention` 피처를 빼야 한다
    (`stage2_pick` 쪽은 `teleop_action`)."""
    if not repo_id.split("/")[-1].startswith("rollout_"):
        raise ValueError(f"rollout 데이터셋 이름은 rollout_ 로 시작해야 한다: {repo_id}")
    ensemble = (
        "  --policy.n_action_steps=1 --policy.temporal_ensemble_coeff=0.01 \\\n" if temporal_ensemble else ""
    )
    return (
        "lerobot-rollout \\\n"
        f"{_robot_teleop_args()} \\\n"
        f"  --robot.cameras='{cameras_json('top', 'wrist')}' \\\n"
        f"  --policy.path={policy_path} --policy.device=cuda \\\n"
        f"{ensemble}"
        f"  --strategy.type=dagger --strategy.record_sent_action=true --fps={CAMERA_KW['fps']} \\\n"
        f"  --dataset.repo_id={repo_id} --dataset.root={dataset_root(repo_id)} \\\n"
        f"  --dataset.num_episodes={num_episodes} \\\n"
        "  --dataset.no_stamp=true --dataset.push_to_hub=false \\\n"
        f"  --task='{task}' --display_data=true"
    )


# --- X-VLA (duplo/docs/Herness-RPent.md §5, 2026-11-21 결정: vla_act = X-VLA-0.9B) ---------------
# 메인 venv 에 `--extra xvla` (transformers) 가 있어야 한다.
XVLA_BASE = "lerobot/xvla-base"  # 0.88 B, Florence-2 + soft prompt, Apache-2.0
# 우리 카메라 → xvla-base 입력 슬롯. 세 번째 슬롯은 --policy.empty_cameras=1 로 비운다.
# rollout 에도 같은 맵을 넘겨야 한다: lerobot-rollout 은 --rename_map 이 비면 카메라 검증에서 멈추고,
# 체크포인트에 저장된 맵을 빈 맵으로 덮어쓴다 (src/lerobot/rollout/context.py, 2026-11-21 확인).
XVLA_RENAME_MAP: dict[str, str] = {
    "observation.images.top": "observation.images.image",
    "observation.images.wrist": "observation.images.image2",
}
# 학습 모드. 2026-11-21 실측 (RTX 3080, duplo/stage2_pick, bf16, 데스크톱 앱이 약 1.3 GiB 차지):
#   frozen_vlm (모드 A): VLM 고정, policy transformer + soft prompt 학습 311 M — bs8 6.1 GiB, 0.26 s/step
#   full (모드 B): 전부 학습 879 M — bs2 8.4 GiB, 0.19 s/step, bs8 OOM. lerobot-train 에 gradient accumulation 없음
XVLA_MODES: dict[str, dict[str, Any]] = {
    "frozen_vlm": {"batch_size": 8, "freeze_vlm": True},
    "full": {"batch_size": 2, "freeze_vlm": False},
}


def xvla_train_args(
    repo_id: str,
    job_name: str,
    steps: int = 20000,
    mode: str = "frozen_vlm",
    episodes: list[int] | None = None,
    init: str = XVLA_BASE,
    output_dir: str | None = None,
    batch_size: int | None = None,
    log_freq: int = 500,
    save_checkpoint: bool = True,
) -> list[str]:
    """X-VLA 미세조정 인자 목록 (lerobot-train 뒤에 붙는다). `xvla_train_command` 와 `train_vram_probe.py` 가 같이 쓴다.
    init: 시작 체크포인트 (기본 xvla-base; 커뮤니티 SO-101 미세조정본이나 우리 체크포인트 경로도 가능).
    output_dir: 기본은 TRAIN_OUTPUT_ROOT/job_name. batch_size: None 이면 모드 기본값 (XVLA_MODES)."""
    if mode not in XVLA_MODES:
        raise ValueError(f"X-VLA 학습 모드는 {sorted(XVLA_MODES)} 중 하나: {mode}")
    m = XVLA_MODES[mode]
    freeze = str(m["freeze_vlm"]).lower()
    bs = batch_size or m["batch_size"]
    args = [f"--dataset.repo_id={repo_id}", f"--dataset.root={dataset_root(repo_id)}"]
    if episodes is not None:
        args.append(f"--dataset.episodes=[{','.join(map(str, episodes))}]")
    args += [
        f"--policy.path={init}",
        "--policy.dtype=bfloat16",
        "--policy.action_mode=auto",  # 6 차원 절대 관절 목표 (도, 그리퍼 0–100)
        f"--policy.freeze_vision_encoder={freeze}",
        f"--policy.freeze_language_encoder={freeze}",
        "--policy.train_policy_transformer=true",
        "--policy.train_soft_prompts=true",
        "--policy.empty_cameras=1",
        f"--rename_map={json.dumps(XVLA_RENAME_MAP)}",
        "--policy.device=cuda",
        "--policy.push_to_hub=false",
        f"--output_dir={output_dir or f'{TRAIN_OUTPUT_ROOT}/{job_name}'}",
        f"--job_name={job_name}",
        f"--batch_size={bs}",
        f"--steps={steps}",
        f"--save_freq={min(10000, steps)}",
        f"--log_freq={log_freq}",
        f"--save_checkpoint={str(save_checkpoint).lower()}",
        "--wandb.enable=false",
    ]
    return args


def xvla_train_command(
    repo_id: str,
    job_name: str,
    steps: int = 20000,
    mode: str = "frozen_vlm",
    episodes: list[int] | None = None,
    init: str = XVLA_BASE,
) -> str:
    """X-VLA 학습 명령 (팔을 움직이지 않는다, 백그라운드로 돌리고 로그는 출력 폴더 옆 .log).
    20k 스텝 예상 시간: frozen_vlm 약 1.4 h, full 약 1.1 h (2026-11-21 스텝 시간 실측으로 계산)."""
    args = xvla_train_args(repo_id, job_name, steps=steps, mode=mode, episodes=episodes, init=init)
    lines = " \\\n".join(f"  {shlex.quote(a)}" for a in args)
    return f"lerobot-train \\\n{lines} \\\n  > {TRAIN_OUTPUT_ROOT}/{job_name}.log 2>&1"


def xvla_rollout_command(
    policy_path: str,
    repo_id: str,
    num_episodes: int = 5,
    episode_time_s: int = 30,
    reset_time_s: int = 15,
    task: str = "Pick up the Duplo brick and press it onto the baseplate.",
) -> str:
    """X-VLA 정책 실행·평가 녹화 (팔이 움직인다). temporal ensembling 은 ACT 전용이라 끈다: X-VLA 는 30 행동 청크를
    통째로 실행하고 청크마다 약 93 ms 멈춘다 (2026-11-21 실측, 30 Hz 에서 약 3 틱). rename map 은 학습 때와 같아야 한다."""
    return rollout_command(
        policy_path,
        repo_id,
        num_episodes=num_episodes,
        episode_time_s=episode_time_s,
        reset_time_s=reset_time_s,
        task=task,
        temporal_ensemble=False,
        rename_map=XVLA_RENAME_MAP,
    )


def calibrate_command(arm: Arm) -> str:
    """팔 하나의 캘리브레이션 명령."""
    if arm.role == "follower":
        return f"lerobot-calibrate --robot.type={ROBOT_TYPE} --robot.port={arm.port} --robot.id={arm.name}"
    return f"lerobot-calibrate --teleop.type={TELEOP_TYPE} --teleop.port={arm.port} --teleop.id={arm.name}"
