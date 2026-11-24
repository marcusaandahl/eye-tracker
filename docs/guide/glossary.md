# Glossary

| Term | Meaning |
|---|---|
| **AprilTag** | a printed black-and-white square code; the scene camera finds it and knows its ID, corners and (from its size) distance. The targets are tag36h11 tags with a dot in the middle |
| **assume 1 m** | putting the gaze point at 1 m, the calibration distance, instead of the target's real depth |
| **b** | the distance from the eye to the scene camera, across the line of sight; it sets the size of the parallax error |
| **board** | a 3×3 grid of targets at one distance (1, 2 or 3 m); tag IDs 9–17, 18–26, 27–35 |
| **calibration target** | the centre of the 1 m board (tag 13), looked at first; kappa is fitted on it |
| **chin rest** | keeps the head still, so the eye barely moves relative to the cameras |
| **crop** | the 320×240 piece of the eye image around the eye that EllSeg sees |
| **distortion** | how a lens bows straight lines; removed by **undistortion** |
| **EllSeg** | a neural network that finds the pupil and iris in an eye image and fits ellipses to them |
| **error (at the scene camera)** | the angle, seen from the scene camera, between the gaze point and the target |
| **error budget** | how much of the total error each cause contributes (Project A's goal) |
| **eyeball centre** | where pye3d thinks the centre of the eyeball is, in mm |
| **fixed eyeball** | the default since 20 Nov: pye3d's eyeball stops moving after the first warm-up |
| **frame** (image) | one picture from a camera; the eye camera gives ~30 a second, the scene camera ~15 |
| **frame** (coordinates) | a set of x, y, z axes: eye camera, rig or scene camera (page 2) |
| **gaze point** | where the line of sight reaches a chosen depth |
| **K** | a camera's lens numbers: focal length in pixels (fx, fy) and the lens centre (cx, cy) |
| **kappa (κ)** | the personal angle between the optical axis and the visual axis, a few degrees |
| **knob** | an error put in on purpose (eyeball offset, kappa error, scene camera offset or tilt) |
| **known depth** | the target's real distance, measured from its tag |
| **lens centre correction** | pye3d assumes the lens centre is the middle pixel; this shifts each ellipse so it is |
| **line of sight / visual axis** | where the person actually looks |
| **null test** | a perfect simulated session must come out at ~0°: proves the pipeline adds no error of its own |
| **optical axis** | the eyeball's own axis, through the pupil centre; what pye3d gives |
| **parallax** | the error from the wrong depth: the gaze point is on the right line but the scene camera sees it from the side |
| **pye3d** | the open-source 3D eye model (Pupil Labs) that turns pupil ellipses into an eyeball and a direction |
| **refraction** | the cornea bends light, so the pupil looks bigger and shifted; pye3d corrects for it (off = the Świrski model) |
| **rig** | the frame holding both cameras; measured in `calibration/rig.json` |
| **scene camera** | the webcam that films what the eye looks at |
| **segment** | one recorded step: which target, from when to when |
| **session / run** | one recording, in one folder under `data/sessions/` |
| **settle** | the first 0.5 s of each target are skipped: the eye is still moving there |
| **square pixel correction** | pye3d assumes one focal length; this stretches each ellipse by fx/fy |
| **Świrski model** | the eye model pye3d builds on, without the cornea (`--no-refraction`) |
| **warm-up** | 10 s of looking at the board's corners, so pye3d can find the eyeball |
