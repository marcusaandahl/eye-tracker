# 0004 — Lens calibration method

**Status:** accepted, 2026-11-13 (grill Q20–Q25; DECISIONS 75–79)

## Context
Every later step turns pixels into directions through each camera's `K` and distortion. pye3d can't model distortion and ignores the lens centre (ADR 0002; the null test, findings F1–F2), so the calibration has to be good and its quality visible. The eye camera only sees sharply at ~5 cm, which needs a tiny board.

## Decision
- **Model:** OpenCV's standard pinhole model with 5 distortion values (k1, k2, p1, p2, k3), fitted with `calibrateCamera` (Zhang 2000). Not the fisheye model, unless the reprojection error comes out poor.
- **Resolution:** calibrate at full resolution, the one we record at (DECISIONS 48). `K` only applies at the resolution it was made at; the file stores it.
- **Corners:** `cv2.findChessboardCornersSB` (sub-pixel), whole board only. OpenCV may number the corners from either end, so corner 0 is always the end nearest the image's top-left. For `K` this makes no difference (reversed numbering is the board turned 180° in its own plane), but comparing views needs one order. On a drawn test board, corners land within 0.07 px of the truth.
- **Which frames are kept** (`is_new_view`): a frame counts only if, against every kept view, the board moved more than 10% of the image width, changed apparent size by more than 15%, or tilted by more than 10°. The tilt uses a rough guessed lens (f = image width), which is enough to tell whether it tilted. Blurry frames are skipped: board sharpness under half the median of kept views. 20 views.
- **Self-check:** calibrate on all views and on each half (in the order grabbed); print the largest gap in fx, fy, cx, cy between the halves.
- **Guided views (added after findings F6, DECISIONS 81):** the overlay shows the board's tilt (which edge points away, ±5° from a guessed lens) and a checklist: ≥ 3 views with each edge ≥ 30° away, and a board corner in each of the image's four corner cells (outer 1/8 × 1/6). Grabbing continues past 20 views until the checklist is done; Enter warns first.
- **Verdict:** PASS if the halves differ by < 2 % of fx and the reprojection error is < 0.5 px. Only a PASS is written to `calibration/`; a FAIL is saved next to its frames.
- **Resolution check:** the script tries sizes from largest to smallest and keeps the first one the camera really delivers (an unsupported request can silently fall back to 640×480).
- **Boards:** A4, 9×6 inner corners, 25 mm squares for the scene camera; 2, 3 or 4 mm squares for the eye camera. The square size passed to the script is the one *measured* on the print. It does not affect `K` at all, only distances, so printing errors don't spoil the lens calibration.

## Consequences
- Command: `uv run calibrate-lens --name eye_camera|scene_camera --square-mm S` (camera 0 = eye, 1 = scene, DECISIONS 80); results in `calibration/<name>.json` (in git), frames in `data/calibration/<name>/<date>/` (not in git), re-runnable with `--from-frames`.
- Tested on synthetic data: a known lens is recovered within 0.5 px from exact corners. On 20 drawn photos (no distortion), the result is within 0.3 px with 0.03 px reprojection error, and the halves agree within 0.64 px. The live camera loop is untested until it runs on the rig.
- k1, k2 and k3 trade off against each other: on the drawn photos (true distortion 0), k3 came out at −0.07. Compare calibrations by `K` and reprojection error, not by individual distortion values.
