"""armconfig 의 X-VLA 명령 빌더 (하드웨어 없음)."""

import json
import shlex

import pytest

from duplo.tools import armconfig


def _shell_args(cmd: str) -> list[str]:
    """빌더가 만든 셸 명령을 실제 셸처럼 쪼갠다 (줄바꿈 이스케이프와 로그 리다이렉트 제거)."""
    body = cmd.replace("\\\n", " ").split(" > ")[0]
    return shlex.split(body)


def _flag(args: list[str], name: str) -> str:
    vals = [a.split("=", 1)[1] for a in args if a.startswith(f"{name}=")]
    assert len(vals) == 1, f"{name}: {vals}"
    return vals[0]


def test_frozen_vlm_mode_defaults():
    args = armconfig.xvla_train_args("duplo/stage2_pick", "xvla_test")
    assert _flag(args, "--policy.path") == armconfig.XVLA_BASE
    assert _flag(args, "--policy.dtype") == "bfloat16"
    assert _flag(args, "--policy.action_mode") == "auto"
    assert _flag(args, "--policy.freeze_vision_encoder") == "true"
    assert _flag(args, "--policy.freeze_language_encoder") == "true"
    assert _flag(args, "--policy.empty_cameras") == "1"
    assert _flag(args, "--batch_size") == "8"
    assert _flag(args, "--dataset.root") == armconfig.dataset_root("duplo/stage2_pick")
    assert _flag(args, "--output_dir") == f"{armconfig.TRAIN_OUTPUT_ROOT}/xvla_test"
    assert json.loads(_flag(args, "--rename_map")) == armconfig.XVLA_RENAME_MAP


def test_full_mode_unfreezes_and_uses_batch_2():
    args = armconfig.xvla_train_args("duplo/stage2_pick", "xvla_test", mode="full")
    assert _flag(args, "--policy.freeze_vision_encoder") == "false"
    assert _flag(args, "--policy.freeze_language_encoder") == "false"
    assert _flag(args, "--batch_size") == "2"


def test_unknown_mode_rejected():
    with pytest.raises(ValueError):
        armconfig.xvla_train_args("duplo/stage2_pick", "x", mode="lora")


def test_probe_overrides():
    args = armconfig.xvla_train_args(
        "duplo/stage2_pick",
        "p",
        steps=20,
        output_dir="/tmp/p",
        batch_size=4,
        log_freq=5,
        save_checkpoint=False,
    )
    assert _flag(args, "--batch_size") == "4"
    assert _flag(args, "--save_checkpoint") == "false"
    assert _flag(args, "--log_freq") == "5"
    assert _flag(args, "--save_freq") == "20"
    assert _flag(args, "--output_dir") == "/tmp/p"


def test_train_command_round_trips_through_shell():
    cmd = armconfig.xvla_train_command("duplo/stage2_pick", "xvla_test", episodes=[0, 3, 5])
    assert cmd.startswith("lerobot-train \\\n")
    assert cmd.endswith(f"> {armconfig.TRAIN_OUTPUT_ROOT}/xvla_test.log 2>&1")
    shell = _shell_args(cmd)
    expected = armconfig.xvla_train_args("duplo/stage2_pick", "xvla_test", episodes=[0, 3, 5])
    assert shell[0] == "lerobot-train"
    assert shell[1:] == expected
    assert _flag(shell, "--dataset.episodes") == "[0,3,5]"


def test_xvla_rollout_passes_rename_map_and_no_ensembling():
    cmd = armconfig.xvla_rollout_command(
        "duplo/outputs/train/x/checkpoints/last/pretrained_model", "duplo/rollout_x"
    )
    shell = _shell_args(cmd)
    assert json.loads(_flag(shell, "--rename_map")) == armconfig.XVLA_RENAME_MAP
    assert not any(a.startswith("--policy.temporal_ensemble_coeff") for a in shell)
    assert not any(a.startswith("--policy.n_action_steps") for a in shell)


def test_xvla_rollout_requires_rollout_prefix():
    with pytest.raises(ValueError):
        armconfig.xvla_rollout_command("p", "duplo/stage2_x")


def test_act_rollout_unchanged_without_rename_map():
    cmd = armconfig.rollout_command("p", "duplo/rollout_x")
    assert "--rename_map" not in cmd
    assert "--policy.temporal_ensemble_coeff=0.01" in cmd
