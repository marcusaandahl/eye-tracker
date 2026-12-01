# Project A

Making a pipeline where i can replace components - primarily geometric gaze estimation.
The goal is to see error contribution from each parts.
It will hopefully result in an error budget.

Pupil detector would include:
- EllSeg (main)
- Hough (simplest baseline)
- RS (only if time)
Geometric modelling would include:
- Swirski using only ellipse (= pye3d with refraction correction off)
- pye3d using ellipse and refraction
- Camera distortion correction is always done (OpenCV) - a switch, not a model
Gaze point estimation would include:
- uncorrected baseline (calibrated at one depth)
- known depth
- multi-depth calibration
- verge (two eyes - simulation)
- ray casting (simulation)
- CorNN / CalNN (later, if time)
- Mike Land - first gaze trackers (history for the report, not a component)

Computer vision background: Hartley & Zisserman, *Multiple View Geometry* (the "blue book", 2003) - epipolar geometry can help explain what happens.

Swap one component at a time, assuming the error adds up. A few combined runs check that assumption - if it doesn't add up, that is a finding.

# Project B
Many geometric pipelines claim zero-error in simulation - especially zero parallax error.
My idea is to take my simulated pipeline, and see if I can model error with a geometric approach, so the simulation mimics real-world parallax-based error.

> **What has to be wrong inside a simulation before it is as wrong as a real eye tracker — and
> wrong in the same _shape_?**

**Goal: a list of the things that must be wrong, with sizes, validated against real measurements.**

| What is wrong                                    | Realistic size | How it shows up                      |
| ------------------------------------------------ | -------------- | ------------------------------------ |
| eyeball centre in the wrong place                | ~1 mm          | shrinks as you look further away     |
| the eye's personal aim offset (kappa) is wrong   | ~0.5°          | the same at every distance           |
| the cornea's bending of light is mismodelled     | ~0.5–1°        | grows as you look further off-centre |
| the camera is not quite where you think          | mm, degrees    | part of each of the above            |
| lens distortion not corrected                    | pixels         | grows toward the edge of the image   |
| pupil detection is noisy, eyelids get in the way | sub-pixel      | random, but **not** evenly random    |
| the headset slips                                | mm             | all of the above, drifting over time |

# How A and B connect
Common infrastructure. Project A uses it to measure error in real life; Project B uses it to inject error in simulation.

The simulator has no real images - it can show a simulated sphere and pupil, but pupil detectors never run on it. EllSeg error (measured on OpenEDS) is injected as noise on the ellipse.

# Rig
2 loose IR cameras (built-in IR LEDs), rigid frame + chin rest, built Tue–Wed 10–11 Nov.
Eye camera below the eye, ~40° up (±2–3°, at worst 5°), ~5 cm away - the tilt EllSeg needed. Scene camera above it, facing away, re-levelled per subject (may tilt down up to ~10° in v1), offset b measured each session. Dominant eye; non-dominant if time.
Second IR camera is the scene camera (supervisor agrees). Tags decode up to ~1 m, shaky beyond; re-tested Fri, webcam as fallback. ~12.5 fps at full resolution, ~30 fps at lower resolution. Focus locked, intrinsics calibrated after locking. Eye camera sits close (EllSeg only works close-up).

# Timeline

| Date           | Goal                                                                                                                               |
| -------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| **Fri 30 Oct** | Scope and timeline agreed. Camera collected.                                                                                       |
| **Tue–Wed 10–11 Nov** | Tue: rig designed. Wed: rig printed and built, then shared core.                                                                                      |
| **Fri 13 Nov** | First real recording A–Z before the 11:00 meeting, then real error-vs-distance measurements.<br>Real eye recorded and running. Error is starting to get measured.<br>Start introducing error in simulated - at least kappa and eyeball center. |
| **Fri 20 Nov** | Final real eye error measurements.<br>Full simulation error.                                                                       |
| **Fri 27 Nov** | Experiments planned, PRDs 05–09 written, plan sent to the supervisor for approval. |
| **Tue 1 Dec** | Plan approved. Issues created; implementation starts (06 → 09 → 08 → 07 → 05). |
| **Sun 6 Dec** | Everything done: all PRDs and experiments, five people recorded, **draft of both reports** to the supervisor. |
| **Fri 11 Dec** | Supervisor feedback worked in. |
| **Mon 14 Dec** | Last read.                                                                                                                         |
| **Tue 15 Dec** | 🎯 **Submit**                                                                                                                      |

# Future work
Live gaze view during recording; the cornea and headset slip in the simulator; TulipTag; the video annotation tool for gaze evaluation; learned mappings (CorNN / CalNN).
