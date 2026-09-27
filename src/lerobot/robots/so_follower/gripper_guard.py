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

"""Local patch 6: gripper contact guard (pure logic, no hardware access).

Why: in position mode the STS3215 has no force command. When the follower gripper is blocked by an
object and the commanded goal stays well below the blocked position, the servo pushes with a torque
proportional to the position error, and after ~2 s of sustained error its overload protection trips
(observed 2026-09-27 on an SO-101 follower: 2.7 % sustained error tripped it; 1.5 % held for 5.7 s
did not). The guard detects the block and then never commands the gripper more than ``hold_margin``
below the contact position, so the sustained error, and with it the current, stays small.

Units: gripper positions are LeRobot's ``RANGE_0_100`` percent (larger = more open). ``current`` is the
raw ``Present_Current`` register, used only as a low auxiliary threshold; it is not a force measurement.
"""

from collections import deque
from dataclasses import dataclass


@dataclass
class GripperContactGuardConfig:
    """Tuning of the contact guard. Defaults come from the 2026-09-27 SO-101 trials (duplo/notes)."""

    enabled: bool = False
    # The goal must be at least this far (percent) below the present position to count as "pushing".
    min_error: float = 1.5
    # The pushing condition must hold this long (seconds) with the position stalled before latching.
    contact_seconds: float = 0.15
    # Maximum position excursion (percent) within the window for the gripper to count as stalled.
    stall_tolerance: float = 0.5
    # Auxiliary condition: raw Present_Current must be at least this. Filters very slow free closes.
    contact_current: float = 15.0
    # While latched, the goal sent is never below ``contact_position - hold_margin`` (percent).
    hold_margin: float = 0.8

    def __post_init__(self) -> None:
        for name in ("min_error", "contact_seconds", "stall_tolerance", "hold_margin"):
            if getattr(self, name) <= 0:
                raise ValueError(f"gripper_guard.{name} must be positive")
        if self.contact_current < 0:
            raise ValueError("gripper_guard.contact_current must be >= 0")
        if self.hold_margin >= self.min_error:
            raise ValueError("gripper_guard.hold_margin must be smaller than min_error")


class GripperContactGuard:
    """Latch the position where the gripper got blocked; never command further closed than that minus a margin.

    States:
      * following: the goal passes through. A window of (time, position) samples is kept while the goal
        is at least ``min_error`` below the present position and the current is at least
        ``contact_current``; any frame that fails either condition clears the window.
      * latched: once the window spans ``contact_seconds`` with the position stalled within
        ``stall_tolerance``, the present position is the contact position. The sent goal becomes
        ``max(goal, contact - hold_margin)``. The latch releases as soon as the requested goal opens to
        the contact position or beyond; the next block is detected afresh.

    Nothing here remaps the operator's input: opening the leader below the block width has no visible
    effect, exactly as without the guard, and re-grasping a narrower object works because the latch is
    released the moment the leader opens past the previous contact.
    """

    def __init__(self, config: GripperContactGuardConfig):
        self.config = config
        self.contact_position: float | None = None
        self._window: deque[tuple[float, float]] = deque()

    @property
    def latched(self) -> bool:
        return self.contact_position is not None

    def reset(self) -> None:
        self.contact_position = None
        self._window.clear()

    def step(self, now: float, goal: float, position: float, current: float) -> float:
        """Return the gripper goal to send given the requested goal and the present position/current."""
        c = self.config

        if self.contact_position is not None:
            if goal >= self.contact_position:
                self.reset()
                return goal
            return max(goal, self.contact_position - c.hold_margin)

        if position - goal >= c.min_error and current >= c.contact_current:
            self._window.append((now, position))
            # Keep one sample at or before the window boundary so the span check is exact.
            while len(self._window) > 1 and self._window[1][0] <= now - c.contact_seconds:
                self._window.popleft()
            if now - self._window[0][0] >= c.contact_seconds:
                positions = [p for _, p in self._window]
                if max(positions) - min(positions) <= c.stall_tolerance:
                    self.contact_position = position
                    self._window.clear()
                    return max(goal, position - c.hold_margin)
        else:
            self._window.clear()
        return goal
