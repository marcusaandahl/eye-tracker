# Realistic error sizes from the literature

*2026-12-01. Purpose: give the simulator a "realistic size" for each error it sweeps, to use until we have our own measurements and as a check on them. Primary sources only. Where a number was read off a plot, or reached us only through a summary or a citing paper, it says so. "Not verified" means we could not read the number in the primary source ourselves.*

Two terms used throughout:

- **Accuracy** is the average offset between where the tracker says you look and where you really look.
- **Precision (RMS-S2S)** is how much the gaze signal jitters during a steady fixation: the root-mean-square of the differences between one sample and the next.

## 1. Eyeball-centre (rotation-centre) error of 3D eye models

- **Świrski & Dodgson 2013** ([PDF](https://www.cl.cam.ac.uk/research/rainbow/projects/eyemodelfit/files/Swirski,%20Dodgson%20-%202013%20-%20A%20fully-automatic,%20temporal%20approach%20to%20single%20camera,%20glint-free%203D%20eye%20model%20fitting.pdf)): this paper reports **gaze error only, not eyeball-centre error in mm**. Conditions: images rendered in Blender (a head model with eyelashes and a dilating pupil), no user calibration. Mean ± SD gaze error: 1.68 ± 0.34° (edge-distance optimisation), 2.21 ± 0.16° (region-contrast optimisation), 2.69 ± 1.53° (model before optimisation), and 3.56 ± 4.24° for plain ellipse unprojection, which reaches up to 29° on a bad pupil fit. The paper does not state whether the renderer bends light at the cornea (not verified).
- **Dierkes, Kassner & Bulling 2018** ([DOI](https://doi.org/10.1145/3204493.3204525)) and **2019** ([DOI](https://doi.org/10.1145/3314111.3319819)), the basis of pye3d: the abstracts say that ignoring corneal refraction gives "systematic deviations" in eyeball position and gaze, and gaze errors of "several degrees". The 2019 abstract says that pooling pupil contours over time improves the eyeball-position estimate. Both papers are paywalled. **We could not read their mm figures for eyeball-centre error: not verified.**
- **No primary source we found reports a mm figure for real eyes**, because a real eye's rotation centre cannot be measured directly. Our own data give two indirect checks:
  - The repo's reasoning (landscape.md, not a measurement): getting the assumed 12 mm eyeball radius 8 % wrong moves the centre by about 1 mm.
  - On real data, pye3d's eyeball depth had an SD of 4.3 mm over one session (findings F12).
- **Effect in degrees on our rig** (findings F15, simulator, after the kappa fit at 1 m): a 2 mm error costs at most 0.21° at 0.5 m, 0.05° at 2 m and 0.04° at 3 m. Before the kappa fit, the error is roughly the offset divided by the distance (2 mm at 1 m ≈ 0.11°).

## 2. Kappa (angle between the optical and visual axis)

The **optical axis** is the eye's geometric axis, which pye3d measures. The **visual axis** runs through the fovea, the sharp-vision spot on the retina. The angle between them is called kappa (strictly it is angle alpha, but eye-tracking papers often call it kappa).

- **Direction (textbook value):** "the fovea falls about 4–5° temporally and about 1.5° below" the optical axis ([Guestrin & Eizenman 2006](https://vemlab.github.io/127.0.0.1/static/attachment/36.pdf), citing anatomy texts). With the fovea below, the visual axis points about 1.5° *up* and about 4–5° *nasally* (towards the nose) relative to the optical axis.
- **Population spread** ([Gharaee et al. 2014](https://pmc.ncbi.nlm.nih.gov/articles/PMC4341357)): **4.96 ± 1.38°** (mean ± SD). Conditions: 977 healthy adults aged 18–45, Orbscan II corneal topographer, one reading per eye. Right eye 5.16 ± 1.44°, left eye 4.78 ± 1.31°. The same paper cites a Tehran population-based mean of 5.46° (Hashemi 2010) and 5.22° (Basmak). Orbscan measures the size of the angle, not its horizontal and vertical parts separately.
- **Between-session repeatability:**
  - Gharaee et al. cite a study from their own centre that measured 4.97 ± 1.24° before eye surgery and 4.99 ± 1.10° six months later (96 eyes; quoted second-hand from that citing paper; not verified in the original).
  - A cataract-patient study measured kappa as an offset in mm, not as an angle: within-subject SD < 0.05 mm, and intraclass correlation (ICC) > 0.96 across sessions and operators ([PMC8976989](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8976989/); read only through a search summary, not verified).
  - So the anatomy is stable. What varies between sessions is how well kappa can be *estimated*.
- **Estimating kappa from one calibration point:**
  - A single-point-calibration remote tracker (2 cameras, several IR lights, corneal glints) reported RMS gaze errors under 12 mm at 65 cm, "about 1°", or 0.6–1° ([vemlab PDF](https://vemlab.github.io/127.0.0.1/static/attachment/32.pdf), most likely Guestrin & Eizenman, EMBS 2007; title not verified).
  - Guestrin & Eizenman 2006 report a preliminary single-point result below 0.68° (7.75 mm).
  - These errors include all error sources, so they are an upper bound on kappa-estimation error for that hardware. Our rig has no glints. Its kappa error is whatever the gaze error is at the calibration target, which kappa absorbs.
  - Our simulator (findings F15): a 0.5° kappa error gives 0.44–0.50° everywhere at the eye.

## 3. Pupil detection noise and eye-tracker precision

- **EllSeg** ([Kothari et al. 2021, arXiv](https://arxiv.org/abs/2007.09600), Table 5): median pupil-centre error at **320×240 input** (read through the ar5iv HTML version):

  | Dataset | Median pupil-centre error (px) |
  |---|---|
  | OpenEDS | 0.7–0.8 |
  | NVGaze | 0.3–0.5 |
  | RIT-Eyes | 0.7–1.0 |
  | LPW | 0.8 |
  | Fuhl | 1.7 |
  | PupilNet | 1.6 |

  These are the DenseElNet and RITnet ellipse-fit values. Centre-of-mass values for RITnet on Fuhl and PupilNet were 73 and 78 px, which are failures. On OpenEDS, 98 % of pupil centres were within 2 px. The paper gives no means, so the tail is not described. Our crop feeds EllSeg the eye at full resolution (findings F16), so these pixels are close to eye-camera pixels.
- **Classic detectors** ([ElSe, Fuhl et al. 2016, arXiv](https://arxiv.org/abs/1511.06575), Table 1): share of frames with the pupil centre within **5 px**.
  - On the Świrski 2012 dataset: Starburst 19 %, Świrski 77 %, ExCuSe 86 %, ElSe 82 %.
  - On the harder real-world sets (384×288, driving and outdoor): ExCuSe 34–82 %, ElSe 60–85 %.
  - PuReST numbers: not verified (paper not read).
- **Tracker precision:**
  - Pupil (Kassner et al. 2014, [arXiv](https://arxiv.org/abs/1405.0006)): accuracy 0.6°, precision **0.08°** (2D pipeline, conditions not given in the abstract).
  - [Pupil Core docs](https://docs.pupil-labs.com/core/best-practices/): 2D pipeline "< 1°" accuracy under ideal conditions; 3D pipeline (pye3d) about **1.0–2.0°**.
  - [Ehinger et al. 2019](https://peerj.com/articles/7086): accuracy 0.82° (Pupil Labs) vs 0.57° (EyeLink 1000), N = 15 (seen only in a search summary; precision values not verified).
  - Niehorster et al. 2020 (see §6) give no precision numbers in the text, only that Tobii and Grip were noisier.
  - Cross-check on our own data (findings F13): **1–1.5° gaze spread** when EllSeg holds the pupil, and much more when it jumps between the pupil and an iris patch.

## 4. Rig and camera extrinsics (camera positions and tilts)

An **extrinsic** is a camera's position and tilt relative to the rest of the rig.

- **Hand measurement with a tape:** for a class II tape, the legal maximum error is ±(0.3 + 0.2·L) mm with L in whole metres, so **±0.5 mm** for anything under 1 m ([OIML R 35-1:2007](https://www.oiml.org/en/files/pdf_r/r035-1-e07.pdf)). We read this formula only through secondary copies, not in the official text: not verified. This bounds the scale, not the human: finding a camera's optical centre and sighting along a ruler is likely the larger error (millimetres; no primary source found).
- **Tilt by hand:** no primary source found. A ±1° guess is reasonable, and our sweep (findings F15) shows that 1° of scene-camera tilt costs at most 0.15°.
- **Eye-to-scene camera calibration in head-mounted trackers:** we found **no primary source reporting a number in mm or degrees**. Commercial systems hide it inside the gaze calibration. One stereo platform uses a checkerboard on a mirror, but reports no figure ([arXiv 2604.24331](https://arxiv.org/abs/2604.24331)). Our sweep: a scene camera 5 mm off in height costs 0.22° at 0.5 m and 0.17° at 3 m, and nothing at the 1 m calibration distance.

## 5. AprilTag pose and depth error

- **Olson 2011** ([PDF](https://april.eecs.umich.edu/pdfs/olson2011a.pdf)), ray-traced images at 400×400 px with f = 400 px: orientation error below about 0.2° up to 60° off-axis, read from Fig. 9. The distance error versus range is shown only as a plot (Fig. 10), with no printed numbers. The authors warn that real-world performance "will be lower" (noise, lens distortion, a tag that is not flat).
- **Wang & Olson 2016, AprilTag 2** ([PDF](https://april.eecs.umich.edu/pdfs/wang2016iros.pdf)):
  - Simulation: position error near zero at 0–10 m, below about 0.5 m out to ~20 m (read from Fig. 5). The tag size used in simulation is not stated.
  - Orientation error: about 1.5–1.9° when the tag faces the camera, and 0.3–0.6° when the tag is turned 20–70° away (Fig. 6). A tag seen head-on gives a poorly determined orientation.
  - **Real data, closest to our case:** a 0.167 m tag, Point Grey camera at 1296×964, images rectified, ground truth from a laser tape at 0.6–7 m. The estimated distance lies on the true-distance line to about 4 m, within what the plot can show (~0.1 m) (Fig. 9). No numeric table is given.
- **Krogius et al. 2019, AprilTag 3** ([PDF](https://april.eecs.umich.edu/media/pdfs/krogius2019iros.pdf)): reports speed and detection rate only (4 cm tags at 20–160 cm). **No pose-accuracy numbers.**
- **Abbas et al. 2019** ([DOI](https://doi.org/10.3390/s19245480), Table 3, via Europe PMC full text):
  - Conditions: a monocular camera pointed at the tag centre, Vicon motion-capture ground truth, family 36h10. Tag size and camera resolution were not found in the text we read.
  - **Depth error** ≤ 0.5 cm at 0.3 m, ≤ 1.3 cm at 0.5 m, ≤ 1.0 cm at 0.7 m. Lateral error up to 2.3 cm.
  - When the camera is yawed 20° off the tag, lateral errors reach about 16 cm at 0.7 m. Yaw is the main source of error.
- **Scaling to our tags (our derivation, not from a paper):** depth comes from apparent size, so the depth error δz ≈ z²·δs / (f·S). Here S is the tag size, f the focal length in px and δs the error in apparent size in px.
  - With f ≈ 1000 px (illustrative) and δs = 0.1 px: 77 mm tag ≈ 1.3 / 5.2 / 11.7 mm at 1 / 2 / 3 m; 164 mm tag ≈ 0.6 / 2.4 / 5.5 mm.
  - The error grows with distance squared.
  - Our own synthetic check (findings F9): 2.3 mm at 1 m for the 77 mm tag with AprilTag corner refinement, and 14.6 mm with OpenCV's default (no refinement).

## 6. Corneal refraction and slippage

- **Refraction:**
  - Dierkes et al. 2018 say ignoring it costs "several degrees" (abstract; exact figures not verified).
  - Our findings F2 show the size of pye3d's correction when it is applied to a cornea-free synthetic eye: **4–12°** gaze and the eyeball **9.3 mm** deeper. This is roughly the size of the refraction effect that pye3d expects to undo, at 40–55° off the camera axis.
- **Slippage** ([Niehorster et al. 2020](https://doi.org/10.3758/s13428-019-01307-0), via [Europe PMC](https://www.ebi.ac.uk/europepmc/webservices/rest/PMC7280360/fullTextXML)). Conditions: 9 participants, targets at 1.5 m out to 17° horizontally and 11° vertically. Participants moved the tracker **1–2 cm at about 1 Hz** by hand; the slip was not measured in mm.
  - Baseline gaze deviation: Tobii Glasses 2 0.8°, SMI 1.0°, Grip 1.1°, Pupil Labs 3D 1.8°.
  - **While the tracker moved:** Pupil Labs 3D 7.6–9.2°, SMI 15–26°, Tobii 1.4–1.5°, Grip 1.6–2.0°.
  - Raising the eyebrows: Pupil Labs 3D 4.8°.
  - A chin rest removes most of this, but the eye can still shift a few mm in the rest (no source found).

## Summary

| Error source | Realistic size (range) | Source | Conditions | Notes for our rig |
|---|---|---|---|---|
| Eyeball-centre estimate | ~1 mm (reasoned); no measured mm value found | Świrski 2013 (gaze 1.7–2.7°, synthetic); Dierkes 2018/19 (mm not verified) | Rendered images, no calibration | Sweep 0–5 mm. 2 mm → ≤ 0.21° after the kappa fit (F15). Real session depth SD 4.3 mm (F12) |
| Kappa, population | 4.96 ± 1.38° (size); ~4–5° nasal, ~1.5° up | Gharaee 2014; Guestrin & Eizenman 2006 | 977 adults, Orbscan II; anatomy texts | Starting value for the simulator: (5°, 1.5°) as now |
| Kappa, 1-point estimate | 0.6–1° RMS total gaze error | Guestrin & Eizenman single-point papers | Remote tracker with glints, 65 cm | Upper bound. Sweep the kappa error 0–1.5°; 0.5° → 0.44–0.50° (F15) |
| Pupil-centre noise (EllSeg) | 0.3–1.7 px median | Kothari 2021 Table 5 | 320×240 input, 6 datasets | Add 0.5–2 px Gaussian, plus a separate "wrong blob" outlier mode (F12/F13) |
| Pupil-centre (classic) | 19–86 % of frames within 5 px | Fuhl 2016 (ElSe) Table 1 | 384×288 and Świrski set | Shows the heavy tail that a Gaussian misses |
| Tracker precision | 0.08° (Pupil 2D); 3D accuracy 1–2° | Kassner 2014; Pupil Core docs | Lab, ideal conditions | Ours: 1–1.5° spread at a good fixation (F13) |
| Rig position by hand | ±0.5 mm (tape scale) + mm (sighting) | OIML R 35-1 (not verified) | Class II tape < 1 m | Sweep 0–10 mm. 5 mm → ≤ 0.22° (F15) |
| Rig tilt by hand | ~1° (no source) | none found | – | 1° → ≤ 0.15° (F15) |
| AprilTag depth | ≤ 1.3 cm at 0.3–0.7 m; on-line to ~4 m (plot) | Abbas 2019; Wang & Olson 2016 | Vicon truth; 0.167 m tag at 1296×964 | Scales with z²: ~1–12 mm at 1–3 m for our tags (derived) |
| AprilTag orientation | 0.2–1.9° | Olson 2011; Wang & Olson 2016 | Ray-traced | Worst when the tag faces the camera |
| Corneal refraction | "several degrees" | Dierkes 2018 abstract | Synthetic | pye3d's correction is 4–12° / 9.3 mm (F2) |
| Slippage | 1–2 cm induced → 7.6–9.2° (Pupil 3D) | Niehorster 2020 | 9 participants, 1.5 m | A chin rest makes this small; not modelled |
