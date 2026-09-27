#!/usr/bin/env python

# Copyright 2026 The HuggingFace Inc. team. All rights reserved.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Local patch 6: gripper contact guard. Pure-logic tests plus SOFollower.send_action integration."""

from contextlib import contextmanager
from unittest.mock import MagicMock

import pytest

from lerobot.robots.so_follower import (
    GripperContactGuard,
    GripperContactGuardConfig,
    SO101Follower,
    SO101FollowerConfig,
)

FPS = 30
DT = 1 / FPS


@pytest.fixture
def cfg():
    return GripperContactGuardConfig(enabled=True)  # trial4 defaults: 1.5 / 0.15 / 0.5 / 15 / 0.8


def run(guard, frames):
    """frames: iterable of (goal, position, current); returns list of sent goals at 30 Hz."""
    return [guard.step(i * DT, g, p, c) for i, (g, p, c) in enumerate(frames)]


def test_free_motion_passes_through(cfg):
    guard = GripperContactGuard(cfg)
    # Closing fast in free air: the follower lags by 8 % but keeps moving, current stays low.
    frames = [(40 - 4 * i, 48 - 4 * i, 5) for i in range(10)]
    assert run(guard, frames) == [g for g, _, _ in frames]
    assert not guard.latched


def test_latches_after_window_and_holds_margin(cfg):
    guard = GripperContactGuard(cfg)
    # Blocked by a brick at 16.4 while the operator squeezes to 0. Current ~120 as measured.
    sent = run(guard, [(0.0, 16.4, 120)] * 10)
    # First frames pass through (window not yet 0.15 s), then latch at contact - 0.8.
    assert sent[0] == 0.0
    assert guard.latched and guard.contact_position == 16.4
    assert sent[-1] == pytest.approx(16.4 - 0.8)
    # The latch happened within the first 0.2 s (6 frames at 30 Hz).
    assert any(s == pytest.approx(15.6) for s in sent[:7])


def test_hold_never_ratchets_closed(cfg):
    guard = GripperContactGuard(cfg)
    run(guard, [(0.0, 16.4, 120)] * 8)
    # The brick compresses slightly and the operator squeezes harder: the sent goal stays put.
    sent = run(guard, [(0.0, 16.0, 30), (0.0, 15.9, 20), (0.0, 15.9, 8)])
    assert sent == [pytest.approx(15.6)] * 3


def test_release_when_leader_opens_past_contact(cfg):
    guard = GripperContactGuard(cfg)
    run(guard, [(1.0, 16.4, 120)] * 8)
    assert guard.latched
    # Opening below the contact position keeps the hold (same as without the guard: nothing moves).
    assert guard.step(1.0, 10.0, 16.4, 8) == pytest.approx(15.6)
    # Opening past the contact releases immediately and the goal passes through.
    assert guard.step(1.1, 17.0, 16.4, 8) == 17.0
    assert not guard.latched


def test_regrasp_narrower_object_after_release(cfg):
    guard = GripperContactGuard(cfg)
    run(guard, [(1.0, 39.0, 110)] * 8)  # 2x4 brick
    assert guard.contact_position == 39.0
    guard.step(2.0, 60.0, 45.0, 3)  # open
    sent = run(guard, [(1.0, 16.3, 115)] * 8)  # 2x2 brick
    assert guard.contact_position == 16.3
    assert sent[-1] == pytest.approx(16.3 - 0.8)


def test_slow_close_with_low_current_does_not_latch(cfg):
    guard = GripperContactGuard(cfg)
    # 1.5 % lag but the gripper is only pushing air: current below the auxiliary threshold.
    frames = [(20 - 0.05 * i, 21.6 - 0.05 * i, 8) for i in range(30)]
    assert run(guard, frames) == [pytest.approx(g) for g, _, _ in frames]
    assert not guard.latched


def test_moving_with_high_current_does_not_latch(cfg):
    guard = GripperContactGuard(cfg)
    frames = [(0.0, 30 - 1.0 * i, 100) for i in range(20)]
    assert run(guard, frames) == [0.0] * 20
    assert not guard.latched


def test_small_error_does_not_latch(cfg):
    guard = GripperContactGuard(cfg)
    # Empty close: goal 0, gripper rests at its mechanical stop 0.7 %.
    assert run(guard, [(0.0, 0.7, 1)] * 20) == [0.0] * 20
    assert not guard.latched


def test_window_resets_when_condition_breaks(cfg):
    guard = GripperContactGuard(cfg)
    frames = [(0.0, 16.4, 120)] * 3 + [(0.0, 16.4, 5)] + [(0.0, 16.4, 120)] * 3
    run(guard, frames)
    assert not guard.latched  # 3 frames (0.1 s) on each side, never 0.15 s in a row


@pytest.mark.parametrize(
    "kwargs",
    [{"min_error": 0}, {"hold_margin": 2.0}, {"contact_seconds": -1}, {"contact_current": -1}],
)
def test_invalid_config(kwargs):
    with pytest.raises(ValueError):
        GripperContactGuardConfig(**kwargs)


# --- SOFollower.send_action integration (mock bus, no hardware) -------------------------------------


def _make_bus_mock() -> MagicMock:
    bus = MagicMock(name="FeetechBusMock")
    bus.is_connected = False

    def _connect():
        bus.is_connected = True

    def _disconnect(_disable=True):
        bus.is_connected = False

    bus.connect.side_effect = _connect
    bus.disconnect.side_effect = _disconnect

    @contextmanager
    def _cm():
        yield

    bus.torque_disabled.side_effect = _cm
    bus.is_calibrated = True
    return bus


@pytest.fixture
def follower_factory(tmp_path, monkeypatch):
    def make(**guard_kwargs):
        bus = _make_bus_mock()

        def _bus_ctor(*_a, **kw):
            bus.motors = kw["motors"]
            return bus

        monkeypatch.setattr("lerobot.robots.so_follower.so_follower.FeetechMotorsBus", _bus_ctor)
        monkeypatch.setattr("lerobot.robots.so_follower.so_follower.make_cameras_from_configs", lambda _c: {})
        config = SO101FollowerConfig(
            port="/dev/null",
            id="test",
            calibration_dir=tmp_path,
            gripper_guard=GripperContactGuardConfig(**guard_kwargs),
        )
        robot = SO101Follower(config)
        robot.connect(calibrate=False)
        return robot, bus

    return make


def _action(gripper):
    return {
        "shoulder_pan.pos": 1.0,
        "shoulder_lift.pos": 2.0,
        "elbow_flex.pos": 3.0,
        "wrist_flex.pos": 4.0,
        "wrist_roll.pos": 5.0,
        "gripper.pos": gripper,
    }


def test_guard_disabled_by_default_no_extra_reads(follower_factory):
    robot, bus = follower_factory()
    assert robot.gripper_guard is None
    sent = robot.send_action(_action(0.0))
    assert sent == _action(0.0)
    bus.read.assert_not_called()


def test_guard_clamps_gripper_only_and_returns_sent_goal(follower_factory, monkeypatch):
    robot, bus = follower_factory(enabled=True)
    # Blocked gripper at 16.4 %, current 120.
    bus.read.side_effect = lambda name, motor, **kw: {"Present_Position": 16.4, "Present_Current": 120}[name]
    t = [0.0]
    monkeypatch.setattr("lerobot.robots.so_follower.so_follower.time.perf_counter", lambda: t[0])
    sent = None
    for i in range(8):
        t[0] = i * DT
        sent = robot.send_action(_action(0.0))
    assert sent["gripper.pos"] == pytest.approx(15.6)
    for k, v in _action(0.0).items():
        if k != "gripper.pos":
            assert sent[k] == v
    goal = bus.sync_write.call_args.args[1]
    assert goal["gripper"] == pytest.approx(15.6) and goal["elbow_flex"] == 3.0
    # Two single-motor reads per call, with the configured retries.
    bus.read.assert_any_call("Present_Position", "gripper", num_retry=robot.config.num_read_retries)
    bus.read.assert_any_call(
        "Present_Current", "gripper", normalize=False, num_retry=robot.config.num_read_retries
    )


def test_guard_read_failure_passes_goal_through(follower_factory, caplog):
    robot, bus = follower_factory(enabled=True)
    bus.read.side_effect = RuntimeError("Failed to read 'Present_Current' ... Overload error!")
    with caplog.at_level("WARNING"):
        sent = robot.send_action(_action(0.0))
    assert sent["gripper.pos"] == 0.0
    bus.sync_write.assert_called_once()
    assert "gripper guard" in caplog.text
