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

# Takways
Worth inverstigating over AprilTag: TulipTag (something with a flower, but it might also be AprilTag but more robust).

Mohammed Husseing has an evaluation tool for gaze estimation, which is a video annotation tool. It could be useful to compare with our own evaluation.

We struggled with EllSeg, but we could easily use glints instead of cropping the first EllSeg result.
Glints only are reflected on the cornea (fact-check), we a simple glint-detection model would be a good baseline to where and how much to crop.
This solution over the EllSeg crop solution we have would be great for the report.

Another note would be in the side-by-side video, to add the pye3d result, primarily the eyeball center, but maybe also the circumference.

Another thing we should do is, have a "PCCR" polynomial model from pupil ellipse to gaze point.
This would be a method we could compare the Geometrical pye3d approach to and compare it for the report.

Also, another idea is to use not just 1 target to calibrate kappa, but do 1-27 targets, and see how the errors and kappa change with more targets

The Matt Pocock workflow employed should also be in the report - this is SE practices applied - worth points.

Also, 1 person's data is not enough, we need 5 people, me and 4 others.
It is important that we are as little reliable on the data as possible, such that it is a "record, plot and discuss" once we have it.
This will make it more effective to get the report done, and not be reliant on the data collection (aka other people's time), which is a bottleneck.

We are aiming for a single exam session, preferably 22-23rd of December, but it might be end-january - TBD.
We will need to have a report PER project though.


Generally, we are missing content for the report.
The goal is to be able to say "what are we trying to do".
For project A, we are trying to measure the error and show it concretely.
For project B, we are trying to see how far a perfect simulated world is away from reality.
We have done a lot, but we have not investigated a lot.
We need to do some experiments, based on the infrastructure we have, and the data we will have, describe how we do them, and why with do them - what purpose.

These experiments is what we need to now find out.

The plan is:
- Today, we plan and scope what we want to do
- Tomorrow, we vocalise the plan and scope, in PRD titles, and send it to the supervisor for approval
- Tomorrow, after approval, we then make the PRDs
- Friday, we create the issues and start implementing them
- Friday, we also write the introductions and background for the reports
- Friday, we record 2 people's data
- Friday, we ask the supervisor about:
    - The report size
    - Any exam nems
    - Update on and PRD changes since last time
    - Update on how the extra recording/data-collection is going
    - Generally ensure we are on track contentwise
- Saturday will record 1 more person
- Sunday and Monday will be off but can be used to any data processing and analysis
- Wednesday will be used to update the report structure based on PRDs and what the data shows (if necessary)
- Wednesday will be used to write the Methodology and Result for both reports
- Wednesday will record 1 more person
- Thursday will be used to write analysis for both
- Thursday will be used to write the discussion for both (don't expect to finish it thursday)
- Friday will be used to write the rest of the discussion for both (don't expect to finish it thursday)
- Friday will be used to write the conclusion and future work for both
- Once done, a draft will be sent to the supervisor for review and feedback
- Once feedback is received, we will make the necessary changes and submit the final report by the deadline which is 15th December - giving us 11 days
