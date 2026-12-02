# PRD 08 — Calibration and mapping: kappa from more targets, polynomial, PCCR

## Problem
The geometric pipeline calibrates **one** thing on **one** target: kappa, on the centre of the 1 m board. Two questions follow:
- How much of the error is that one-point calibration? Does kappa from more targets help, and where does it stop helping?
- How does the geometric approach compare with the standard alternative, a **fitted mapping** (a polynomial from the pupil's position in the eye image to the gaze point), including how parallax hits it?

A first look on the five pilot full runs (25 Nov, throwaway script): kappa from 1 target gives a median 2.5–3.7° at the eye, from 9 targets 2.1–3.2°, levelling off after 3–9. A pupil-only polynomial fitted at 1 m gives 1–4° at 1 m but 9–84° at 2–3 m on the solo runs, far more than the 4–6° parallax, probably because the eye moves in the image after sitting back down.

## Solution
Two experiments, run through the experiment runner (PRD 06), on real **and** simulated sessions (decision 154).

**E6: kappa from 1–27 targets.** For N = 1…27, fit kappa on N targets (many random picks per N) and measure the error on the targets left out. Plot: error vs N per distance, and the fitted kappa vs N. A first look shows the existing data is enough.

**E7: polynomial mapping vs geometry**, in four parts (decisions 161, 175–178). Background and references: [research/2026-12-01-depth-aware-polynomial.md](../../research/2026-12-01-depth-aware-polynomial.md).

- **(a) Same distance:** fit on a board's targets, test on the same board (leave one out). Compared with the geometric pipeline at 1, 2 and 3 m. Polynomials (decision 176):
  - **6-term second order** (1, x, y, xy, x², y²): the main one; Blignaut 2014 found it best-or-near-best for 9 points;
  - **7-term** (+ x²y², the Pupil Labs basis), for comparison;
  - **third order**, to check the literature's claim that it is worse with few points (Blignaut 2014) but better with ~16 (Mardanbegi et al. 2018). Its 10 terms cannot be fitted on one board's 9 targets, so it only runs where enough targets are pooled: in (b), fitted across boards.
- **(b) Distance as an input:** the 6-term polynomial plus terms in 1/d, e.g. (1/d)·[1, x, y], the literature's 1/depth correction (Narcizo & Hansen 2015; Mardanbegi's thesis ch. 9) written as one regression. It appears not to be tested in the literature. Tested two ways (decision 177):
  - **leave one board out:** fit on two boards, test on the third, for each board;
  - **n targets per board:** fit on n random targets of **every** board, test on the other 9 − n of every board, for n from the smallest that fits (n = 3 for 6 + 3 terms; n = 5 for third order + depth) up to 8, many random picks per n. Plot: error vs n per distance.
- **(c) Wrong distance:** fit at one distance, test at the others. Check whether the error is about the polynomial's own error at the fitting distance plus the predicted parallax b × |1/d − 1/d_fit|, as signed vectors, not only sizes. **Fitted at 1 m** (the main case, where kappa is fitted too) **and at 2 m** (an extra case, decision 178), so there are targets both farther and closer than the fitting distance.
- **(d) Checking Mardanbegi & Hansen 2012's predictions** (decision 175), on real **and** simulated sessions:
  1. parallax is 0 at the fitting distance and grows **faster for targets closer** than it (from (c) at 2 m: the 1 m board vs the 3 m board);
  2. the error vectors point along **epipolar lines** through the epipole (the eyeball centre seen from the scene camera); a camera shifted only sideways or up/down gives the **same vector over the whole image**, a forward offset makes it vary (our rig: mostly up, 4 mm forward; in simulation the scene camera knob moves it forward on purpose);
  3. **kappa barely changes parallax** (simulation: sweep the kappa knob; real: compare people with different kappas).
  The real side is already partly confirmed: parallax moves the gaze by the predicted 4–6° at 2–3 m (findings F18).

Each part runs twice:
- **Pupil-only:** the pupil centre in the eye image → the gaze point (as angles at the scene camera).
- **PCCR** (pupil centre / corneal reflection): the vector from the glint to the pupil centre → the gaze point (decision 163). It uses PRD 07's glint detection, on real sessions only, and on the frames where the glints are found; the share of frames lost is reported.

## User stories
1. As the researcher, I can fit kappa on any chosen set of targets and evaluate on the others.
2. As the researcher, I can run E6 and get error vs number of calibration targets per distance, with the spread over random picks.
3. As the researcher, I can fit a pupil-only polynomial on chosen targets and evaluate it on others, giving errors in the same metric as the geometric pipeline (angle at the scene camera).
4. As the researcher, I can fit a polynomial that also takes the target's distance.
5. As the researcher, I can run E7 (a), (b), (c) and (d) and get one plot per part, geometry and polynomial side by side; for (c), measured error next to "own error + predicted parallax".
7. As the researcher, I can choose the polynomial (6-term, 7-term, third order, each with or without 1/d terms) and the fitting distance (1 m or 2 m).
8. As the researcher, I can fit on n targets of every board and test on the rest, for a range of n.
9. As the researcher, for E7(d) I can see the error vectors drawn on the scene image with the epipolar lines and the epipole, real and simulated.
6. As the researcher, I can run the same with PCCR once glints are detected (PRD 07).

## Implementation decisions
- **Mapping code lives in `et_core`** (`et_core.mapping`): it needs only ellipses, glints and targets, so it runs on simulated sessions too.
- **Polynomial terms:** 6-term second order is the main one; 7-term and third order for comparison; each can add terms in 1/d (decision 176). A fit with fewer targets than terms is refused, not attempted.
- **Same frames, same metric:** the per-target median after settling, as in the geometric pipeline, so the numbers compare directly.
- **Kappa from N targets** reuses `Kappa.fit` on the chosen targets' calibration frames. The one-target default is unchanged.

## Testing
- A perfect simulated session: E6 gives ≈ 0° for every N; a polynomial fitted and tested at the same distance gives ≈ 0°; fitted at 1 m (or 2 m) and tested at the others it gives the predicted parallax; with the scene camera shifted only up, every target's parallax vector is the same.
- The epipole drawn for a simulated session sits where the true eyeball centre projects into the scene image.
- A polynomial fitted on points from a known polynomial gets its coefficients back.
- Kappa fitted on N targets of a simulated eye with a known kappa returns it.

## Out of scope
- Glints in the simulator (PCCR is real-only).
- Learned mappings (CorNN, CalNN): future work.
- Recalibration over time.

## Open questions
- **Candidate (researcher, 2 Dec, not decided):** does an error in the eye's depth hurt a fitted mapping more than the geometric model? The eyeball's depth moves 12–23 mm between sessions with little effect on the geometric gaze (F21, F23). Test in simulation: move the eye in depth after calibration and compare geometry vs polynomial (pupil-only and PCCR).
- The distance-aware polynomial: see the research note; our 1/d form appears untested in the literature.
