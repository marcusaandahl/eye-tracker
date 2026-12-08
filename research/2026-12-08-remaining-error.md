# Why ~3–3.5° remains (issue #51)

*Draft conclusion for the report, 8 Dec. Evidence in research/findings.md (F49, with F23–F28, F42–F48). Certainty: **shown** (measured on our data), **supported** (consistent with our data and the literature), **open** (not tested).*

## Draft conclusion

With the final pipeline (pye3d computing its gaze on our iris-based, steady eyeball, the pupil's tilt chosen towards the boards) the median error is 3.0–4.0° per board for both participants, with almost no failed targets (2 of 187 for S01, 5 of 135 for S02).

This remaining error is **not measurement noise** (shown). The gaze wobbles by about 2° from frame to frame, but each target's median over 53–90 frames keeps only about 0.5° of it. The rest is **systematic** and has two parts:

1. **An offset that is fixed for a session and changes between sessions** (shown). Kappa and the eyeball are each set once per session from short recordings of noisy pupil ellipses, so their errors are frozen into every target of that session: kappa varies by about 1° between sessions of the same person, our eyeball by 3–7 mm.
2. **A pattern that depends on where the person looks** (shown), repeating at the same grid position across boards and sessions. Its shape is shared by the two participants (supported: the eye model's fixed assumptions, such as a cornea correction borrowed from a different camera geometry and a fixed eyeball radius), and its strength is personal (supported: eyes differ in their cornea, size and how squarely they face the camera; S02's pattern is about three times S01's).

The rig, tag and board measurements contribute at most a few tenths of a degree (shown). One participant's calibration recording adds a constant upward lean (shown), which the other's does not; methods tuned on one person may not hold for another (shown with two people: calibrating on a board target helped S01 and hurt S02).

## How it was measured

Reproduce with `uv run experiment REMAIN` (issue #51, `packages/analysis/src/et_analysis/remaining.py`; output of the run used here: `figures/experiments/REMAIN/2026-12-08_084122/`: results.csv, figure.png, noise.png, about.md). Final pipeline (decision 399) on all 12 sessions (S01 × 7, S02 × 5). Everything per person; "error" is the gaze error at the target's known depth, measured at the scene camera; signed errors: + horizontal = right, + vertical = below.

1. **Noise vs systematic.** For every target, after the 0.5 s settle, each frame's signed error (horizontal, vertical) is computed; its standard deviation over the hold is the *wobble*. What of it survives into the target's median is the standard error of a median, 1.2533 × √(SDh² + SDv²) / √frames. Compared with the target's error: whatever the median keeps beyond that is systematic.
2. **Set once per session.** Kappa (fitted on the calibration recording) and our eyeball (its median eye-camera position) per session; their standard deviation between a person's sessions. Each board's *offset* (the mean signed error of its targets) and its spread show the same in the gaze.
3. **A pattern by where the person looks.** Each board's offset is subtracted from its targets. Of what is left, the share explained by grid position = 1 − (sum of squares within positions) / (total sum of squares); 0 = no pattern, 1 = the same error at the same position every time. The mean left at each of the 9 positions is the person's pattern (figure.png). The two people's patterns (h and v at 9 positions, 18 numbers each) are correlated: a shared shape points at the model's assumptions, a different strength at the person.
4. **The rig.** The rig sweep of #50 (eye- and scene-camera tilt ±2.5 / ±5°, camera-to-camera offset ±10 mm per axis) re-run on the final pipeline; median per person.

## Limitations

- The pupil's tilt is chosen towards the boards: prior knowledge of the task, legitimate here, not for general use.
- The cornea correction is pye3d's, evaluated at 49 mm (the edge of its training) because our eyeball sits ~90–110 mm from the camera.
- Two participants, a chin rest, one rig.

## To be researched

- A cornea model of our own, valid at our distance (#49's option 2): the likeliest cause of the shared pattern (open).
- Per-person eye parameters (eyeball radius, cornea curvature) fitted from the calibration, so the pattern's personal part can be removed (open).
- Kappa from more than one short recording without letting a single bad recording through (F45–F46) (open).
- What is left at a grid position once the pattern is removed (78 % / 36 % of the residual): the person's own fixation accuracy, per-target detection bias (open).
