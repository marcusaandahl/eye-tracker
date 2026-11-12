# PRD 04 — Simulator v1 + first error injection

## Problem
Project B asks: what has to be wrong inside a simulation before it is as wrong as a real eye tracker, and wrong in the same *shape*?

To answer that we need a simulation that:
- copies the real rig and recording exactly;
- gives ≈ 0° error when nothing is wrong;
- lets us switch on one error at a time, with a size we choose, and see what it does to the error curves.

## Solution
A simulator (`packages/sim`), inspired by PyEtSimul but our own.
It builds a virtual version of the rig: an eyeball with a pupil and a kappa, an eye camera, a scene camera b away,
and the same 36 targets in the same order as a real recording.

For every simulated frame it computes **the exact pupil ellipse** the eye camera would see, plus the true answers (eyeball position, gaze, target).
It writes these in the same format as a processed real session, so **the same processing code from PRD 03** (from "find the eyeball" onwards)
handles both. Real and simulated results can then go on the same figure.

**What v1 leaves out on purpose:**
- **No eye images.** The simulator only computes ellipses. Pupil-detector error is added later as noise on the ellipse, measured from EllSeg on OpenEDS.
- **No corneal refraction.** The ellipses are what the camera would see without the cornea bending the light. Refraction comes in v2 as its own switch, so its effect can be measured.

**The first two errors to switch on ("knobs"):**
- **Eyeball centre in the wrong place** (millimetres, in a chosen direction). Predicted to shrink as targets get further away.
- **Kappa wrong** (degrees). Predicted to stay the same at every distance.

## User stories
1. As the researcher, I can describe a simulated session with the same rig measurements as a real one: b, eye-camera tilt, lens calibration, target layout and recording order.
2. As the researcher, the simulator gives, for every frame, the pupil ellipse plus the true eyeball centre, gaze and target, in the same format as a processed real session.
3. As the researcher, processing a simulated session with nothing switched on gives ≈ 0° error. This is the end-to-end null test.
4. As the researcher, I can switch on an eyeball-centre error or a kappa error, of a size I choose, and see its error-vs-distance curve.
5. As the researcher, I can plot simulated and real error curves on the same axes.
6. As the researcher, I can look at the simulated eye, cameras, targets and gaze rays in 3D, for checking and for report figures.

## Implementation decisions
- **Same rig, same recording:** the simulated targets, distances, grid angles, calibration target and order follow PRD 02 exactly. The simulator knows where the targets are, so it needs no AprilTags.
- **One knob at a time,** each with a size and, where it applies, a direction. More knobs come later in the same form: camera position wrong, lens distortion not corrected, ellipse noise, headset slip.
- **Warm-up:** simulated sessions also start with a look-around, so pye3d gets the same chance to find the eyeball as in a real recording.

## Testing
- The end-to-end null test is an automatic test.
- For each knob, the error comes out with the predicted shape: for example, a kappa error of 0.5° gives about 0.5° at every distance.

## Out of scope
- Corneal refraction (simulator v2).
- The EllSeg error model.
- Other depth methods.
- Checking that errors add up when several knobs are on at once.

## Open questions
- None yet. Revisit once PRD 03 has produced the first real curves.
