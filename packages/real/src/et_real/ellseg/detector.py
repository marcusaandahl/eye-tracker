"""Lean EllSeg inference for live video.

frame -> gray -> letterbox into 320x240 -> z-score -> DenseElNet -> 3-class segmentation
(background / iris / pupil) -> ellipse fitted to the largest pupil and iris regions,
mapped back to original pixels.

EllSeg segments the whole elliptical pupil and iris, including parts hidden by eyelids,
so the iris class covers the pupil.
"""

from __future__ import annotations

import os
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import torch

from et_core.named_types import Affine2D

from .model import INPUT_HW, DenseElNet

BACKGROUND, IRIS, PUPIL = 0, 1, 2

_COMMIT = "8f1ea13336fa9c662403bd5823ac13cc6a6dd632"
_URL = "https://raw.githubusercontent.com/RSKothari/EllSeg/{commit}/weights/{name}.git_ok"
WEIGHT_VARIANTS = ("all", "openeds", "nvgaze", "riteyes", "LPW", "Fuhl", "pupilnet")

# OpenCV RotatedRect: ((cx, cy), (full width, full height), angle in degrees)
CvEllipse = tuple[tuple[float, float], tuple[float, float], float]


@dataclass
class EllSegResult:
    pupil: CvEllipse | None  # original image pixels
    iris: CvEllipse | None
    pupil_confidence: float  # mean P(pupil) over pupil pixels; 0 if none
    seg: np.ndarray  # 240x320 uint8 labels on the network canvas: 0 background, 1 iris, 2 pupil
    to_canvas: Affine2D  # 3x3: original pixels -> canvas pixels
    ms: float  # total time for this call


def _weights_file(name: str) -> Path:
    if name not in WEIGHT_VARIANTS:
        path = Path(name)
        if not path.is_file():
            raise FileNotFoundError(f"{name!r} is neither a file nor one of {WEIGHT_VARIANTS}")
        return path
    cache = Path(os.environ.get("EYE_TRACKER_CACHE", Path.home() / ".cache" / "eye-tracker")) / "ellseg"
    path = cache / f"{name}.pt"
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        url = _URL.format(commit=_COMMIT, name=name)
        print(f"Downloading EllSeg '{name}' weights from {url}")
        tmp = path.with_suffix(".part")
        try:
            urllib.request.urlretrieve(url, tmp)
        except urllib.error.URLError:
            # python.org builds on macOS often lack root certificates; curl uses the system store.
            subprocess.run(["curl", "-fsSL", "-o", str(tmp), url], check=True)
        tmp.rename(path)
    return path


def _pick_device() -> torch.device:
    if torch.cuda.is_available():
        return torch.device("cuda")
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def _letterbox(gray: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Fit gray into the 240x320 canvas keeping aspect ratio; return canvas and orig->canvas map."""
    h, w = gray.shape
    out_h, out_w = INPUT_HW
    s = min(out_w / w, out_h / h)
    nw, nh = min(out_w, round(w * s)), min(out_h, round(h * s))
    resized = cv2.resize(gray, (nw, nh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    x0, y0 = (out_w - nw) // 2, (out_h - nh) // 2
    canvas = np.zeros(INPUT_HW, np.float32)
    canvas[y0:y0 + nh, x0:x0 + nw] = resized
    to_canvas = np.array([[nw / w, 0, x0], [0, nh / h, y0], [0, 0, 1]], np.float64)
    return canvas, to_canvas


def _fit_largest(mask: np.ndarray, min_area: int = 30) -> CvEllipse | None:
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    if n < 2:
        return None
    k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    if stats[k, cv2.CC_STAT_AREA] < min_area:
        return None
    contours, _ = cv2.findContours((labels == k).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    pts = max(contours, key=len)
    if len(pts) < 5:
        return None
    (cx, cy), (w, h), ang = cv2.fitEllipse(pts)
    return (float(cx), float(cy)), (float(w), float(h)), float(ang)


def _to_original(el: CvEllipse | None, to_canvas: np.ndarray) -> CvEllipse | None:
    """Undo the letterbox (uniform scale + offset), so angle is unchanged."""
    if el is None:
        return None
    (cx, cy), (w, h), ang = el
    s, x0, y0 = to_canvas[0, 0], to_canvas[0, 2], to_canvas[1, 2]
    return ((cx - x0) / s, (cy - y0) / s), (w / s, h / s), ang


class EllSeg:
    def __init__(self, weights: str = "all"):
        self.device = _pick_device()
        ckpt = torch.load(_weights_file(weights), map_location="cpu", weights_only=True)
        self.model = DenseElNet()
        self.model.load_state_dict(ckpt["state_dict"], strict=True)
        self.model.eval().to(self.device)

    @torch.no_grad()
    def __call__(self, frame: np.ndarray) -> EllSegResult:
        t0 = time.perf_counter()
        gray = frame if frame.ndim == 2 else cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        canvas, to_canvas = _letterbox(gray)
        x = (canvas - canvas.mean()) / (canvas.std() + 1e-6)

        logits, _ = self.model(torch.from_numpy(x)[None, None].to(self.device))
        probs = torch.softmax(logits[0], 0).cpu().numpy()
        seg = probs.argmax(0).astype(np.uint8)

        pupil_px = seg == PUPIL
        conf = float(probs[PUPIL][pupil_px].mean()) if pupil_px.any() else 0.0
        return EllSegResult(
            pupil=_to_original(_fit_largest(pupil_px), to_canvas),
            iris=_to_original(_fit_largest(seg != BACKGROUND), to_canvas),
            pupil_confidence=conf,
            seg=seg,
            to_canvas=to_canvas,
            ms=(time.perf_counter() - t0) * 1000,
        )
