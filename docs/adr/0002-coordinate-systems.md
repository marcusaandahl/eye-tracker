# 0002 — Coordinate systems

**Status:** accepted, 2026-11-13 (grill Q12)

## Context
pye3d returns positions in mm with the eye camera's lens at (0, 0, 0), using OpenCV's axes. The scene camera sees the targets. The rig measurements link the two. Each axis direction and sign has to be fixed once, or errors appear that look like physics.

## Decision
- **Camera frames:** each camera has its own frame. The origin is at the lens, **x points right in the image, y points down in the image, and z points out of the lens** into the scene. Units are mm. This matches OpenCV and pye3d, so pye3d's output needs no conversion.
- **Image pixels:** origin at the top-left, with x right and y down. A pupil is an `Ellipse` (`et_core.ellipse`): centre, full major and minor axis lengths, and the **direction of the major axis** in degrees from +x towards +y, in [0, 180). OpenCV and pye3d instead give the minor axis first, with the angle of that axis; the converters handle this.
- **Gaze direction:** a unit vector along the optical axis, pointing **out of the eye**. Kappa (PRD 03) turns it into the visual axis.
- **Rig file (`et_core.rig`, one `rig.json` per session).** Each saved file starts with a `_conventions` block that repeats the definitions below.
  - `scene_camera_position_mm` (x, y, z): measured with calipers **from the tip (front glass) of the eye camera's lens to the tip of the scene camera's lens**, along the eye camera's axes. x is to the right in the eye camera's image, y is down in its image, and z is straight out of its lens. Each value is the distance between the two tips along that axis, signed. Values come from the mount design and are checked with calipers each session (DECISIONS 29). Because the eye camera is tilted, its axes are not level, which makes this awkward to measure by hand (issue for an easier way: see DECISIONS 70).
  - **Caveat:** pye3d and OpenCV put the camera origin at the *optical centre*, which sits a few mm behind the lens tip and isn't visible from outside. The cameras face opposite ways, so measuring tip to tip misses the sum of both cameras' tip-to-centre depths, along roughly the viewing direction. That error is part of the "camera is not quite where you think" row. It is accepted for now (DECISIONS 52).
  - **No b in the file.** b (eye → scene camera) follows from pye3d's eyeball centre (eye-camera frame) and `scene_camera_position_mm`, so it is computed, not measured (DECISIONS 70).
  - `eye_camera_tilt_deg`, `scene_camera_tilt_deg`: phone inclinometer held along each camera's viewing direction, read as the angle **above the horizontal, up = positive**. Rig v1: eye camera ≈ +40°, scene camera 0 to −10° (DECISIONS 63).
- **Eye camera → scene camera:** sideways turn (yaw) and roll are taken as 0, because they aren't measured. The two cameras face opposite ways, so the rotation is a 180° turn about the vertical, combined with the two tilts. The translation comes from `scene_camera_position_mm`. It is built in issue #4, where it is first used; any error in it belongs to the "camera is not quite where you think" row.
- **Synthetic eye (`et_core.synthetic.gaze_direction`):** yaw and pitch are measured from looking straight ahead, which in rig v1 is 40° away from looking into the eye camera. Positive pitch looks up; positive yaw looks towards the image's +x.

## Consequences
- pye3d and OpenCV output is used as is.
- Leaving yaw and roll unmeasured adds error that the error budget has to carry.
