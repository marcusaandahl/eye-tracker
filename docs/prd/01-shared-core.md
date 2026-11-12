# PRD 01 — Shared core

## Problem
Project A (measuring real error) and Project B (injecting error in simulation) need the same basic code:
- a shared way to describe a pupil ellipse, a camera and a gaze direction;
- a geometric eye model that turns pupil ellipses into a gaze direction;
- one way to measure how wrong a gaze direction is.

None of it exists yet. The geometric eye model we chose, **pye3d**, also has no ready-made install for this Mac.

There is a second problem. When the real tracker comes out, say, 4° wrong, we need to know whether that is a bug in our code or real physics. That needs a test where the right answer is known: the **null test**.

## Solution
One shared code package (`core`) that both projects use. It holds:
1. **Shared descriptions** of an ellipse, a camera and the rig.
2. **The geometric eye model:** pye3d, with refraction correction on or off. Off is the Świrski model; on is full pye3d.
3. **Error measurement:** the angle between an estimated and a true gaze direction.
4. **The null test:** draw a perfect pupil ellipse with maths (no camera, no noise), give it to pye3d, and check that the gaze comes back ≈ 0° wrong. Every step of the test is also shown as a figure.

## User stories
1. As the researcher, I can install everything with one command (`uv sync`) and run any part of the project from the repo root.
2. As the researcher, every part of the code (EllSeg, the simulator, pye3d) describes a pupil ellipse the same way: centre, the two axis lengths and the tilt angle. Converters handle each tool's own format.
3. As the researcher, I can store a camera's lens calibration and the rig's measurements in a file, and load them in code:
   - the **lens calibration**: the camera matrix `K` (focal length in pixels, and the pixel the lens centre hits) and the **distortion** values (how much the lens bows straight lines);
   - the **rig measurements**: where the scene camera sits relative to the eye camera, the measured b, and the eye-camera tilt.
4. As the researcher, I can give pye3d a stream of pupil ellipses and get, for every frame, the **eyeball centre** and the **direction the eye points**. Positions are in millimetres, measured from the eye camera's lens as (0, 0, 0). Refraction correction can be switched on or off.
5. As the researcher, I can measure the angle between an estimated and a true gaze direction, and summarise it per target and per distance.
6. As the researcher, I can run the null test and see ≈ 0° error with refraction off. I also get a figure of each step: the true eye → the ellipse it produces → what pye3d recovered → the error.

## Implementation decisions
- **Code layout:** one repository with several Python packages (a "`uv` workspace"), Python 3.13. This PRD creates the `core` package. `real`, `sim` and `analysis` come in later PRDs. `tools/` stays for quick utilities like `camview`.
- **Installing pye3d:** build it from its source code on Python 3.13, using two libraries from Homebrew (Eigen and OpenCV). If that hasn't worked within half a day, move the whole project to Python 3.11. The outcome is written up as an ADR.
- **Things pye3d does not handle, which we handle around it:**
  - **Lens distortion.** pye3d's camera is only a focal length and an image size. So images are corrected for distortion (OpenCV) before EllSeg sees them, always.
  - **Lens centre.** pye3d assumes the lens centre hits the middle pixel of the image. On real cameras it is usually a few pixels off. We correct for this by default, with an on/off switch so its effect can be measured.
  - **Warm-up.** pye3d finds the eyeball centre by combining ellipses from many different gaze directions, and waits about 5 seconds before trusting its estimate (from pye3d's code). So every recording, real or simulated, starts with some looking around.
- **Coordinate systems:** every position is in millimetres, either from the eye camera (as pye3d uses it) or from the scene camera. The rig measurements convert between the two. Axis directions are written down in an ADR.
- **How error is measured:** by default, the angle *seen from the scene camera* between where we think the person looked and where the target really is. This is how the parallax papers report it. The angle seen from the eye is also computed for comparison. Written down in an ADR.
- **The null test:** choose an eyeball position, the pupil centre 10.39 mm from the eyeball centre (pye3d's fixed value; it equals √(12² − 6²), apparently a 12 mm eyeball with the pupil inset — check in issue #1) and a set of gaze directions. Compute exactly what pupil ellipse a perfect camera would see for each. Give those ellipses to pye3d with refraction off.
  - **Pass:** gaze error and eyeball-centre error are tiny. The starting threshold is 0.1°, adjusted after the first run and written down.
  - **If pye3d adds a small error even here** (for example from its internal smoothing), that error is reported, not hidden. It becomes the lowest possible error in the error budget.

## Testing
- The ellipse converters give back the same ellipse after converting there and back.
- The error functions are checked against angles worked out by hand.
- The null test is itself an automatic test and runs in seconds.

## Out of scope
- The full simulator (PRD 04).
- Corneal refraction inside the simulation.
- Any real data.
