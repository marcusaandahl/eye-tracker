"""How wrong a gaze estimate is, as an angle in degrees (ADR 0003)."""

from __future__ import annotations

import numpy as np


def angle_between(a, b) -> float:
    """Angle in degrees between two directions (lengths don't matter).

    Uses atan2(|a×b|, a·b), which stays accurate near 0°, unlike arccos.
    """
    a, b = np.asarray(a, float), np.asarray(b, float)
    return float(np.degrees(np.arctan2(np.linalg.norm(np.cross(a, b)), np.dot(a, b))))


def gaze_point_at_depth(eye, gaze_dir, depth: float) -> np.ndarray:
    """Where the gaze ray from `eye` reaches the plane z = depth (same frame, mm)."""
    eye, g = np.asarray(eye, float), np.asarray(gaze_dir, float)
    return eye + (depth - eye[2]) / g[2] * g


def error_at_scene_camera(eye, gaze_dir, target, depth: float) -> float:
    """Main metric: angle seen from the scene camera (the origin) between the
    gaze point at `depth` and the target. All inputs in scene-camera mm."""
    return angle_between(gaze_point_at_depth(eye, gaze_dir, depth), target)


def error_at_eye(eye, gaze_dir, target) -> float:
    """Secondary metric: angle at the eye between the gaze and eye -> target."""
    return angle_between(gaze_dir, np.asarray(target, float) - np.asarray(eye, float))
