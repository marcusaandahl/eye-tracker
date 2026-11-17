# 0002 — Coordinate systems

**Status:** accepted, 2026-11-13 (grill Q12)

## Context
pye3d returns positions in mm with the eye camera's lens at (0, 0, 0), using OpenCV's axes. The scene camera sees the targets. The rig measurements link the two. Each axis direction and sign has to be fixed once, or errors appear that look like physics.

## Decision
- **Camera frames:** each camera has its own frame. The origin is at the lens, **x points right in the image, y points down in the image, and z points out of the lens** into the scene. Units are mm. This matches OpenCV and pye3d, so pye3d's output needs no conversion.
- **Image pixels:** origin at the top-left, with x right and y down. A pupil is an `Ellipse` (`et_core.ellipse`): centre, full major and minor axis lengths, and the **direction of the major axis** in degrees from +x towards +y, in [0, 180). OpenCV and pye3d instead give the minor axis first, with the angle of that axis; the converters handle this.
- **Gaze direction:** a unit vector along the optical axis, pointing **out of the eye**. Kappa (PRD 03) turns it into the visual axis.
- **Rig file (`et_core.rig`; DECISIONS 93, replacing the lens-tip-to-lens-tip measurement of DECISIONS 70).** The default rig, `calibration/rig.json`, is the template: it is checked or updated before each recording and copied into the session as its `rig.json` (DECISIONS 96). Each file starts with a `_conventions` block that repeats the definitions below, and has a free-text `notes` field for anything provisional.
  - `scene_pivot_from_eye_pivot_mm` (x, y, z): calipers from the **middle of the eye camera's tilt axis to the middle of the scene camera's tilt axis**, in the **level rig frame**: x = the subject's right, y = down, z = forward towards the targets. The tilt axes don't move when a camera is tilted, so this is a fixed, easy measurement (lens tips move with every tilt, and the eye camera's own axes aren't level).
  - `eye_pivot_to_lens_tip_mm`, `scene_pivot_to_lens_tip_mm` (x, y, z): **known from the mount design**: each camera's tilt axis to its lens tip, in that camera's own axes (x right, y down, z out of the lens, as in its image). Kept in the default rig file, so typed in once. Rig v1 (2026-11-17): 45.75 mm from each tilt axis to the **end of the lens holder**, straight along the viewing direction, i.e. (0, 0, 45.75); the holder-end-to-lens distance (focus-dependent, a few mm) is still to be measured and added.
  - `eye_camera_tilt_deg`, `scene_camera_tilt_deg`: phone inclinometer along each camera's viewing direction, the angle **above the horizontal, up = positive**. Rig v1: eye camera ≈ +40°, scene camera 0 to −10° (DECISIONS 63). The recorder warns if the eye camera is tilted up less than the scene camera (likely swapped).
  - From these, each lens tip's position in the rig frame is computed, never measured: **lens tip = pivot + R(tilt) · offset**. The pivots are fixed points (tilt-independent); each `*_pivot_to_lens_tip_mm` offset is fixed in the camera's own axes and does **not** include the tilt; R(tilt) (with the eye camera's 180° turn to face the subject) rotates it into the level rig frame. Changing a tilt therefore only changes the inclinometer value, not the measured offsets. **Caveat:** pye3d and OpenCV put the camera origin at the *optical centre*, a few mm behind the lens tip and not visible; that remaining offset is part of the "camera is not quite where you think" row (DECISIONS 52).
  - **No b in the file.** b (eye → scene camera) follows from pye3d's eyeball centre and the camera positions, so it is computed, not measured (DECISIONS 70).
  - Old rig files (lens tip to lens tip) are refused with a clear message; their sessions still load and play, but need the rig re-entered before processing.
- **Eye camera → scene camera:** sideways turn (yaw) and roll are taken as 0, because they aren't measured. The two cameras face opposite ways, so the rotation is a 180° turn about the vertical, combined with the two tilts. The translation comes from the pivots and pivot-to-lens offsets above. It is built in issue #4, where it is first used; any error in it belongs to the "camera is not quite where you think" row.
- **Synthetic eye (`et_core.synthetic.gaze_direction`):** yaw and pitch are measured from looking straight ahead, which in rig v1 is 40° away from looking into the eye camera. Positive pitch looks up; positive yaw looks towards the image's +x.

## Consequences
- pye3d and OpenCV output is used as is.
- Leaving yaw and roll unmeasured adds error that the error budget has to carry.
