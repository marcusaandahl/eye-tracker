"""The geometric eye model: pupil ellipses -> eyeball centre + gaze direction.

A wrapper around pye3d (DECISIONS 6):
- refraction=False is the Świrski (2013) model, refraction=True is full pye3d.
- Ellipses must come from UNDISTORTED images (always done before detection):
  pye3d's camera has no distortion model.
- pye3d assumes the lens centre is the middle pixel. With
  lens_centre_correction (default on, DECISIONS 37) each ellipse is shifted
  so the real lens centre (cx, cy from K) lands on the middle pixel.
- pye3d assumes square pixels (one focal length). With square_pixel_correction
  (default on, findings F10) each ellipse is stretched in y by fx/fy.
- pye3d only trusts its eyeball centre after ~5 s of varied gaze (warm-up).
- fix_eyeball() (issue #18, DECISIONS 150): for a chin rest. The eyeball centre stops
  moving, and each frame's gaze comes from the pupil ellipse's own shape; the fixed
  eyeball only picks which of its two possible directions is right. pye3d's default
  takes the gaze from where the pupil sits on a short-term eyeball that keeps being
  re-fitted, and on 20 Nov that eyeball moved ~10 mm and flipped the gaze (findings F17).

Outputs are mm in eye-camera coordinates (ADR 0002).
"""

from __future__ import annotations

from typing import Callable

from dataclasses import dataclass

import numpy as np
from pye3d.camera import CameraModel
from pye3d.detector_3d import Detector3D

from et_core.ellipse import Ellipse
from et_core.lens import LensCalibration
from et_core.named_types import Direction, PointMM, Seconds

WARM_UP_S = 5.0
ALIGNED_NUDGE_DEG = 1e-6


@dataclass(frozen=True)
class EyeEstimate:
    timestamp: Seconds
    eyeball_centre_mm: PointMM  # eye camera frame
    gaze_direction: Direction  # the optical axis, pointing out of the eye, eye camera frame
    pupil_centre_mm: PointMM  # pye3d's own 3D pupil circle: centre and radius, eye camera frame (issue #45)
    pupil_radius_mm: float
    confidence: float
    out_of_range: tuple[str, ...]  # which of pye3d's model-confidence range checks failed (issue #45)
    model_confidence: float
    warmed_up: bool


def _range_failures(out: dict) -> tuple[str, ...]:
    """pye3d's model-confidence checks (detector_3d, pye3d ≥ 0.1): its refraction-corrected eyeball centre within
    x ±15, y ±10, z 15-75 mm, its 3D pupil 1-9 mm across, its gaze angles in range. Model confidence is 0.1 if any
    fails."""
    x, y, z = out["sphere"]["center"]
    fails = [name for name, ok in (("centre x", -15 <= x <= 15), ("centre y", -10 <= y <= 10), ("centre z", 15 <= z <= 75),
                                   ("pupil diameter", 1.0 <= out.get("diameter_3d", 0.0) <= 9.0))
             if not ok]
    phi, theta = out.get("phi"), out.get("theta")
    if phi is None or theta is None or not (-90 <= np.rad2deg(phi) + 90 <= 90 and -80 <= np.rad2deg(theta) - 90 <= 80):
        fails.append("gaze angles")
    return tuple(fails)


def pye3d_choice(model, pair) -> int:
    """Which of the pupil's two candidate circles pye3d's own test picks (0 or 1), with the model's eyeball."""
    return 0 if model._disambiguate_circle_3d_pair(pair) is pair[0] else 1


class EyeModel:
    def __init__(self, lens: LensCalibration, refraction: bool, lens_centre_correction: bool = True,
                 square_pixel_correction: bool = True,
                 start_sphere_mm: tuple[float, float, float] | None = None) -> None:
        self.refraction = refraction
        width, height = lens.resolution
        K = lens.K
        fx, fy, cx, cy = K[0, 0], K[1, 1], K[0, 2], K[1, 2]
        # pye3d's camera is one focal length with the lens centre in the middle pixel. Map each
        # ellipse into such a camera, exactly (an affine map takes ellipses to ellipses):
        #  - square pixels (findings F10): stretch y about the lens centre by fx/fy, focal = fx;
        #  - lens centre (DECISIONS 37): shift so (cx, cy) lands on the middle pixel.
        s = fx / fy if square_pixel_correction else 1.0
        dx, dy = (width / 2 - cx, height / 2 - cy) if lens_centre_correction else (0.0, 0.0)
        self._to_pye3d = [[1.0, 0.0, dx], [0.0, s, cy * (1 - s) + dy]]
        focal = fx if square_pixel_correction else (fx + fy) / 2
        self._detector = Detector3D(camera=CameraModel(focal_length=focal, resolution=(width, height)))
        if start_sphere_mm is not None:  # instead of pye3d's 35 mm default (issue #45, decision 322)
            for model in (self._detector.short_term_model, self._detector.long_term_model,
                          self._detector.ultra_long_term_model):
                model.set_sphere_center(np.asarray(start_sphere_mm, float))
        self._start: float | None = None
        self.eyeball_fixed = False

    def fix_eyeball(self) -> None:
        """From now on: the eyeball centre stays where it is, the gaze comes from each
        ellipse's shape (pye3d's frozen long-term model plus its unprojected normal)."""
        self._detector.is_long_term_model_frozen = True
        self.eyeball_fixed = True

    def _datum(self, ellipse: Ellipse, timestamp: Seconds, confidence: float = 1.0) -> dict:
        shifted = ellipse.transformed(self._to_pye3d)
        # pye3d cannot unproject an ellipse whose axes line up EXACTLY with the
        # image axes (it returns no result). Synthetic eyes produce these on
        # every straight-ahead target; a 1e-6° turn avoids it.
        # (Near-)aligned counts too: the exact transform can leave e.g. 1e-15° instead of 0°.
        off = shifted.angle % 90.0
        if min(off, 90.0 - off) < ALIGNED_NUDGE_DEG:
            aligned = round(shifted.angle / 90.0) * 90.0
            shifted = Ellipse(shifted.center, shifted.major, shifted.minor, (aligned + ALIGNED_NUDGE_DEG) % 180.0)
        return {"timestamp": timestamp, "confidence": confidence, "ellipse": shifted.to_pye3d()}

    def gaze_on_eyeball(self, ellipse: Ellipse, timestamp: Seconds, eyeball_mm: np.ndarray, from_shape: bool,
                        cornea: str = "pye3d", choose: Callable[[list[np.ndarray], int], int] | None = None
                        ) -> tuple[np.ndarray, np.ndarray, float] | None:
        """pye3d's gaze computed with ANOTHER eyeball as its own (issue #52, decisions 391-392): its long-term
        model's eyeball is set to `eyeball_mm`, then pye3d picks the pupil's tilt, puts the pupil on the eyeball and
        reads the gaze itself: from the ellipse's shape (from_shape, its frozen-model way) or from the pupil's place
        on the eyeball (its normal mode). Cornea (with refraction on): "pye3d" its own correction as is, "49mm" the
        gaze turn only, evaluated at 49 mm (et_core.eye_fit.cornea_gaze). Returns (gaze, pupil centre, pupil
        radius), or None when pye3d gives no circle. pye3d's own eyeball is put back afterwards.
        choose (decision 396): given both candidates' final gazes and pye3d's own pick (0 or 1), returns the one to
        use; None = pye3d's pick (its test: the tilt points away from the eyeball's centre in the image)."""
        det = self._detector
        model = det.long_term_model
        own = np.array(model.sphere_center, float)
        obs = det._extract_observation(self._datum(ellipse, timestamp))
        pair = getattr(obs, "circle_3d_pair", None)
        if not pair:
            return None
        try:
            model.set_sphere_center(np.asarray(eyeball_mm, float))
            pick = pye3d_choice(model, pair)
            outs = []
            for k in (0, 1):  # both of the pupil's tilts, each finished as pye3d would
                model._disambiguate_circle_3d_pair = (lambda _pair, k=k: pair[k])  # type: ignore[method-assign]
                try:
                    circle = model.predict_pupil_circle(obs, use_unprojection=from_shape)
                finally:
                    del model._disambiguate_circle_3d_pair
                if circle.is_null():
                    outs.append(None)
                    continue
                normal, centre, radius = np.array(circle.normal), np.array(circle.center), float(circle.radius)
                if self.refraction and cornea == "pye3d":
                    c = model.apply_refraction_correction(circle)
                    normal, centre, radius = np.array(c.normal), np.array(c.center), float(c.radius)
                elif self.refraction and cornea == "49mm":
                    from et_core.eye_fit import cornea_gaze
                    normal = cornea_gaze(np.asarray(eyeball_mm, float), normal, radius)
                elif self.refraction:
                    raise ValueError(f"unknown cornea {cornea!r}")
                outs.append((normal, centre, radius))
            if outs[pick] is None:
                return None
            if choose is not None and outs[0] is not None and outs[1] is not None:
                pick = choose([outs[0][0], outs[1][0]], pick)
            return outs[pick]
        finally:
            model.set_sphere_center(own)

    def update(self, ellipse: Ellipse, timestamp: Seconds, confidence: float = 1.0) -> EyeEstimate:
        if self._start is None:
            self._start = timestamp
        datum = self._datum(ellipse, timestamp, confidence)
        # frame=None: pye3d only looks at the image for its 2D pupil search, which is not used here
        out = self._detector.update_and_detect(datum, frame=None,  # pyright: ignore[reportArgumentType]
                                               apply_refraction_correction=self.refraction)
        normal = np.array(out["circle_3d"]["normal"])
        pupil_centre, pupil_radius = np.array(out["circle_3d"]["center"]), float(out["circle_3d"]["radius"])
        if self.eyeball_fixed:
            det = self._detector
            circle = det.long_term_model.predict_pupil_circle(det._extract_observation(datum), use_unprojection=True)
            if self.refraction:
                circle = det.long_term_model.apply_refraction_correction(circle)
            if not circle.is_null():
                normal = np.array(circle.normal)
                pupil_centre, pupil_radius = np.array(circle.center), float(circle.radius)
        return EyeEstimate(
            timestamp=timestamp,
            eyeball_centre_mm=np.array(out["sphere"]["center"]),
            gaze_direction=normal,
            pupil_centre_mm=pupil_centre,
            pupil_radius_mm=pupil_radius,
            confidence=out["confidence"],
            out_of_range=_range_failures(out),
            model_confidence=out["model_confidence"],
            warmed_up=timestamp - self._start >= WARM_UP_S,
        )
