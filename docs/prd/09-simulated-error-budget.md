# PRD 09 — The error budget in simulation: realistic sizes and fake people

## Problem
Project B asks: **how far is a perfect simulated eye tracker from the real one?**

The simulator already gives ≈ 0° when nothing is wrong, and its knobs put in one error at a time (PRD 04, findings F15). What is missing:
- **how big** each error should be. A plot of "eyeball 1 mm wrong" means nothing if 1 mm is made up;
- **pupil-detection noise**, which the simulator does not have, and which is likely a large part of the real 3–5°;
- **all errors at once**, the way a real person has them, compared with the real people.

## Solution
Two experiments, run through the experiment runner (PRD 06).

**E10: one error at a time, swept.** Each error is swept from 0 to **beyond** its realistic size, up to the literature's upper value where that is larger (decision 160). Plot: error at 1 / 2 / 3 m against the error's size, with the realistic range marked.

| Error | Realistic size measured from |
|---|---|
| eyeball centre (x, y, z) | how much pye3d's eyeball moves between one person's runs (the real eyeball sits in the same chin rest) |
| kappa (horizontal, vertical) | how much the fitted kappa varies between one person's runs |
| scene camera position and tilt | the rig's measuring precision (ruler, inclinometer) |
| target position | the tag pose's error (distance vs tape, corner noise) |
| pupil ellipse noise (centre, axes, angle) | how much the ellipse wobbles frame to frame while the eye holds still on a target |

Until the real data exists, literature values stand in. Afterwards they are kept as a cross-check.

**E11: all errors together.** About 200 simulated "people", each with **every** error at once, each drawn at random at its realistic size and in a random direction. Their spread of error per distance, in both size and signed direction, is put beside the 5 real people. If the real people sit inside the simulated spread, the simulation explains reality. If not, **the gap is Project B's answer**, and which errors would have to be larger to close it is the discussion.

## User stories
1. As the researcher, I can put noise on the pupil ellipse in a simulated session (centre, axes, angle), with sizes I choose.
2. As the researcher, I can put in an error in the target's position.
3. As the researcher, I can measure each error's realistic size from a set of real sessions with one command: between-run spread of the eyeball and kappa per person; frame-to-frame ellipse noise during fixation.
4. As the researcher, I can sweep any one error over a range and get error vs size at 1, 2 and 3 m (E10).
5. As the researcher, I can make N simulated people with all errors drawn at random and get their error distribution per distance next to the real people's (E11).
6. As the researcher, E11 also says, per distance, how much of the real median error the simulation explains.

## Implementation decisions
- **Pupil noise acts before pye3d**, so it re-runs pye3d (about 2–5 s per session). It is a batch setting (`--knob ellipse=…`) and stays out of the explorer (decision 136).
- **Noise is drawn per frame** from the measured spread. If the real noise turns out not to be evenly random (for example larger on lower targets because of the eyelid), it is drawn per grid position.
- **E11 draws are reproducible** (fixed random seed, written in `about.md`).
- **One simulated person = one simulated session** in the recording order of a real run (warm-up, calibration target, 1-2-3 m), so it is processed by the same code as a real one.

## Testing
- With every size set to 0, E10 and E11 give ≈ 0° at known depth.
- Ellipse noise with a known spread comes out with that spread when measured back from the simulated `ellipses.csv`.
- A kappa error swept from 0 to X gives the F15 shape (constant over distance; × cos(elevation) horizontally).
- The realistic-size measurement on a hand-made set of sessions returns the known spreads.

## Out of scope
- The cornea in the simulator (refraction), headset slip, uncorrected lens distortion in the simulator: limitations and future work.
- Eye images in the simulator: pupil detection itself is never simulated, only its noise.

## Open questions
- None.
