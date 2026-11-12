> **Note (2026-11-12):** written before the scoping decisions. Where it disagrees with DECISIONS.md or the PRDs, those win.

## The chain

An eye tracker answers *where is this person looking?* in three steps. Each step takes what the
previous one produced:

> **a photo of the eye** → ① **where the pupil is** → ② **which way the eye points** → ③ **what it
> is pointing at**

Step ① is a computer-vision problem. Step ② is geometry. Step ③ is the hard one, because a
direction on its own cannot tell you *how far along it* to stop. That missing distance is called
**d₂**, and most of this page is about it.

**Project A** makes all three steps swappable so each one's error can be measured separately.
**Project B** is about step ③.

---

# ① Finding the pupil

**Input:** one infrared photo of the eye. **Output:** an ellipse — the outline of the pupil.

The pupil is a black circle, but the camera sits off to one side, so it photographs as an **ellipse**
(a squashed circle). Worse, the eyelid and the eyelashes usually cover part of it. The job is to
find the full outline anyway.

### EllSeg — our choice

*Kothari, Chaudhary, Bailey, Pelz & Diaz, 2020*

**What it does.** A neural network that outputs the pupil and iris as complete ellipses.

**How it works.** Most methods label the pixels they can *see* and fit a shape to those. EllSeg is
trained differently: it is shown images where part of the pupil is hidden, and taught to output the
**whole ellipse anyway** — including the part behind the eyelid. It predicts the five numbers that
define an ellipse directly, rather than a pixel mask you then have to fit.

**What it adds.** Robustness to occlusion. Its authors report at least a **10 % higher pupil-centre
hit rate** within a two-pixel margin versus standard eye-part segmentation. On our own 100-image
OpenEDS test it is the clear winner (centre error **0.053** versus 0.144 and 0.798 — lower is
better).

**Why it matters for Project A.** Blinks and partial occlusion are *the* error source that the
standard eye-tracking error taxonomy has no category for. Starting from the detector that is
explicitly built for occlusion means we are measuring a real system's weak points, not a straw man.

### Edge-based detectors — the classical state of the art

*ExCuSe 2015 → ElSe 2016 → PuRe 2018; Fuhl, Santini et al.*

**What they do.** Find the pupil outline without any training data.

**How they work.** All three share one recipe: detect edges in the image, discard the edge segments
that cannot plausibly be a pupil, then fit an ellipse to what remains. They differ in how they
choose. **ExCuSe** keeps the longest edge segment that surrounds a dark area. **ElSe** filters the
edge image and scores candidate ellipses. **PuRe** adds a **confidence measure**, so it can say *how
sure* it is — which matters, because a tracker that knows it is unsure can discard the frame.

**What they add.** No training, no GPU, and no dependence on having seen a similar eye before — a
neural network can fail silently on an eye unlike its training set. They are the honest baseline for
"is the deep-learning model actually earning its keep?"

### Hough circles and radial symmetry — the floor

**What they do.** The textbook answers.

**How they work.** **Hough circles**: every edge pixel votes for all the circles it could belong to,
and the circle with the most votes wins. **Radial symmetry**: look for the darkest roughly-round
blob.

**What they add.** Nothing, as results. They are **discovery material** — they show *why* the better
methods win, which is a teaching point in Project A, not a contribution.

---

# ② From an ellipse to a direction

**Input:** the ellipse. **Output:** a **ray** — a line in 3D saying *from here, pointing that way*.

There are two philosophies here, and they fail differently.

### The 3D eye model — our choice

*Świrski & Dodgson 2013, then Dierkes, Kassner & Bulling 2018/19 → shipped as **pye3d***

**What it does.** Builds a 3D model of the eyeball from the video, and reads the gaze direction off
it. No per-user calibration of the mapping at all.

**How it works.** The trick is to run the camera backwards. A circle seen at an angle makes an
ellipse — so given the ellipse, you can work out which way the circle must have been facing. Two
problems come free with that:

- Two different orientations make the *same* ellipse. Solved by knowing roughly where the eyeball's
  centre is: the pupil must face **away** from it.
- A small near circle and a big far circle also make the same ellipse. Solved by **assuming the
  eyeball is 12 mm in radius**. (Remember this assumption — it is the weak point.)
	- This is where we can use distance to found pupil centre possibly?

Where does the eyeball centre come from? Every pupil ellipse gives a *line* in the image that must
pass through it. Collect hundreds of frames, intersect the lines, and the centre falls out. So the
model builds itself from ordinary use.

**What Dierkes added.** The camera never actually sees the pupil — it sees a distorted image of it,
bent by the cornea like a spoon in a glass of water. Świrski's model ignores this and is therefore
systematically wrong by **several degrees**. Dierkes fixed it with a move worth remembering:
*simulate* an eye with known truth, run the broken estimator on the simulated pictures, record how
wrong it was, and subtract that. Learn the shape of the mistake in simulation; remove it in reality.

**The one thing still calibrated: kappa.** Your eyeball does not point where you are looking. The
sharp part of the retina sits slightly off-centre, so your *line of sight* is about **5° away** from
where the eyeball is aimed. That offset is personal and permanent — so it needs **one** calibration
dot, once per person, and crucially **it stays valid even if the headset slips**, because it belongs
to the person and not to the hardware.

**What it adds.** Almost nothing is fitted, so almost nothing goes stale. That is the whole argument
for this branch.

### Glints

*Guestrin & Eizenman 2006 — the canonical derivation*

**What it does.** Uses reflections to pin down the eye's geometry directly.

**How it works.** Shine infrared lights at the eye. Each produces a bright dot — a **glint** — on the
cornea. Where those dots sit tells you where the cornea is in 3D, which anchors the eye model
without having to infer it over time.

**What it adds.** Immediate accuracy, and a clean trade: *more cameras and more lights buy you fewer
calibration points.* One camera and one light means the head must stay still; multiple cameras and
multiple lights allow free head movement with a **single** calibration point.

**What it cannot do.** Give you kappa. Glints bounce off the *outside* of the eye; kappa is set by
where the fovea sits *inside* it. No reflection can see that. So glints and the one-point
calibration are complementary, not competing — they fix different halves.

### Fitted mapping — the other philosophy

*Narcizo, dos Santos & Hansen 2018, 2021 (the supervisor's group)*

**What it does.** Skips the geometry entirely and learns the relationship from examples.

**How it works.** Show the user nine dots. Record where the pupil sits for each. Fit a curve from
"pupil is here in the eye image" to "person is looking there". Then apply that curve to every later
frame. Their 2021 work improves it in two ways: **normalisation** (first squash the nine recorded
points onto a standard square, so the result no longer depends on exactly where the camera was
bolted) and **undistortion** (straighten the remaining bow in that pattern using the same maths
used to correct camera lenses).

**What it adds.** It is simple, fast, needs no 3D model, and it works well: they moved real users
from 32 % to **62 %** of estimates within half a degree.

**Its weakness, and it is structural.** Everything is fitted *once*, describing the geometry that
existed during calibration. Move the headset, or move your head, and the fitted curve describes a
world that no longer exists. In simulation they reach 98 %; on 83 real people, 62 %. **That gap is
the honest measure of the approach.**

---

# ③ Finding the distance — d₂

**Input:** the ray. **Output:** a point in the world.

**This is where parallax error lives, and it is the whole of Project B.**

Here is the problem in one image. The tracker has two cameras: one on your eye, one looking out at
the world. They sit a few centimetres apart — call that gap **b**. Hold your gaze still and imagine
a near object and a far object both exactly on your line of sight. Your eye cannot tell them apart.
But the world camera, a few centimetres to the side, sees them in **two different directions**. It
must choose. Whichever distance you calibrated at is the one it gets right; everything else is
wrong, by

```
error ≈ b × ( 1/d_view − 1/d_calibration )
```

With a 5 cm gap calibrated at 2 m: **4.3° wrong at half a metre.** That is enough to point at the
wrong word on a page.

The seven answers below are in order of increasing honesty — and increasing cost.

### 1. Just assume it — the baseline to beat

**What it does.** Nothing. Pretends everything is at the calibration distance.

**Why it is here.** Because Project B needs a system that **visibly suffers** the problem, measured,
before any fix can claim to have improved anything. This is that system, deliberately built.

**Worth noting:** if you never calibrate for depth at all, `1/d_calibration` goes to zero and the
formula collapses to the single term **`b / d_view`** — always positive, worst up close, fading with
distance. For a world camera that was never tied to a plane, that is the honest description.

### 2. Tell it the distance

*Narcizo & Hansen 2015 — depth compensation for sports analysis*

**What it does.** Corrects the error exactly, provided you already know how far away the target is.

**How it works.** The formula above has two unknowns. Supply the distance by hand and it becomes
arithmetic.

**What it adds.** Proof that the geometry is understood, and an **upper bound**: this is the best
any depth-based fix could possibly do, because the depth here is perfect.

**What it costs.** It only works where you control the scene. Step outside the lab and you no longer
know the distance.

### 3. Calibrate at several depths

*Mansouryar, Steil, Sugano & Bulling 2016* ⚡

**What it does.** Avoids measuring the distance by calibrating at more than one.

**How it works.** Run the nine-dot routine at three distances instead of one, then blend between
them. The tracker is now right at three depths instead of one, and less wrong in between.

**What it adds.** A fix that needs **no extra hardware at all** — just a longer calibration. Their
test is also the closest published match to our rig: monocular, head-mounted, 14 people, five depths
between 1 and 2 m.

**Why it matters more than it looks.** They also tested the fully-3D route, and reported that it
*"theoretically eliminates parallax error in simulation but proves difficult to achieve reliably in
real-world conditions."* Hold that thought.

### 4. Let a network learn it

*CorNN / CalNN, Neural Computing and Applications, 2025*

**What it does.** Learns the distance-related error instead of modelling it.

**How it works.** Two networks. **CorNN** is trained on thousands of examples until it can predict
the bias caused by viewing distance — parallax and lens distortion together — and subtract it.
**CalNN** separately improves the per-person calibration. The training data was collected by a
**robot**, so the ground truth is dense and automatic.

**What it adds.** The current state of the art, on real hardware (Pupil Labs Invisible, 11 wearers),
with the biggest gains **at short range** — exactly where the `1/d` law says the error is worst.

**The caveat.** The preprint is titled *"...Using Distance Information"*, which suggests the distance
is an **input** rather than something the network infers. If so it is closer to method 2 than it
first appears. ⚠️ Unresolved — the full text is paywalled.

### 5. Both eyes — vergence

*Cerrolaza et al. 2016*

**What it does.** Measures the distance using your own two eyes.

**How it works.** Your eyes cross inward for near things and straighten for far ones. Track both,
work out where the two rays meet, and that meeting point *is* the distance. No scene knowledge
needed.

**What it adds.** The first genuine **measurement** on this list, and it comes free with a second eye
camera. It also solves kappa for free, via the same geometry.

**Where it breaks, and this is decisive.** The crossing angle shrinks towards zero as things get
further away, so the estimate becomes very noisy at distance — a VR study found vergence
**unreliable beyond roughly 3 m**. There is a second problem: a 2026 study measured that **pupil
size contaminates the vergence estimate** by up to several degrees per millimetre of pupil
diameter, differently for different people.

**Our position:** off by default, available as an option for close-range work.

### 6. Two world cameras — stereo

*Gibaldi, DuTell & Banks 2021* ⚡

**What it does.** Measures the distance with cameras instead of eyes.

**How it works.** Fit **two** outward-facing cameras a known distance apart. The same object lands on
different pixels in the two images, and the size of that shift gives the distance — the same trick
your two eyes use, done in hardware.

**What it adds.** The cleanest available measurement, and an important claim: once you have the
distance *and* the eye's position properly in 3D, going fully "3D-to-3D" gives **angular error close
to zero even with only one calibration depth.** In other words, the problem dissolves.

**What it costs.** A custom stereo rig, and calibration between three cameras.

### 7. Ray casting — ask the world — our choice

*the standard method in VR; Frontiers in Virtual Reality 2022; Pfeiffer 2013; Gaze3DFix 2018*

**What it does.** Gets the distance from the scene itself rather than from the eyes or a second
camera.

**How it works.** Give the world camera the ability to measure depth. Then take the gaze ray and
**follow it outward until it hits something**. Where it first meets a surface is the gaze point, and
the distance falls out as a by-product — you never had to estimate it.

**What it adds.** It needs no second eye, and it does not degrade with distance the way vergence
does. A VR study compared it directly against vergence and **recommended ray casting**, precisely
because vergence failed for distant targets.

**The subtlety that matters, and it is easy to get wrong.** There is a naive version — convert the
gaze into a pixel in the world image, then read the depth at that pixel. That is broken, because the
parallax error happens *before* the depth lookup, so you read the depth of the wrong pixel, possibly
of a completely different object. The correct version never forms a 2D point at all: it marches the
**3D ray** through the depth data. Then parallax never enters, because the world camera is used only
as a **depth source**, never as the frame the gaze is measured in.

**Where it actually gets hard.** Ray casting adds no error of its own — it *inherits* the ray's
error and amplifies it by the scene's shape. For a ray wrong by `Δθ`, hitting a surface at distance
`d` and at angle `φ` from straight-on:

```
distance error ≈ d · Δθ · tan φ
```

At 1 m with a 1° ray: **0 mm** error head-on, **30 mm** at 60°, **99 mm** at 80°. Same ray, same
target distance — the tilt of the surface alone changes the answer by two orders of magnitude. That
sensitivity is a real, measurable, unpublished curve, and Project A's instrument is exactly what
measures it.

### A door we closed: the pupil near response

Your pupil also constricts slightly when you look at something near. Could that give the distance?
**No — checked and ruled out.** The constriction is **transient**: it fires on the *change* and then
fades. A VR study tested fixation at 1.5, 1.75, 2, 3 and 4 m and found **no significant difference
in average pupil size between them.** It is also triggered by the eyes crossing, so it carries
nothing that vergence does not already carry, only weaker.

---

# The contradiction — and why Project B exists

Put two of the entries above side by side:

|                                 | Says                                                                                 |
| ------------------------------- | ------------------------------------------------------------------------------------ |
| **Gibaldi+ 2021** (method 6)    | going fully 3D makes parallax error **≈ zero**, even calibrated at one depth         |
| **Mansouryar+ 2016** (method 3) | true in simulation, but **"difficult to achieve reliably in real-world conditions"** |

**Both are published. Neither explains the other.** That unexplained gap is the opening.

**Our candidate explanation.** The geometric route is not error-free — it just has *different*
errors, and in simulation they are zero. A ray has a start and a direction, and both can be wrong:

- **Wrong start.** Remember the 12 mm eyeball assumption from step ②? Get it wrong by 8 % and the
  eyeball centre is misplaced by about **1 mm**. A ray starting 1 mm off is *exactly the same physics
  as parallax* — it is a tiny extra gap `b`, obeying the same `1/d` law. So geometry does not escape
  parallax. **It shrinks the lever arm from 50 mm to about 1 mm.**
- **Wrong direction.** Get kappa wrong by half a degree and you are half a degree wrong **at every
  distance**. A flat floor that no amount of good geometry removes.

So the honest statement is: **going geometric does not remove the dependence on distance — it
re-expresses it**, as a 50× smaller distance-dependent term plus a new distance-independent floor.

⚠️ This is reasoning, not a result. The 1 mm and 0.5° are plausible estimates, not measurements.
**Measuring what they really are, on real hardware, is Project B.**

---

# Where that leaves us

| Step | Our choice | Why |
|---|---|---|
| ① pupil | **EllSeg** | built for occlusion, and occlusion is the error nobody counts |
| ② direction | **pye3d** (3D eye model) | almost nothing fitted, so nothing goes stale; one calibration dot |
| ③ distance | **ray casting**, simulated | does not degrade with distance; needs no second eye; the hardware version is next semester |
| — | a **deliberately broken** fitted baseline | so "we improved it" has a number to improve on |

**What Project B actually produces:** both architectures on one rig, error measured against viewing
distance, and the **crossover** — the distance at which each one wins.
