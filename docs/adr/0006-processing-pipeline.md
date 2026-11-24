# 0006 — Processing a session

**Status:** accepted, 2026-11-17 (grill Q42–Q49; DECISIONS 98–106)

## Context
A recording is two videos plus labels (ADR 0005). It has to become an error per target, reproducibly, with the switches the error budget needs (refraction, lens centre, square pixels, undistortion) and with a way to test everything that isn't image processing.

## Decision
- **Stages that save their output** in `<session>/processed/`:
  1. **Image stages** (`et_real.image_stages`, slow, once per undistortion setting): undistort (on the fly, same K) → EllSeg on eye frames (since DECISIONS 143–145: on a 320×240 crop that follows the eye, fed at full resolution; the whole image only for the first frame and after a pupil fails a check; findings F16) → `images_undistort-<on|off>/ellipses.csv` with the iris ellipse and the check measures; undistort → AprilTag detection (AprilTag corner refinement, findings F9) → `tags.csv`.
  2. **Gaze stage** (`et_core.gaze`, shared by real and simulated sessions; run by `et_real.process`, ~30 s): EllSeg frames with confidence < 0.8, not darker than the ring around them, or more than half the iris's width dropped (counted per reason; each check switchable), the rest to pye3d with confidence 1.0 (findings F8) → eyeball centre + optical axis per frame → rig frame (`RigGeometry`, ADR 0002) → kappa as Fick angles in the rig frame, fitted on the calibration target after 0.5 s → line of sight → scene-camera frame → gaze points at known depth and at 1 m → errors (ADR 0003). Target positions: median tag position over each step, measured tag sizes. Per target: median after 0.5 s.
  Since DECISIONS 150 (ADR 0008) the eyeball is fixed after the first warm-up and the gaze comes from the ellipse shape.
  2b. **Split for the knobs** (issue #10, DECISIONS 123): `track_eye` (pye3d + target positions, slow, once) and `evaluate` (kappa onwards, ~350 ms, in memory, writes nothing). `process_gaze` = both + saving. Knobs (errors put in on purpose after pye3d) are a field of `GazeSettings` and add `_knob-...` to the run folder name.
  3. **Video**: `gaze.mp4`, eye (with the pupil ellipse) | scene (yellow target, green known-depth dot, red 1 m dot), time-matched.
- **Run folder** `processed/<model>_lenscentre-<on|off>_undistort-<on|off>[_squarepx-off]/`: `gaze.csv` (per frame), `results.csv` (per target, with frame, drop and tag counts), `kappa.json`, `settings.json`, `gaze.mp4`.
- **pye3d's camera assumptions are met by mapping each ellipse exactly** (affine): lens centre to the middle pixel (DECISIONS 37), square pixels (DECISIONS 106).
- **Synthetic sessions** (`et_real.synthetic_session`) write the image stages' outputs directly, so the gaze stage is tested end to end without images (DECISIONS 9).

## Consequences
- Command: `uv run process-session <session> [--no-refraction] [--no-lens-centre] [--no-square-pixels] [--no-undistort] [--min-confidence 0.8] [--redo-images] [--no-video] [--knob eyeball=X,Y,Z] [--knob kappa=H,V] [--knob scenecam=X,Y,Z] [--knob scenetilt=DEG] [--knob-after-kappa]`.
- On perfect synthetic data the gaze stage is exact (≤ 0.0002°, findings F11); real-data error comes from images, measurements and the eye.
- Pupil detection quality is not checked beyond confidence; the first real run shows EllSeg sometimes fits the wrong blob with high confidence (findings F12). Addressed in #14 (findings F16): the crop fixed most of it; two checks remain as a safety net. Runs with the crop off get `_crop-off` in their folder names.
