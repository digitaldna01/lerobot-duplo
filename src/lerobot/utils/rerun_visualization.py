# Copyright 2024 The HuggingFace Inc. team. All rights reserved.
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

"""Rerun visualization backend.

Live control-loop streaming to the Rerun viewer (:func:`log_rerun_data`). Callers usually select a
backend at runtime through the dispatch in :mod:`lerobot.utils.visualization_utils` rather than
importing from here directly. Requires the ``viz`` extra (``pip install 'lerobot[viz]'``).
"""

import atexit
import contextlib
import logging
import numbers
import os
import queue
import threading
import time

import numpy as np

from lerobot.configs import DEPTH_MILLIMETER_UNIT, infer_depth_unit
from lerobot.lerobot_types import RobotAction, RobotObservation

from .constants import ACTION, ACTION_PREFIX, OBS_PREFIX, OBS_STR
from .import_utils import require_package


def _is_scalar(x):
    return isinstance(x, (float | numbers.Real | np.integer | np.floating)) or (
        isinstance(x, np.ndarray) and x.ndim == 0
    )


# Local patch: never let the Rerun SDK block the robot control loop.
#
# If the viewer is absent or stops consuming (e.g. it crashed, or it never started because the GPU
# stack cannot run it, as happens under WSLg), the SDK's internal channel fills after a few seconds
# and every `rr.log()` call blocks *forever* inside native code. Called from the control loop, that
# freezes the follower with torque enabled and swallows Ctrl+C (observed 2026-09-20). Both
# `rr.disconnect()` and `rr.rerun_shutdown()` block the same way once the channel is full.
#
# So `init_rerun` starts a background thread that performs the actual `rr.log()` calls, and
# `log_rerun_data` only hands the newest frame to that thread (dropping frames when it is behind).
# `shutdown_rerun` bounds every potentially-blocking call with a timeout and, if the SDK is stuck,
# unregisters its atexit flush so the process can still exit.

# How long the worker may sit inside one `rr.log()` before we tell the operator frames are being dropped.
RERUN_STALL_WARN_AFTER_S = 3.0
# How long shutdown waits for the worker / the SDK's final flush before giving up on them.
RERUN_SHUTDOWN_TIMEOUT_S = 3.0

_worker: "_RerunLogWorker | None" = None


class _RerunLogWorker:
    """Runs `_log_rerun_data_sync` on a daemon thread. Keeps at most one pending frame (the newest)."""

    def __init__(self) -> None:
        self._queue: queue.Queue = queue.Queue(maxsize=1)
        self._stop = threading.Event()
        self._busy_since: float | None = None
        self._stall_warned = False
        self.dropped = 0
        self._thread = threading.Thread(target=self._run, name="lerobot-rerun-log", daemon=True)
        self._thread.start()

    @property
    def stalled(self) -> bool:
        busy_since = self._busy_since
        return busy_since is not None and (time.perf_counter() - busy_since) > RERUN_STALL_WARN_AFTER_S

    def submit(self, observation, action, compress_images: bool) -> None:
        item = (observation, action, compress_images)
        try:
            self._queue.put_nowait(item)
        except queue.Full:
            # The worker is behind: replace the waiting frame with this newer one.
            with contextlib.suppress(queue.Empty):
                self._queue.get_nowait()
            with contextlib.suppress(queue.Full):
                self._queue.put_nowait(item)
            self.dropped += 1

        if self.stalled:
            if not self._stall_warned:
                logging.warning(
                    "Rerun viewer is not consuming data (no rr.log() has returned for "
                    f"{RERUN_STALL_WARN_AFTER_S:.0f}s). Display frames are being dropped; the control loop "
                    "keeps running. Is the viewer window open?"
                )
                self._stall_warned = True
        else:
            self._stall_warned = False

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                item = self._queue.get(timeout=0.1)
            except queue.Empty:
                continue
            if item is None:
                break
            self._busy_since = time.perf_counter()
            try:
                _log_rerun_data_sync(*item)
            except Exception:
                logging.exception("Rerun logging failed; continuing without this frame.")
            self._busy_since = None

    def stop(self, timeout: float) -> bool:
        """Ask the thread to finish. Returns False if it is still alive (stuck in native code) after `timeout`."""
        self._stop.set()
        with contextlib.suppress(queue.Full):
            self._queue.put_nowait(None)
        self._thread.join(timeout)
        return not self._thread.is_alive()


def _call_with_timeout(fn, timeout: float) -> bool:
    """Run `fn` on a daemon thread; return True if it finished within `timeout` seconds."""
    done = threading.Event()

    def _target() -> None:
        try:
            fn()
        finally:
            done.set()

    threading.Thread(target=_target, name="lerobot-rerun-shutdown", daemon=True).start()
    return done.wait(timeout)


def init_rerun(
    session_name: str = "lerobot_control_loop",
    ip: str | None = None,
    port: int | None = None,
    background: bool = True,
) -> None:
    """
    Initializes the Rerun SDK for visualizing the control loop.

    Args:
        session_name: Name of the Rerun session.
        ip: Optional IP for connecting to a Rerun server.
        port: Optional port for connecting to a Rerun server.
        background: Log from a background thread so a stalled viewer can never block the caller
            (see the local-patch note above). Set to False to log synchronously.
    """

    require_package("rerun-sdk", extra="viz", import_name="rerun")
    import rerun as rr

    global _worker
    if _worker is not None:
        _worker.stop(timeout=RERUN_SHUTDOWN_TIMEOUT_S)
        _worker = None

    log_rerun_data.blueprint = None  # Reset blueprint cache for new session

    batch_size = os.getenv("RERUN_FLUSH_NUM_BYTES", "8000")
    os.environ["RERUN_FLUSH_NUM_BYTES"] = batch_size
    rr.init(session_name)
    memory_limit = os.getenv("LEROBOT_RERUN_MEMORY_LIMIT", "10%")
    if ip and port:
        rr.connect_grpc(url=f"rerun+http://{ip}:{port}/proxy")
    else:
        rr.spawn(memory_limit=memory_limit)

    if background:
        _worker = _RerunLogWorker()


def shutdown_rerun() -> None:
    """Shuts down the Rerun SDK gracefully, without ever hanging the caller (see the local-patch note)."""

    require_package("rerun-sdk", extra="viz", import_name="rerun")
    import rerun as rr

    global _worker
    worker, _worker = _worker, None

    stuck = False
    if worker is not None and not worker.stop(timeout=RERUN_SHUTDOWN_TIMEOUT_S):
        stuck = True  # Worker is inside a blocked rr.log(); the SDK flush below would block too.

    sdk_shutdown = getattr(rr, "rerun_shutdown", None)
    if sdk_shutdown is not None:
        if not stuck:
            stuck = not _call_with_timeout(sdk_shutdown, RERUN_SHUTDOWN_TIMEOUT_S)
        if stuck:
            logging.warning(
                f"Rerun did not flush within {RERUN_SHUTDOWN_TIMEOUT_S:.0f}s (viewer not consuming data). "
                "Skipping the final flush so the process can exit; the remaining display data is lost."
            )
            # rerun registers its own atexit flush at import time; it would hang the interpreter exit.
            atexit.unregister(sdk_shutdown)


def _build_blueprint(observation_paths: set[str], action_paths: set[str], image_paths: set[str]):
    """Build a Rerun blueprint laying out camera images, observation and action scalars in separate views.

    Camera images, observation and action scalars are arranged in a grid.
    """

    # Safe + zero-overhead: `log_rerun_data` already ran the `require_package` guard and imported rerun.
    import rerun.blueprint as rrb

    views = [rrb.Spatial2DView(origin=path, name=path) for path in sorted(image_paths)]

    if observation_paths:
        views.append(rrb.TimeSeriesView(name="observation", contents=sorted(observation_paths)))
    if action_paths:
        views.append(rrb.TimeSeriesView(name="action", contents=sorted(action_paths)))

    return rrb.Blueprint(rrb.Grid(*views))


def _ensure_blueprint(observation_paths: set[str], action_paths: set[str], image_paths: set[str]) -> None:
    """Build and send the blueprint once, from the first observation and action data."""
    if getattr(log_rerun_data, "blueprint", None) is not None:
        return

    if not (observation_paths or action_paths or image_paths):
        return

    # Safe + zero-overhead: `log_rerun_data` already ran the `require_package` guard and imported rerun.
    import rerun as rr

    blueprint = _build_blueprint(observation_paths, action_paths, image_paths)
    log_rerun_data.blueprint = blueprint
    rr.send_blueprint(blueprint)


def log_rerun_data(
    observation: RobotObservation | None = None,
    action: RobotAction | None = None,
    compress_images: bool = False,
) -> None:
    """
    Logs observation and action data to Rerun for real-time visualization.

    When :func:`init_rerun` started the background worker, this only hands the frame to that worker
    and returns immediately (older pending frames are dropped). Otherwise it logs synchronously.
    See :func:`_log_rerun_data_sync` for what gets logged.
    """

    if _worker is not None:
        _worker.submit(observation, action, compress_images)
        return
    _log_rerun_data_sync(observation, action, compress_images)


def _log_rerun_data_sync(
    observation: RobotObservation | None = None,
    action: RobotAction | None = None,
    compress_images: bool = False,
) -> None:
    """
    Logs observation and action data to Rerun for real-time visualization (synchronously).

    This function iterates through the provided observation and action dictionaries and sends their contents
    to the Rerun viewer. It handles different data types appropriately:
    - Scalars values (floats, ints) are logged as `rr.Scalars`.
    - 3D NumPy arrays that resemble images (e.g., with 1, 3, or 4 channels first) are transposed
      from CHW to HWC format, (optionally) compressed to JPEG and logged as `rr.Image` or `rr.EncodedImage`.
    - 1D NumPy arrays are logged as a single `rr.Scalars` batch under one entity path, so that every
      dimension shares the same view instead of being split across one view per element.
    - Multi-dimensional **action** arrays are flattened and logged as a single `rr.Scalars` batch.

    Keys are automatically namespaced with "observation." or "action." if not already present.

    On the first call, a blueprint is built and sent so observation and action scalars get separate
    time-series views and each image gets its own spatial view.

    Args:
        observation: An optional dictionary containing observation data to log.
        action: An optional dictionary containing action data to log.
        compress_images: Whether to compress images before logging to save bandwidth & memory in exchange for cpu and quality.
    """

    require_package("rerun-sdk", extra="viz", import_name="rerun")
    import rerun as rr

    observation_paths: set[str] = set()
    action_paths: set[str] = set()
    image_paths: set[str] = set()

    if observation:
        for k, v in observation.items():
            if v is None:
                continue
            key = k if str(k).startswith(OBS_PREFIX) else f"{OBS_STR}.{k}"

            if _is_scalar(v):
                rr.log(key, rr.Scalars(float(v)))
                observation_paths.add(key)
            elif isinstance(v, np.ndarray):
                arr = v
                # Convert CHW -> HWC when needed
                if arr.ndim == 3 and arr.shape[0] in (1, 3, 4) and arr.shape[-1] not in (1, 3, 4):
                    arr = np.transpose(arr, (1, 2, 0))
                if arr.ndim == 1:
                    rr.log(key, rr.Scalars(arr.astype(float)))
                    observation_paths.add(key)
                else:
                    if arr.shape[-1] == 1:
                        # At record time, the depth unit is inferred from the frame type.
                        depth_unit = infer_depth_unit(arr.dtype)
                        img_entity = rr.DepthImage(
                            arr,
                            meter=1000.0 if depth_unit == DEPTH_MILLIMETER_UNIT else 1.0,
                            colormap=rr.components.Colormap.Viridis,
                        )
                    else:
                        img_entity = rr.Image(arr).compress() if compress_images else rr.Image(arr)
                    rr.log(key, entity=img_entity, static=True)
                    image_paths.add(key)

    if action:
        for k, v in action.items():
            if v is None:
                continue
            key = k if str(k).startswith(ACTION_PREFIX) else f"{ACTION}.{k}"

            if _is_scalar(v):
                rr.log(key, rr.Scalars(float(v)))
                action_paths.add(key)
            elif isinstance(v, np.ndarray):
                # Flatten any (incl. higher-dimensional) array into a single batched Scalars
                rr.log(key, rr.Scalars(v.reshape(-1).astype(float)))
                action_paths.add(key)

    _ensure_blueprint(observation_paths, action_paths, image_paths)
