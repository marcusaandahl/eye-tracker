"""How wrong a gaze estimate is, as an angle in degrees (ADR 0003)."""

from __future__ import annotations

from typing import Hashable, TypeVar

import numpy as np

from et_core.named_types import PointMM, Seconds, Times, Vector3Like

K = TypeVar("K", bound=Hashable)  # whatever names the windows, e.g. a step number


def angle_between(a: Vector3Like, b: Vector3Like) -> float:
    """Angle in degrees between two directions (lengths don't matter).

    Uses atan2(|a×b|, a·b), which stays accurate near 0°, unlike arccos.
    """
    a, b = np.asarray(a, float), np.asarray(b, float)
    return float(np.degrees(np.arctan2(np.linalg.norm(np.cross(a, b)), np.dot(a, b))))


def gaze_point_at_depth(eye: Vector3Like, gaze_dir: Vector3Like, depth: float) -> PointMM:
    """Where the gaze ray from `eye` reaches the plane z = depth (same frame, mm)."""
    eye, g = np.asarray(eye, float), np.asarray(gaze_dir, float)
    return eye + (depth - eye[2]) / g[2] * g


def error_at_scene_camera(eye: Vector3Like, gaze_dir: Vector3Like, target: Vector3Like, depth: float) -> float:
    """Main metric: angle seen from the scene camera (the origin) between the
    gaze point at `depth` and the target. All inputs in scene-camera mm."""
    return angle_between(gaze_point_at_depth(eye, gaze_dir, depth), target)


def error_at_eye(eye: Vector3Like, gaze_dir: Vector3Like, target: Vector3Like) -> float:
    """Secondary metric: angle at the eye between the gaze and eye -> target."""
    return angle_between(gaze_dir, np.asarray(target, float) - np.asarray(eye, float))


def per_window_median(times: Times | list[float], values: Times | list[float], windows: dict[K, tuple[Seconds, Seconds]],
                      settle_s: float = 0.5) -> dict[K, tuple[float, int]]:
    """For each window (key -> (start, end), seconds): the median of the values from
    start + settle_s up to end (the eye is still settling at first), and how many
    frames that used. NaN with 0 frames if none: reported, not hidden."""
    t, v = np.asarray(times, float), np.asarray(values, float)
    out: dict[K, tuple[float, int]] = {}
    for key, (start, end) in windows.items():
        m = (t >= start + settle_s) & (t < end) & ~np.isnan(v)
        out[key] = (float(np.median(v[m])) if m.any() else float("nan"), int(m.sum()))
    return out
