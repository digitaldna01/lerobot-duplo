"""Synthetic values below exercise logic, not hardware tuning."""

import csv
import io
from dataclasses import replace
from unittest.mock import Mock

import pytest

from duplo.tools.gripper_guard import GripperGuard, GuardConfig
from duplo.tools.gripper_guard_trial import control_loop, replay, teleoperate


@pytest.fixture
def config():
    return GuardConfig(
        contact_current=80,
        contact_seconds=0.1,
        stall_tolerance=0.2,
        min_error=2,
        hold_margin=0.5,
        relax_per_second=1,
        opening_deadband=0.1,
        rearm_distance=2,
        max_sample_gap=0.2,
    )


def contact(guard, pos=16, start=0, leader=0):
    guard.step(start, leader, pos, 100)
    guard.step(start + 0.06, leader, pos, 100)
    result = guard.step(start + 0.12, leader, pos, 100)
    assert result.state == "hold"
    return result


@pytest.mark.parametrize("position", [4, 16, 42, 80])
def test_each_object_gets_its_own_contact(config, position):
    result = contact(GripperGuard(config), position)
    assert result.contact_position == position
    assert result.target == position - config.hold_margin


def test_free_motion_is_unchanged(config):
    guard = GripperGuard(config)
    for i in range(10):
        desired = 40 - i
        result = guard.step(i * 0.03, desired, desired + 3, 10)
        assert result.target == desired
        assert result.state == "follow"


def test_moving_with_high_current_is_not_contact(config):
    guard = GripperGuard(config)
    for i in range(10):
        assert guard.step(i * 0.03, 0, 40 - i, 100).state == "follow"


def test_current_spike_or_stall_alone_does_not_latch(config):
    guard = GripperGuard(config)
    for i, current in enumerate([100, 0, 100, 0, 100, 0, 0, 0]):
        assert guard.step(i * 0.05, 0, 16, current).state == "follow"


def test_hold_does_not_ratchet_closed_or_reapply_leader_pressure(config):
    guard = GripperGuard(config)
    target = contact(guard, leader=4).target
    for i, (leader, pos) in enumerate([(3, 15.8), (2, 15.6), (0, 15.4), (0, 15.2)]):
        result = guard.step(0.15 + i * 0.03, leader, pos, 20)
        assert result.target == target
        assert result.state == "hold"


def test_high_current_only_relaxes_with_elapsed_time(config):
    guard = GripperGuard(config)
    target = contact(guard).target
    result = guard.step(0.17, 0, 16, 100)
    assert result.target == pytest.approx(target + 0.05)
    # Position moving below the previous target must not drag that target closed.
    assert guard.step(0.22, 0, 15, 100).target == result.target


def test_slow_opening_accumulates_and_bypasses_contact_delay(config):
    guard = GripperGuard(config)
    contact(guard)
    assert guard.step(0.15, 0.06, 16, 0).target == 15.5
    result = guard.step(0.18, 0.12, 16, 100)
    assert result.target == pytest.approx(16.12)


def test_external_motion_without_leader_opening_does_not_rearm(config):
    guard = GripperGuard(config)
    contact(guard)
    assert guard.step(0.15, 0, 20, 0).state == "hold"


def test_open_rebase_and_grab_different_object(config):
    guard = GripperGuard(config)
    contact(guard)
    result = guard.step(0.15, 5, 19, 0)
    assert result.state == "follow" and result.contact_position is None
    assert result.target == 24
    # No snap back to the old leader input (5).
    assert guard.step(0.18, 5, 24, 0).target == 24
    # Close again on a different, wider object at 30.
    result = contact(guard, pos=30, start=0.21, leader=0)
    assert result.contact_position == 30 and result.target == 29.5


def test_full_open_restores_original_mapping(config):
    guard = GripperGuard(config)
    contact(guard)
    guard.step(0.15, 5, 19, 0)
    assert guard.step(0.18, 100, 90, 0).target == 100
    assert guard.step(0.21, 99, 100, 0).target == 99


@pytest.mark.parametrize(
    "sample",
    [(0.15, 0, 16, float("nan")), (0.15, 0, 16, -1), (0.15, 101, 16, 0), (0.12, 0, 16, 0), (0.5, 0, 16, 0)],
)
def test_bad_or_stale_input_raises_instead_of_sending_new_goal(config, sample):
    guard = GripperGuard(config)
    contact(guard)
    with pytest.raises(ValueError):
        guard.step(*sample)


@pytest.mark.parametrize(
    "field,value",
    [("contact_current", 0), ("contact_seconds", float("nan")), ("hold_margin", 3), ("rearm_distance", 0.05)],
)
def test_invalid_config(config, field, value):
    with pytest.raises(ValueError):
        replace(config, **{field: value})


def test_offline_replay_keeps_input_and_proposed_target_separate(config, tmp_path):
    source, dest = tmp_path / "source.csv", tmp_path / "out.csv"
    source.write_text("t,cmd_gripper,pos_gripper,cur_gripper\n0,0,42,100\n.06,0,42,100\n.12,0,42,100\n")
    replay(source, dest, config)
    rows = list(csv.DictReader(dest.open()))
    assert rows[-1]["leader_gripper"] == "0.0"
    assert rows[-1]["target_gripper"] == "41.5"
    with pytest.raises(FileExistsError):
        replay(source, dest, config)


def test_sensor_failure_does_not_send_a_command(config):
    leader = Mock()
    leader.get_action.return_value = {"gripper.pos": 0}
    follower = Mock()
    follower.get_observation.return_value = {"gripper.pos": 16}
    follower.bus.read.side_effect = OSError("read failed")
    stream = io.StringIO()
    with pytest.raises(OSError):
        control_loop(leader, follower, GripperGuard(config), csv.writer(stream), stream, 1, 30)
    follower.send_action.assert_not_called()


def test_other_joints_unchanged_and_actual_command_logged(config, monkeypatch):
    leader = Mock()
    leader.get_action.return_value = {"gripper.pos": 0, "elbow_flex.pos": 23}
    follower = Mock()
    follower.get_observation.return_value = {"gripper.pos": 16}
    follower.bus.read.return_value = 100
    follower.send_action.return_value = {"gripper.pos": 15.5, "elbow_flex.pos": 23}
    guard = GripperGuard(config)
    contact(guard)
    ticks = iter([0, 0.13, 0.13, 0.15, 0.16, 2])
    monkeypatch.setattr("duplo.tools.gripper_guard_trial.time.monotonic", lambda: next(ticks))
    monkeypatch.setattr("duplo.tools.gripper_guard_trial.time.sleep", lambda _: None)
    stream = io.StringIO()
    control_loop(leader, follower, guard, csv.writer(stream), stream, 1, 30)
    action = follower.send_action.call_args.args[0]
    assert action["elbow_flex.pos"] == 23
    assert action["gripper.pos"] > 15.5
    assert leader.get_action.return_value["gripper.pos"] == 0
    assert list(csv.reader(io.StringIO(stream.getvalue())))[0][4] == "15.5"


@pytest.mark.parametrize("failure", ["connect", "calibration", "configure", "read", "interrupt"])
def test_trial_cleans_up_both_buses_on_failures(config, tmp_path, monkeypatch, failure):
    import lerobot.robots.so_follower as followers
    import lerobot.teleoperators.so_leader as leaders

    leader, follower = Mock(), Mock()
    for device in (leader, follower):
        device.bus.is_connected = True
        device.is_calibrated = True
    monkeypatch.setattr(leaders, "SO101Leader", lambda _: leader)
    monkeypatch.setattr(followers, "SO101Follower", lambda _: follower)
    if failure == "connect":
        follower.bus.connect.side_effect = RuntimeError("connect")
    elif failure == "calibration":
        follower.is_calibrated = False
    elif failure == "configure":
        follower.configure.side_effect = RuntimeError("configure")
    else:
        monkeypatch.setattr(
            "duplo.tools.gripper_guard_trial.control_loop",
            Mock(side_effect=KeyboardInterrupt() if failure == "interrupt" else RuntimeError("read")),
        )
    with pytest.raises((RuntimeError, KeyboardInterrupt)):
        teleoperate(tmp_path / "trial.csv", config, 1, 30)
    follower.bus.disconnect.assert_called_once()
    leader.bus.disconnect.assert_called_once()


def test_smaller_object_is_reachable_after_rearm(config):
    guard = GripperGuard(config)
    contact(guard, pos=42)
    guard.step(0.15, 5, 45, 0)
    assert guard.step(0.18, 5, 50, 0).target == 50
    # Rebased mapping still reaches zero; an additive offset cannot do this.
    assert guard.step(0.21, 0, 4, 100).target == 0
    guard.step(0.27, 0, 4, 100)
    result = guard.step(0.33, 0, 4, 100)
    assert result.state == "hold" and result.contact_position == 4
    assert result.target == 3.5


def test_slow_read_does_not_send_a_command(config, monkeypatch):
    leader = Mock()
    leader.get_action.return_value = {"gripper.pos": 0}
    follower = Mock()
    follower.get_observation.return_value = {"gripper.pos": 16}
    follower.bus.read.return_value = 100
    ticks = iter([0, 0.01, 0.02, 0.5])
    monkeypatch.setattr("duplo.tools.gripper_guard_trial.time.monotonic", lambda: next(ticks))
    stream = io.StringIO()
    with pytest.raises(RuntimeError, match="too long"):
        control_loop(leader, follower, GripperGuard(config), csv.writer(stream), stream, 1, 30)
    follower.send_action.assert_not_called()


def test_cleanup_failure_still_releases_other_bus_and_is_not_silenced(config, tmp_path, monkeypatch):
    import lerobot.robots.so_follower as followers
    import lerobot.teleoperators.so_leader as leaders

    leader, follower = Mock(), Mock()
    for device in (leader, follower):
        device.bus.is_connected = True
        device.is_calibrated = True
    follower.bus.disconnect.side_effect = RuntimeError("disconnect failure")
    monkeypatch.setattr(leaders, "SO101Leader", lambda _: leader)
    monkeypatch.setattr(followers, "SO101Follower", lambda _: follower)
    monkeypatch.setattr("duplo.tools.gripper_guard_trial.control_loop", Mock())
    with pytest.raises(RuntimeError, match="cleanup failed"):
        teleoperate(tmp_path / "trial.csv", config, 1, 30)
    leader.bus.disconnect.assert_called_once()
