# Supervisor meeting — Fri 13 Nov 2026, 11:00

## Status
- Rig v1 built: chin rest, eye camera ~5 cm below the eye tilted ~40° up, second IR camera as scene camera above it.
- PRDs 01–04 written and approved (shared core, rig & recording, real pipeline, simulator v1).
- EllSeg runs live on the IR camera; good close-up, poor at a distance.
- AprilTags decode with the IR scene camera up to ~1 m.
- _Fill in before 11:00:_ lens calibration result (reprojection error), solo 1 m recording, first error number.

## Questions
1. **Scene camera:** tags get shaky beyond ~1 m on the IR camera. If the re-test at 2–3 m fails, can we get a webcam for the scene camera?
2. **Rig v1 deviations:** eye-camera tilt ended at ~40° (not 30°) and ~5 cm (not 3 cm); scene camera may tilt down ≤10°. Acceptable for now, fix in v2?
3. **Depth:** "assume the calibration depth (1 m)" is the main line, known depth from tags is the best case. Agree?
4. **Rig-measurement precision** (b, eye-to-camera distance) is parked until the plan is done. Agree?

## Notes
- Supervisor recommended that the error of finding K and not having it is part of the error, and should be taken into account in the budget.
- Supervisor recommended doing nonlinear distances from 0.5m to 2-3m. He expects the distance error to flatten at 2m+. Let's do 1m as baseline, then 0.5, 0.75, 1.5, 2, 2.5, 3 m.
- Supervisor is busy friday next week. The week after will have a meeting. Findings can be sent to him as they are ready. I need to send him an email about when he can meet.
