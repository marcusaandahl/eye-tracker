# PRD 07 — Finding the eye: glint crop, a simple detector, and pye3d on the video

## Problem
Finding the pupil was the biggest single error source so far: EllSeg on the whole image gave 12.5°, on a crop around the eye 2.5° (findings F16). Today's crop comes from a **first EllSeg pass**, which works but is hard to explain and justify. The supervisor suggested using the **glints** instead: the reflections of the camera's infrared LEDs, which sit on the eye.

A first look (25 Nov, about 300 target frames of each pilot full run): the four LEDs show as a 2×2 cluster of dots on the iris, but **22–32% of target frames have no bright dot near the pupil**, and a frame holds 31–78 other small bright spots (tear line, skin, windows). So "glints are only on the cornea" does not hold; the glints must be found as a **cluster**, with a fallback.

Also:
- EllSeg is the only pupil detector. One participant has a very dark iris, which EllSeg may struggle with. Is that EllSeg's problem, or every detector's?
- The parts were only ever swapped one at a time. Whether one part's choice changes what another is worth has not been tested.
- pye3d's eyeball cannot be seen on the video, so a run like 13:35 (eyeball 17 mm from the camera) is only found from numbers.

## Solution
Three experiments through the experiment runner (PRD 06), plus a video overlay.

**E3: cropping.** Three ways to choose where EllSeg looks: the whole image; today's EllSeg crop; a **glint crop** centred on the LED cluster. The crop must **stay on the pupil** whichever method is used, also when the eye moves in the image (after sitting back down, decision 162). Reported: error per distance, frames dropped, how often the glints are found, and how often each crop falls back.

**E4: a simple pupil detector** (decision 165). Threshold the dark pupil, take the largest dark blob, fit an ellipse: a classic baseline next to EllSeg, using the same crop and the same pupil checks. Reported per person, with the dark iris shown separately.

**E9: how methods interact** (decision 164). A grid on the same sessions: crop (whole / EllSeg / glint) × detector (EllSeg / simple) × eye model (fixed / re-fitted eyeball) × mapping (geometric / polynomial / PCCR, PRD 08). Plot: one table of median errors per distance, and which combinations change their ranking.

**pye3d on the video** (decision 166). The eye half of `gaze.mp4` and `side_by_side.mp4` also shows pye3d's eyeball centre and its outline (the sphere as the eye camera sees it).

## User stories
1. As the researcher, I can detect the glint cluster in an eye frame, and get its centre and its dots, or "not found".
2. As the researcher, I can process a session with `--crop glint` (or `whole`, `ellseg`), and the crop follows the pupil, falling back when glints are missing.
3. As the researcher, I can process a session with `--detector simple` instead of EllSeg.
4. As the researcher, E3 reports glint hit rates per person and per grid position.
5. As the researcher, I can run E9's grid with one command, reusing every run already processed.
6. As the researcher, the gaze videos show pye3d's eyeball centre and outline.
7. As the researcher, the glints found are saved per frame (`glints.csv`), so PCCR (PRD 08) can use them.

## Implementation decisions
- **Glints are found as the LEDs' pattern:** small saturated spots that sit in a 2×2 cluster of the expected size, near the last pupil. A single spot or a scattered set does not count.
- **Fallback order for every crop method:** this frame's estimate → the last good pupil → the whole image.
- **New image runs are named by their settings** (`images_undistort-on_crop-glint`, `..._detector-simple`), like today's, so they never overwrite.
- **The simple detector's threshold** is set from the labelled frames in `data/labelled/`, then fixed for everyone.

## Testing
- The 18 labelled frames: the glint crop contains the pupil on every frame where the glints are visible; the simple detector's pupil centre lies within a few pixels of the labelled one on the good frames.
- A drawn frame with a known 2×2 cluster plus scattered decoys: the cluster is found, the decoys ignored.
- The overlay draws the eyeball centre at its projected pixel (a known eyeball through the real eye lens).
- Each crop method's fallback order on frames with glints missing.

## Out of scope
- Training or fine-tuning EllSeg. Other learned detectors.
- Glints in the simulator.

## Open questions
- None.
