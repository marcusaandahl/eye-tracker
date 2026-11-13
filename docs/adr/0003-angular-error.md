# 0003 — How gaze error is measured

**Status:** accepted, 2026-11-13 (grill Q13). Revisit if the 3D gaze-point error is added (DECISIONS 67).

## Context
Gaze error can be measured from different viewpoints, and the numbers differ, most of all when the depth is wrong (parallax). The parallax papers report the angle seen from the scene camera.

## Decision
Error is an angle in degrees (`et_core.error`):
- **Main metric: `error_at_scene_camera`.** The angle *seen from the scene camera* between the gaze point and the target. The gaze point is where the gaze ray from the eye reaches the plane z = depth in the scene-camera frame. The depth is either **assume 1 m** (the calibration depth) or **known depth** (the target's z from its tag) (DECISIONS 51).
- **Secondary: `error_at_eye`.** Stand at the eye and draw two lines: one along where the tracker says the eye is looking, one straight to the real target. The error is the angle between them. Both lines start at the eye, so no depth is needed and the wrong-depth error (parallax) can't appear. It measures only how well the eye's *direction* was recovered (pye3d + kappa). The gap between this and the main metric is then the part added by moving into the scene camera (parallax + rig error). This was in grill Q13, but only in one line, so it is spelled out here.
- **Null test (for now):** there is no scene camera, so it uses the angle between the true and estimated **optical** axis, plus the eyeball-centre error in mm. Once kappa is built (issue #4), a second null test with a known kappa must recover the **visual** axis; that is expected to supersede this point with a new ADR (noted on #4).
- Angles are computed as atan2(|a × b|, a · b), which stays accurate near 0°, unlike arccos.

## Consequences
- Worked example: with the eye 50 mm below the scene camera, a 0.5 m target viewed with "assume 1 m" gives 2.862° error (atan(50/1000)), and 0° at known depth. Tested in [`packages/core/tests/test_error.py`](../../packages/core/tests/test_error.py) (`test_assuming_1m_for_a_05m_target_gives_the_parallax_error`, `test_scene_camera_error_is_zero_at_the_known_depth`).
- The 3D gaze-point error (where the gaze lands, not just its direction) is not measured yet; it is parked (DECISIONS 67).
