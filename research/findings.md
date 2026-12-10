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

**Worst: 0.0002° gaze, 0.0005 mm eyeball centre** (the maxima over the 9 targets, not one fixed value; it varies per target from 0.00000° to 0.00021°). It is also an upper bound on pye3d's own bias, because the synthetic ellipses are fitted in 32-bit floats (`cv2.fitEllipse`), which adds a little of their own. **Correction (2026-11-17):** pye3d's eyeball fit is only reproducible to ~0.006 mm: changing one input angle by 3 × 10⁻¹⁴ ° (an exact affine transform instead of a plain shift) moved the worst eyeball-centre error from 0.0005 to 0.0057 mm, with the gaze error unchanged (0.0002°). So the floor is ≈ 0.0002° and ≈ 0.006 mm; the 0.0005 mm was a lucky value inside the solver's own numerical noise. This is pye3d's own bias on perfect data (DECISIONS 38).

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

## F8 — EllSeg's confidence would starve pye3d's eyeball model
*2026-11-17, first solo session (`data/sessions/2026-11-13_141208_S01_solo1m`), every 2nd eye frame, raw (not yet undistorted) frames, EllSeg `all` weights.*

EllSeg finds a pupil in 96 % of frames. Its `pupil_confidence` has median 0.90 (5th–95th percentile 0.56–0.99): 93 % of frames ≥ 0.7, 90 % ≥ 0.8, 51 % ≥ 0.9, **16 % ≥ 0.98**. By step, the share ≥ 0.98 is **0 % during the warm-up**, 89 % for the first calibration target (centre, looked at head-on), 43 % for the second time at the centre, and 0–9 % for the other targets.

pye3d only builds its eyeball model from ellipses with confidence ≥ 0.98 (F4). Passed through unchanged, EllSeg's confidence would leave the warm-up with no eyeball model and fit it almost only from centre-target frames, the opposite of the varied gaze it needs. EllSeg's confidence is the network's average certainty over the pupil pixels, not a calibrated probability that the ellipse is right, so it can't be compared with the 2D-detector confidences pye3d's thresholds were tuned for. Lower confidence away from the centre is expected (a more oblique pupil, more eyelid).

## F9 — OpenCV's default tag corners put a 1 m target 14 mm too far away
*2026-11-17, issue #4, test `test_tag_position_from_a_drawn_and_detected_tag_is_within_1_percent_of_the_distance` (a 76.8 mm tag drawn at a known pose 1 m away, turned 20°, real scene-lens K).*

A tag's distance comes from its apparent size, and at 1 m the tag is only ~52 px wide, so sub-pixel corner errors become millimetres. Error of the recovered tag centre by OpenCV's corner refinement setting: none (the default) **14.6 mm** (14.1 mm in depth), contour 14.3 mm, sub-pixel 5.2 mm, **AprilTag 2.3 mm**. The detector uses AprilTag refinement. This is part of the error of the "true answer" (target position), alongside the tag test against the tape measure (DECISIONS 39).

## F10 — pye3d assumes square pixels; the eye lens's fx and fy differ by 0.26 %
*2026-11-17, issue #4. Tests: `test_square_pixel_correction_handles_unequal_focal_lengths` (null test), `test_process.py` (end to end).*

pye3d's camera has a single focal length. The eye camera's calibration has fx 773.8 px and fy 775.8 px (F7). Giving pye3d their average left the null test's eyeball centre **0.32 mm** off and the gaze up to **0.25°** off; in the end-to-end test the error showed up as a fitted kappa 0.09° too high (kappa absorbs it at the calibration target). `EyeModel` now maps each ellipse exactly into a square-pixel camera (stretch y about the lens centre by fx/fy, focal length fx), alongside the lens-centre shift (DECISIONS 106): errors back to the floor (< 0.01 mm, < 0.01°).

## F11 — The processing pipeline is exact on perfect data, including kappa
*2026-11-17, issue #4, `test_process.py` (acceptance test). Synthetic session in the recording format: rig v1, the real lens matrices (lens centre 55 px off, fx ≠ fy), eye frames at 30 fps, scene at 20 fps, a perfect eye with kappa (5°, 1.5°), the 1 m board at 23 cm spacing, refraction off (no cornea).*

Kappa recovered as (5.000°, 1.5005°). All 10 targets (calibration + 9): error ≤ 0.0002° at known depth, at "assume 1 m" (the targets are at 1 m) and at the eye, 45 frames each after the 0.5 s settling. So everything after the image stages (pye3d wrapper, rig geometry, kappa, depths, errors, timing) adds no error of its own; real-data error comes from the images, the measurements and the eye.

## F12 — First real run: the chain works; the big errors come from EllSeg picking the wrong dark blob
*2026-11-17, issue #4, `uv run process-session data/sessions/2026-11-13_141208_S01_solo1m` (pye3d with refraction, lens-centre and square-pixel corrections, undistortion on). A pipeline test: the rig was measured after recording and the pivot-to-lens offsets stop at the lens holder (DECISIONS 97), so absolute numbers aren't trustworthy.*

The whole chain runs (EllSeg on 3557 eye frames + tags on 2216 scene frames ~2 min; gaze stage + video ~30 s). Kappa: +0.42° horizontal, +4.85° vertical. Error at known depth, per target (median after 0.5 s): centre (calibration) 2.3°, centre again 2.8°, top row 12.8 / 20.1 / 12.7°, middle row 8.6 / – / 31.8°, bottom row 80.3 / 36.5 / 64.4°. Tags were seen in every scene frame of every target.

Looking at `gaze.mp4`: at the centre target EllSeg's ellipse sits on the pupil (confidence 0.99) and the gaze dot lands inside the tag (1.2° in that frame). At bottom-left (tag 15) EllSeg fits its ellipse to a **dark patch of iris beside the pupil**, with confidence 0.90, so the 0.8 confidence gate (DECISIONS 99) does not catch it, and the gaze lands 81° away. The largest errors are therefore pupil-detection failures, not geometry. A second failure seen in the warm-up: EllSeg's "pupil" ellipse goes round the **whole iris** (confidence 0.95). Both are handled in [#14](https://github.com/marcusaandahl/eye-tracker/issues/14) (Q50). pye3d puts the eyeball 41 mm from the eye camera (std 4.3 mm in depth over the session), plausible for the ~5 cm rig.

## F13 — Gaze moves a lot during a target, mostly because the pupil detection jumps
*2026-11-17, the user watching `side_by_side.mp4` of the 13 Nov session: "EllSeg is doing terribly overall" and "the gaze point moves a lot when looking". Measured from `ellipses.csv` and `gaze.csv`, per target, after the 0.5 s settle (2 s hold, ~55 eye frames each).*

| Tag | Pupil centre spread, x / y (px, std) | Gaze spread, horiz / vert (°, std) | First vs second half of the hold (°) |
|---|---|---|---|
| 13 (calibration) | 5.7 / 3.1 | 2.0 / 2.8 | 2.8 |
| 9 | 8.2 / 2.0 | 7.1 / 5.5 | 3.8 |
| 10 | 2.4 / 1.2 | 4.9 / 2.9 | 1.9 |
| 11 | 2.2 / 1.6 | 3.2 / 2.0 | 5.0 |
| 12 | 14.9 / 1.3 | 10.5 / 11.4 | 20.8 |
| 13 | 1.0 / 0.5 | 0.5 / 1.5 | 0.7 |
| 14 | 20.2 / 5.6 | 15.2 / 7.4 | 9.1 |
| 15 | 17.1 / 0.9 | 24.7 / 7.0 | 35.7 |
| 16 | 17.0 / 1.2 | 17.3 / 6.6 | 15.2 |
| 17 | 4.7 / 1.6 | 3.9 / 2.5 | 2.1 |

Where EllSeg holds the pupil (tag 13, second time), the gaze stays within ~1–1.5°. The big movements line up with the pupil centre jumping 15–20 px sideways (EllSeg switching between the pupil and a dark iris patch, F12). Some movement remains even with a steady pupil centre (tag 10: 2.4 px but 4.9°), so the ellipse's shape noise (flattened ellipses at tags 10–11) also moves the gaze. A longer hold gives more frames for the median but does not remove the cause.

## F14 — Simulator v1: the null session is exact at all 36 targets, and "assume 1 m" costs 4–10° on this rig
*2026-11-17, issue #9: `uv run simulate-session` (rig and lenses from `calibration/`, eye at (3.1, 1.2, 40.8) mm in the eye camera's frame as pye3d placed it on 13 Nov, kappa 5° / 1.5°), then `process-session --no-refraction`.*

- **Null test:** every target (calibration + 4 × 9) comes out at 0.00° with known depth and at the eye; kappa recovered as +5.00° / +1.50°. pye3d's eyeball centre matches the truth within 0.5 mm on every frame (automatic test); the visual null test (#8) shows it is within 7 × 10⁻⁶ mm once the model is ready. The gaze stage takes ~2 s.
- **"Assume 1 m" (parallax):** 0.00° on the 1 m board, but 6.7–10.3° at 0.5 m, 4.1–5.6° at 2 m and 6.3–7.6° at 3 m. With this rig the eye sits ~198 mm from the scene camera's axis (mostly below it: the scene camera is 250 mm above the eye camera in `rig.json`) and 115 mm behind it. Geometry predicts 9.15°, 5.35° and 7.25° at the centre targets of 0.5, 2 and 3 m; the simulator gives exactly that. A head-mounted tracker typically has the scene camera a few cm from the eye, so this offset makes the depth problem far larger than usual.

## F15 — The first knobs on the simulated full session (issue #10)
*2026-11-17: a perfect simulated full session (rig and lenses from `calibration/`, eye ~41 mm from the eye camera), one knob at a time, refraction off. Median error at known depth (angle at the scene camera, ADR 0003) of each board's 8 non-calibration targets, in degrees. Each evaluation takes ~350 ms, as the explorer needs (DECISIONS 123).*

| Knob | 0.5 m | 1 m | 2 m | 3 m |
|---|---|---|---|---|
| kappa +0.5° horizontal | 0.60 | 0.54 | 0.51 | 0.51 |
| kappa +0.5° vertical | 0.68 | 0.57 | 0.53 | 0.52 |
| eyeball 2 mm right, after the kappa fit | 0.21 | 0.11 | 0.05 | 0.04 |
| eyeball 2 mm right, before the kappa fit | 0.09 | 0.01 | 0.05 | 0.07 |
| eyeball 2 mm forward, before the kappa fit | 0.06 | 0.03 | 0.02 | 0.02 |
| scene camera 5 mm higher than measured | 0.22 | 0.01 | 0.13 | 0.17 |
| scene camera tilt 1° off | 0.15 | 0.04 | 0.06 | 0.06 |

- **A kappa error is constant at the eye, but not exactly 0.5° everywhere.** Kappa is stored as Fick angles (DECISIONS 100), so a horizontal error turns the gaze about the vertical axis and moves it by 0.5° × cos(elevation): 0.44–0.50° at the eye, matching the formula to 0.0001° on every target. A vertical error gives exactly 0.5°. Measured at the scene camera instead of at the eye, the same error looks larger close up (0.60–0.68° at 0.5 m), because the scene camera sits ~20 cm from the eye (F14).
- **An eyeball-centre error has the shape of the "assume 1 m" parallax once kappa is fitted.** Seen raw (after the kappa fit) it shrinks with distance as offset ÷ distance (within 10 %). In the real pipeline the kappa fit at 1 m absorbs it, so it is ~0 at 1 m and grows towards 0.5 m and 3 m.
- **Rig measurement errors do the same:** a scene camera 5 mm off in height costs 0.22° at 0.5 m and 0.17° at 3 m, and nothing at 1 m.


## F16 — EllSeg on a crop around the eye: errors from 12.5° to 2.5° (issue #14)
*2026-11-20, `2026-11-20_102839_S01_solo1m` (1 m board, eye camera at +30°, C525 scene camera at 720p, 3 s holds), `process-session` defaults (pye3d with refraction, undistortion on). Decisions 143–146.*

EllSeg's input is 320×240, so the whole 640×480 eye image used to be halved and the ~13 px pupil became ~6 px. On the whole image EllSeg put the pupil on the wrong place in 2 of 3 test frames (ellipses of 36×50 and 39×79 px around a ~13 px pupil, confidence 0.87–0.92). On a 320×240 crop around the iris, fed at full resolution, all three sat on the pupil at confidence 0.99–1.00, at crop sizes 180, 240 and 320 alike. The crop follows the eye from frame to frame; the whole-image pass ran on 22 of 2546 frames.

| Run | Kappa (h / v) | Median error, 9 board targets | Worst target |
|---|---|---|---|
| Whole image (before) | −6.44° / −6.57° | 12.52° | 32.39° (tag 13) |
| Crop | −2.90° / −0.16° | 2.48° | 5.04° (tag 15) |
| Crop + checks (default now) | −2.75° / −0.30° | 2.49° | 5.03° (tag 15) |

The calibration target itself went from 17.4° to 0.7° of scatter. **The crop is the fix; the checks are a safety net.** With the crop, the checks (darker inside: ring minus inside ≥ 20 grey levels; pupil ≤ half the iris's width) only fire before the targets: a closed or half-closed eye (the "pupil" on a glint or the lid) and ~30 frames where the crop followed a dark patch of background beside the eye at confidence up to 0.85, which the 0.8 gate let through. On the 1114 target frames the good pupils are far from the thresholds (contrast ≥ 71.9, size ratio ≤ 0.22). Inside-the-iris caught nothing the confidence gate didn't and was dropped. A pupil failing a check now also makes the crop start again from the whole image. The 18 labelled frames (10 good, 8 bad) are in `data/labelled/` (out of git: eye images) and are a test.

What is left is ~2–5° on the board, largest at tags 10 and 15; not yet looked into (eye model, rig, kappa from one target).

## F17 — A fixed eyeball on a chin rest: no more flipped gaze, ~1° more at 1 m (issue #18)
*2026-11-20, `2026-11-20_123834_S01_full` (first solo 1-2-3 m run), `2026-11-20_102839_S01_solo1m` and `2026-11-20_115230_S01_solo1m` (1 m runs, same rig). `process-session` defaults otherwise (crop and checks on, pye3d with refraction). Decision 150.*

pye3d keeps a **long-term** eyeball model (the eyeball position it reports) and a **short-term** one that is re-fitted all the time and sets the gaze direction: the gaze is where the pupil sits on that short-term eyeball. In the 1-2-3 m run the short-term eyeball centre moved ~10 mm in y after sitting back down for the 2 m board while the long-term one stayed within ~4 mm, so the gaze flipped steeply down on every frame of 8 of the 9 targets (errors 47–90°), with the pupil in the same place in the image as at 3 m. Milder on the 1 m bottom row (27°, 17°). The short-term model is there for headset slip, which a chin rest doesn't have.

Tried in memory on the saved ellipses (median error per board, 1 / 2 / 3 m, not the calibration target):

| Gaze from | 1 m | 2 m | 3 m | 102839 (1 m) |
|---|---|---|---|---|
| pye3d as is (before) | 4.7° | 66° | 4.2° | 2.5° |
| long-term eyeball instead | 11.7° | 21.5° | 9.5° | – |
| a fresh pye3d per board | 4.7° | 14.1° | 20.6° | – |
| ellipse shape, eyeball still re-fitted | 4.3° | 69.5° | 3.6° | 3.5° |
| eyeball fixed after the 1 m warm-up, gaze from the eyeball | 12.8° | 12.9° | 14.5° | 10.0° |
| **eyeball fixed after the 1 m warm-up, gaze from the ellipse shape** (default now) | **4.3°** | **5.1°** | **4.3°** | **3.5°** |

"Ellipse shape": a pupil ellipse fits two possible pupil circles; the eyeball only picks which one (pye3d's unprojected normal). Taking the direction from where the pupil sits on the eyeball is very sensitive to the eyeball's position, which pye3d gets wrong by millimetres; the ellipse shape isn't. Fixing at the end of the warm-up or of the calibration target gives the same result.

With the new default, written to the sessions (old runs renamed `_fixed-off`):

| Session | Before: median (worst) | Fixed: median (worst) |
|---|---|---|
| 123834 full, 1 m | 4.67° (26.95°) | 4.34° (6.47°) |
| 123834 full, 2 m | 66.07° (90.01°) | 5.12° (6.75°) |
| 123834 full, 3 m | 4.15° (9.54°) | 4.27° (6.63°) |
| 102839, 1 m | 2.49° (5.03°) | 3.48° (6.18°) |
| 115230, 1 m | 1.49° (15.62°) | 2.70° (8.50°) |

**No flips, worst target under 10° everywhere; the cost is ~1° of median at 1 m.** The calibration target's own scatter rises from ~0.7° to ~2.5°: the ellipse shape is noisier frame to frame, likely because these ellipses are nearly round (minor/major ~0.7–0.9), where the shape says little about the direction. Not yet checked.

## F18 — Parallax is there, but it cancels the pipeline's own upward offset (issue #7)
*2026-11-24, the three good full runs of 20 Nov (`123834`, `135547`, `140529`), defaults (fixed eyeball, refraction on). `uv run report-figures`; numbers in `figures/<session>/report/parallax.csv`. Decision 151.*

On a perfect simulated eye "assume 1 m" costs exactly the parallax: the measured error matches the prediction within 5% at 0.5, 2 and 3 m; the small-angle formula b × |1/d − 1/1 m| is within 15% at 2 and 3 m but not at 0.5 m.

On the real runs, assuming 1 m **moves the gaze point by the predicted parallax** (b = 149–164 mm, mostly vertical: the eye sits below the scene camera): 3.9–4.4° at 2 m (predicted 4.0–4.5°) and 5.3–5.8° at 3 m (predicted 5.4–6.0°), downwards. But the **size** of the "assume 1 m" error is about the same as the known-depth error (difference −0.7° to +0.7°), because the known-depth gaze already sits **2–3.6° above** the target at every distance:

| Run | vertical error, known depth 1 / 2 / 3 m | "assume 1 m" 1 / 2 / 3 m |
|---|---|---|
| 123834 | −2.3° / −3.2° / −2.1° | −2.4° / +0.8° / +3.4° |
| 135547 | −1.8° / −3.6° / −3.5° | −1.9° / +0.8° / +2.2° |
| 140529 | −2.1° / −2.1° / −1.8° | −2.1° / +1.6° / +3.3° |

(− = above the target.) The parallax first cancels that offset, then overshoots. So comparing error **sizes** hides the parallax; the report should show signed errors. The upward offset is the same at every distance, so it looks like a direction error (kappa-like, or a tilt) rather than an eyeball-position error, which would shrink with distance. Kappa is fitted at 1 m, so a constant offset at 1 m is unexpected: not yet explained. It may come from the gap between the calibration target's median (what kappa is fitted to) and how the grid targets are looked at.

Switches on `140529` (median known-depth error, 1 / 2 / 3 m): default 4.0 / 3.2 / 2.8°; refraction off 3.7 / 2.8 / 2.5° (kappa vertical +6.7° instead of +0.5°); lens centre off 4.0 / 3.3 / 2.8°; fixed eyeball off 3.5 / 6.0 / 4.9° (worst 24°).

## F19 — E1 on the pilot runs: 4.3 / 4.6 / 4.3° at 1 / 2 / 3 m; 2 of 7 runs fail (issue #21)
*2026-12-01, `uv run experiment E1` on the 7 full S01 runs (20 Nov 12:38, 13:35, 13:55, 14:05, 14:28; 25 Nov 11:49, 12:07), defaults (crop, checks, pye3d with refraction, fixed eyeball). Known depth, angle at the scene camera. Output: `figures/experiments/E1/2026-12-01_145415/`.*

- **Median error (S01, median of 7 sessions): 4.3° at 1 m, 4.6° at 2 m, 4.3° at 3 m.** Flat over distance, as expected at known depth. The five working runs lie at 2.8–6.7° per board.
- **Failures (target > 10°): 25 of 187 targets**, almost all in two runs: 13:35 (17 targets; boards at 9 / 65 / 63°, pye3d put the eyeball 17 mm from the camera) and 25 Nov 12:07 (6 targets at 2–3 m, 84°). Besides them, one target each in 13:55 (29°) and 14:05 (13.5°). Tag 17 was never found in 13:55 and 14:05 and is left out there.
- **Grid position:** corners worst (4.8–5.3°), then edges (4.3–4.9°), centre best (3.4–4.1°) on every board.
- **Why 10°:** the #18 criterion (decision 150). No target lies between 9.2° and 13.5°, so any line from 9.5° to 13° gives the same 25 failures. Not a literature value.

## F20 — E2 on the pilot runs: the crop matters most; the fixed eyeball and lens centre each save or break whole runs (issue #22)
*2026-12-01, `uv run experiment E2` on the 7 full S01 runs, defaults otherwise. Change in median error at known depth when one part is turned off, per session → pooled (S01 only, so pooled = median of the 7 sessions); + = worse without it. Output: `figures/experiments/E2/2026-12-01_224916/`.*

| Part turned off | 1 m | 2 m | 3 m | Δ kappa (h, v) | Failures (targets > 10°), change |
|---|---|---|---|---|---|
| crop (EllSeg on the whole image) | +41.4° | +9.9° | +15.3° | −7.2°, +7.8° | +41 / +36 / +48 |
| fixed eyeball | +0.3° | +2.8° | +1.3° | −0.2°, +0.7° | +14 / +26 / +16 |
| refraction (Świrski) | −0.2° | −1.3° | −1.5° | −1.2°, **+8.4°** | −1 / 0 / 0 |
| undistortion | +0.3° | −1.1° | −0.5° | +1.5°, −0.7° | −1 / −2 / −1 |
| lens centre | −0.0° | +0.3° | +0.3° | +1.0°, −2.6° | +5 / +8 / +8 |
| square pixels | +0.1° | +0.0° | +0.1° | 0.0°, +0.3° | 0 |
| pupil check: darker | +0.0° | +0.0° | +0.0° | 0.0°, −0.1° | 0 / −2 / 0 |
| pupil check: size | 0.0° | 0.0° | +0.0° | 0.0°, 0.0° | 0 |

- **The crop is the one part that matters on every run** (+12° to +78° per session board).
- **The fixed eyeball and the lens centre matter by run, not on average.** Without the fixed eyeball, 12:38, 13:55 and 12:07 flip (+47° to +86°), but **13:35 gets 51–52° better**: fixing the eyeball is what makes 13:35 fail (its eyeball sits 17 mm from the camera). Without the lens-centre correction, the whole 13:55 run flips (+57° to +70°); elsewhere it changes < 0.5° because kappa absorbs it.
- **Refraction off is slightly better at 2–3 m, but moves kappa by 8.4° vertically**: one part's error hidden in another (as on 14:05, guide page 9). 13:35 improves by 11–16° at 2–3 m without it.
- **Undistortion off is slightly better at 2–3 m** (−0.5° to −1.1°), not explained yet; kappa moves 1.5°.
- **Square pixels and both pupil checks change nothing** measurable (≤ 0.1°) on these runs.
- Undistort-off image stage: 6.7–14.2 min a run (the long ones ran alongside tests).

## F21 — E5 on the pilot runs: the fixed eyeball stays the best; a fresh pye3d per board puts the eyeball ~10 cm away (issue #23)
*2026-12-02, `uv run experiment E5` on the 7 full S01 runs. Four eye-model variants; median error at known depth (pooled = median of the 7 sessions), failures (targets > 10°, of 61–63 per board), pye3d's eyeball distance from the eye camera. Output: `figures/experiments/E5/2026-12-02_100236/`.*

| Variant | 1 m | 2 m | 3 m | Failures 1 / 2 / 3 m | Eyeball distance (median) |
|---|---|---|---|---|---|
| as is (re-fitted all the time) | 4.7° | 14.5° | 4.9° | 20 / 36 / 25 | 29–33 mm |
| **fixed after the first warm-up (default)** | **4.3°** | **4.6°** | **4.3°** | **6 / 10 / 9** | 32 mm |
| fresh per board | 4.7° | 6.4° | 6.6° | 20 / 26 / 27 | 33 → 97 mm |
| fresh per board, fixed | 4.3° | 8.9° | 8.5° | 6 / 24 / 27 | 32 → 95 mm |

- **The default stays: it has the lowest error and a third of the failures.** Re-fitting all the time flips whole boards (12:38, 13:55, 12:07 at 2 m: 52–79°).
- *Note added 5 Dec (#45, F38): the rig is at ~8–10 cm, so the 80–106 mm placements below may be the right ones and the 1 m warm-up's ~32 mm the wrong one; 11:49 (86 mm) also has the smallest pupil miss (9 px). The gaze is still worse with a fresh pye3d per board.*
- **A fresh pye3d per board does worse, because its eyeball lands 80–106 mm from the camera** (the 1 m warm-up gives 22–52 mm, plus 86 mm on 11:49). Likely cause: the 2 and 3 m warm-ups look at corners only ±10–15° apart, too narrow a range of eye turns for pye3d to place the eyeball; the 1 m warm-up was enough. So re-seating is not what hurts; a short, narrow warm-up is.
- **The eyeball's depth can be far off without the gaze being off:** 11:49 has its fixed eyeball at 86 mm yet the lowest error (3.0 / 2.7 / 2.9° at 1 / 2 / 3 m), because the gaze comes from the ellipse's shape (decision 150). 13:35 fails at 22 mm. Where the eyeball sits sideways or up/down, not its depth, is the next suspect for 13:35.
- **To discuss in the report** (researcher, 2 Dec): why these results come out this way; the explanations above are hypotheses, not tested.

## F22 — E8 on the pilot runs: parallax as predicted (slightly less), and a constant 2.4° upward offset (issue #24)
*2026-12-02, `uv run experiment E8` on the 7 full S01 runs, defaults. Output: `figures/experiments/E8/2026-12-02_102921/`.*

- **The shift ("assume 1 m" vs known depth) follows the geometry:** pooled 3.9° at 2 m (predicted 4.3°), 5.3° at 3 m (predicted 5.8°), about 9% under the prediction on every working run. Only 13:35 is off (0.6° and 1.2°: its gaze is flipped).
- **Signed vertical error, pooled:** known depth −2.3 / −2.1 / −1.8° (above the target at every distance); assume 1 m −2.3 / +1.6 / +3.4°: parallax cancels the offset, then overshoots (as F18).
- **Least-squares fit** of the "assume 1 m" signed error to c + b × (1/1 m − 1/d): pooled **b = 149 mm** (rig: 159 mm) and **c = −2.4°** (rms 0.2°). Per working session b = 102–221 mm and c = −0.3 to −3.4°; 13:35 does not fit (b = 1200 mm, rms 13°). So the rig's b is about right (the parallax behaves as if 6% smaller), and the unexplained part is a constant offset of 2.4° upward, not a depth effect.
- **To look into:** 11:49 has almost no offset (c = −0.3°) and is also the run whose fixed eyeball sits at 86 mm (F21). Whether the offset depends on where pye3d puts the eyeball is a hypothesis, not tested.

## F23 — SIZES on the pilot runs: kappa and eyeball x within ~1.5; the eyeball's depth moves by centimetres (issue #26)
*2026-12-02, `uv run experiment SIZES` on the 7 full S01 runs (one person, so "pooled" = S01). Spread between sessions (SD; MAD × 1.48 beside it) and the ellipse's wobble within a target's hold. Output: `figures/experiments/SIZES/2026-12-02_115453/`.*

| Error | SD | MAD × 1.48 | Literature | E10 sweeps to |
|---|---|---|---|---|
| eyeball x | 1.6 mm | 1.3 mm | ~1 mm (reasoned) | 3.1 mm |
| eyeball y | 1.7 mm | 0.4 mm | ~1 mm | 3.3 mm |
| eyeball z (depth) | **22.8 mm** | **11.7 mm** | ~1 mm | 45.6 mm |
| kappa horizontal | 1.5° | 1.1° | 0.6–1° | 3.1° |
| kappa vertical | 1.3° | 0.9° | 0.6–1° | 2.6° |
| ellipse centre (within a hold) | 0.61 px | — | 0.3–1.7 px (EllSeg) | 3.4 px |
| ellipse axes | 0.47 px | — | (as centre) | 3.4 px |
| ellipse angle | 3.0° | — | none (guess 5°) | 10° |
| scene camera position / tilt, target depth | not measurable | | 1 mm / 1° / 12 mm | 2 mm / 2° / 24 mm |

- **SD and MAD agree for eyeball x and kappa** (within ~1.5×), so those spreads are not driven by one run. **They disagree for eyeball y (1.7 vs 0.4 mm) and depth (23 vs 12 mm)**: one or two runs (13:35, 11:49 at 86 mm) pull the SD.
- **The eyeball's depth moves by 1–2 cm between sessions in the same chin rest**, far beyond the ~1 mm assumed in the literature table. Since the gaze comes from the ellipse's shape, depth costs little (F21); it matters for E10's eyeball sweep, which now goes to 46 mm.
- **Kappa varies by 1–1.5° between sessions**, at or above the literature's 0.6–1°: the one-point kappa fit is a real error source (E6 will show how much more targets help).
- **The ellipse wobbles 0.6 px (centre), 0.5 px (axes) and 3° (angle) within a hold**, the same at the centre, edges and corners (0.60–0.73 px). It is an upper bound on detection noise (the eye's own small movements are in it), and within the literature's EllSeg range.

## F24 — E10: alone, only kappa and ellipse-angle noise come near the real error (issue #27)
*2026-12-02, `uv run experiment E10` on the 7 full S01 runs (sizes from SIZES, F23). A perfect simulation of today's rig (S01's eye (5.3, −0.7, 31.4) mm, kappa (−2.26°, −1.96°), refraction off) with one error at a time. Error at known depth at the realistic size, 1 / 2 / 3 m, and its share of the real pooled 4.3°. Output: `figures/experiments/E10/2026-12-02_122245/`.*

| Error (realistic size) | 1 m | 2 m | 3 m | Share of 4.3° |
|---|---|---|---|---|
| **kappa horizontal (1.5°)** | 1.57° | 1.53° | 1.54° | **36 %** |
| **kappa vertical (1.3°)** | 1.41° | 1.35° | 1.33° | **32 %** |
| **ellipse angle noise (2.9°)** | 1.73° | 1.52° | 1.35° | **40 %** |
| eyeball depth z (23 mm) | 0.27° | 0.46° | 0.56° | 13 % |
| target vertical offset (12 mm) | 0.02° | 0.32° | 0.42° | 10 % |
| ellipse axes noise (0.47 px) | 0.19° | 0.19° | 0.20° | 5 % |
| target depth noise (12 mm) | 0.07° | 0.04° | 0.04° | 2 % |
| eyeball x, y (1.6–1.7 mm); scene camera height (1 mm), tilt (1°); ellipse centre noise (0.6 px) | ≤ 0.06° | | | ≤ 1 % each |

- **A kappa error costs its own size at every distance** (as F15). With kappa varying 1.3–1.5° between sessions (F23), the one-point calibration alone is a third of the real error.
- **Ellipse-angle noise is the other big one**: 3° of wobble in the ellipse's angle gives ~1.5°, because the gaze comes from the ellipse's shape. Its measured size is an upper bound (it holds the eye's own small movements), so this is a worst case. Centre noise of the same scale costs almost nothing.
- **Eyeball and rig errors at their realistic sizes are small** (≤ 0.6°), even the 23 mm of depth: the geometric model with gaze from the ellipse's shape is insensitive to them.
- **No single error explains the real 4.3°**; the largest three are ~1.5° each. Whether they add up to the real error is E11's question.

## F25 — Signed errors: the gaze leans up and a little right; the top row is stretched up (issue #40)
*2026-12-02, E1, E2, E5, E8, E10 re-run with signed horizontal (+ = right of the target, subject's view) and signed vertical (+ = below) next to the combined error (decision 222), on the 7 full S01 runs. Outputs: `figures/experiments/E1/2026-12-02_132756/`, `E2/…_133121/`, `E5/…_133301/`, `E8/…_133328/`, `E10/…_133827/`.*

- **E1: pooled signed error, 1 / 2 / 3 m: right +1.1 / +0.5 / −0.2°, down −2.6 / −2.6 / −1.9°** (combined 4.3 / 4.6 / 4.3°). The lean is mostly up, a little right.
- **E1's bias map: not one constant shift.** On the top row the gaze overshoots up (and outward at the top corners) by 3–5°; the middle and bottom rows move up only ~1–3°, and some bottom targets barely move. That looks like a vertical scale error (the gaze's up/down movement too large) plus an offset, which a constant kappa error alone would not give. Not yet tested.
- **E8: horizontally, the parallax behaves as if the scene camera sat 13 mm to the side (b = −13 mm; rig: 0 mm), with a constant +1.2° rightward offset** (rms 0.1°). The rig's side-to-side measurement is confirmed to about a centimetre; vertically unchanged: b = 149 mm (rig 159), c = −2.4°.
- **E5: a fresh pye3d per board leans the gaze 6–8° to the left at 2–3 m** (fixed or not), besides misplacing the eyeball's depth (F21); the default's lean is the smallest.
- **E2: turning refraction off moves the gaze 1.3° down** (towards the targets, halving the upward lean) while moving kappa 8.4°; turning the crop off leans it 5.9° left and 3.9° down; the other parts move it ≤ 0.7°.
- **E10: each simulated error's direction is as geometry says**: a kappa error moves the gaze only along its own axis; eyeball and scene-camera errors move it mostly up/down (the camera sits above the eye).

## F26 — E11: the measured errors explain about half of the real error; every error would have to be ~1.9× larger (issue #28)
*2026-12-02, `uv run experiment E11` on the 7 full S01 runs: 200 simulated people of today's rig, each with their own true eye (1.6 mm spread around S01's, kappa ±1.3–1.5°) and every error from SIZES at once (fixed errors N(0, size), random errors at their size), each from its own seed; 40 people per k for the scaling. 0 of 200 could not be fitted. Output: `figures/experiments/E11/2026-12-02_140133/`. Took 5.3 min on 4 processes.*

| Board | Real median | Simulated median | Real's percentile | Share explained | k to match |
|---|---|---|---|---|---|
| 1 m | 4.34° | 2.37° | 97.5 | 55 % | 1.84 |
| 2 m | 4.58° | 2.19° | 99.0 | 48 % | 1.98 |
| 3 m | 4.27° | 2.17° | 98.0 | 51 % | 1.93 |

- **The errors we measured explain about half of the real error.** A simulated person with every measured error at its realistic size has a median ~2.2–2.4°; the real one 4.3–4.6°, at the 97.5–99th percentile of the simulated people.
- **Every error would have to be ~1.9× larger** (k = 1.84–1.98) for the simulation to match reality. The simulated median grows almost linearly with k (1.1° at k = 0.5, 2.3° at 1, 4.6° at 2, 9.4° at 4).
- **The horizontal lean is within what random errors give** (real +0.5…+1.1° right sits at the 48–76th percentile), but **the vertical lean is not**: the real −1.9…−2.6° (up) sits at the 5.5–11th percentile, while the simulated people centre on 0. The upward offset is a systematic error the budget lacks (F22's c = −2.4°), not an unlucky draw.
- **What is missing, candidates:** the cornea (the simulator has none; refraction off moves the real gaze 1.3° down, F25), the vertical stretch of the top row (F25), and errors not in the budget (head movement within the chin rest, the eye's own fixation movements during calibration).

## F27 — E6: the upward offset comes from the dedicated calibration recording, not from using one target (issue #29)
*2026-12-02, `uv run experiment E6` on the 7 full S01 runs, 50 random picks per N (decision 229 asked 200; 50 for time, Q193 pending), kappa from N targets (median per target, then over targets). Error on the targets left out. 14.7 min on 4 processes. Output: `figures/experiments/E6/2026-12-02_174028/`.*

| Kappa fitted on | Combined error left out (median of boards) | Offset c (E8's fit) |
|---|---|---|
| **today: the dedicated calibration target** (first fixation after the warm-up) | 4.34° | **−2.48°** |
| one random grid target | 3.73° | **+0.01°** |
| best N (13 random targets) | 3.38° | −0.02° |
| 1 m board only, N = 1…9 | 4.0–4.5° (1 m held out), 3.5–4.5° (2–3 m) | −0.8…+1.2° |

- **The upward offset is not caused by fitting kappa on one target: any single grid target removes it** (c −2.5° → 0.0°). Against today's default, the agreed criterion (decision 232) is met for the offset. *Corrected 2 Dec (#41, F28):* the combined error gains only at 2–3 m (2 m 4.58 → 3.73°, 3 m 4.27 → 3.32° with one random target), not at 1 m (4.34 → 4.30°); the earlier "~1° (4.34° → 3.38°)" compared the median of boards with the 1 m value.
- **Against one random target, more targets help little:** 3.73° → 3.38° (0.36°), the offset is already ~0. By the criterion as worded (best N vs N = 1) that is "not met"; the researcher is asked (decision 232).
- **The calibration recording itself differs:** fitting kappa on grid target 13 (the same spot, recorded ~25 s later) instead of the calibration step turns kappa's vertical part 0.7–3.7° lower in 6 of 7 runs and lowers the median error 0.4–0.9° where comparable. The calibration is the first fixation after the warm-up (~12 s into the run): the eye or head may not have settled yet. Not yet tested why.
- **Picking only from the 1 m board** leaves a −0.8…−1.2° horizontal lean on the other boards and does worse at 2–3 m than picking from all boards.
- Kappa from many targets: horizontal ≈ −3.0°, vertical ≈ −2.4° (today's: −2.3°, −2.0°), spread between sessions ±1°.

## F28 — Why the calibration recording differs (#41, tests 0–5): not timing, settle or the eye model; a shrinking pupil is the lead
*2026-12-02, `uv run experiment CAL` on the 7 full S01 runs (decision 239: "explains" = on the calibration step, kappa within 0.5° of the grid targets' kappa and at least half of the offset removed, in ≥ 5 of 7 runs). Output: `figures/experiments/CAL/2026-12-02_190028/`.*

| Test | Kappa − grid kappa (vertical, median) | Offset c (median) | Runs meeting the criterion |
|---|---|---|---|
| today (calibration step, after 0.5 s) | +2.3° | −2.2° | — |
| 1 timing: 0.5 s windows, 0–2.5 s | +1.4 … +3.1° | −1.5 … −3.3° | 0 of 7 each |
| 1 timing: **last window, 2.5–3 s** | **+0.7°** | **−0.55°** | 0 of 7 (kappa not within 0.5° in enough runs) |
| 2 settle 1 s / 2 s | +2.1° | −2.2 / −1.9° | 0 of 7 |
| 3 pye3d as is (no eyeball fixing) | +1.3° | −2.3° | 0 of 7 |

- **Test 0, pupil size:** the pupil (the ellipse's long axis) is larger during the calibration step than at the same target later in all 7 runs (+0.8 to +3.4 px, 5–21 %), and kappa shifts most where it shrank most (13:35, 12:38, 13:55, 14:05: −2.8 … −3.7°; 14:28, 12:07: −0.7, −1.9°); 11:49 is the exception (+2.7 px, +0.9°; also its eyeball at 86 mm, F21). Consistent with the pupil-size artefact (0.3–5° in the literature, research/2026-12-02-progressive-recalibration.md); not proof with 7 runs. The pupil is also larger at 2–3 m than at 1 m (near viewing narrows it).
- **Tests 1–3 do not explain it** by the criterion. The eye model's fixing moment is not the cause (test 3). Longer settling does not help (test 2), but the very end of the 3 s hold comes close (test 1: +0.7°, −0.55°): something changes *during* the hold, as a pupil still shrinking after the warm-up would.
- **Test 4:** kappa from any single grid target removes the offset (c −0.1 … +0.3° on the other targets, against −2.2° from the calibration step), but the combined error on the other targets is about the same (4.3–4.7° against 4.5°): the gain is in direction (no lean), at 2–3 m in size (F27 corrected).
- **Test 5, progressive recalibration** (kappa from all targets fixated so far, each scored only with the earlier ones): median error 4.14° starting from the calibration step, 4.08° starting without it; the first 9 targets 4.4°, the last 18 3.9°: about 0.5° gained once ~10 targets are known, at no extra calibration time (decision 240).

## F29 — A 9-point polynomial cannot follow our eye camera's view, even on a perfect eye (#30)
*2026-12-04, perfect simulated session (`solo_full`, no noise), pupil → gaze-direction polynomials (et_core.mapping), median error per board (decisions 258–260).*

| Polynomial | On its own 9 targets, 1/2/3 m | Leave one out, 1/2/3 m | E7(c) gap to "own + parallax" (worst, vertical) |
|---|---|---|---|
| linear | 1.89 / 1.56 / 0.77 | 3.89 / 3.12 / 1.49 | 3.07° |
| Hennessey | 1.76 / 1.53 / 0.68 | 5.46 / 4.77 / 2.06 | 3.02° |
| 6-term (main) | 0.92 / 0.61 / 0.18 | 3.07 / 2.69 / 0.83 | 0.91° |
| 7-term | 0.63 / 0.54 / 0.19 | 3.65 / 3.19 / 0.94 | 1.10° |
| Cerrolaza & Villanueva 2008 | 2.24 / 1.96 / 0.78 | 5.16 / 4.17 / 1.76 | 7.32° |
| Blignaut & Wium 2013 | 0.33 / 0.27 / 0.09 | 1.13 / 1.05 / 0.37 | 1.37° |
| Blignaut 2013 | 0.21 / 0.23 / 0.07 | 1.64 / 1.80 / 1.11 | 1.37° (horizontal 3.06°) |
| ellipse | 1.81 / 1.56 / 0.73 | 4.63 / 4.22 / 1.87 | 2.68° |
| ellipse 7-term | 0.21 / 0.21 / 0.06 | 0.97 / 1.15 / 0.39 | 0.64° |
| ellipse + size | 0.28 / 0.32 / 0.10 | 1.15 / 1.18 / 0.36 | 0.28° |
| ellipse + size 7-term | 0.10 / 0.15 / 0.05 | 2.02 / 2.02 / 0.63 | 0.04° (horizontal 1.53°) |

- The pupil's path in our eye-camera image is curved and uneven (the camera looks up at the eye at a steep angle), so the literature's 9-point polynomials leave 1–5° on a perfect eye when one target is left out, mostly where a corner has to be extrapolated. Geometry gives ≈ 0° on the same session.
- **More terms overfit:** Blignaut 2013 and "ellipse + size 7-term" fit their own targets best and lose most when one is left out.
- The pupil's shape and size help on a perfect eye (its size never changes there, so the apparent size tells where the eye points).
- **"Own error + parallax" holds when the own error is small** (0.28° for ellipse + size); with a single own-error number per board the gap grows with the polynomial's own error, which varies across the image.
- Cerrolaza & Villanueva gives each output its own terms, assuming image x ↔ horizontal gaze; our eye image is turned relative to the scene, so it fails.

## F30 — E7(a): fitted and tested on the same board, a polynomial beats geometry by ~2° (#30)
*2026-12-04, `uv run experiment E7a` on the 7 full S01 runs. Output: `figures/experiments/E7a/2026-12-04_095941/`. Median over picks, sessions, then people; N = 8 is leave one out, N = 9 scored on its own targets.*

| Method | Leave one out, 1/2/3 m | On its own 9 targets, 1/2/3 m |
|---|---|---|
| geometry (kappa from the 8 / 9 targets) | 4.06 / 3.34 / 3.31 | 3.74 / 3.15 / 3.16 |
| geometry, today's default (calibration recording) | 4.3 / 4.6 / 4.3 (E1) | — |
| linear | 1.77 / 1.45 / 2.12 | 1.44 / 0.99 / 1.39 |
| Hennessey | 1.73 / 1.74 / 2.73 | 1.19 / 0.97 / 1.67 |
| 6-term (main) | 1.74 / 1.97 / 1.97 | 0.97 / 0.74 / 0.99 |
| 7-term | 2.59 / 1.87 / 2.29 | 0.91 / 0.69 / 0.79 |
| Cerrolaza & Villanueva 2008 | 2.02 / 1.59 / 2.42 | 1.24 / 0.88 / 1.34 |
| Blignaut & Wium 2013 | 1.40 / 1.82 / 2.80 | 1.07 / 0.77 / 1.08 |
| Blignaut 2013 | 4.53 / 5.38 / 8.16 | 1.00 / 0.78 / 1.27 |
| ellipse | 1.74 / 1.83 / 2.28 | 1.17 / 1.05 / 1.49 |
| ellipse 7-term | 2.08 / 3.15 / 2.34 | 1.41 / 1.19 / 1.43 |
| ellipse + size | 2.06 / 2.84 / 2.53 | 1.29 / 1.24 / 1.66 |
| ellipse + size 7-term | 3.83 / 2.31 / 3.65 | 1.71 / 1.21 / 1.40 |
| 6-term + calibration recording (1 m) | 1.95 | 1.43 |

- **At the distance it was fitted at, every simple polynomial beats geometry** (1.4–2.1° against 3.3–4.1° leave one out); the linear one with only 3 targets (≈ 2.7–3.4°) already does as well as geometry with 8. Signed errors are ≈ 0 for every method fitted on grid targets.
- **The simplest polynomials are the most robust:** linear, Hennessey, 6-term and Blignaut & Wium are within ~0.4° of each other; Blignaut 2013 (third order) and the 7-term ellipse models overfit (good on their own targets, 3.6–8° left out), as the literature warns for 9 points (Blignaut 2014).
- **The ellipse's shape and size do not help on real data** (unlike the perfect eye, F29): size changes with light (F28).
- **Adding the calibration recording as a fitting point hurts** at few targets (>8° at N = 5) and slightly at N = 8 (1.95 vs 1.74°): the same calibration-moment problem as F27–F28.
- Geometry's error barely falls with N (4.6 → 4.1° at 1 m), consistent with E6 (F27).

## F31 — E7(c): at the wrong distance the polynomial fails far beyond parallax, because the eye moves in the image between boards (#30)
*2026-12-04, `uv run experiment E7c` on the 7 full S01 runs. Output: `figures/experiments/E7c/2026-12-04_094901/`. Pooled signed error (+ right, + below).*

| 6-term, fitted → tested | measured h / v | own error + parallax h / v | parallax v |
|---|---|---|---|
| 1 m → 2 m | −2.4 / +12.6 | −0.2 / +4.4 | +4.3 |
| 1 m → 3 m | −5.4 / +20.8 | −0.2 / +5.8 | +5.7 |
| 2 m → 1 m | +0.7 / −14.8 | +0.2 / −4.3 | −4.3 |
| 2 m → 3 m | −13.1 / +2.1 | +0.1 / +1.3 | +1.4 |

- **The measured error is 9–16° (vertical) and up to 13° (horizontal) beyond the predicted parallax**, for every polynomial and input alike; sessions scatter from −24° to +36°. The direction of the predicted parallax is right in most cases (down for farther targets when fitted at 1 m, up for closer ones when fitted at 2 m), but its size is swamped.
- **Why:** the pupil for each board's centre target sits 10–52 px apart between boards (median 34 px; a board's whole 3×3 grid spans ~100 px), far more than parallax explains (~16 px). The subject gets up to move each board and sits back down, so the eye sits elsewhere in the eye image; a pupil-position polynomial reads that as a gaze change. Geometry reads the gaze from the ellipse's shape with a fixed eyeball and stays at 3–4° on every board (E1).
- Consistent with the head-worn slippage literature (Niehorster et al. 2020: pupil-only mappings without an eye-position model drift 0.8–25° when the tracker moves). On a rigid head-mounted tracker the eye would not move this much: the chin rest's re-seating is our rig's form of slippage.
- Mardanbegi & Hansen's prediction (own error + parallax) holds on the perfect eye within the polynomial's own error (F29); on real data it cannot be checked against this larger effect. E7(d) (#32) checks the predictions in simulation and with signed vectors.

## F32 — E7(b): distance as an input works on a perfect eye; on real data the eye moving between boards dominates (#31)
*2026-12-04, `uv run experiment E7b` on the 7 full S01 runs and a perfect simulated session. Output: `figures/experiments/E7b/2026-12-04_104321/` (figure.png: leave one board out; figure_n.png: n targets per board). Combined / signed horizontal (+ right) / signed vertical (+ below), median over sessions then people. Baseline: E7(c), a polynomial fitted on one board (decision 262).*

**Perfect eye, leave one board out:** the 6-term with (1/d)·[1, x, y] beats E7(c)'s one-board fits in all three on every left-out board: 1 m out 2.7° / −0.4 / −2.1 (baseline 5.1–6.6° / +0.8…+1.2 / −5.2…−6.4), 2 m out 0.6° / −0.1 / +0.1 (1.9–4.9° / −1.0…+0.3 / −1.7…+4.8), 3 m out 1.1° / −0.0 / +0.8 (1.8–7.4° / −0.4…−1.2 / +1.6…+7.4). Ellipse + size + depth: 0.2–1.2°. Geometry 0.0°.

**Real data, leave one board out — decision 262 is not met:**

| Left out | 6-term + depth (other two boards) | 6-term, no depth (other two) | E7(c) 6-term on one board | geometry |
|---|---|---|---|---|
| 1 m | 67.0° / −55.9 / −24.7 | 30.6° / +0.8 / −6.8 | 30.4–43.8° / +0.7…+21.2 / −14.8…−25.2 | 4.3° / +1.1 / +0.3 |
| 2 m | 16.5° / +9.1 / −1.3 | 12.3° / +1.9 / +1.2 | 20.0–33.3° / −2.4…+11.0 / −3.2…+12.6 | 3.6° / −1.0 / −0.2 |
| 3 m | 20.1° / −13.0 / −1.8 | 22.7° / −6.5 / +9.3 | 22.3–47.2° / −5.4…−13.1 / +2.1…+20.8 | 3.4° / −1.2 / −0.2 |

- The distance terms mostly remove the **vertical** error (the parallax direction on our rig) at 2 and 3 m, but not the **horizontal** one, which stays at 9–13°; at 1 m (extrapolating 1/d from 0.33–0.5 to 1.0) everything gets worse. Every polynomial and input behaves alike.

**Real data, n targets of every board** (6-term, n = 8 per board, 1 / 2 / 3 m):

| Variant | Combined | Signed horizontal | Signed vertical |
|---|---|---|---|
| no distance (pooled) | 9.6 / 7.9 / 8.8° | +0.4 / +0.8 / −4.7 | −5.3 / +0.5 / +2.5 |
| + distance | 3.2 / 4.6 / 3.2° | −0.4 / +3.0 / −1.3 | +0.0 / +0.3 / +0.0 |
| one constant per board (diagnostic) | **1.9 / 2.3 / 2.5°** | −0.1 / −0.1 / −0.4 | −0.1 / +0.5 / +0.1 |
| geometry (kappa from the same targets) | 4.1 / 4.3 / 3.5° | +0.1 / −0.6 / −0.4 | −0.3 / −0.3 / −0.2 |

- With targets on every board, distance helps a lot over no distance (9.6 → 3.2° at 1 m) and removes the vertical error, but leaves +3.0° horizontal at 2 m and −1.3° at 3 m.
- **One constant per board beats distance** (1.9–2.5°, both signed errors ≈ 0), about as good as fitting on the same board (E7a, F30): what separates the boards is mostly a shift of the eye in the image (re-seating, F31), in both directions, not depth. Distance can only model a shift that follows 1/d, so it captures the vertical parallax part and misses the rest.
- More terms need more targets: third order + depth (13 terms) only becomes usable at n ≥ 8 (6.5 / 5.7 / 3.4°); the linear + depth is usable from n = 3 (5.6 / 5.7 / 6.7°).
- **Conclusion:** distance as an input is right in principle (perfect eye) but on our rig the polynomial's real problem is the eye moving in the image between boards; #44 (an eye-movement-robust input) is the next test. Geometry stays at 3.4–4.3° throughout.

## F33 — E7(d): Mardanbegi & Hansen's parallax predictions hold in simulation; on real data only the first does (#32)
*2026-12-04, `uv run experiment E7d` on the 7 full S01 runs and perfect simulated sessions (decisions 267–275). Output: `figures/experiments/E7d/2026-12-04_115840/` (figure.png: error vectors and epipolar lines; figure_sweeps.png: forward offset and kappa). Polynomial "ellipse + size" (6-term in results.csv); combined, signed horizontal (+ right), signed vertical (+ below).*

**Simulation, fitted at 1 m** (scene camera 195 mm above the eyeball):

| Camera forward of the eyeball | 2 m board: h / v | spread h / v (°) | exact predicted spread (px) | angle to the epipolar line |
|---|---|---|---|---|
| 0 mm (only above) | −0.01 / +5.44 | 0.33 / 0.56 | 0.0 / 0.0 | 1° |
| 25 mm | −0.01 / +5.21 | 0.33 / 0.50 | 1.8 / 1.8 | 1° |
| 50 mm | −0.01 / +4.98 | 0.37 / 0.49 | 3.6 / 3.6 | 1° |
| rig as is (~115 mm) | −0.90 / +4.93 | 0.61 / 0.60 | 8.1 / 8.1 | 2° |

- **Prediction 1 holds:** at the fitting distance the error is the polynomial's own (−0.00 / −0.04°); it grows to ~5° at 2 m and ~7° at 3 m, and when fitted at 2 m it is larger on the closer 1 m board than on the 3 m board.
- **Prediction 2 holds:** the error vectors run along the epipolar lines within 1–2°. With the camera only above the eye the exact parallax is the same vector on every target in pixels (0.0 px spread; in degrees 0.16–0.20° vertical, from the angle conversion); a forward offset makes it vary (3.6 px at 50 mm, 8 px on the rig as it is). The polynomial's measured spread (0.2–0.6°) is mostly its own error (0.20 / 0.35° on the fitting board itself).
- **Our rig is not "only above":** the scene camera sits ~115 mm in front of the eyeball, so its parallax varies across the image (0.6–0.7° spread) and has a horizontal part (−0.9° at 2 m, −1.2° at 3 m).
- **Prediction 3 holds:** sweeping kappa 0–8° horizontally or −4…4° vertically changes the parallax by under 0.05° in combined, horizontal and vertical.

**Real data (S01, fitted at 1 m / 2 m):**

| Fit → board | combined | h / v | angle to the epipolar line | variation left vs predicted (h / v, °) |
|---|---|---|---|---|
| 1 → 2 m | 35.4° | −2.1 / +13.9 | 23° | 2.9 / 2.8 vs 0.27 / 0.32 |
| 1 → 3 m | 51.0° | −7.9 / +19.1 | 19° | 2.8 / 2.3 vs 0.31 / 0.34 |
| 2 → 1 m | 35.2° | −1.1 / −8.7 | 38° | 3.9 / 2.4 vs 0.32 / 0.34 |
| 2 → 3 m | 13.2° | −13.1 / −0.3 | 56° | 2.5 / 1.7 vs 0.08 / 0.11 |

- **Prediction 1 by sign and size order only:** fitted at 1 m the gaze lands below the farther targets, more at 3 m than at 2 m; fitted at 2 m it lands above the closer 1 m board, and the closer board's error is larger (35° vs 13°).
- **Prediction 2 cannot be confirmed on real data:** the vectors are 19–56° off the epipolar lines, and what varies over a board after taking out its mean is 2–4°, ten times the predicted 0.1–0.3°. The eye moving in the image between boards (F31) dominates, also in the horizontal direction (−13° at 2 → 3 m).
- Kappa across people waits for the five people (#43, decision 271).

## F34 — E3: the glint crop works as well as today's EllSeg crop; glints never show for the top row (#33)
*2026-12-04, `uv run experiment E3` on the 7 full S01 runs (decisions 276–283). Output: `figures/experiments/E3/2026-12-04_132625/`. Pooled (median per person, then over people); signed horizontal + right, vertical + below.*

| Crop | 1 m: combined / h / v | 2 m | 3 m | target frames dropped | failures (> 10°) |
|---|---|---|---|---|---|
| whole image | 45.4° / −4.8 / +1.6 | 18.7° / −6.0 / +0.3 | 28.8° / −6.1 / +6.8 | 23 / 6.5 / 2.6 % | 7–9 per board |
| EllSeg crop (today) | 4.34° / +1.1 / −2.6 | 4.58° / +0.5 / −2.6 | 4.27° / −0.2 / −1.9 | 0 % | 0 |
| glint crop | 4.56° / +1.0 / −1.9 | 4.72° / +0.7 / −2.5 | 4.62° / +0.1 / −1.7 | 0 % | 0 |

- **The glint crop is as good as today's crop, not better:** 0.15–0.35° more combined error, a slightly smaller upward lean (−1.7 to −2.5° vs −1.9 to −2.6°), no dropped frames or failures. It is easier to explain (the LEDs' reflection, not a first EllSeg pass) but brings no accuracy.
- **Where the crop came from (share of eye frames):** glint crop 48 % from the glints, 26 % around the last good pupil, 26 % the whole image (warm-ups, blinks and frames after a failed pupil; today's crop starts from the whole image as often, 26 %).
- **Glints are a rig constraint (decision 282):** found (full square or pair) on 82–100 % of the frames of every middle- and bottom-row target at every distance, and on **0 %** of the top-row targets: looking up, the LEDs' reflection leaves the cornea or is hidden by the upper lid. Full squares are rare (0–99 frames per target over 7 runs); mostly a pair shows.
- **The whole image** is far worse (19–45°, a quarter of the 1 m frames dropped): EllSeg's halved whole-image input loses the ~13 px pupil (F16), confirmed on all 7 runs.
- Labelled frames: inside the last iris the glints are found on all 7 good frames where they are visible (3 full, 4 pairs) and the glint crop contains the pupil; the earlier whole-image search found false clusters on the skin and lid (decision 283).

## F35 — PCCR (glint → pupil vector) copes with the eye moving: at the wrong distance ~5° instead of ~30°, and the parallax prediction shows on real data (#36)
*2026-12-04, `uv run experiment E7a-pccr | E7b-pccr | E7c-pccr | E7d-pccr` on the 7 full S01 runs (decisions 289, 297–304). Outputs: `figures/experiments/E7a-pccr/2026-12-05_001833/`, `E7b-pccr/2026-12-04_135233/`, `E7c-pccr/2026-12-04_133442/`, `E7d-pccr/2026-12-04_212308/`. Every result next to the pupil centre on exactly the same frames ("pupil"); combined / signed horizontal (+ right) / signed vertical (+ below), pooled.*

**Coverage (a rig constraint, decision 304).** The top row never has glints (F34), so PCCR fits and scores the middle and bottom rows only: at most 6 targets a board. Frames with a cluster per session: full squares 13–52 %, pairs resolved against a recent square 3–42 %, top-row defaults 0–78 % (decision 303, in the 4 runs where ≥ 85 % of resolvable horizontal pairs are the top row), dropped 5–28 %; targets kept per board 3–6 (6 in 4 of 7 runs at 2 and 3 m). Polynomials with more terms than targets cannot be fitted (7-term, Blignaut, the 7-term ellipse ones); the 6-term and ellipse + size fit but have no leave-one-out own error.

**Wrong distance (E7c, decision 302: the re-seating gap halved in both directions):**

| Polynomial | gap h: PCCR vs pupil | gap v | combined | closed? |
|---|---|---|---|---|
| linear | 0.55° vs 4.80° | 1.29° vs 9.50° | 4.9° vs 33.0° | yes |
| Cerrolaza & Villanueva | 0.73° vs 8.91° | 0.68° vs 6.22° | 4.8° vs 32.0° | yes |
| ellipse | 0.96° vs 5.79° | 0.78° vs 5.44° | 5.4° vs 30.9° | yes |
| Hennessey | 1.03° vs 11.91° | 1.83° vs 2.60° | 4.7° vs 27.9° | no (vertical) |
| 6-term | no own error | | 5.5° vs 39.9° | — |

- **PCCR closes the re-seating gap** for 3 of the 4 polynomials whose gap can be measured, and cuts the wrong-distance error from ~30° to ~5° for all of them. What is left is the parallax: fitted at 1 m the gaze lands below the farther boards as predicted, fitted at 2 m above the closer one, with the horizontal error near 0 (figure).

**Same board (E7a, middle and bottom rows; N = 5 of 6 is leave one out):** PCCR linear 1.19 / 0.73 / 0.50° at 1 / 2 / 3 m, Hennessey 0.88 / 0.95 / 0.53°, against the pupil on the same frames 2.21 / 1.54 / 1.48° (linear) and geometry with kappa from the same targets 4.10 / 3.99 / 3.57°; signed errors within ±0.4° throughout. On the targets it can see, PCCR is the most accurate method so far.

**Distance as an input, leave one board out (E7b; 6-term + depth, PCCR vs pupil):** 1 m out 6.9° / −4.7 / +2.6 vs 59.4° / −11.0 / +1.2; 2 m out 1.7° / +1.1 / +0.2 vs 14.2° / +8.6 / −1.1; 3 m out 2.6° / −1.5 / −0.3 vs 18.6° / −13.0 / −4.8; geometry 4.9 / 3.8 / 3.6°. With PCCR the distance terms work at 2 and 3 m (better than geometry); at 1 m (extrapolating 1/d) a −4.7° horizontal error stays.

**Mardanbegi & Hansen on real data (E7d, ellipse + size, fitted at 1 m):** the error vectors are 10–11° off the epipolar lines (pupil: 19–23°), and what varies over a board after taking out its mean is 0.7–0.9° (pupil: 2–3°) against a predicted 0.1–0.3°. Fitted at 2 m the 3 m board is still off the lines (62°). Closer to the prediction than the pupil centre, not yet within it.

- The 7-term and the asymmetric models (Cerrolaza, Blignaut) are not closed under shifting x and y, so they depend on where the image origin is, and subtracting the glints changes what they can fit; the linear, Hennessey, 6-term and ellipse ones are not (a test checks PCCR equals the pupil centre with fixed glints).

## F36 — E4: classic non-ML detectors find the pupil less often and lose 0.5–3.5°; EllSeg stays (#35)
*2026-12-05, `uv run experiment E4` on the 7 full S01 runs (decisions 291–296). Output: `figures/experiments/E4/2026-12-05_001945/`. Pooled; signed horizontal + right, vertical + below.*

| Detector | 1 m: combined / h / v | 2 m | 3 m | target frames dropped | failures (> 10°) per person |
|---|---|---|---|---|---|
| EllSeg (today's crop) | 4.34° / +1.1 / −2.6 | 4.58° / +0.5 / −2.6 | 4.27° / −0.2 / −1.9 | 0 % | 0 |
| Hough | 4.82° / +1.5 / −0.7 | 5.63° / +0.6 / −2.5 | 5.13° / +1.4 / −3.1 | 8–14 % | 2 per board |
| dark blob | 7.60° / +0.9 / −2.1 | 7.95° / +1.9 / −5.0 | 6.73° / +0.5 / −2.9 | 0 % | 2–3 per board |

- **On the 10 labelled frames both classic detectors are as precise as EllSeg** (within 0.6 px of the label), but over whole runs they find a pupil less often: Hough in 61 % of eye frames, the blob in 71 %, EllSeg in 93 %.
- **Hough comes closest:** 0.5–1.1° more than EllSeg, with 8–14 % of target frames dropped by the pupil checks and 2 targets above 10° per board.
- **The dark blob is worst** (2.5–3.4° more) and on one run (14:05) found no usable pupil at the calibration target, so that run could not be calibrated (counted as failed, decisions 156, 227).
- The single grey level and Hough's settings were tuned on 10 frames of one 20 Nov session (decision 292); lighting and pupil size change between runs, which is where a fixed threshold loses (EllSeg, trained on many eyes, does not).
- Only S01 so far: whether a dark iris hurts EllSeg or every detector waits for the five people (#43).

## F37 — pye3d's eyeball does not match the pupil it sees, also while fitting (#34)
*2026-12-05, #34's overlay on 14:05 and 13:35 (stills in `data/checks/34-eyeball-overlay-stills.png`, out of git) and a check over three runs (decisions 284–287, 305–306).*

- **What the researcher saw:** the blue cross (pye3d's eyeball centre) mostly beside or below the eye, the outline (pye3d's 10.39 mm sphere) far larger than the eye (14:05, eyeball 51–52 mm from the camera) or off to the side (13:35, 22–25 mm).
- **The drawing is pye3d's own geometry:** pye3d projects with f·x/z + the image centre and reads ellipses with the image's origin and y direction, the same as the overlay; our lens-centre and square-pixel adjustments cancel exactly.
- **The check:** pye3d's eyeball centre + 10.39 mm along its gaze, projected, should land on the pupil EllSeg found. Median miss: 14:05 79 px during the warm-up (still fitting), 73 / 56 / 22 px on the 1 / 2 / 3 m boards after fixing; 13:55 273 px, then 282–291 px; 13:35 296 px, then 448–462 px. With refraction off (Świrski's model) about the same (14:05 70 px, 13:35 543 px), so refraction is not the cause.
- **So pye3d's eyeball position is not trustworthy on our recordings**, even while it is fitting. The geometric pipeline still reaches 3–4° because kappa (fitted on top) absorbs much of it and, with the eyeball fixed, the gaze comes from the ellipse's shape. The eyeball's position feeds the parallax maths and the error-budget simulation: issue #45, before E9 (#37).

## F38 — Why pye3d's eyeball fails on our rig: not the distance, not our code; something in the real images (#45)
*2026-12-05, `uv run experiment PYE3D` (`figures/experiments/PYE3D/2026-12-05_094141/`) and the follow-up tests of decisions 313–326; research note `research/2026-12-05-pye3d-eyeball-problems.md`. Measure: pye3d's eyeball centre + 10.39 mm along its gaze, projected, against EllSeg's pupil (px), scored on the same warm-up frames for every variant (decision 318).*

- **Our use of pye3d is right:** on a perfect simulated session (refraction off, matching its missing cornea) the miss is 1.2 px and the eyeball 40.9 mm (true 40.8 mm).
- **The distance does not break pye3d:** S01's eye simulated 3–15 cm from the eye camera with realistic ellipse noise (SIZES): pye3d finds the eyeball within 0.1–0.7 mm and the miss is 0.8–4 px at every distance (model confidence 0.10 beyond 75 mm only because its range check stops there). The pupil alone is enough at our distance, as a geometric model should be.
- **Our rig is at ~8–10 cm** (the researcher: 5–10 cm): the real warm-up moves the pupil ~20 / 13 px, as the simulated eye does at ~10 cm (17 / 14 px), and the iris is ~100 px across.
- **On real images pye3d settles at ~32 mm** (its default start is 35 mm), where the ~18 px pupil would be ~0.7 mm across: its own range check fails on the 3D pupil size in 58–100 % of frames, so model confidence is 0.10 throughout. Fixed further away the model fits far better (median miss 123 → 30–45 px at 75–100 mm, pupil 1.6–2.7 mm with refraction off); its cornea correction breaks down beyond ~75 mm (trained for Pupil Labs' ~49 mm camera).
- **Ruled out:** focal length (× 0.8–1.2), our lens-centre and square-pixel adjustments, refraction on/off, the warm-up's gaze pattern (in simulation it barely matters; fitting on the first board's ±15° targets is not better), pye3d's starting eyeball (overwritten at once), the ellipse shape (EllSeg and Hough agree within 0.3 px, 0.015 axis ratio, 2.5°). Partly helping: fitting only on ellipses with axis ratio ≤ 0.8 (Pupil Labs' advice: 144 → 97 px), dropping the frames Hough drops (→ 79 px).
- **Open:** what in the real images pulls pye3d to ~32 mm: the cornea (it bends the pupil's image; the simulator has none), the lids covering the pupil when looking up, or EllSeg's ellipses being biased (not random). Testing it needs simulator v2 with a cornea (future work).
- **Consequence (decisions 325, 327):** pye3d's eyeball position is unreliable on this rig; the geometric gaze still reaches 3–4° because kappa, fitted on top, absorbs much of the error and the gaze comes from the ellipse's shape; PCCR (F35) is the image-only backup. No pipeline or rig change.

## F39 — E9: the detector matters for geometry, hardly for PCCR; the fixed eyeball stays best (#37)
*2026-12-05, `uv run experiment E9` on the 7 full S01 runs (decisions 328–331). Output: `figures/experiments/E9/2026-12-05_122458/` (figure redrawn from its results.csv for layout only). Each mapping calibrated once at 1 m; pooled combined error at 1 / 2 / 3 m, middle and bottom rows (PCCR's reach); signed errors in results.csv.*

| Image run | geometric, eyeball fixed | re-fitted | fresh per board | polynomial (pupil) | PCCR |
|---|---|---|---|---|---|
| whole image | 53 / 37 / 27 | 34 / 60 / 66 | 53 / 29 / 29 | 4.6 / 34 / 37 | 5.5 / 8.3 / 12.3 |
| EllSeg crop (today) | **4.2 / 4.6 / 4.0** | 4.0 / 11.8 / 5.0 | 4.2 / 9.1 / 8.9 | 1.7 / 34 / 42 | **1.4 / 4.8 / 7.5** |
| glint crop | 4.5 / 4.4 / 4.5 | 3.3 / 68.8 / 4.1 | 4.5 / 10.1 / 10.1 | 1.7 / 34 / 42 | 1.4 / 5.3 / 7.5 |
| Hough | 4.8 / 5.5 / 5.1 | 4.0 / 38 / 35 | 4.8 / 10.5 / 15.9 | 1.5 / 34 / 41 | 1.2 / 5.7 / 7.3 |
| dark blob | 8.4 / 9.6 / 7.1 | 40 / 56 / 43 | 8.4 / 22 / 19 | 1.8 / 34 / 36 | 1.5 / 4.9 / 8.0 |

- **The main interaction: the pupil detector and crop matter a lot for geometry and hardly for PCCR.** With geometry the dark blob doubles the error and the whole image fails (27–53°); with PCCR every detector gives 1.2–1.5° at 1 m and 4.8–5.7° at 2 m, and even the whole image stays at 5.5–12°. The glints carry the eye's position, so a worse pupil detector costs PCCR little.
- **PCCR against geometry:** better at 1 m (1.2–1.5° vs 4.2°), about even at 2 m, worse at 3 m (7.5° vs 4.0°, the parallax of a fit at 1 m). Geometry is the steadiest across distance; PCCR the most accurate near its calibration distance; but PCCR cannot see the top row (F34).
- **pye3d left free is worse than fixed:** re-fitted and fresh-per-board eyeballs fail on some boards (9–69°), consistent with pye3d's eyeball being unreliable on real images (F38); today's fixed eyeball (decision 150) stays the best geometric choice.
- **The pupil-centre polynomial** is best at 1 m (1.5–1.8°) and fails at 2–3 m (34–42°) with every detector: re-seating (F31) does not depend on the detector.
- **Ranking flips (> 0.3° each way):** 47 in the main table, 77 in all; the largest involve cells that fail anyway (the whole image, the re-fitted eyeball), so they reflect failures rather than trade-offs. The meaningful ones are the two above: the detector's rank changes between geometry and PCCR, and geometry's rank against PCCR changes with distance.
- Empty cells: the dark blob cannot calibrate 14:05 (F36); PCCR keeps too few 1 m targets with the whole image on 12:07 and the dark blob on 14:05.

## F40 — The quick check: the calibration recording is usable in all 7 pilot runs (#38)
*2026-12-05, `uv run quick-check --all` (decisions 332–336).*

- With today's pipeline (EllSeg on its crop) the calibration recording gives a usable kappa in **7 of 7** runs; the one unusable case so far is the dark-blob detector on 14:05 (E4, F36), which the quick check does not use. So it is not a setup flaw of the rig or protocol on the pilot data; `quick-check` reports it with why (tag frames, pupils found, drops) if it happens with the five people.
- Example (14:05): fine, one target left out (tag 17, its tag never seen), tags and usable pupils at 100 % elsewhere, one failure (tag 16, 13.5°).

## F41 — #46: no steady eyeball explains the real ellipses; an exact per-frame fit removes the upward lean (#46)
*2026-12-05–06, the researcher's idea: pye3d's model transformed so its pupil ellipse matches EllSeg's, judged by decision 339 against today's fixed eyeball and visually on 14:05 (videos and stills in data/checks/ and the session's `_pye3d-*` run folders; decisions 337–351). Combined error at 1 / 2 / 3 m, pooled over the 7 S01 runs.*

| Version | Ellipses matched to | Eyeball | Gaze | Failures |
|---|---|---|---|---|
| today: pye3d fixed | 70–300 px | 22–86 mm, pupil 0.2–1 mm | 4.34 / 4.58 / 4.27° (vertical −1.9…−2.6°) | 25 |
| move the eyeball only (pye3d free) | centres only | slides to 250 mm (depth unconstrained) | 6.4 / 12.1 / 4.0° | 81 |
| fit per board (from free / fixed) | — | 59–188 mm, pupil 1.4–3.8 mm | 10.8–39.4° | 136–153 |
| (a) one eyeball per session | 0.9–2.0 px | 36–203 mm, steady | 11.1 / 15.8 / 17.3° | 125 |
| **(p) exact per frame** | **0.000 px** | wanders 9–31 mm | **4.46 / 4.40 / 3.80°, vertical −0.1…+0.4°** | 68 |
| (a) with a slowly drifting eyeball | 0.6–2.7 px | wanders 3–17 mm | 17.9 / 18.4 / 50.9° | 136 |

- **On a perfect simulated eye every version works** (eyeball within 0–0.5 mm, also with realistic ellipse noise and ~1.7 mm of simulated head drift), so the method and code are right.
- **On real images no steady eyeball explains the ellipses:** one eyeball per session leaves 0.9–2 px of mismatch and breaks the gaze; matching every ellipse exactly needs an eyeball wandering 9–31 mm, which a head on a chin rest does not do.
- **The exact per-frame fit (p) is the best result:** it removes the upward lean the pipeline has had all along (signed vertical −1.9…−2.6° → −0.1…+0.4° on every board) and lowers the error at 2–3 m, but more than doubles the failures (decision 339 not met).
- **Why, as far as the data shows:** (1) the cornea: our fits project the pupil through a plain camera, but the real pupil is seen through the cornea, which magnifies and shifts it more as the eye turns; pye3d models that, our fits do not (the simulator has no cornea either, which is why it works there); (2) the researcher, from the videos: the fitted eyeball grows and shrinks with the pupil's size, which changes with refocusing between distances and with light (#41's calibration-moment lead, F28), and settles the longer a target is fixated. Follow-up issue: normalise the pupil with the iris before pye3d.
- Today's fixed pye3d stays the default; the cornea-aware fit is future work.

## F42 — #47 and #49: our own eye fit looks right but aims wrong; the cornea correction does not close the gap (#47, #49)
*2026-12-06. Our least-squares eye model (#46) with each frame's pupil size from EllSeg's iris (11.7 mm × pupil/iris width), the eyeball re-anchored per board and drifting slowly; then pye3d's cornea correction on its gaze (only the gaze turn, evaluated at 49 mm, the edge of its training; its size and eyeball corrections break beyond 60 mm). Decisions 354–366; 14:05 videos `_pye3d-fit-follow_iris-pupil` and `…_cornea`, stills in data/checks/.*

| Version | Gaze 1 / 2 / 3 m | Failures | Eyeball |
|---|---|---|---|
| today: pye3d fixed | 4.34 / 4.58 / 4.27° | 25 | 22–86 mm, too big on video |
| one eyeball, iris pupil | 6.46 / 26.85 / 30.77° | 109 | 73–98 mm, steady |
| exact per frame, iris pupil | 7.95 / 16.98 / 35.43° | 107 | 81–110 mm, shaky |
| drifting per board, iris pupil | 15.20 / 43.70 / 41.30° (h −4.2…−7.7, v −2.2…+4.3) | 140 | 90–115 mm, looks right |
| + pye3d's cornea correction | 15.29 / 51.31 / 47.70° (h −4.5…−8.4, v −3.7…+4.6) | 149 | unchanged |

- **In simulation the iris fixes a changing pupil:** a pupil swinging 2.4–6 mm makes a one-size fit's eyeball wander 7.4 mm (30 mm at the 90th percentile); with the iris setting each frame's size, 0.22 mm.
- **On real data the eyeball is now where the iris says** (90–115 mm vs the iris alone 87–101 mm), the ellipses match EllSeg's to about 1 px, and the researcher judges the drifting per-board version to look right on video (after re-anchoring per board removed a ~90° turn at 2–3 m).
- **But its gaze is 3–10× worse than today's pye3d**, and gets worse with distance. pye3d's cornea correction (about 2.5 / 5 / 8° for eyes turned 15 / 30 / 45° from the camera) makes it slightly worse, so the missing cornea is not the main cause, as far as the borrowed correction can show.
- **What looks right and what aims right are opposite** on our rig: the misplaced pye3d eyeball (about 32 mm) gives the best gaze. Kappa and the rig geometry have only ever been fitted with that eyeball; a right-placed eyeball may be exposing errors elsewhere (the rig measurements, how the gaze is carried to the scene camera, the targets). A cornea of our own (#49's option 2) is future work.

## F43 — Where the eye is hardly matters; our fit's gaze is what breaks (#50, Q319–Q320)
*2026-12-06, the 7 S01 runs; eyeball (pye3d's fixed ~32 mm, or our #47 fit's ~95 mm) crossed with gaze (pye3d's, or our fit's). Decisions 370, 374.*

| Eyeball | Gaze | 1 m | 2 m | 3 m | Failures |
|---|---|---|---|---|---|
| pye3d | pye3d (today) | 4.34° (h +1.14, v −2.63) | 4.58° (h +0.47, v −2.58) | 4.27° (h −0.22, v −1.94) | 25 |
| ours | pye3d | 4.67° (h +1.19, v −2.74) | 4.33° (h −0.08, v −1.71) | 4.29° (h −0.52, v −1.15) | 25 |
| pye3d | ours | 15.34° (h −3.99, v +2.70) | 43.45° (h −2.27, v −2.91) | 41.15° (h −7.69, v +2.96) | 139 |
| ours | ours | 15.20° (h −4.19, v +2.65) | 43.70° (h −2.29, v −2.19) | 41.30° (h −7.68, v +4.31) | 140 |

- **Moving the eyeball from pye3d's 32 mm to where the iris says (~95 mm) costs pye3d's gaze nothing:** 2 m slightly better, the upward lean at 2–3 m smaller, the same failures. The eye's position in the rig is not the problem.
- **Our fit's gaze fails with either eyeball.** It is read mostly from where the pupil sits relative to the eyeball's centre, only 10.4 mm apart, so 1 mm of sideways eyeball error turns the gaze ~5.5°. pye3d's gaze comes from the ellipse's shape, which does not depend on the eyeball.
- **Our eyeball moves too much for a chin rest** (Q320): per target a median 4.4–10.7 mm from its run's middle (largest 9–32 mm), and 6–32 mm between the 1 m and 3 m boards; that alone is 20–60° of gaze through the geometry above.
- **Our eyeball with pye3d's gaze is physically right and as accurate as today:** the candidate to carry forward.

## F44 — The tags, the boards and the rig are not the error source; the upward lean stays (#50, Q321–Q322)
*2026-12-06, the 7 S01 runs, on today's pye3d and the green version (our eyeball, pye3d's gaze; decision 376). Decisions 371–372, 377.*

- **The tag and board measurements are consistent:** neighbour spacing 269 / 425 / 535 mm on the 1 / 2 / 3 m boards with a run-to-run spread of 0.4 / 0.8 / 1.5 mm; boards 1.04 / 2.07 / 3.03 m from the scene camera. A ±2 % tag-size error moves either version ≤ 0.1° (signed ≤ 0.1° on both axes).
- **The rig sweep moves the error by tenths of a degree,** both versions alike: eye-camera tilt ±5° ≤ 0.35°, scene-camera tilt ±5° ≤ 0.2°, camera-to-camera offset ±10 mm on any axis ≤ 0.35°; no change helps every distance.
- **The upward lean at 1 m (vertical −2.6 to −2.9°) does not respond to any rig change.** Only the scene tilt (+5°) and the vertical offset (+10 mm) shrink it at 2–3 m (green 3 m: −1.15 → −0.83 / −0.79°). The lean comes from the calibration recording (F27/F28: kappa from any grid target removes it), not from the rig.

## F45 — Calibrating on a board target instead of the calibration recording removes the upward lean on both versions (#50, Q325)
*2026-12-06, the 7 S01 runs; kappa from the dedicated calibration recording (today), from the 1 m centre grid target (the same spot, ~25 s later), or progressively (from every target fixated so far, each target scored with the earlier ones only). The 1 m centre target is left out of the scoring everywhere, so today's 1 m reads 4.55° here, not 4.34°. Decision 380.*

| Version | Kappa from | 1 m | 2 m | 3 m | Failures |
|---|---|---|---|---|---|
| today | calibration recording | 4.55° (h +1.51, v −2.69) | 4.58° (h +0.47, v −2.58) | 4.27° (h −0.22, v −1.94) | 25 |
| today | 1 m centre grid target | 3.96° (h +0.93, v +0.60) | 3.88° (h −0.37, v +0.21) | 3.71° (h −0.42, v +0.04) | 26 |
| today | progressive | 4.31° (h +0.57, v −0.54) | 3.81° (h −0.72, v +0.10) | **3.15°** (h −0.76, v −0.21) | 31 |
| green | calibration recording | 5.03° (h +1.46, v −2.94) | 4.33° (h −0.08, v −1.71) | 4.29° (h −0.52, v −1.15) | 25 |
| green | 1 m centre grid target | 4.46° (h +1.00, v +0.67) | 4.11° (h −0.84, v +1.42) | 3.62° (h −0.62, v +1.23) | 26 |
| green | progressive | 4.68° (h +0.67, v −0.23) | **3.69°** (h −0.95, v +0.50) | **3.15°** (h −0.85, v +0.49) | 30 |

- **The upward lean is gone with either lever, on both versions** (vertical −1.2…−2.9° → −0.5…+1.4°): it came from the calibration recording, confirming F27/F28 on the green version.
- **Kappa from the 1 m centre grid target: 0.4–0.7° better at every distance**, the same failures (26 vs 25).
- **Progressive recalibration: the best at 2–3 m** (3.15° at 3 m on both versions, up to 1.1° better), but 5–6 more failures, from the early targets scored with few known.
- **The green version gains as much as today's:** the calibration lever and the eye model are independent.

## F46 — F45 does not generalise: on S02 the calibration recording is already best, and calibrating elsewhere adds failures (#50, Q327)
*2026-12-07, 12 sessions (S01 × 7, S02 × 5), today's version and the green one; kappa from the calibration recording, the 1 m centre grid target, or both combined; the 1 m centre target left out of the scoring. Decisions 385–386; S02 15:27 stills in data/checks/s02-1527.png.*

| Kappa from | S01: 1 / 2 / 3 m, failures | S02: 1 / 2 / 3 m, failures |
|---|---|---|
| calibration recording (today) | 4.55 / 4.58 / 4.27° (v −2.69 / −2.58 / −1.94), 25 | 4.23 / 3.44 / 3.79° (v −0.85 / −0.21 / +0.21), 38 |
| 1 m centre grid target | 3.96 / 3.88 / 3.71°, 26 | 3.96 / 3.93 / 4.31°, 44 |
| both combined | 4.35 / 4.22 / 3.98°, 25 | 4.03 / 3.41 / 3.67°, 52 |
| green, calibration recording | 5.03 / 4.33 / 4.29°, 25 | 4.35 / 3.20 / 3.69°, 39 |
| green, 1 m centre grid target | 4.46 / 4.11 / 3.62°, 26 | 4.03 / 3.80 / 4.80°, 45 |
| green, both combined | 4.96 / 3.98 / 4.00°, 26 | 4.03 / 3.52 / 4.22°, 53 |

- **The upward lean is S01's, not the method's:** S02 calibrated on the calibration recording has none (vertical −0.85…+0.21°).
- **On S02 both alternatives add failures** (+6 to +14): a single bad recording, like tag 13 in 15:27, pulls kappa off whether used alone or combined.
- **S02 15:27's failures are pye3d's gaze flipping** (tags 12, 13: pye3d's pupil jumps from above to below the eye, the gaze points 60–70° down-right; F17's flip in a new person, likely because S02's eye faces the camera more squarely, so the pupil looks rounder and its two possible tilts are harder to tell apart) **and the lid** (tag 15, looking down). Both versions flip alike (the green one uses pye3d's gaze).
- **Kappa stays on the calibration recording;** F45 is reported as an S01 result.

## F47 — pye3d on our eyeball (A2) fixes S02's flips and is the best on S02; on S01 better at 2–3 m but more failures (#52)
*2026-12-07, 12 sessions (S01 × 7, S02 × 5). pye3d's eyeball set to our green eyeball on every frame; pye3d computes the tilt, pupil and gaze itself, from the ellipse's shape (A) or the pupil's place (B); cornea by pye3d's own correction (1) or the gaze turn at 49 mm (2). Decisions 391–394.*

| Version | S01: 1 / 2 / 3 m | S01 failures | S02: 1 / 2 / 3 m | S02 failures |
|---|---|---|---|---|
| today | 4.34 / 4.58 / 4.27° (v −2.63 / −2.58 / −1.94) | 25 | 4.21 / 3.44 / 3.79° | 40 |
| green | 4.67 / 4.33 / 4.29° | 25 | 4.24 / 3.20 / 3.69° | 41 |
| A1 shape, pye3d cornea | 6.31 / 4.15 / 11.46° | 69 | 6.14 / 6.22 / 8.06° | 37 |
| **A2 shape, cornea at 49 mm** | 4.46 / **3.87 / 3.91°** (v −2.25 / −1.26 / −1.50) | 44 | **3.48 / 3.46 / 2.82°** (v −1.26 / +0.07 / +1.10) | **9** |
| B1 place, pye3d cornea | 15.30 / 62.98 / 57.97° | 141 | 6.31 / 11.82 / 20.40° | 96 |
| B2 place, cornea at 49 mm | 15.41 / 51.41 / 47.80° | 149 | 7.61 / 9.53 / 16.34° | 71 |

- **The simulated check passes both ways** (pye3d given the true eyeball reproduces the true gaze).
- **A2 fixes the flips:** S02 15:27's tags 12 / 13 go from 71.3 / 57.8° (today) to 4.5 / 3.5°; S02 16:02, failed everywhere, goes from 25 failures to 3. S02's failures 40 → 9, its error lower at every distance.
- **On S01, A2 is better at 2–3 m (−0.7 / −0.4°) but 19 more failures,** mostly in two runs (25 Nov 12:07: 6 → 18; 25 Nov 11:49: 0 → 5); decision 394's rule (fewer failures on both people) is not met on S01.
- **pye3d's own cornea correction on our ~95 mm eyeball is unusable** (A1), as F42 predicted; the 49 mm gaze turn works.
- **Reading the gaze from the pupil's place on the eyeball fails (B),** as our own fit did (F43): 1 mm of eyeball error turns the gaze ~5.5°.

## F48 — pye3d on our steady eyeball, the gaze chosen towards the boards: 2 and 5 failures instead of 25 and 40 (#52)
*2026-12-07, 12 sessions (S01 × 7, S02 × 5). A/B and 1/2 as in F47; our eyeball drifting per board or one per session (steady); the pupil's tilt by pye3d's test, towards the boards (the candidate closer to the scene camera's forward direction), or towards the boards then the previous frame's gaze. Decisions 396–397.*

| Version | S01: 1 / 2 / 3 m | S01 failures | S02: 1 / 2 / 3 m | S02 failures |
|---|---|---|---|---|
| today | 4.34 / 4.58 / 4.27° (v −2.63 / −2.58 / −1.94) | 25 | 4.21 / 3.44 / 3.79° (v −0.64 / −0.21 / +0.21) | 40 |
| green | 4.67 / 4.33 / 4.29° | 25 | 4.24 / 3.20 / 3.69° | 41 |
| A2 drift, pye3d's test | 4.46 / 3.87 / 3.91° | 44 | 3.48 / 3.46 / 2.82° | 9 |
| A2 drift, boards | 4.28 / 3.87 / 3.41° | 2 | 3.48 / 2.99 / 2.82° | 5 |
| A2 steady, pye3d's test | 3.98 / 3.34 / 3.36° | 22 | 3.43 / 3.01 / 2.95° | 8 |
| **A2 steady, boards** | **3.98 / 3.12 / 3.26°** (h +1.18 / +0.38 / −0.35, v −1.93 / −1.63 / −0.93) | **2** | **3.43 / 3.01 / 3.01°** (h −0.02 / −0.01 / −0.92, v −0.73 / −0.13 / +1.30) | **5** |
| A1 steady, boards | 3.93 / 3.19 / 3.14° | 2 | 4.62 / 3.29 / 3.14° | 9 |
| any, boards then previous | 50–83° | 145–161 | 3–13° | 44–78 |
| B (place), any cure | 5–63° | 122–149 | 6–36° | 71–124 |

- **Towards the boards removes nearly every failure** with pye3d on our eyeball: S01 44 → 2, S02 9 → 5 (drifting); 22 → 2 and 8 → 5 (steady). The flips were most of the failures.
- **The steady eyeball (one per session) is better than the drifting one** at every distance on S01 (−0.3 to −0.75°); on S02 about equal. Its tilt choice is right more often (22 vs 44 failures before the boards rule).
- **A2 steady with the boards rule meets decision 394 on both people:** fewer failures (25 → 2, 40 → 5) and every board better (S01 −0.36 / −1.46 / −1.01°, S02 −0.78 / −0.43 / −0.78°); the upward lean shrinks on S01 (−2.6 → −1.9 / −1.6 / −0.9°).
- **With the steady eyeball and the boards rule, pye3d's own cornea correction (A1) works too** (S01 as good as A2; S02 slightly worse, 9 failures).
- **Adding the previous-frame rule breaks everything** (50–83° on S01): once a frame picks wrong (a blink, a jump between targets within 0.2 s), it carries the wrong choice on; not investigated further.
- **Reading the gaze from the pupil's place (B) fails with any cure,** as in F43/F47.
- **The boards rule is prior knowledge of the task** (the person looks at the boards): legitimate here, a limitation for general use.

## F49 — The remaining ~3–3.5° is systematic: per-session offsets and a pattern by gaze direction; noise and the rig are small (#51)
*2026-12-08, `uv run experiment REMAIN` (packages/analysis/src/et_analysis/remaining.py; output `figures/experiments/REMAIN/2026-12-08_084122/`: results.csv, figure.png = the pattern per person, noise.png, about.md; method in research/2026-12-08-remaining-error.md), the final pipeline (decision 399) on 12 sessions (S01 × 7, 187 targets; S02 × 5, 135 targets). Decisions 400–407. Certainty: **shown** = measured on our data, **supported** = consistent with our data and the literature but not isolated, **open** = not tested.*

| Source | Size | Noise or systematic | Evidence | Certainty |
|---|---|---|---|---|
| Frame-to-frame wobble (EllSeg's ellipse, the eye's fixation movements) | ~2° per frame, but only **0.43° (S01) / 0.57° (S02)** left in a target's median | noise | this finding | shown |
| A per-session offset (kappa from one recording, the eyeball fitted per session) | board offsets vary ±1.27° h / ±0.83° v (S01), ±0.51° / ±1.04° (S02); kappa varies ±1.1–1.2° (S01), ±0.4–0.9° (S02) between sessions; our eyeball ±3–7 mm | systematic per session | this finding; F23 | shown |
| A pattern by gaze direction, repeating at the same grid position across boards and sessions | explains **22 % (S01) / 64 % (S02)** of what is left after the board offsets; S02: up to 4–4.5° vertically at the top-left and bottom corners (the vertical range stretched: above the target at the top, below it at the bottom) | systematic per person | this finding; F25 | shown |
| … of which shared by both people (the eye model's assumptions) | the two people's patterns correlate +0.64 | systematic, the model | this finding | supported |
| … of which per person (each eye differs: cornea, eyeball size, how squarely it faces the camera) | the pattern's strength differs ~3× (22 % vs 64 %) | systematic per person | this finding; F46 | supported |
| S01's upward lean | board offsets v −1.15° (S01), +0.38° (S02) | systematic, S01's calibration moment | F27, F45–F46 | shown |
| The rig measurements | ±5° tilt / ±10 mm offset move the error ≤ 0.3° on the new pipeline | — | this finding; F44 | shown |
| Tags and boards | ≤ 0.1° | — | F44 | shown |
| What is left at a grid position after the pattern (fixation accuracy, per-target detection bias) | 78 % (S01) / 36 % (S02) of the residual after the board offsets | unclear | — | open |

- **It is not noise:** the frame-to-frame wobble (~2°) shrinks to 0.4–0.6° in each target's median of 53–90 frames; the per-target error is 3.1–3.6°, so ~85 % is systematic.
- **Two systematic parts dominate:** an offset that is constant within a session and changes between sessions (kappa and the eyeball are each set once per session from short, noisy recordings), and a pattern that depends on where the person looks.
- **The pattern supports the researcher's hypothesis that our eye assumptions cause a per-person error that repeats by location:** its shape is shared by both people (r = +0.64: the model's fixed assumptions, such as the borrowed cornea correction and the fixed eyeball radius), its strength is personal (S02's is ~3× S01's, with a stretched vertical range, like F25's top row).
- **The rig is ruled out again** on the new pipeline (≤ 0.3°).

## F50 — Five people: the final pipeline is 2.9–3.3° pooled with 13 failures instead of 123; better or equal for everyone (#39)
*2026-12-10, `uv run experiment E1 --pipeline final|original` in the overnight run (decision 419; `figures/experiments/E1/2026-12-09_220930_final/` and `…/2026-12-09_222840_original/`), 25 sessions (S01–S05 × 5, 673 targets). Per person: the median of their sessions; pooled: the median over people, each once. Participants' marks in decision 416.*

| Person | Final: 1 / 2 / 3 m | Failures | Original: 1 / 2 / 3 m | Failures | Note |
|---|---|---|---|---|---|
| S01 | 4.14 / 3.34 / 3.36° (v −2.41 / −1.71 / −0.93) | 2 | 4.34 / 4.58 / 4.27° | 19 | the researcher; upward lean (F27) |
| S02 | 3.43 / 3.01 / 3.01° | 5 | 4.21 / 3.44 / 3.79° | 40 | contact lenses, long blinks |
| S03 | 2.75 / 2.94 / 2.91° (h +0.65 / +1.75 / +1.53) | 0 | 2.79 / 3.04 / 2.90° | 2 | |
| S04 | 3.26 / 3.11 / 2.76° (v −0.68 / +1.35 / +1.34) | 5 | 3.42 / 3.44 / 2.98° | 15 | dark iris |
| S05 | 2.34 / 1.83 / 2.48° | 1 | 3.97 / 7.70 / 6.68° | 47 | head moved between sessions 1–2 and 3–5 |
| **Pooled** | **3.26 / 3.01 / 2.91°** | **13** | 3.97 / 3.44 / 3.79° | 123 | |
| Pooled without dark iris | 3.09 / 2.98 / 2.96° | 8 | 4.09 / 4.01 / 4.03° | 108 | |

- **The final pipeline is better or equal for every person on every board** (−0.04 to −5.9°; S03 at 3 m equal, +0.01°), and **failures drop from 123 to 13 of 673 targets**; 12 of the 13 are at 1 m.
- **The original pipeline's failures are pye3d's gaze flips, and they are personal:** S05 47, S02 40, S03 2; whole sessions flip (S05 18:46: 62–69°; S02 16:02 and S04 13:58 at 2–3 m). The final pipeline removes them for everyone, so F48's fix holds on three new people.
- **The three new people are at or below S01 and S02:** 1.8–3.3°. S01 (the researcher) is the worst at 1 m on both pipelines, as before: their upward lean (v −2.4° at 1 m) is still the largest signed error.
- **The dark iris does not hurt:** S04 is at the pooled level (3.26 / 3.11 / 2.76°), and leaving S04 out changes the pool by ≤ 0.17°; S04 has 5 of the 13 failures (all at 1 m).
- **Contact lenses (S02) give no extra error beyond F48** (same sessions, same numbers).
- **S05's head move shows up as a vertical shift, not a larger error:** sessions 1–2 land below the targets (v +0.45 to +1.65°, one board −1.20°), sessions 3–5 above (v −0.25 to −2.04° on all nine boards; signed vertical is + below, decision 222); the error is 2.2–4.2° before and 1.6–2.7° after. Each session is calibrated on its own, so the move should be absorbed; that it shows as a sign change agrees with F49's per-session offset.
- **Each person has their own lean** (S01 up, S03 right, S04 below at 2–3 m, S05 per head position), so the pooled signed errors (≤ 0.74°) hide per-person offsets of up to 2.4°, as in F49.

## F51 — Every experiment on five people and both pipelines: the final pipeline helps every geometric result, the polynomials are unchanged, the classic detectors fail on whole people, and the simulation explains more (#43)
*2026-12-10, the overnight run (decision 419) plus `uv run experiment E1-both`, E4 per person (decision 425) and E10/E11/PYE3D with the simulator's eye moved to 83 mm (decision 428). Every number per experiment: `research/results-summary.md` (`uv run experiment-summary`, decisions 422, 424). 25 sessions, S01–S05; pooled = median per person, then over people.*

| | Original | Final |
|---|---|---|
| E1, pooled 1 / 2 / 3 m | 3.97 / 3.44 / 3.79°, 123 failures | 3.26 / 3.01 / 2.91°, 13 failures (F50) |
| E3, glint crop vs EllSeg crop | 4.05 / 3.60 / 3.67 vs 3.97 / 3.44 / 3.79° | 3.10 / 2.91 / 2.91 vs 3.26 / 3.01 / 2.91° |
| E5, fresh pye3d per board | 4.28 / 13.80 / 13.01° | 3.27 / 3.01 / 2.99° (the switch no longer matters) |
| E6, kappa on 26 targets vs the calibration recording | 3.88 / 3.39 / 2.99 vs 3.97 / 3.44 / 3.79° | 3.08 / 2.83 / 2.67 vs 3.26 / 3.01 / 2.91° |
| E8, fitted b (rig) and offset c | 141 mm (146), −0.60° | 137 mm (126), −0.65° |
| E11, share explained; k (simulated eye at 83 mm) | 95–106 %; 0.86–0.99 | 61–65 %; 1.58–1.68 |

- **The final pipeline improves every experiment that uses the geometric gaze**, and makes the eyeball switches (E2's fixed eyeball and lens centre, E5) irrelevant: it fits its own eyeball and no longer flips.
- **The polynomial and PCCR experiments (E7a–d, E7*-pccr) are identical on both pipelines**: they map the pupil or glint directly; only the parallax prediction moves with the eyeball's place. PCCR still closes the re-seating gap (wrong distance ~5° vs ~24° for the pupil, 11 of 11 polynomials).
- **The classic detectors fail on whole people (E4):** Hough and the dark blob calibrate none of S02's five sessions (contact lenses), the dark blob none of S05's, Hough 3 of 5. The dark iris (S04) is fine on all three (3.0–3.1°). Pooled E4 numbers flatter the classic detectors, because they pool only the people they worked for.
- **The glints reach the top row for some people (E3):** never for S01 and S03, 0–30 % for S05, but 35–91 % for S02 and 89–100 % for S04; on the middle and bottom rows a median of 95–100 % for four people, 39 % for S05. The top-row limit of F34 is personal, not only the rig.
- **The calibration moment's lean is S01's (E6, E8, CAL):** the pupil is larger during the calibration recording in 24 of 25 sessions for everyone, but only S01's kappa shifts much (−3.0° v; others −1.2 to +0.9°); offset c −2.6° for S01, −1.1 to +0.3° for the others. Pooled, the lean disappears (E11's real vertical lean at the 17.5–74.5th percentile).
- **The simulator's eye at 83 mm (decision 428) changes the error budget (E10):** the ellipse's axes noise now costs ~0.9° (was ~0.2° at 31 mm) next to the angle (0.9–1.2°) and kappa (0.8–0.9°); the eyeball's position ≤ 0.14°. With five people's sizes, the simulation explains 61–65 % (k ≈ 1.6), up from ~50 % (k ≈ 1.9) on S01's development sessions.
- **E11 on the original pipeline explains everything only because its sizes are large:** its kappa varies 2.8° between sessions (SIZES, flips included) against 0.8° on the final pipeline, so the simulated people come out as poor as the real ones.
- **The remaining pattern by gaze direction is partly shared (REMAIN):** 8 of 10 pairs correlate positively (up to +0.72); its share of what is left ranges 21–79 % by person; S05's pattern is the odd one out.
