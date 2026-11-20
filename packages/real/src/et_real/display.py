"""Showing the eye and scene cameras together."""

import cv2
import numpy as np


def side_by_side(eye: np.ndarray, scene: np.ndarray) -> np.ndarray:
    """eye | scene in one image. The cameras can differ in size (C525 webcam
    1920×1080 next to the 640×480 eye camera, DECISIONS 140), so the scene image
    is scaled to the eye image's height, keeping its shape. Draw on each image
    at full size first."""
    h = eye.shape[0]
    if scene.shape[0] != h:
        w = round(scene.shape[1] * h / scene.shape[0])
        scene = cv2.resize(scene, (w, h), interpolation=cv2.INTER_AREA)
    return np.hstack([eye, scene])
