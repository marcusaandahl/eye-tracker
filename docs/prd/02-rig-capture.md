# PRD 02 — Rig, calibration & recording

## Problem
To measure real gaze error, we need recordings where we know, at every moment, what the person was really looking at and where that thing was. The recordings should be made once, carefully, and be reusable as the processing code improves (PRD 03).

That needs four things that don't exist yet:
- a **rig** that holds the head and both cameras still, with known measurements;
- a **lens calibration** for each camera, so pixels can be turned into real directions;
- **targets** whose identity and position the scene camera can read by itself;
- a **recording script** that saves everything, labelled.

## Solution
1. **The rig:** a chin rest and a rigid frame holding both IR cameras (see the [rig diagram](https://claude.ai/artifact/9sBYujHzKuZPLpdbV3k4HL), source in [docs/rig.html](../rig.html)).
2. **Lens calibration:** photograph a printed checkerboard, and software works out each camera's lens properties. Background: [research/checkerboards-and-apriltags.md](../../research/checkerboards-and-apriltags.md).
3. **Targets:** 36 printed AprilTags on boards and a wall. Each tag tells the scene camera *which* target it is and *where* it is.
4. **A recording script:** guides you through the targets and saves both cameras' video, labelled per target.

## User stories
1. As the researcher, I can do a one-time tag test: check that the scene camera reads an AprilTag at 0.5, 1, 2 and 3 m, and see how far the distance it reports is from a tape-measured one.
2. As the researcher, after locking each camera's focus, I can calibrate its lens from checkerboard photos. I get its camera matrix `K` and distortion values (see PRD 01). I also get a **reprojection error**: how many pixels, on average, the checkerboard corners land from where the calibration predicts. Below about 0.5 px is good.
3. As the researcher, I can write down the rig measurements for each recording session:
   - the measured offset b from the eye to the scene camera;
   - both cameras' tilts, measured with a phone inclinometer;
   - the caliper-measured position of the scene camera relative to the eye camera;
   - who the subject is, and which eye;
   - which lens calibration files apply.
4. As the researcher, I can start a recording and be guided step by step. Each step is spoken aloud and shown on screen: it tells the subject what to look at and the helper what to put up. Space moves to the next step, Enter repeats the current instruction.
5. As the researcher, each recording is saved as a folder with:
   - both cameras' raw video;
   - the time each frame was taken;
   - a list of which target was looked at, from when to when;
   - the rig measurements.

   Nothing is processed at this stage, so everything can be reprocessed later.
6. As the researcher, I can play a recording back right after making it, to check it before leaving the rig.
7. As the researcher, I can do a solo trial recording with only the 1 m board (all 9 targets), to test the whole chain before a full recording with a helper.

## Implementation decisions

### Rig
- Chin rest and a rigid frame. One eye, the dominant one, is recorded.
- **Eye camera:** below the eye, beside the nose and below the line of sight, tilted up about 40° and about 5 cm away (rig v1: EllSeg needed this tilt to see the pupil clearly). The tilt is accurate to about 2–3°, at worst 5°.
  - Close enough that the eye fills the image, since EllSeg only works close-up.
  - Its built-in IR LEDs light the eye.
- **Scene camera:** above the eye camera, above eye level so it doesn't block the view, facing the targets. It is **re-levelled for each subject**, and b is measured every session. In rig v1 it may tilt down by up to about 10°. The error from this is expected to show up in the results.
- **Position of the scene camera relative to the eye camera:** from the mount design, checked with calipers every session (about ±1 mm, ±1–2°). The two cameras face opposite ways, so they can't be calibrated against each other with one checkerboard.

### Lens calibration
- Lock each camera's focus first with its screws, because a calibration is only valid for the focus it was made at. Then calibrate **once per camera**. Recalibrate only if the focus or lens is touched. Taking a camera off the rig and back on doesn't change its lens calibration, only the rig measurements.
- **Two checkerboards:**
  - the A4 board (25 mm squares) for the scene camera;
  - a small board with squares of a few millimetres for the eye camera, which only sees sharply at about 5 cm. The small board is added to `tools/make_targets.py`.
- About 10–20 views of the board per camera. The method needs at least 2 views at different angles to work at all (Zhang 2000). More views, including the board near the image edges where distortion is strongest, make it accurate. In practice: move the board around in front of the camera for a minute or two while the script grabs frames.

### Targets
- **Distances:** 0.5, 1, 2 and 3 m, at floor marks measured straight ahead from the front of the scene camera's lens.
- **At each distance:** a 3×3 grid, spanning ±15° at 0.5–2 m and ±10° at 3 m. That is 36 targets in total.
- **Where they are:** the 3 m grid is on the wall. The 0.5, 1 and 2 m grids are on boards (about 30, 55 and 110 cm wide), placed one at a time on a stand at eye height. The head stays in the chin rest the whole recording.
- **The calibration target** is the centre of the 1 m grid. It is used to measure the person's kappa (PRD 03).
- **Tags:** 36 unique AprilTags (`tag36h11`), one per target.
  - ID = distance number × 9 + grid position.
  - 80 mm tags up to 1 m, 170 mm at 2–3 m.
  - Only 5 are generated so far. The rest are added to `tools/make_targets.py`.
- **Tag test (once, for the project):** a flat tag, square to the scene camera, at each floor mark. It answers two questions. Can the scene camera read tags at every distance? And how accurate is the distance a tag reports? That difference is the error in our "true answer", and it goes into the error budget. Redo it only if the scene camera's lens or calibration changes.

### Recording
- **Order:**
  1. Warm-up: look around for a few seconds, so pye3d can find the eyeball.
  2. The calibration target: the centre of the 1 m board. It comes first so the person's kappa is known before anything else.
  3. The 1 m grid, then 0.5 m, then 2 m, then 3 m (the wall).
- **Guided steps:** the script tells the subject which target to look at and the helper which board to put up. Each instruction is **spoken aloud** with the Mac's built-in voice (`say`), so the subject never has to look away from the targets, and also shown on screen for the helper. **Space** moves to the next step, **Enter** repeats the current instruction. For each target: look at it, press space, hold the gaze for 5 seconds (was 2 s; DECISIONS 110).
- **Automatic check:** when space is pressed, the script checks that the scene camera sees the expected tag, and warns if not.
- **Resolution:** record and show the live picture at full resolution (about 12.5 fps). Frames are only shrunk for EllSeg, during processing.
- **Both cameras** are read by one program, and every frame is stamped with the computer's time when it arrived. That is accurate enough because we record steady fixations, not fast eye movements.
- **Video:** saved without lossy compression where possible.
- **Storage:** one folder per session under `data/`, which is kept out of git.

## Testing
- **Calibration:** the reprojection error is printed and saved. Calibrating twice, from two separate sets of photos, should give nearly the same `K`.
- **Recording:** a 30-second trial run. Then play it back and check the frame counts, the times and the target labels.

## Out of scope
- Turning recordings into gaze and error (PRD 03).
- Calibrating the two cameras against each other with a mirror.
- A head-worn rig.
- Hardware syncing of the two cameras.

## Open questions
- None.
