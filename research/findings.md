# Findings for the reports

Results worth reporting, as they come in. Each has its date, how to reproduce it, and where the details are.

## F1 — Null test, refraction off (Świrski model): the floor of the error budget
*2026-11-13, issue #1. Reproduce: `uv run pytest -s packages/core/tests/test_null.py`.*

A perfect synthetic eye: no noise, no cornea, pupil 10.39 mm from the eyeball centre at (0, 0, 50) mm. Camera 640×480, f = 600 px, lens centre in the middle. 5 s of warm-up over ±20°, then a 3×3 grid at ±15° around straight ahead (40° from looking into the camera). Values are from the last frame of each target.

| yaw | pitch | gaze error (°) | eyeball-centre error (mm) |
|---|---|---|---|
| −15 | −15 | 0.00002 | 0.00005 |
| 0 | −15 | 0.00021 | 0.00005 |
| +15 | −15 | 0.00002 | 0.00030 |
| −15 | 0 | 0.00003 | 0.00030 |
| 0 | 0 | 0.00001 | 0.00054 |
| +15 | 0 | 0.00002 | 0.00054 |
| −15 | +15 | 0.00001 | 0.00017 |
| 0 | +15 | 0.00005 | 0.00017 |
| +15 | +15 | 0.00000 | 0.00033 |

**Worst: 0.0002° gaze, 0.0005 mm eyeball centre** (the maxima over the 9 targets, not one fixed value; it varies per target from 0.00000° to 0.00021°). It is also an upper bound on pye3d's own bias, because the synthetic ellipses are fitted in 32-bit floats (`cv2.fitEllipse`), which adds a little of their own. This is pye3d's own bias on perfect data (DECISIONS 38).

## F2 — Refraction on, given a cornea-free eye: 4–12° error
*2026-11-13, issue #1. Same setup as F1 with `refraction=True`; pinned by `test_refraction_on_keeps_its_measured_bias_on_a_cornea_free_eye`.*

| pitch \ yaw | −15 | 0 | +15 |
|---|---|---|---|
| −15 | 4.95° | 4.23° | 4.92° |
| 0 | 7.69° | 7.19° | 7.68° |
| +15 | 11.58° | 11.14° | 11.58° |

The eyeball centre is pushed **9.27 mm deeper** (z 50 → 59.27 mm), the same for every target. The error grows as the eye turns away from the camera: pitch +15 is 55° from looking into it. This is what pye3d's learned cornea correction should do when there is no cornea: it undoes a bending of light that never happened. So the refraction model must match the eye. A real cornea that differs from pye3d's assumed one gives a smaller error of the same shape (the OVERVIEW refraction row). A true refraction-on null test needs refracted synthetic ellipses (simulator v2, DECISIONS 69).

## F3 — pye3d cannot unproject perfectly symmetric pupil images
*2026-11-13, issue #1. Source: `pye3d/cpp/unproject_conicoid.h` (Safaee-Rad et al. 1992, eq. 12).*

pye3d turns the 2D ellipse into a 3D circle by intersecting the viewing cone with a plane. Equation (12) of the method divides by the cone's cross-terms (`g`, and `t2`, which contains `f`, `g` and `h`). Those are zero when the image is mirror-symmetric, so it divides 0 by 0 and gets NaN, and pye3d returns no result:
- **An ellipse whose axes are exactly along the image axes, centred on the image's vertical (or horizontal) centre line.** Example: the synthetic eye looking straight ahead (yaw 0) gives a 57 × 38 px ellipse at angle exactly 0°. It is not a circle, but it fails. Turning it by 1e-6° fixes it, and `EyeModel` does that.
- **A perfect circle at the image centre:** the eye looks straight into the camera with the pupil on the camera axis. Every cross-term is zero, and turning a circle changes nothing, so it **cannot be fixed by the nudge**.
- **What pye3d outputs then:** confidence 0, pupil radius 0 and a placeholder direction (0, 0, −1), i.e. "nothing found". Without an image to search, it crashes instead.
- **Near straight-on it works, slightly less accurately:** 0.0092° off when the gaze is 0.01° from the camera axis, 0.0004° at 0.1°, and 0.018° for a pupil 5 mm to the side looking straight at the lens. A near-circle looks almost the same tilted either way, so pye3d's two candidate answers nearly merge.
- **Relevance:** real camera data is never exactly symmetric, and rig v1 views the eye about 40° off-axis. Synthetic data hits this case on every straight-ahead target, so the simulator must keep the nudge. A head-on camera design would also sit near the badly conditioned zone.

## F4 — pye3d's confidence thresholds decide which frames build the eyeball model
*2026-11-13, from `pye3d/detector_3d.py`. Relevant to issue #4.*

Each ellipse is given to pye3d with a 2D **confidence** (0–1): how sure the pupil detector is. For us that is EllSeg's `pupil_confidence`, the mean network probability of "pupil" over the pupil pixels. pye3d uses it at fixed thresholds:
- **≥ 0.98:** used for the long-term eyeball model (eyeball centre) and to correct the Kalman filter that smooths the gaze;
- **≥ 0.8:** used for the short-term model (gaze direction);
- **< 0.7:** the ellipse is not trusted. pye3d instead runs its own built-in fallback pupil search on the image: it crops around the predicted pupil, smooths it, finds edges (Canny), and fits a pupil circle on the eyeball sphere to those edges. It needs the eye image for that.

So if EllSeg's confidence is usually below 0.98, the eyeball centre is fitted from few or no frames. Issue #4 must check EllSeg's confidence on real frames and choose to pass it through, rescale it, or drop low-confidence frames.

**Open (DECISIONS 74):** the thresholds themselves are open to re-evaluation. They are `Detector3D` settings (`threshold_long_term`, `threshold_short_term`, `threshold_kalman`, `threshold_swirski`). The aim is to use EllSeg's ellipses as much as is reasonable, rather than letting pye3d discard them or fall back to its own edge search.

## F5 — OpenCV 5.0 breaks pye3d 0.3.2
*2026-11-13.* pye3d's Kalman filter passes a flat array to `cv2.KalmanFilter.correct`, which OpenCV 5.0 rejects. Pinned to OpenCV 4.x ([ADR 0001](../docs/adr/0001-build-pye3d-from-source.md)). Minor; a reproducibility note for the methods section.

## F6 — A low reprojection error does not mean a good lens calibration
*2026-11-13, issue #2, first real calibrations (frames in `data/calibration/*/2026-11-13_*`).*

Both cameras fitted well (reprojection error 0.31 px eye, 0.36 px scene, both under the 0.5 px target), yet the results were unstable:
- **Scene camera:** the first half of the views gave fx 675 px, the second half 778 px (a 103 px gap; 738 px in the live run). The second half's views were nearly face-on (tilt 2–12°); the first half's were tilted 16–31°.
- **Eye camera:** dropping a single view moved fx from 782 to 749 px. Tilts were at most 25°, and the board filled only ~¼ of the image (44% of the image covered).
- **Fixing k3 = 0 did not help** (scene gap 346 px), so the views were the problem, not the lens model.

Why: a face-on board looks the same through a long lens from far away as through a short lens from close up, so only **tilted** views pin down the focal length (Zhang 2000). Strong barrel distortion (k1 ≈ −0.5, wide-angle-like) also needs views near the image edges. The reprojection error only measures how well the fit matches the views it was given. The halves check (DECISIONS 78) is what caught it. For the report: calibration quality must be shown by stability (halves, repeat runs), not by reprojection error alone.

**Follow-up, same day.** With the guided script, the **scene camera passed**: fx 680.9 px, reprojection 0.44 px, halves within 4.5 px, close to the morning's (unstable) 678 px. The **eye camera failed six times**: fx 739–945 px, lens centre wandering by up to 120 px, reprojection 0.5–1.1 px. Per view, face-on views fit to 0.3–0.5 px, and the error grows steadily with tilt (1.3 px at 33°, 1.8 px at 57°). The frames show why: the 3 mm board was **loose paper held in the fingers and visibly bent** when tilted, plus IR-LED glare on the paper. A non-flat board looks like a different lens in every tilted view. Pooling the six runs, dropping steep views, or fixing k3 and fx = fy didn't stabilise it, so the board has to be fixed, not the maths. Lesson for the report: at macro distance the calibration target's flatness dominates.

## F7 — Lens calibrations, and the eye camera's lens centre is ~55 px off
*2026-11-13, issue #2. Files: `calibration/eye_camera.json`, `calibration/scene_camera.json`; both PASS (ADR 0004).*

| | Eye camera | Scene camera |
|---|---|---|
| Board | 4 mm squares, 49 views, 73 % of image | 24 mm squares, 52 views, 81 % of image |
| fx / fy | 773.8 / 775.8 px | 680.9 / 680.2 px |
| Lens centre vs middle pixel (320, 240) | −33.1, +43.3 px (54.5 px) | −10.4, +7.1 px (12.6 px) |
| Reprojection error | 0.436 px | 0.440 px |
| Halves agree within | 7.4 px | 4.5 px |
| Distortion (k1, k2, p1, p2, k3) | −0.433, 0.306, 0, 0, −0.189 | −0.459, 0.355, −0.001, −0.002, −0.233 |

Both cameras run at 640×480; that is their full resolution (the script tries larger sizes first). Both lenses have strong barrel distortion (k1 ≈ −0.45), so undistortion is not optional. The eye camera's lens centre is 54.5 px off the middle pixel. pye3d assumes the middle, and in the null test 15 px cost ~1° (`docs/null-test.md`), so the lens-centre correction (DECISIONS 37) matters a lot for this camera. Its effect can be measured with the switch in #4. The scene camera's fx came out at 678 px from the unstable first run and 681 px from this one: close, from completely different views.
