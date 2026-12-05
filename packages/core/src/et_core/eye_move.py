"""pye3d never fixed, its eyeball moved so its pupils land on EllSeg's (issue #46, decisions 337-342; the
researcher's idea after #45, F38).

pye3d's pupil sits on its eyeball's surface: the eyeball centre E plus 10.39 mm along its gaze g. On our rig its
eyeball is misplaced, so those pupils land 70-300 px from EllSeg's, though the ellipses' shapes agree. Here pye3d
runs free, and for each frame its eyeball is replaced by the point E that, with pye3d's own gaze directions, puts the
pupils of the last WINDOW_S of confident frames (EllSeg confidence ≥ MIN_CONFIDENCE) closest to EllSeg's pupil
centres, by least squares (a damped Gauss-Newton on 3 numbers, started from pye3d's own eyeball). The depth is
found because the gaze differs from frame to frame; the ellipses' size is not used (pye3d's 3D pupil size was set at
its wrong depth). Eye-camera frame, mm; undistorted pixels.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import numpy as np

from et_core.pupil_miss import PYE3D_SPHERE_MM

if TYPE_CHECKING:
    from et_core.gaze import TrackedFrame

WINDOW_S = 2.0  # decision 337
MIN_CONFIDENCE = 0.95  # decision 338
MIN_FRAMES = 8  # fewer confident frames in the window: keep pye3d's eyeball
DEPTH_MM = (10.0, 250.0)  # the move stays in front of the camera, within reason


def fit_eyeball(gazes: np.ndarray, centres: np.ndarray, K: np.ndarray, start: np.ndarray, iters: int = 30) -> np.ndarray:
    """The eyeball E minimising Σ |project(E + R·g_i) − c_i|² (px), Levenberg-Marquardt from `start`."""
    fx, fy, cx, cy = K[0, 0], K[1, 1], K[0, 2], K[1, 2]
    E = np.asarray(start, float).copy()
    g = gazes / np.linalg.norm(gazes, axis=1, keepdims=True)
    lam = 1e-3

    def residual(e: np.ndarray) -> np.ndarray:
        p = e + PYE3D_SPHERE_MM * g
        return np.concatenate([fx * p[:, 0] / p[:, 2] + cx - centres[:, 0], fy * p[:, 1] / p[:, 2] + cy - centres[:, 1]])

    cost = float(np.sum(residual(E) ** 2))
    for _ in range(iters):
        p = E + PYE3D_SPHERE_MM * g
        z = p[:, 2]
        J = np.zeros((2 * len(g), 3))
        J[:len(g), 0], J[:len(g), 2] = fx / z, -fx * p[:, 0] / z ** 2
        J[len(g):, 1], J[len(g):, 2] = fy / z, -fy * p[:, 1] / z ** 2
        r = residual(E)
        A = J.T @ J
        step = np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-9), -J.T @ r)
        trial = E + step
        trial[2] = float(np.clip(trial[2], *DEPTH_MM))
        new = float(np.sum(residual(trial) ** 2))
        if new < cost:
            E, cost, lam = trial, new, lam / 3
            if np.linalg.norm(step) < 1e-4:
                break
        else:
            lam *= 4
    return E


def move_eyeballs(frames: list[TrackedFrame], K: np.ndarray, window_s: float = WINDOW_S,
                  min_confidence: float = MIN_CONFIDENCE) -> list[TrackedFrame]:
    """Each kept frame's eyeball replaced by the one fitted on the confident frames of its last `window_s`; pye3d's
    own eyeball kept as `pye3d_eye_cam` (for the video). Frames with too few confident frames behind them keep
    pye3d's eyeball."""
    kept = [(i, f) for i, f in enumerate(frames) if f.eye is not None]
    t = np.array([f.t for _, f in kept])
    ok = np.array([float(f.eye.ellseg_confidence) >= min_confidence for _, f in kept])  # type: ignore[union-attr]
    gaze = np.array([f.eye.optical_cam for _, f in kept], float)  # type: ignore[union-attr]
    centre = np.array([f.eye.ellipse.center for _, f in kept], float)  # type: ignore[union-attr]
    out = list(frames)
    last = None
    for j, (i, f) in enumerate(kept):
        eye = f.eye
        assert eye is not None
        own = np.asarray(eye.eye_cam, float)
        win = ok & (t > t[j] - window_s) & (t <= t[j])
        moved = own
        if win.sum() >= MIN_FRAMES:
            moved = fit_eyeball(gaze[win], centre[win], K, last if last is not None else own)
            last = moved
        out[i] = replace(f, eye=replace(eye, eye_cam=moved, pye3d_eye_cam=own))
    return out
