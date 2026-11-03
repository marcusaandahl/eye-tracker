# Two MSc projects, seven weeks

Marcus Aandahl · ITU Copenhagen · both hand in **Tuesday 15 December 2026**

---

## 1 · What I am building, and why there are two of them

**The shared starting point.** An eye tracker works out where a person is looking. It does this as a
chain of steps: photograph the eye → find the pupil in the picture → work out which way the eye is
pointing → work out what, in the world, that direction lands on. **Every step adds error.** Almost
everyone reports a single accuracy number at the end, which hides which step is actually to blame.

### Project A — measure the error at every step

Build a working eye tracker in which **each step can be swapped for a different method, and the
error that step adds can be measured on its own.**

**Goal: an error budget.** For each source of error, answer three questions — *how big is it?*,
*can it be corrected?*, and if not, *can it at least be measured and reported?*

**Why it matters.** A tracker that is 2° off might be limited by a weak pupil detector or by bad
geometry. Those need completely different fixes, and one number at the end cannot tell them apart.

*This is the engineering project — building and measuring, not discovering.*

### Project B — work out what simulations leave out

Here is a strange fact. Papers that build the **geometric** kind of eye tracker — the kind that
models the eyeball in 3D rather than fitting a curve to calibration dots — report **almost no error
when they test it in a simulation**. The same approach on real hardware is visibly wrong. **No paper
explains where the difference went.**

So the question is not *"is the geometric approach good?"*. It is:

> **What has to be wrong inside a simulation before it is as wrong as a real eye tracker — and
> wrong in the same _shape_?**

"Same shape" is the important bit. Not just *as big on average*, but wrong in the same way as the
viewing distance changes, as the gaze angle changes, and from person to person. A simulation that
reproduces the real curve has proved it contains the right mechanisms. One that only matches the
average has not.

**Goal: a list of the things that must be wrong, with sizes, validated against real measurements.**
Each candidate makes a *different* prediction, which is what lets the experiment fail:

| What is wrong | Realistic size | How it shows up |
|---|---|---|
| eyeball centre in the wrong place | ~1 mm | shrinks as you look further away |
| the eye's personal aim offset (kappa) is wrong | ~0.5° | the same at every distance |
| the cornea's bending of light is mismodelled | ~0.5–1° | grows as you look further off-centre |
| the camera is not quite where you think | mm, degrees | part of each of the above |
| lens distortion not corrected | pixels | grows toward the edge of the image |
| pupil detection is noisy, eyelids get in the way | sub-pixel | random, but **not** evenly random |
| the headset slips | mm | all of the above, drifting over time |

*This is the research project.*

### How they fit together

> **A is the instrument. B is the experiment it was built to run.**

And they meet at one exact place. The simulator starts where pupil detection ends — it hands you an
**ellipse**. So:

> **Project A measures how wrong that ellipse is on real images. Project B injects exactly that
> wrongness into the simulation.** It is row six of the table above.

One rig, one codebase, **one recording session**, two reports. Build once, report twice — this is
the only reason two projects fit in seven weeks.

---

## 2 · How the work is split, and why

This is the part that was wrong in the first draft of this page, so it is spelled out.

**The simulator cannot produce pictures.** PyEtSimul — the simulation framework already in the
repository — outputs *points*: the pupil outline, the pupil centre, the glints. It never produces an
image. So **the pupil detectors have nothing to look at inside it**, and building a photorealistic
eye renderer would be a whole thesis on its own.

That draws the line for us, cleanly:

| Step | Runs where | Why |
|---|---|---|
| ① **find the pupil** — EllSeg, Hough, radial symmetry | **real images only** — the OpenEDS dataset (done) plus footage from the rig | there is no picture in the simulator |
| ② **work out the direction** — one geometric model with switches | **simulation first**, one path repeated on the rig | only the simulator knows the true answer at every step |
| ③ **work out the distance** — known depth, learned correction, vergence, stereo, ray casting | **simulation only**, except *known depth* | the others need a second eye camera, two world cameras, or a depth sensor. We have none of them |

**On real hardware there is exactly one path**: EllSeg → geometric model → known depth. That is not
a limitation to apologise for — it is the **validation sample**. It is the column that says whether
the simulation is telling the truth.

### Three decisions that keep this inside seven weeks

**Swap one thing at a time, not everything against everything.** Three detectors × three models ×
five depth methods is 45 combinations. Instead: one **spine** (EllSeg → geometric → known depth),
then substitute a single component at a time. 3 + 3 + 5 = **11 runs**, same error budget.

**Step ② is one model with switches, not three models.** Refraction on or off, lens undistortion on
or off, glints on or off. Switches are exactly what an error budget wants, because each one isolates
one mechanism. *(This is also what "Świrski versus pye3d" really means — pye3d is Świrski plus the
refraction switch.)*

**Write the geometric model rather than installing one.** The ready-made library, `pye3d`, has no
build for this Mac and fails to compile. But the real reason is Project B: **you cannot inject "the
eyeball centre is 1 mm out" into a compiled black box that works the centre out internally.** B
needs an estimator we can reach inside. The library stays as an optional benchmark, not as the
instrument.

---

## 3 · The timeline

![](05-timeline.png)

**The one-third rule.** 48 days remain. **31 days to build (63 %)**, then a hard stop, then **18
days to write (37 %)**. The hard stop is the important part: **after Friday 27 November no new
results are produced.** Whatever exists on that day is what goes in both reports. Writing has
sunk more projects than building has.

Meetings with the supervisor are every second Friday at 11:00 — 30 Oct, 13 Nov, 27 Nov, 11 Dec.

---

## 4 · What has to exist, and when

| Date | Must exist by end of day | Why this one |
|---|---|---|
| **Fri 30 Oct** 👤 | Scope agreed — the three splits in §2 above. Camera collected and characterised. | Everything downstream depends on which rig we are actually building. |
| **Fri 6 Nov** 🔑 | 🔑 **The geometric model is written and passes the null test**: feed the simulation's own truth back in, get ≈ 0° out. | **The critical path.** Both projects hang off this one piece. Getting 0° is not the finding — it is the proof that the plumbing is right *before* anything is perturbed. |
| **Fri 13 Nov** 👤 | (a) The one real path running on rig footage — EllSeg → geometric → known depth, with one-dot personal calibration. (b) The error-injection layer, with the first two knobs (eyeball centre, kappa) and both of their signatures plotted. | A becomes a real tracker and B becomes a real experiment, on the same day. |
| **Fri 20 Nov** | Full sweep in simulation = **error budget v1**. Plus the real-versus-simulated comparison on the one shared path. | The first thing that can fail. Leaves one week to react if it does. |
| **Fri 27 Nov** 🔒 👤 | 🔒 **RESULTS FREEZE.** Every figure for both reports final, with repeats and error bars. | Walk into this meeting with the figure set that will be in the reports. |
| **Fri 4 Dec** | Both reports skeletoned: every section headed, every figure placed, shared chapters written. | Writing is assembly from here, not invention. |
| **Fri 11 Dec** 👤 | **Both complete drafts** handed to the supervisor. Not partial. | Last meeting. A draft handed in later cannot be acted on. |
| **Mon 14 Dec** | References, formatting, proofread. **No new content.** | |
| **🎯 Tue 15 Dec** | **Submit both.** | |

👤 supervisor meeting, 11:00 · 🔑 critical path · 🔒 hard stop

**The three risks, and what happens to them.**

- **The rig is late.** Project A keeps its simulated columns and the OpenEDS pupil results, which
  already exist. The real column becomes a smaller validation sample, stated honestly.
- **A result comes out negative.** Still a result: showing *why* a published method underperforms on
  real hardware is a finding, not a failure.
- **The error model matches too easily.** If three obvious mismatches reproduce the real curve on
  the first attempt, the finding is thin. The fallback deliverable is the **decomposition** — how
  much of the real error each mechanism owns — which is interesting either way.

---

*Detail behind all of this: [[00-READ-THIS-FIRST]] for the research in seven short pages,
[[LANDSCAPE]] for every method in pipeline order, [[ANSWERS]] for the specific questions.*
