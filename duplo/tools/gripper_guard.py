"""Experimental gripper command conditioning; no hardware access.

Positions use LeRobot's gripper range 0..100 (larger means more open).
Current is the raw Present_Current register, NOT amperes or measured grip force.
All tuning values must be supplied explicitly; none are validated hardware defaults.
"""

import math
from collections import deque
from dataclasses import dataclass, fields


@dataclass(frozen=True)
class GuardConfig:
    contact_current: float
    contact_seconds: float
    stall_tolerance: float
    min_error: float
    hold_margin: float
    relax_per_second: float
    opening_deadband: float
    rearm_distance: float
    max_sample_gap: float

    def __post_init__(self):
        for field in fields(self):
            value = getattr(self, field.name)
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{field.name} must be finite and positive")
        if self.hold_margin >= self.min_error:
            raise ValueError("hold_margin must be smaller than min_error")
        if self.opening_deadband >= self.rearm_distance:
            raise ValueError("opening_deadband must be smaller than rearm_distance")
        if self.rearm_distance >= 100:
            raise ValueError("rearm_distance must be smaller than 100")


@dataclass(frozen=True)
class GuardOutput:
    target: float
    state: str
    contact_position: float | None


class GripperGuard:
    """Latch each contact independently; never ratchet a held target closed.

    Opening is mapped relative to the operator's minimum input since contact.
    After sufficient measured opening, resume following with a rebased input mapping
    to avoid jumping back to the old close command. This indicates rearming, not
    proof that the object has been released. A new contact gets a new latch.
    """

    def __init__(self, config: GuardConfig):
        self.config = config
        self._history: deque[tuple[float, float]] = deque()
        self._last_time: float | None = None
        self._pivot: tuple[float, float] | None = None
        self._target = 0.0
        self._contact: float | None = None
        self._leader_anchor = 0.0
        self._leader_min = 0.0

    def step(self, now: float, leader: float, position: float, current: float) -> GuardOutput:
        c = self.config
        if not all(math.isfinite(v) for v in (now, leader, position, current)):
            raise ValueError("Non-finite sensor sample; stop the control loop")
        if not (0 <= leader <= 100 and 0 <= position <= 100 and current >= 0):
            raise ValueError("Sensor sample outside gripper/raw-current range")
        dt = 0.0 if self._last_time is None else now - self._last_time
        if self._last_time is not None and not 0 < dt <= c.max_sample_gap:
            raise ValueError("Non-monotonic or stale sample; stop the control loop")
        self._last_time = now

        if self._contact is not None:
            # Track a valley so slow opening is not lost to per-frame deadbands.
            delta = leader - self._leader_anchor
            self._leader_min = min(self._leader_min, leader)
            if delta > c.opening_deadband:
                self._target = min(100.0, max(position, self._target) + delta)
                self._leader_anchor = leader
            else:
                self._leader_anchor = min(self._leader_anchor, leader)
            if delta <= c.opening_deadband and current >= c.contact_current:
                # Relax only. Never chase a moving contact toward closed.
                self._target = max(self._target, min(position, self._target + c.relax_per_second * dt))

            if position >= self._contact + c.rearm_distance and leader - self._leader_min >= c.rearm_distance:
                self._pivot = (leader, self._target)
                self._contact = None
                self._history.clear()
            return self._output()

        # Map through (0, 0), the rearm point, and (100, 100). An additive
        # offset would make smaller objects unreachable on the next grasp.
        desired = leader
        if self._pivot is not None:
            pivot_input, pivot_target = self._pivot
            if leader <= pivot_input and pivot_input > 0:
                desired = pivot_target * leader / pivot_input
            elif pivot_input < 100:
                desired = pivot_target + (100 - pivot_target) * (leader - pivot_input) / (100 - pivot_input)
            if leader == 100:
                self._pivot = None
        desired = min(100.0, max(0.0, desired))
        self._target = desired

        if position - desired >= c.min_error and current >= c.contact_current:
            self._history.append((now, position))
            # Keep one sample at/before the window boundary.
            while len(self._history) > 1 and self._history[1][0] <= now - c.contact_seconds:
                self._history.popleft()
            if now - self._history[0][0] >= c.contact_seconds:
                positions = [p for _, p in self._history]
                if max(positions) - min(positions) <= c.stall_tolerance:
                    self._contact = position
                    self._leader_anchor = leader
                    self._leader_min = leader
                    self._target = max(desired, position - c.hold_margin)
                    self._history.clear()
        else:
            self._history.clear()
        return self._output()

    def _output(self) -> GuardOutput:
        return GuardOutput(self._target, "hold" if self._contact is not None else "follow", self._contact)
