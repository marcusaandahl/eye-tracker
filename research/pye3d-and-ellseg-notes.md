# pye3d and EllSeg — facts for implementation

Collected while writing PRDs 01–04 (Nov 2026). Read before working on `core` or `real`.

## pye3d 0.3.2
- **Install:** built from source; needs `eigen@3` ([ADR 0001](../docs/adr/0001-build-pye3d-from-source.md)). It imports `cv2` without declaring it.
- **Świrski vs pye3d:** the same detector. `apply_refraction_correction=False` gives the Świrski (2013) model; `True` adds pye3d's learned refraction correction.
- **Camera:** `CameraModel(focal_length, resolution)` only. No distortion model, and the principal point is assumed to be the image centre. Hence: undistort first (always), and shift ellipses so the real principal point lands at the image centre (on by default, switchable; DECISIONS 37).
- **Input:** a dict per frame: `{'timestamp', 'confidence', 'ellipse': {'center': (x, y), 'axes': (full major, full minor), 'angle': degrees}}`. Axes are full lengths, not half.
- **Output keys:** `circle_3d` (pupil centre + normal = optical axis), `sphere` (eyeball centre, radius), `confidence`, `model_confidence`, `phi`, `theta`, `diameter_3d`, `projected_sphere`, `location`, `ellipse`, `diameter`, `timestamp`. Units are mm in eye-camera coordinates.
- **Warm-up:** the eyeball model needs varied gaze and only becomes trustworthy after about 5 s.
- **Error injection (simulator):** `detector.long_term_model.sphere_center` has a setter and can be overwritten, to force a wrong eyeball centre.
- **Eyeball size:** `pye3d.constants._EYE_RADIUS_DEFAULT` = 10.39 mm (checked in 0.3.2). pye3d uses it as the radius the **pupil centre** moves on. It equals √(12² − 6²), so apparently a 12 mm eyeball with the pupil inset (the 12 mm reading is still inferred from the number). Confirmed in issue #1: pye3d places the pupil centre at `sphere_center + 10.39 × gaze` (`detector_3d._predict_from_kalman_filter`), and the null test with the pupil at 10.39 mm recovers the eyeball centre to 0.0005 mm. Synthetic eyes (null test, simulator) must put the pupil 10.39 mm from the centre, or they start with a built-in error.
- **OpenCV 5 breaks pye3d:** its Kalman filter passes a flat array to `cv2.KalmanFilter.correct`, which OpenCV 5.0 rejects. `core` pins `opencv-python<5`.
- **Exactly symmetric ellipses can't be unprojected** (axes exactly along the image axes and centred on a centre line, or a circle at the image centre): see [findings F3](findings.md). `EyeModel` turns aligned ellipses by 1e-6°; a centred circle can't be fixed that way.
- **Confidence thresholds** (0.98 eyeball model, 0.8 gaze, < 0.7 its own edge search on the image, which crashes without a frame): see [findings F4](findings.md).
- **Refraction on, on a cornea-free eye:** 4–12° and the eyeball 9.3 mm deeper: see [findings F2](findings.md).
- **Square pixels assumed** (one focal length): the eye lens has fx/fy = 773.8/775.8; `EyeModel` stretches y by fx/fy (findings F10).
- **"INDEX OUT OF BOUNDS: n" printed by pye3d** (`observation.py`, `BinBufferedObservationStorage.add`): an ellipse whose centre lies outside the image grid is left out of the long-term eyeball fit. Harmless; seen with wrong detections near the image edge.
- **Known floor:** pye3d may not reach exactly 0° on perfect ellipses. Any remaining bias is reported as the floor (DECISIONS 38). Measured with refraction off (issue #1): worst gaze 0.0002°, eyeball centre 0.0005 mm.

## EllSeg (pretrained, `all` weights)
- The network is DenseElNet, with input **320×240** grayscale. Frames are letterboxed to that size and the ellipse is mapped back (`packages/real/src/et_real/ellseg/detector.py`, moved there in issue #4).
- Weights are downloaded once to `~/.cache/eye-tracker/ellseg/` from a pinned EllSeg commit, with a curl fallback for the SSL certificate error on python.org Python.
- It predicts the **full** pupil ellipse, including the part under the eyelid. OpenEDS labels only the visible part (relevant for the later EllSeg error model).
- **Can fit a dark iris patch instead of the pupil** with high confidence (0.90) at some gaze angles (findings F12): confidence alone does not catch it.
- It only works close-up. With the rig v1 geometry (~5 cm, ~40° tilt) the pupil is stable.

## Camera
- Two identical generic "VGA USB Camera" IR modules (`05a3:9210`) with built-in IR LEDs. On this Mac, index 0 has been the IR camera, but check with `tools/camview.py` (keys n/p).
- About 12.5 fps at full resolution and about 30 fps at a lower one. Manual focus, locked with screws.

## Reference code
`~/projects/et2/archive/` (pes, openeds, eye-detection-dl, eye-detection-classic, simple-eye-detection-pipeline) is **inspiration only**; this repo is a fresh start. PyEtSimul (`pip install pyetsimul`) is inspiration for the simulator.
