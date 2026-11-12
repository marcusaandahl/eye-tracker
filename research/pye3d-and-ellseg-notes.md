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
- **Eyeball size:** `pye3d.constants._EYE_RADIUS_DEFAULT` = 10.39 mm (checked in 0.3.2). pye3d uses it as the radius the **pupil centre** moves on. It equals √(12² − 6²), so apparently a 12 mm eyeball with the pupil inset (inferred from the number; confirm in issue #1). Synthetic eyes (null test, simulator) must put the pupil 10.39 mm from the centre, or they start with a built-in error.
- **Known floor:** pye3d may not reach exactly 0° on perfect ellipses. Any remaining bias is reported as the floor (DECISIONS 38).

## EllSeg (pretrained, `all` weights)
- The network is DenseElNet, with input **320×240** grayscale. Frames are letterboxed to that size and the ellipse is mapped back (`tools/ellseg/detector.py`; moves to `packages/real` in issue #4).
- Weights are downloaded once to `~/.cache/eye-tracker/ellseg/` from a pinned EllSeg commit, with a curl fallback for the SSL certificate error on python.org Python.
- It predicts the **full** pupil ellipse, including the part under the eyelid. OpenEDS labels only the visible part (relevant for the later EllSeg error model).
- It only works close-up. With the rig v1 geometry (~5 cm, ~40° tilt) the pupil is stable.

## Camera
- Two identical generic "VGA USB Camera" IR modules (`05a3:9210`) with built-in IR LEDs. On this Mac, index 0 has been the IR camera, but check with `tools/camview.py` (keys n/p).
- About 12.5 fps at full resolution and about 30 fps at a lower one. Manual focus, locked with screws.

## Reference code
`~/projects/et2/archive/` (pes, openeds, eye-detection-dl, eye-detection-classic, simple-eye-detection-pipeline) is **inspiration only**; this repo is a fresh start. PyEtSimul (`pip install pyetsimul`) is inspiration for the simulator.
