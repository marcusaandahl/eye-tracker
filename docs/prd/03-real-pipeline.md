# PRD 03 — Real pipeline A–Z

## Problem
A recording from PRD 02 is just two videos and some labels. Nothing yet turns it into "how wrong was the tracker, for each target".

Both projects need that number:
- **Project A** needs the real error of the tracker, split by step.
- **Project B** needs the real error's *shape*: how it changes with distance and with where in the grid the target is. The simulation has to reproduce that shape.

## Solution
A program that processes one recorded session, step by step, after the recording is done:

1. **Correct the lens distortion** in every eye-camera frame.
2. **Find the pupil** with EllSeg.
3. **Find the eyeball and the direction it points** with pye3d.
4. **Measure kappa** from the calibration target, and turn "where the eyeball points" into "where the person looks".
5. **Move into the scene camera's view**, using the rig measurements.
6. **Find each target** from its AprilTag in the scene-camera video.
7. **Place the gaze point** at a depth, in two ways (below).
8. **Measure the error** for each target.
9. **Make the figures:** error vs distance, and error by grid position.

**Two ways of choosing the depth** come out of the same recording at no extra cost:
- **Known depth:** the gaze point is placed at the target's real distance, read from its tag. This is the best case.
- **Assume the calibration depth:** every gaze point is placed at 1 m, the distance of the calibration target. This is the simple approach that suffers from parallax: right at 1 m, wrong elsewhere. It is the baseline the other approach is compared against.

## Words used here
- **Optical axis:** the direction the eyeball points, through the centre of the pupil. This is what pye3d gives.
- **Visual axis / line of sight:** the direction the person actually looks. It differs from the optical axis by about 5°, because the sharpest spot on the retina sits slightly off-centre.
- **Kappa:** that difference, personal and fixed for each person. Measured once with the calibration target.
- **Parallax:** the eye and the scene camera are b apart, so they see the same target from slightly different directions. If the depth is wrong, the gaze lands on the wrong spot in the scene camera's view.

## User stories
1. As the researcher, I can run one command on a session folder and get a results table: for each frame and each target, the estimated gaze, the true target position, and the error in degrees.
2. As the researcher, EllSeg runs on lens-corrected eye frames, shrunk to the size it was trained on, and its ellipse is scaled back to full resolution. Frames where EllSeg is unsure of the pupil are dropped and counted.
3. As the researcher, I can run the same recording with refraction correction off (Świrski) and on (pye3d), and with the lens-centre correction on and off (PRD 01).
4. As the researcher, kappa is measured from the calibration target and applied to every other target.
5. As the researcher, each target's position comes from its AprilTag in the scene-camera video.
6. As the researcher, I get a figure of error vs distance, one line per depth method (and per refraction setting), with the spread across the 9 targets at each distance.
7. As the researcher, I get the error split by grid position (centre vs edges and corners), so the refraction pattern shows.
8. As the researcher, I can process the solo trial session (1 m board only), which gives the error at one distance.
9. As the researcher, I get a copy of the scene-camera video with the gaze drawn as a coloured dot on every frame that has a gaze point, so I can see the error, not just read it.

## Implementation decisions
- **Package:** `packages/real`. The EllSeg code moves here from `tools/ellseg` (with EllSeg's MIT licence).
- **Lens correction:** each eye frame is corrected with the eye camera's lens calibration before EllSeg (always on, PRD 01).
- **Unsure frames:** EllSeg reports a pupil confidence. Frames below a threshold are dropped. The threshold is chosen after looking at the first recording and written down.
- **Warm-up:** the warm-up part of the recording is fed to pye3d first, so it has found the eyeball before the targets start.
- **Per target:** the first ~0.5 s after pressing space is dropped (the eye is still settling). The median over the rest is that target's result.
- **Kappa:** one fixed rotation from optical axis to visual axis, measured on the calibration target and saved with the results.
- **Eye camera → scene camera:** from the rig measurements written down for the session (PRD 02). Their error is part of the "camera is not quite where you think" row, not corrected here.
- **Error:** the angle seen from the scene camera between the estimated gaze point and the true target (PRD 01). The angle seen from the eye is computed too.
- **Figures:** saved to `figures/`, with the session name in the filename.
- **Gaze video:** the scene-camera video with a gaze dot on every frame that has one. Saved next to the results. Not the live view during recording (PRD 05).

## Testing
- **Synthetic session:** the null-test generator from PRD 01 writes a session folder in the recording format. Processing it with known depth must give ≈ 0°.
- **Parallax check:** the "assume 1 m" baseline's error must grow towards 0.5 m and shrink towards 3 m, as `error ≈ b × (1/d − 1/1 m)` predicts. If it doesn't, something in the geometry is wrong.

## Out of scope
- Other pupil detectors (Hough) and other depth methods. Those come in later PRDs, one at a time.
- The live gaze view (PRD 05).
- More than one subject (later, same pipeline).
- The EllSeg error model from OpenEDS (later PRD).

## Open questions
- If pye3d needs more varied gaze than the warm-up and the 9 targets give, the warm-up gets longer (PRD 02).
