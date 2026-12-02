# Progressive recalibration and early-fixation bias (2026-12-02)

Question: why can kappa fitted on the first fixation after the warm-up be biased (F27: a constant ~2.5° upward offset, gone when kappa comes from any later grid target), and how should kappa be updated as more known targets come in? This feeds issue #41.

**Terms.** *Kappa*: the angle between the eye's optical axis (through the pupil) and its visual axis (through the fovea). *Drift correction*: shifting the calibration by the error measured on one known target. *Implicit calibration*: getting calibration points without a calibration session, for example from mouse clicks or from moving targets the eye follows. *Pupil-size artefact (PSA)*: the measured gaze moves when the pupil changes size, although the eye does not rotate. *Held-out target*: a target not used for fitting, used only to measure error.

## 1. Updating the calibration as known fixations arrive

| Source | Form of the update | Reported effect |
|---|---|---|
| EyeLink drift check / drift correction ([SR Research forum, thread 213](https://sr-research.com/support/thread-213.html)) | One known target. *Check*: report the offset only (passes if < 2°). *Correct*: shift the whole calibration map by the measured offset. | On EyeLink 1000/1000 Plus/Portable Duo in pupil-CR mode the default is **check only**: SR Research says a correction "generally doesn't improve accuracy" and can hurt it if the person is not fixating. EyeLink I and II corrected by default. |
| [Hornof & Halverson 2002, BRM](https://doi.org/10.3758/BF03195487) | *Required fixation locations*: known targets placed at intervals in the task. Their offsets are used to measure and remove systematic error offline. | Separates systematic error (accuracy) from variable error (precision): averaging removes only the second. Their numbers were not read (**not verified**). |
| [Padikal et al. 2025, *Vision* 9(2):29](https://doi.org/10.3390/vision9020029) ([full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC12015841/)) | Fit a linear transform (translate, stretch, shear or a 6-parameter affine) to validation 1, then apply it to validation 2 about 10 min later. EyeLink 1000 Plus and Tobii Pro Nano, 140 blocks. | **In-sample** RMS gain 8.9–12.6 arcmin. On the **later, held-out** validation the gain is only 4.5–5.7 arcmin (median 2.6–3.8). About half of the in-sample gain is fitted noise. |
| [Liu et al. 2026, arXiv:2608.29739](https://arxiv.org/abs/2608.29739) (abstract only) | Session-specific correction functions (global, local, composite) applied after the vendor calibration of a geometric tracker. 18-point fitting grid, 32-point test grid, 12 people. | Mean error 1.53° → 1.03° (best classical correction) → 0.96° (neural refiner), measured on held-out test points. The correction forms were **not verified** (full text not read). |
| [Chen & Ji 2015, IEEE TIP 24(3)](https://doi.org/10.1109/TIP.2014.2383326) ([CVPR 2011 version](https://www.ecse.rpi.edu/~cvrl/lab-eye-related/papers/Chen2011a.pdf)) | **Probabilistic and incremental**: keeps a probability distribution over the eye parameters (in a 3D model, the personal angles) instead of a point estimate. It is updated as the person looks at the screen, using where people tend to look as a weak target. | < 3° without any explicit calibration (abstract). Whether the parameter is exactly kappa was **not verified**. |
| [Blignaut et al. 2012/2014, "post-calibration regression"](https://www.lunduniversity.lu.se/lup/publication/f848cb06-b537-4ab2-be24-1dd9e0388fa3) | A second regression fitted on the residuals after calibration and applied in real time. | Numbers **not verified** (only the record was found). |

**What the updates look like.** In practice there are three forms: (a) a constant offset (drift correction, which is what a kappa change does to a 3D model); (b) a low-order map such as an affine or polynomial correction on the residuals; (c) a probabilistic update, where a prior from the first calibration is combined with each new observation. None of the sources reports a "running average of kappa" for a 3D model in exactly our form. *Not found; the search was not exhaustive.*

## 2. Implicit calibration: ways to collect many points

- **Pursuit calibration** ([Pfeuffer et al. 2013, UIST](https://doi.org/10.1145/2501988.2501998); [PDF](https://www.unibw.de/usable-security-and-privacy/publikationen/pdf/pfeuffer2013uist.pdf/@@download/file/pfeuffer2013uist.pdf)). A target moves around the screen edge and gaze samples are kept only while they correlate with the target's motion. 15 people, Tobii X300. With durations of 10 s or more the error was < 1°, as good as Tobii's 19 s 5-point calibration. A post-hoc analysis refitted the mapping **every 100 ms on all samples so far** (a progressive calibration). The accuracy could not be computed before ~40% of the path, because one axis alone cannot fix a 2D map. It became stable at ~66%, so a 10 s run could have stopped at 7 s. **For validation they discarded the first 0.8 s and the last 0.2 s of each 2 s static target**, "to compensate for the time participants' eyes need to travel to reach the target and for anticipation movements".
- **CalibMe** ([Santini, Fuhl & Kasneci 2017, CHI](https://doi.org/10.1145/3025453.3025950)). Head-mounted. The person looks at a marker while moving the head, which collects many points, and outliers are removed automatically. Mean error 0.59° (SD 0.23) against 0.82° (SD 0.15) for a 9-point calibration. The numbers come from the abstract; the full text could not be reached.
- **Sugano et al.** ([ECCV 2008](https://doi.org/10.1007/978-3-540-88690-7_49); [IEEE THMS 2015](https://doi.org/10.1109/THMS.2015.2400434)). Each mouse click is taken as a known gaze point and the gaze model is updated incrementally. About 2.9° in real use. That figure comes from a secondary copy of the abstract (**not verified**).
- **Kasprowski et al. 2019** ([Sensors 19(1):216](https://doi.org/10.3390/s19010216)). Probable fixation targets from saliency maps, then a polynomial fit. Their own conclusion: worse than classic calibration, but sometimes good enough.
- **Uramune et al. 2023** ([arXiv:2311.00391](https://arxiv.org/abs/2311.00391)). VR self-calibration that estimates **exactly the optical-to-visual-axis offset (kappa)** by making fixations from different viewpoints cluster tightly. 2.1° mean error, 18 people (preprint).

## 3. Why the first fixation after a warm-up can be off

No paper was found that names a "first calibration fixation" effect directly. These are the candidate mechanisms with numbers:

| Mechanism | Size | Timing | Notes for us |
|---|---|---|---|
| **Pupil-size artefact** | [Drewes et al. 2014, PLoS ONE](https://doi.org/10.1371/journal.pone.0111197): 0.3–5.2° (mean 2.6°) between dilated and constricted pupil, 39 people, EyeLink. [Salari et al. 2025, BRM](https://doi.org/10.3758/s13428-025-02880-3): **Pupil Core (3D gaze mapping) 3.46°**, the largest of 5 trackers (Tobii Glasses 2: 1.49°, SMI ETG: 1.81°, Neon: 0.94°). [Hooge et al. 2024, BRM](https://doi.org/10.3758/s13428-024-02564-4): up to 0.5° within the time of one calibration or validation (5–20 s), and often mainly **vertical** in their example participants. | Pupil light response starts after 130–500 ms (cited in Drewes 2014). Full constriction or dilation takes seconds. | **The strongest candidate.** During the look-around warm-up the pupil sees different brightness, so its size at the calibration fixation can differ from its size during the grid. Direction (Drewes): going from dilated to constricted moves the measured gaze **mostly down and nasal**. Applied to us (*my inference, not tested*): an upward offset on the grid means the pupil was **smaller** at calibration than on the grid. The direction varies between people and trackers. |
| **Fixation window includes the landing** | Saccade landing, post-saccadic oscillations (the pupil wobbles inside the iris after a saccade, [Nyström et al. 2013, Vision Res.](https://doi.org/10.1016/j.visres.2013.09.009)) and anticipation. | Pfeuffer drops the first **0.8 s**. Hooge 2024 uses fixations starting ≥ **100 ms** after target onset. The duration of these oscillations is "tens of ms" (**not verified**). | Only matters if our calibration window starts at target onset. |
| **Accommodation and vergence settling** | The eye has to refocus and change its convergence for the target distance. | Accommodation latency ~300–400 ms and vergence latency 100–200 ms ([Campbell & Westheimer 1960](https://doi.org/10.1113/jphysiol.1960.sp006438), Rashbass & Westheimer 1961 (link not found), numbers as quoted second-hand, **not verified**). Both finish within about 1 s. | Vergence rotates each eye **horizontally**, so it predicts a horizontal error, not our vertical one (*my reasoning*). |
| **Small head movement in the chin rest** | [Holmqvist, Örbom & Zemblys 2022, BRM](https://doi.org/10.3758/s13428-021-01648-9): breathing and balance movements remain in a chin rest and add noise, and EyeLink's own head restraints gave *more* noise. | No settling time found (**not verified**). | Testable from the eye camera: does the eyeball or pupil position in the image drift during the first ~30 s? |
| **Eye-model state** | pye3d keeps three models: short-term (last 10 observations, used for gaze), long-term (~5–25 s, used for pupil radius and refraction correction) and ultra-long-term (~1–5 min) ([pye3d docs](https://docs.pupil-labs.com/core/developer/pye3d/)). | At ~12 s the long-term model has seen only the warm-up. | We freeze the eyeball after the warm-up (F21), but it is still worth checking whether the per-frame refraction or radius estimates still change at that time. |
| **Human refixation** | [Hooge et al. 2024](https://doi.org/10.3758/s13428-024-02564-4): with a retinal tracker, people refixate a target precisely. | — | So "the person looked slightly off" is an unlikely cause of 2.5°. [Nyström et al. 2013, BRM](https://doi.org/10.3758/s13428-012-0247-4): accuracy improves when the *participant* says when they are fixating. |

## 4. One point vs several for model-based (3D) gaze

- [Guestrin & Eizenman 2006, IEEE TBME 53(6)](https://doi.org/10.1109/TBME.2005.863952): a general model for pupil centre plus corneal reflections. With one camera and two or more lights, **a single calibration point is enough**. RMS 0.4–0.6° in adults, "comparable to … systems that require multiple-point calibration" (abstract via [Guestrin's thesis record](https://hdl.handle.net/1807/24349)). The main error sources are a non-spherical cornea and feature noise.
- [Villanueva & Cabeza 2008, IEEE TSMC-B 38(4)](https://doi.org/10.1109/TSMCB.2008.926606): two glints plus one calibration point give ~1°; **more lights and more calibration points lower the error further** (abstract; the size of the gain is **not verified**).
- Pupil Labs ([best practices](https://docs.pupil-labs.com/core/best-practices/)): 3D pipeline ~1.0–2.0°; calibration points should cover the gaze range and sit at the stimulus distance. **"Use different points for validation than you used for calibration"**, and recalibrate each block because slippage builds up.
- So the literature fits kappa from one point because the geometry needs only that, but it always validates on **separate** targets. Padikal 2025 shows why: errors measured on the fitting data overstate the gain.

## 5. A constant vertical offset after one-point calibration?

No paper was found that reports a constant vertical offset caused by the calibration point being the first fixation, or by the eyelid (**not found**). The closest is the pupil-size artefact. It is a shift that stays constant while the pupil size stays the same, it is often mostly vertical (Drewes 2014: mostly downward-nasal; Hooge 2024), and it is largest for Pupil Core's 3D mapping (Salari 2025). A one-point kappa absorbs whatever shift exists at the moment of calibration, so a pupil that was a different size then would give exactly a constant offset afterwards (*inference*).

## What this means for issue #41

All of these can run on existing per-frame data (7 sessions; one calibration fixation, then 27 targets at 1, 2 and 3 m).

1. **Settling checks (run first).**
   - (a) Split the calibration fixation into 250 ms bins after target onset and fit kappa per bin. Does the vertical part trend over time, and does it reach target 13's kappa?
   - (b) Do the same for all 27 grid targets, as the signed vertical residual against time since onset, averaged over targets. Where the curve flattens is the window start to use (compare Pfeuffer's 0.8 s).
   - (c) Plot the signed vertical error of each grid target against time since the run started. A decay in the first 30–60 s points to settling; a flat line points to something specific to the calibration recording.
2. **Pupil-size test.**
   - Compare pye3d's pupil diameter during the calibration fixation with the diameter during the grid targets, per session.
   - Prediction from the pupil-size artefact: the sessions with the largest upward offset had the **smallest** pupil at calibration relative to the grid.
   - Correlate the vertical kappa difference (calibration vs target 13, F27) with the diameter difference over the 7 sessions. With n = 7 this can only point a direction.
   - Also check the eyeball and pupil-centre position in the eye image over the first 30 s, to look for head settling.
3. **Progressive kappa update.**
   - Treat kappa as two angles (horizontal, vertical).
   - After each grid target i, compute a per-target estimate k_i: the median over frames after the settling window from step 1.
   - Update rule (a precision-weighted running mean, i.e. a simple Bayesian update): k̂ = (k_cal/σ0² + Σ k_i/σ_t²) / (1/σ0² + n/σ_t²).
   - σ_t is the target-to-target spread of k_i (from SIZES). σ0 is how much the calibration kappa is trusted; F27 suggests a large σ0, or simply drop k_cal once n ≥ 1.
   - Reject a target whose k_i lies more than 3 MAD from the current estimate, in the spirit of CalibMe's outlier removal.
   - Compare three variants: (i) the median of the k_i, (ii) the weighted update above, (iii) an exponential forgetting update k̂ ← (1−α)k̂ + α·k_i, which handles slow drift.
4. **Evaluation on held-out targets.**
   - **Test-then-train in recording order**: score each target with the kappa from the targets *before* it only, then add it. Plot the error against n and compare with today's fixed k_cal and with a fixed kappa from the first grid target.
   - Report the error on targets never used, as well as on other boards (fit on 1 m, test on 2 and 3 m), as E6 does. Keep in-sample and held-out numbers apart (Padikal 2025).
   - As a robustness check, use random orders of the 27 targets (as E6's random picks). The real order stays the main result, because time and order are mixed in it.
5. **Cheap protocol change to suggest.** Record the calibration fixation again at the *end* of each run, or add a second calibration fixation ~20 s after the first. That separates "first fixation" from "this recording step" directly.
