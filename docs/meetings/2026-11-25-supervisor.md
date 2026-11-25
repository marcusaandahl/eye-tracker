# Supervisor meeting — Wed 25 Nov 2026, 12:30

**Goal:** know where I stand, agree the scope for the last 3 weeks.

## 1. Demo
1. `side_by_side.mp4` of the 14:05 run: the pipeline works end to end at 1, 2 and 3 m.
2. The same run in the explorer: 4.0 / 3.2 / 2.8° (compare 12:38 and 13:55).
3. Parallax: show `report/parallax.png`. The gaze moves by the predicted 4–6°, but it cancels a constant ~2° upward offset, so the error's size barely changes.
4. A simulation in the explorer: ~0° at known depth; "assume 1 m" gives pure parallax (4–10°).
5. Errors put into the simulation: each one has its own shape over distance.

## 2. The error budget: mostly there already
- Each error can be put into the simulation, its shape shown, and the shape explained geometrically (F15, F18).
- Still to do (a few days, from what exists, no new tool):
  - **a budget table:** each error at a *realistic* size (from the literature or my measurements), and what it costs at 1, 2 and 3 m;
  - **a comparison with the real total:** the errors put in add up to ~1°, but the real error is 3–5°. The gap is the finding: a constant ~2° upward offset (looks like a kappa or tilt error), and probably pupil-detection noise.
- **Ask:** is the table plus this comparison enough for the budget?

## 3. More components?
- Already swappable:
  - Świrski vs pye3d (refraction);
  - undistortion, lens centre, square pixels;
  - crop, pupil checks, fixed eyeball;
  - known depth vs assume 1 m.
- My proposal: **no new real-world components** (Hough, multi-depth calibration, vergence, ray casting → future work).
- The one addition: **noise on the pupil ellipse in the simulation.** It is small to build, and without it the simulation can't get from ~1° to the real 3–5° (Project B's question).
- **Ask:** agree? Also: is it enough to have only 1, 2 and 3 m (no 0.5 m) and one subject?

## 4. Report structure
- Drafts in `report/project-a/` and `report/project-b/`. The system chapter is shared.
- **Ask:** can the two reports share text? How long should they be?

## 5. Exam
- When, and in what format? One exam or two? One report or two?

## 6. Where do I stand?
- **A** (a physical pipeline: see and introduce error): built and working.
- **B** (a simulation that mimics real error): errors can be put in, but matching real life is still manual.
- **Ask:** is this good? What would make it clearly better? Is the scope right?
- To be open about: I understand the overall flow; my understanding of the code in detail is still growing.

## 7. Timeline
- Results freeze is set for Fri 27 Nov. Allow until ~Wed 2 Dec for the budget table and the ellipse noise? Submission is Tue 15 Dec.

## Notes
- We need to decide on next semester subject - what are your thoughts?
