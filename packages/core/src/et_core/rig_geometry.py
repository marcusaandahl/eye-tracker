"""From rig.json to where each camera is and which way it looks (ADR 0002, DECISIONS 93, 97).

Rig frame: level, origin at the middle of the eye camera's tilt axis; x = the
subject's right, y = down, z = forward towards the targets. Each camera frame is
OpenCV's (x right and y down in its image, z out of its lens), origin at its lens
tip (the optical centre is a few mm behind; DECISIONS 52).

    lens tip = pivot + R(tilt) · offset

The scene camera faces forward; the eye camera faces back towards the subject,
mounted upright, so its image's right is the subject's left. Tilts are "viewing
direction above the horizontal, up = positive"; yaw and roll are taken as 0.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from et_core.named_types import Direction, PointMM, Rotation, Vector3Like
from et_core.rig import Rig


def _camera_axes(tilt_deg: float, facing_forward: bool) -> Rotation:
    """Camera axes (columns x, y, z) in the rig frame."""
    t = np.radians(tilt_deg)
    s, c = np.sin(t), np.cos(t)
    if facing_forward:
        x, z = np.array([1.0, 0, 0]), np.array([0, -s, c])
    else:  # faces back towards the subject
        x, z = np.array([-1.0, 0, 0]), np.array([0, -s, -c])
    y = np.cross(z, x)  # right-handed: x × y = z
    return np.column_stack([x, y, z])


@dataclass(frozen=True)
class RigGeometry:
    eye_R: Rotation  # eye camera's axes in the rig frame: eye-camera directions -> rig frame
    eye_origin: PointMM  # eye camera's lens tip, rig frame
    scene_R: Rotation  # scene camera's axes in the rig frame
    scene_origin: PointMM  # scene camera's lens tip, rig frame

    @classmethod
    def from_rig(cls, rig: Rig) -> RigGeometry:
        eye_R = _camera_axes(rig.eye_camera_tilt_deg, facing_forward=False)
        scene_R = _camera_axes(rig.scene_camera_tilt_deg, facing_forward=True)
        eye_origin = eye_R @ np.asarray(rig.eye_pivot_to_lens_tip_mm, float)
        scene_origin = np.asarray(rig.scene_pivot_from_eye_pivot_mm, float) + scene_R @ np.asarray(
            rig.scene_pivot_to_lens_tip_mm, float)
        return cls(eye_R, eye_origin, scene_R, scene_origin)

    def eye_dir_to_rig(self, d: Vector3Like) -> Direction:
        return self.eye_R @ np.asarray(d, float)

    def scene_dir_to_rig(self, d: Vector3Like) -> Direction:
        return self.scene_R @ np.asarray(d, float)

    def eye_to_rig(self, p: Vector3Like) -> PointMM:
        return self.eye_origin + self.eye_R @ np.asarray(p, float)

    def rig_to_scene(self, p: Vector3Like) -> PointMM:
        return self.scene_R.T @ (np.asarray(p, float) - self.scene_origin)

    def rig_dir_to_scene(self, d: Vector3Like) -> Direction:
        return self.scene_R.T @ np.asarray(d, float)

    def eye_to_scene(self, p: Vector3Like) -> PointMM:
        return self.rig_to_scene(self.eye_to_rig(p))

    def scene_to_eye(self, p: Vector3Like) -> PointMM:
        """A scene-frame point back into the eye camera's frame (e.g. eyeball.csv for the eye video, #34)."""
        rig = self.scene_R @ np.asarray(p, float) + self.scene_origin
        return self.eye_R.T @ (rig - self.eye_origin)

    def scene_dir_to_eye(self, d: Vector3Like) -> Direction:
        return self.eye_R.T @ (self.scene_R @ np.asarray(d, float))

    def eye_dir_to_scene(self, d: Vector3Like) -> Direction:
        return self.rig_dir_to_scene(self.eye_dir_to_rig(d))
