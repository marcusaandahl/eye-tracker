#import "../shared/preamble.typ": *
// Condensed version of main.typ (researcher, 10 Dec): 15-25 pages, the vital parts only, no repetition, simple sentences.
// Writing rule: one sentence per line, an empty line between paragraphs. No "we" or "I".
#show: report.with(
  title: "How far is a perfect simulation from a real eye tracker?",
  author: "Research Project MSc Computer Science 2026
  IT University of Copenhagen
  
  Marcus Andreas Aandahl (maraa@itu.dk)\nSupervisor: Dan Witzner Hansen (witzner@itu.dk)
  
  Project can be seen on GitHub:
https://github.com/marcusaandahl/eye-tracker",

  date: "Draft, " + datetime.today().display()
  )

#pagebreak()

#abstract[
A perfect simulation of a physical eye tracker gives a near-zero error, whilst the real tracker it copies is about 3° off.
To find out what explains the difference, a simulator was built as a copy of a home-made chin-rest rig, so that simulated and real sessions run through the same processing code.
Error sizes were measured on the real rig, from five people's repeat sessions, and then put into the simulation, first one at a time and then all together.

On their own, four errors come near a third of the real error: noise in the angle and in the axes of the pupil ellipse, and a wrong kappa, horizontally and vertically.
All twelve errors simulated together explain about 60--65% of the real error, and every error would have to be about 1.6--1.7 times larger for the simulation to match.

Scaling the errors up is, however, not enough.
The real error also has shapes the simulation cannot make: a lean set at the moment of calibration (in one of the five participants), a pattern by gaze direction that differs in strength between people, and a steady part whose source could not be found.
Every eye-model method tried worked on the simulated eye and failed in the same way on real sessions, which points at two things the simulation is missing: the cornea, and a pupil that changes size.
]

#pagebreak()

#outline(depth: 2)

#pagebreak()

// =====================================================================
= Introduction <sec:intro>
An eye tracker reports where a person is looking.
Its error is _the angle between where it says the person looks and where the person really looks_, and is usually a few degrees.

Simulations are common in eye tracking @bohme2008simulating.
Synthetic eye images are used to train and test pupil detectors @kim2019nvgaze @nair2020riteyes @wood2016unityeyes, and simulated eyes, whose true position and gaze are known, are used to check gaze methods.
Fed perfect simulated data, a gaze method usually comes out exact, which says little about how it fares on real people.
#cite(<mansouryar2016>, form: "prose") found a geometric method that was exact in simulation but more than 10° off on real data.
Such gaps are usually reported as one number, and are rarely broken down, error by error, on a real rig.

A simulation that is wrong in the same way as reality would be useful.
It could predict a design's error before it is built, give an error budget, and show which errors are worth fixing.

== Research question
#align(center)[
_What has to be wrong inside a simulation before it is as wrong as a real eye tracker, and wrong in the same shape?_
]

"In the same shape" refers to the fact that the error should not only have the same size, but also grow and change in the same way, over distance and over the direction of gaze.

== Approach and contributions
The project was approached in four steps:
+ Build a simulator as a copy of a real rig, and a perfect session is checked to give no error through the real processing code.
+ Measure realistic error sizes on the real rig, from repeat sessions of the same people.
+ Put these errors into the simulation, one at a time and all together.
+ The gap that remains between simulation and reality is studied, in size and in shape.

The project contributes with:
- A simulator of the rig and its recording protocol, identical to the real pipeline.
- Realistic error sizes from five people's repeat sessions.
- The cost of each error on its own, and of all of them together in 200 simulated people.
- The shape of the error that remains, and which parts of it the simulation can and cannot make.
- A session explorer. An interactive page that shows a real or simulated session in 3D, with sliders called knobs, that put errors in and show their effect in-place.

The rig and the real measurements come from a companion project, realized in parallel to this on, called _"Seeing the error: a physical gaze-estimation pipeline with swappable parts"_, referred to as the companion report.

== Structure of the report
@sec:background explains how an eye tracker works, which errors it has, and how simulation is used in the field, as to establish common ground between the reader and the author.
Thereafter, @sec:simulator describes the simulator built for the project, whilst @sec:method describes the methodology used throughout the project, along with the real data and the tests.

@sec:results then presents the results of each test, which @sec:discussion discusses, and critically question what they mean and what limits them.

Finally, @sec:conclusion answers the research question and suggests future work.

// =====================================================================
= Background <sec:background>
This section gives the background needed to follow the report.
For a broader overview of the field, see #cite(<hansen2010beholder>, form: "prose").

== How a video-based eye tracker works
Most eye trackers film the eye and work out where the person looks in three steps @hansen2010beholder  as shown in @fig:chain:
#figure(
  image("../shared/img/kappa.pdf", width: 95%),
  caption: [The steps of the chain on the project's rig: EllSeg finds the pupil ellipse, pye3d turns it into the optical axis, and the personal angle kappa turns that into the visual axis.],
) <fig:chain>
1. The pupil is found in the eye image, and an ellipse is fitted to its outline, since a circle seen at an angle looks like an ellipse. Here, this is done by the ellipse segmentation model EllSeg @kothari2021ellseg.
2. The ellipse is turned into the direction the eye points, the _gaze ray_. Here, this is done by pye3d, a _geometric model_ (explained further in @sec:geo).
3. The gaze ray is turned into a _gaze point_ in the world, which requires knowing how far away the person looks.

The rig has an _eye camera_ filming the eye at close range, and a _scene camera_, filming what the person sees.
The setup is essential much like a head-mounted eye tracker.
Unlike a worn tracker though, it stands on a table, and the person rests their chin on a mount.
The eye is lit by four infrared lights, in which the pupil stands out whatever the colour of the eye.

== The eye, kappa and the cornea <sec:kappa>
The eye's _optical axis_ runs through the centre of the eyeball and the centre of the pupil, and is what a camera can measure.
However, this is not where the person looks.
That is called the _visual axis_, through the _fovea_, the spot of sharp vision at the back of the eye (@fig:kappa-eye).

#figure(
  image("../shared/img/kappa-eye.svg", width: 85%),
  caption: [The eye cut in half, not to scale, showcasing Kappa between optical and visual axis.],
) <fig:kappa-eye>

The two differ by an angle called _kappa_, about 5° in adults @gharaee2014kappa.
Kappa differs between people and cannot be seen in an image, so it is usually found via _calibrating_.
This is done by having the person look at a target at a known position, from which kappa is set to the angle between the measured optical axis and the true direction of the target.

The _cornea_ is the clear dome at the front of the eye, and bends light like a lens.
An external camera therefore sees a magnified and shifted pupil, more so the further the eye turns away from the camera @dierkes2018.

The pupil also changes size with light and viewing distance, and its centre moves slightly when it does.
This can also shift the measured gaze, even though the eye has not turned. This is called the _pupil-size artefact_ @drewes2014psa.

== Geometric gaze estimation <sec:geo>
Since the pupil stragiht-on is essentially a circle, the shape of the pupil as an ellipse can tell how the pupil is oriented.

Within geometric gaze estimation, this is used over many frames, in which the eye looks in different directions, to give the most plausible eyeball on which the pupil ellipses could have been moves @swirski2013.
Seen from the eye camera, each ellipse's short axis points towards the eyeball's centre, so the lines along the short axes of many ellipses meet there, as showcased in @fig:eyeball-fit:

#figure(
  image("../shared/img/eyeball-fit.svg", width: 85%),
  caption: [Pupil ellipses in the eye image, one per frame, as the eye looks in different directions. Each ellipse is flatter the further the eye looks away from the camera, and its short axis, extended, points towards the eyeball's centre. Many ellipses together therefore give the eyeball @swirski2013.],
) <fig:eyeball-fit>

Once the eyeball is known, each new ellipse gives the optical axis.
They do so by simply finding out where on the eyeball the newest pupil ellipse fits best given its shape.

A geometric model called pye3d also adds correction for the cornea, learned on simulated eyes with a cornea @dierkes2018 @dierkes2019.
From there on, kappa can then be used to turn the optical axis into the visual axis, or gaze ray in other words, from which the gaze point is put at a chosen depth.

== Parallax <sec:parallax>
In the rig scene camera sits about 20cm above the eye.
Two points on the person's line of sight, one near and one far, therefore lie in the same direction from the eye, but in different directions from the scene camera, as showcased in @fig:parallax.

#figure(
  image("../shared/img/parallax.svg", width: 90%),
  caption: [Parallax, seen from the side and not to scale. A person looks at the target T on the 3m board. If the gaze point is put at the right depth, it lands on T, but if it is put at 1m, it lands at P. From the point of view of the eye, the two gaze points lie in the same direction, but from the scene camera, a distance $b$ above the eye, they do not.],
) <fig:parallax>

If the gaze point is put at the calibration depth $d_"cal"$ instead of the target's true depth $d$, the scene camera, a distance $b$ from the eye, sees it shifted by about $b(1\/d_"cal" - 1\/d)$ @mardanbegi2012parallax.
This _parallax error_ is zero at the calibration depth, and grows away from it.

== Simulation in eye tracking <sec:sim-lit>
Simulations in eye tracking come in two flavors:
- _Image-based_ simulations render eye images, so that pupil detectors can be trained and tested on known answers @kim2019nvgaze @nair2020riteyes.
- _Geometric_ simulations leave out the images and produce the pupil ellipse directly from a known eye @bohme2008simulating.
The latter is enough to test everything after the pupil detector, and is the kind built in this project.

Both kinds usually leave out what is hard to model: the cornea, the eyelids, a pupil that changes size, and movement of the person.
#cite(<mansouryar2016>, form: "prose") found that a fully geometric method, which in simulation removed parallax, was more than 10° off on real data. It was also found that a fitted mapping calibrated at several distances usually did better.
Similarly, #cite(<narcizo2021>, form: "prose") report a far higher share of accurate gaze estimates in simulation than on real participants for their fitted mapping.

These gaps are, however, usually reported as a single number, without being broken down into its causes, which is what this project seeks to do.

== Error sources, their shapes and sizes <sec:shapes>
Each error has a _shape_, which this report defines as the way the rror grows, shrinks or stays the same over distance and over the direction of gaze.
Comparing shapes, and not just sizes, is what can help tell the sources apart.
The sources of error considered in this project include:
- *A wrong kappa* (@sec:kappa) turns every gaze direction by the same angle, so its error is the same at every distance.
- *A wrongly placed eyeball or scene camera* is a small offset in millimetres. The calibration mostly hides it at the calibration distance, since it will for the most part be baked into the calibrated kappa. However, away from that distance, it is expected to grow the same way as the parallax by $o (1\/d_"cal"-1\/d)$ where $o$ is the offset.
- *A gaze point put at the wrong assumed depth* gives the parallax error in the format $b (1\/d_"cal"-1\/d)$.
- *A mismodelled cornea* gives an error that grows with how far the eye turns away from the camera. This is expected since the cornea bends the light more, the more obliquely the camera looks through it.
- *Noise in the pupil detection* is random from frame to frame.
- *Head movement and slippage* moves all of the above over time @niehorster2020slippage.

// =====================================================================
= The simulator <sec:simulator>
The simulator is a copy of the real rig.
It uses the rig's measurements and both cameras' calibrated lenses, and follows the real recording protocol:
1. A _warm-up_, in which the eye looks around the board, so that pye3d can fit the eyeball.
2. A _calibration target_ at 1m, used to find kappa.
3. The nine targets for each of the 1, 2 and 3m boards, each fixated for 3 seconds.

The simulated eye is a circular pupil on a sphere, seen by the eye camera through its calibrated lens.
No images are rendered.
The simulator writes the pupil ellipses and the target tags' corners directly, in the same format as the session files in a real recording, together with the truth.

Simulated and real sessions then go through the same processing code, so any difference between them comes from the inputs.
The eye sits about 83mm from the eye camera, where the companion report's final pipeline places the real eyes.
It has no cornea, so pye3d's cornea correction is turned off for simulated sessions.

Errors are put in through _knobs_ (@tab:knobs in the appendix), each adding one error of a chosen size.
One knob can add random noise to each pupil ellipse's centre, axes and angle in every frame, before pye3d.

The other knob act after pye3d.
Theres include not only an offset of the eyeball, an error in kappa, in the scene camera's position and tilt, and in the eye camera's tilt, but also an offset of every target and random noise in each target's depth.
Random knobs are drawn from a numbered _seed_, so they can be repeated.

The simulator leaves out the eye images and with them the pupil detector itself, as well as the cornea, the eyelids and a tracker that slips/moves as it is used.

For the eye-model study (@sec:eye-model-results), the simulator later gained the more inputs, such as the iris, being able to simulate a pupil that changes size, and even a slow drift of the eye.

// =====================================================================
= Method <sec:method>
#include "../shared/way-of-working-condensed.typ" // LOCKED

== Real data
The real data comes from the companion report.
It includes five participants with five sessions each for a total of 25 sessions.
Noteworthy characteristics were noted about the participants, such as S02 wearing contact lenses, S04 having a dark iris, and S05 moved their head between the second and third session.
Each session covers the 1, 2 and 3m boards with nine targets each, and all real numbers come from the companion report's final pipeline.

The error is used both as a size and _signed_, meaning horizontal (positive is right of the target) and vertical (positive is below).
The signed error, also referred to as _lean_, is used later to show whether the gaze leans one way or scatters.

== The tests
Some tests and experiments were designed throughout this project, each with their own purpose.

=== The null test
A perfect simulated session must come out at zero error at the targets' known depths, and, with the gaze put at 1m, at exactly the parallax error that geometry predicts. This test was used to ensure the simulation does not add any errors.

=== The sizes test
For the errors that are set once per session, such as kappa and the fitted eyeball, the spread over each person's five sessions is measured, and the median of the five people's spreads is used as the realistic size.

The spread is given both as the standard deviation and as the median absolute deviation (MAD) times 1.48.
The factor 1.48 makes the MAD equal to the standard deviation when the values follow a normal distribution @rousseeuw1993mad, so the two can be compared directly.
As the MAD is built on medians, one unusual session hardly changes it, whilst it can raise the standard deviation a lot.
If the two differ, a single session therefore drives the spread.

The wobble of the pupil ellipse within a target's hold also gives an upper bound on the pupil detector's noise.
That is because the eye's own small movements are considered part of it.

This test is used for the E10 test.

=== The E10 test: one error at a time
This test is done to analyse the cost at the realistic size from each error when compared with the total real error.
This also helps get an approximation of the contribution of each error.

Each error is swept from zero to twice its realistic size on a perfect simulated session.
This is not only done with fixed errors in both directions, but also with random errors over five seeds.

=== The E11 test: all errors together
This test is done to try and find out which combination of the errors explains the total error.

200 simulated people are made, each with their own eye and every error drawn at its realistic size.
The simulations are then compared with the real sessions in three ways: 1. The real error's _percentile_ among the simulated people.
2. The share of the total errorexplained (simulated median divided by real median).
3. The _factor_ $k$ by which every error size must be multiplied, in order for the simulated median to meet the real one. If the simulated error grows in proportion to the sizes put in, $k$ is simply one divided by the share explained (point 2.).

=== The eye-model study
The companion report tried several ways of fitting the eyeball, first on a simulated eye and then on real sessions.
Where a method works in simulation but fails on real images, the difference shows something the simulation lacks, which is what the study seeks to uncover.

=== The remains test
The error left on the final pipeline is split into noise, an offset per session and a pattern by grid position, and these shapes are compared with what the simulator's knobs can make.

// =====================================================================
= Results <sec:results>

== The null test
A perfect simulated session came out at 0.0002° or less on every target, wherein kappa was recovered exactly and pye3d's eyeball was within 0.5mm of the truth.

With the gaze put at 1m, the error was 0° on the 1m board, 4.1--5.6° at 2m and 6.3--7.6° at 3m, all within 5% of the parallax predicted.
The simulator and the pipeline are thus exact together, and all of the real rig's error must come from elsewhere.

== The sizes test <sec:sizes-results>
@tab:sizes gives the measured sizes:

#figure(
  table(
    columns: 4,
    align: left,
    table.hline(),
    [Error], [Std. dev.], [MAD×1.48], [Literature],
    table.hline(),
    [eyeball sideways / up--down], [2.6 / 3.4mm], [2.1 / 2.0mm], [$tilde$1mm],
    [eyeball depth], [6.4mm], [4.2mm], [$tilde$1mm],
    [kappa horizontal / vertical], [0.8 / 0.8°], [0.8 / 0.5°], [0.6--1°],
    [ellipse centre (within a hold)], [0.60px], [--], [0.3--1.7px],
    [ellipse axes (within a hold)], [0.45px], [--], [--],
    [ellipse angle (within a hold)], [2.3°], [--], [--],
    table.hline(),
  ),
  caption: figure.caption(position: bottom)[Realistic error sizes: the median over five people of each person's spread over their five sessions.],
) <tab:sizes>

The fitted eyeball varied by a 2.6mm sideways, 3.4mm vertically and 6.4 in depth, more than the literature would assume.
Although not a consolation, it is still far less than the 23mm that pye3d's own eyeball varied by in depth on S01's development sessions.

Kappa varied by 0.4° (S03) to 1.3° (S01) between a person's sessions, so the median person is within the literature's 0.6--1°.

Ellipse centres show a spread of 0.6px, aligning with the range given in the literature of 0.3--1.7px @kothari2021ellseg.

Within a target fixation, also refered to as hold, the pupil ellipse wobbled by 0.6px in its centre, 0.5px in its axes and 2.3° in its angle.

The scene camera's position and tilt and the targets' depth cannot be measured from the data, so 1mm, 1° (how precisely they were measured by hand) and 12mm @wang2016apriltag2 are used.

== The E10 test: each error alone <sec:e10-results>
As reference, the real error on the final pipeline is 3.3, 3.0 and 2.9° at 1, 2 and 3m, pooled over the five participants.

@tab:e10 below displays each error's cost at its realistic size (@fig:e10-all in the appendix shows every error swept):
#figure(
  table(
    columns: 5,
    align: left,
    table.hline(),
    [Error (realistic size)], [1m], [2m], [3m], [Share of the real error],
    table.hline(),
    [ellipse angle noise (2.3°)], [1.24°], [1.06°], [0.93°], [32--38%],
    [ellipse axes noise (0.45px)], [0.82°], [0.90°], [0.87°], [25--30%],
    [kappa horizontal (0.83°)], [0.88°], [0.84°], [0.84°], [27--29%],
    [kappa vertical (0.75°)], [0.84°], [0.79°], [0.78°], [26--27%],
    [target offset (12mm)], [0.02°], [0.32°], [0.41°], [1--14%],
    [eyeball depth (6.4mm)], [0.07°], [0.12°], [0.14°], [2--5%],
    [others], [≤0.09°], [≤0.09°], [≤0.09°], [≤3% each],
    table.hline(),
  ),
  caption: figure.caption(position: bottom)[The E10 test: each error alone at its realistic size, against the real error.],
) <tab:e10>

=== The errors that matter
Four errors each cost about a quarter to a third of the real error each:
- *Noise in the ellipse's angle* (2.3°) cost 0.9--1.2°.
  The angle tells which way the pupil is tilted, so turning it turns the gaze around the eye camera's line of sight to the eye.
  As the camera looks up at the eye from below, whilst the eye looks forward, the gaze points well away from that line, meaning even a small turn moves it noticeably.
- *Noise in the ellipse's axes* (0.45px) costs 0.8--0.9°.
  With the eye at 83mm, the pupil is only 35--40px across in the image, so 0.45px is more than 1% of it moved.
- *A kappa error* cost more less its own size at every distance, as expected.

This can also be seen in @fig:e10-large (snippet from @fig:e10-all in appendix):
#figure(
  image("../shared/figures/e10-large.png", width: 85%),
  caption: [The four primary errors, each swept from zero to beyond its realistic size (green). Each line is one board and the shaded bands are the spread over five seeds.],
) <fig:e10-large>

=== Offsets are absorbed by kappa
A 12mm realistic depth offset of every target cost 0.02, 0.32 and 0.41° at 1, 2 and 3m respecitvely.
This accounts a wide range of 1-14%, as can be seen in @tab:e10.

This is becuase, seen from the eye, an offset 12mm at a distance 1m is an angle of about 0.69°.
However, the E10 test shows an error of just 0.02°.
This is becuase kappa, fitted at 1m, absorbs this angle.
At 2m, the same offset is only 0.32°, so kappa over-corrects by $0.69 - 0.36 = 0.34°$, and at 3m by $0.69 - 0.23 = 0.46°$, close to the 0.32 and 0.41° measured in E10.
In general, the leftover is $o(1\/d_"cal" - 1\/d)$, the same form as parallax, where $o$ is the offset, 12mm in this case.

The offsets of the eyeball and the scene camera behave the same way, but as they are only a few millimetres, they cost at most 0.14°.

=== Direction
Each fixed error moves the gaze mainly one way.

Kappa moves the error along its own axis, and an eyeball offset moves it in the direction of that offset.

The eyeball's depth moves it up or down, as depth is measured along the eye camera's upward line of sight to the eye.

The random errors hardly lean the gaze (0.3° at most).
A lean shared by a whole board must therefore come from a fixed error, such as kappa.

=== Errors do not simply add up <sec:add-up>
Independent errors sometimes point the same and sometimes opposite ways.
On average, their combined size is therefore not their sum, but the square root of the sum of their squares. This is the standard rule for combining independent errors @taylor1997error @jcgm2008gum

At 1m, the twelve costs add up to 4.03°, whilst the square root of the sum of their squares is 1.92°.
The E11 test, which puts all twelve in at once, measures 1.99° (@sec:e11-results), so the rule holds, although it is only approximate for medians.

The same rule says what fixing one error is worth.
Removing the largest, the angle noise of 1.24°, leaves $sqrt(3.70 - 1.24^2) = 1.47°$, a gain of 0.45° rather than 1.24°.
With several errors of a similar size, fixing one alone helps little.

== The E11 test -- all errors together <sec:e11-results>
@tab:e11 compares the 200 simulated people with the real sessions.

#figure(
  table(
    columns: 7,
    align: left,
    table.hline(),
    [Board], [Error, sim.], [Error, real], [Real's percentile], [Share explained], [$k$], [Lean, sim. / real],
    table.hline(),
    [1m], [1.99°], [3.26°], [99.5], [61%], [1.68], [1.08 / 1.61°],
    [2m], [1.92°], [3.01°], [99.0], [64%], [1.58], [1.12 / 1.57°],
    [3m], [1.90°], [2.91°], [99.0], [65%], [1.60], [1.10 / 1.57°],
    table.hline(),
  ),
  caption: figure.caption(position: bottom)[The E11 test: the median simulated person against the real sessions (final pipeline). The real error is pooled over the five participants; the real lean is the median over the 25 sessions.],
) <tab:e11>

=== Error
Almost every simulated person had a smaller error than the real sessions, so the simulated errors explain about 60--65% of the real error.
Every error would have to be 1.6--1.7 times larger for the simulation to match, as seen in plot (c) in @fig:e11:

#figure(
  image("../shared/figures/e11-report.png", width: 88%),
  caption: [The E11 test: 200 simulated people (boxes) against the 25 real sessions (red crosses).],
) <fig:e11>

The simulated error grew almost in proportion to $k$ (0.97, 1.94, 2.91 and 3.90° at 1m for $k$ = 0.5, 1, 1.5 and 2 respectively).
This means that $k$ is close to one divided by the share explained.

=== Lean
The simulated people lean in both directions, since each has their own fixed errors assigned a random sign (see @fig:e11 plot (b)).
Pooled over the participants, the real lean was within the range of the simulated people (17.5--77th percentile), so it is hard to argue or see that real sessions share an obvious common lean.

In a session, S01 leaned upward by up to 2.9° at 1m, at the very edge of the simulated people, which is that one person's systematic error.
The real boards lean about 45% more than the simulated ones, so the simulated errors do not explain all of the lean either.

=== Where the missing error lies
The gap between simulated and real sesions in the lean (about 0.5°) is about half the gap in the error (1.0--1.3°).

Part of the missing error is thus probably not a lean of the whole board, but error that differs from target to target, or more noise.
This, however, can only be said loosely, and this project did not find a defenitive reason for it.

== The eye model: exact in simulation, wrong on real images <sec:eye-model-results>
On the simulated eye, pye3d found the eyeball within 0.1--0.7mm, with the eye anywhere from 3 to 15cm from the camera and with realistic ellipse noise.
On the real sessions, it placed the eyeball about 32mm from the camera, whilst the rig and the iris put it at 8--10cm.

Going from that eyeball along the gaze to where the pupil should be missed the real pupil by 22--462px.
Tested issues included the focal length, the image corrections, the cornea correction, the warm-up, pye3d's starting point and the ellipses' shape.

The companion report then fitted the eyeball in multiple other ways.
On a simulated eye, all worked, within 0.5mm, also with noise and 1.7mm of head drift.
On real images, however, all failed in the same way.
Two things the simulation lacked explain the difference.

Firstly, the pupil changes size, and a larger pupil looks like a closer one. This was not accounted for.
In simulation, a pupil that changes size made the session's eyeball model wander by 7.4mm (median).
However, fixing the geometric model to take each frame's pupil size normalised as a ratio to the iris kept it within 0.22mm.
On real images, that fit put the eyeball where the iris says it is, 90--115mm away.

Secondly, the cornea.
The real pupil is seen through it, whilst the simulator has none.

== The remains test <sec:remain-results>
=== Steady error and noise
Each target's error has a steady part, its lean over the hold (the median of each frame's signed error), and noise around it.
The lean was 75--78% of the median target's error for S01, S02, S03 and S05, and 94% for S04.
The noise showed up as a wobble of 1.1--2.5° per direction, and added 0.2--1.0° on top of the error from the lean.
Most of the error is thus steady, and it has two shapes, plus a part that could not be traced.

=== An offset per session
Between a person's sessions, kappa varied by 0.3--1.1° per direction, the fitted eyeball by 4--10mm, and each board's mean error by 0.5--1.3°.
The simulator can make this shape through its kappa and eyeball knobs, but makes less of it than the real sessions show (@tab:e11).

=== A pattern by gaze direction
With each board's offset removed, the grid position explains 21--79% of what is left, as shown in @fig:remain:
#figure(
  image("../shared/figures/remain.png", width: 100%),
  caption: [The error left at each grid position once each board's offset is removed, per participant (final pipeline). The arrow shows where the gaze lands.],
) <fig:remain>
For S02, the gaze lands up to 4° too high at the top left and 3--4.5° too low at the bottom.
For S04, the bottom corners are pulled inward by up to 6°.

Eight of the ten pairs of participants have patterns that correlate positively, up to +0.72.
This means that part of the shape might be shared whilst its strength is personal.

No knob was able to make this shape realistically, however.
This is because kappa is the same for every target, offsets shift the whole board, and noise is random -- nothing shapes the individual targets.

=== What is left unexplained
The rest, 21--79% of what is left after the offset depending on the participant, is steady during a hold but follows neither the board nor the grid position.
Some of it may be noise left in each target's lean, but its source could not be found with these tests.

// =====================================================================
= Discussion <sec:discussion>
== How far is the simulation from reality?
With twelve errors at the sizes measured on the real rig, the simulation explains about 60--65% of the real error.
Scaling every error up by 1.6--1.7 would match the size, but not the shapes.
The missing 35--40% is partly a larger lean of whole boards, partly a pattern by grid position, and partly steady error of unknown source.
This report believes that 21--79% of the missing 35--40% is rig and person dependant, and the strength depends on the subject themselves.

== What must be wrong inside the simulation
@tab:must seeks to answer the research question as far as the data allows.


#figure(
  table(
    columns: 5,
    align: left,
    table.hline(),
    [What is wrong], [Size on the real rig], [How it shows up], [Is simulated?], [Cost at 1 / 2 / 3m],
    table.hline(),
    [kappa from one calibration], [0.3--1.3° between sessions], [the same over targets and distance], [yes], [1.22 / 1.15 / 1.15°],
    [the eyeball's position], [4--10mm], [small once kappa is fitted], [yes], [0.08 / 0.16 / 0.19°],
    [noise in the ellipse's shape], [2.3° and 0.45px (upper bounds)], [random, ≈1° each], [yes], [1.49 / 1.39 / 1.27°],
    [rig and targets], [0.4° or less], [grows away from the calibration distance], [yes], [0.06 / 0.33 / 0.42°],
    table.hline(),
    [*all simulated errors together*], [], [], [], [*1.99 / 1.92 / 1.90°*],
    table.hline(),
    [the calibration moment], [-1.1 to +0.3° for 80% of subjects], [a constant lean, per person], [no], [],
    [unknown], [21--79% of what is left within a board], [steady, no pattern found], [no], [],
    [the pupil changing size], [moves a fitted eyeball by 7mm], [moves a size-based eyeball], [eye-model study only], [],
    table.hline(),
    [*all errors not simulated together*], [], [], [], [*2.58 / 2.32 / 2.20°*],
    table.hline(),
    [*the real error*], [], [], [], [*3.26 / 3.01 / 2.91°*],
    table.hline(),
  ),
  caption: figure.caption(position: bottom)[What must be wrong in the simulation, with sizes on the real rig, whether the simulator can put it in, and its cost.],
) <tab:must>

The costs of the simulated errors come from the E10 test, with the errors within a row combined as the square root of the sum of their squares.

"All simulated errors together" is the E11 test.

"All errors not simulated together" is what the same rule leaves of the real error: $sqrt("real"^2 - "simulated"^2)$, assuming they are independent of the simulated errors.

== Which error matters most
At realistic sizes, for this rig, noise in the ellipse's shape and a wrong kappa dominate, whilst noise in the eyeball's position and the rig matter little.

This is because although gaze is read from the ellipse's shape, kappa absorbs most offsets at the calibration target.

As the four large errors are of a similar size, improving one alone, such as the pupil detector, helps little.
Kappa's spread between sessions is at the upper end of the literature's 0.6--1°, so the one-point calibration is a real source of error within the context of this project.

In essence, which error matters most depends much on which error is not yet addressed well enough.

== A lean set at the moment of calibration
S01's upward lean is believed to come from the moment of calibration.
Kappa fitted on the first look at the calibration target leaves out the lean, whilst later looks at the same exact target show it is there.

This reports believes the cause to be the pupil-size artefact @drewes2014psa @hooge2024psa @choe2016.
The pupil was larger during calibration in 24 of the 25 sessions.
The shift in Kappa between sessions was also different from person to person, hence why it is believed that this effect is personal.

== Possible sources of the unexplained error <sec:unexplained>
The following could explain the error that could not be traced, but none were tested:
- *The cornea* bends light more the further the eye turns, which would give a pattern by gaze direction. It would be shared in shape but personal in strength.
- *The eye model's fixed assumptions*, such as one eyeball radius for everyone. This shared shape between people is bound to introduce error, but it is hard to argue it is enough for what is observed.
- *The use of perferct models* such as ellipses and spheres for pupils and eyeballs respectively. Those shapes are simply models, yet the reality is slightly different.
- *A pupil that changes size* with light and distance moves a fitted eyeball, and could change the error from board to board and target to target. This is also a personal artefact.
- *Where the person really looks* is never perfect. There might be imperfections in gazes, dominant eyes. This assumes that the fixation holds are perfect, which they are unlikely all to be.

== The eye model as evidence
Every eye-model method worked on the simulated eye and failed on real images in the same way.
A simulation that is exact by construction cannot reveal a method's weaknesses on real eyes, which matches the gaps reported in the literature @mansouryar2016.

Measured sizes for eye models, as described above, not assumed ones, are thus needed for a realistic error budget, amongst other things.

== Weaknesses
The results are limited in five ways.

The pupil detector's own failures are not simulated, only its noise.
The simulator writes the pupil ellipses directly, so a pupil that is missed, or an ellipse that is badly fitted, never occurs in a simulated session.
The noise that is simulated comes from the wobble of the real ellipses during a hold, which is an upper bound, as it also contains the eye's own small movements.
As the pupil detector is the start of the pipeline, a simulation that is not realistic here may underestimate the errors further down the line.

The simulator also lacks physics that the real eye has.
It has no cornea, so the bending of light that grows as the eye turns away from the camera is not simulated, and pye3d's cornea correction is turned off for simulated sessions.
It has no eyelids either, which on a real eye can cover part of the pupil and change the shape of the ellipse.
Errors that come from either can therefore not be made by the simulator, which may be part of why the pattern by gaze direction cannot be reproduced completely.

The dataset is also small.
The error sizes come from only five people with five sessions each, so each size is the median of five spreads, each worked out from five values.
The 200 simulated people are originally built primarily around one person's eye.
The five participants differ in ways the simulation does not cover, such as S02's contact lenses and S04's dark iris, so the results may not hold for other eyes.

The errors are drawn independently of each other, whilst some are linked in reality.
For example, the eye-model study showed that the pupil's size changes both the pupil ellipse and where the fitted eyeball sits, and the calibration moment showed that it can shift kappa.
Linked errors can reinforce each other, in which case their combined cost would be larger than the simulation gives.

Some numbers are approximate.
Combining errors as the square root of the sum of their squares is exact for spreads, but only approximate for medians, although the E11 test agrees with it within 0.1°.
The remains test's split between steady error and noise, and the sizes of the leans, were worked out from the experiments' outputs, not by the experiment code, which still estimates the noise with a rule meant for signed errors.

// =====================================================================
= Conclusion and future work <sec:conclusion>
A perfect simulation of the rig is exact, whilst the real tracker is about 3° off.
When the twelve errors are simulated together, at the sizes measured on the real rig, the simulated median error is 1.9--2.0°, or 60--65% of the real median error.
For the simulation to match, every error would have to be 1.6--1.7 times larger than measured.

More importantly, the real error has shapes the simulation cannot make.
One is a lean set at the moment of calibration, which was large for one of the five participants.
Another is a pattern by gaze direction, which is partly shared between people and personal in strength.
The last is a steady part of the error whose source could not be found.
Even making every error larger would did not produce any of these shapes.

What must be wrong inside the simulation, beyond the errors it already has, is thus at least the person's own calibration moment.
For the rest, there are four candidates that remain to be tested: the cornea, the eye model's fixed assumptions, a pupil that changes size, and where the person really looks.

Future work should therefore start by adding what the simulation is known to lack.
A cornea would let the simulator bend the light from the pupil as a real eye does, and a pupil whose size follows light and distance, with each person's own pupil-size artefact, would hopefully let it reproduce the lean set at calibration.
Rendered eye images would let the pupil detector itself run, so that its failures, and not only its noise, become part of the simulation.
Drawing the errors together rather than independently would show whether linked errors reinforce each other.

The candidate sources of the unexplained error should also be tested one by one, for example by measuring how precisely people fixate a target.
Finally, the same approach could be applied to other rigs, such as a head-mounted one, where slippage of the tracker replaces the person re-seating between boards.

#pagebreak()

#bibliography("../shared/refs.bib", style: "apa")

#pagebreak()

#counter(heading).update(0)
#set heading(numbering: "A.1")
= Knobs
#figure(
  caption: [The simulator's knobs (`--knob name=value` on `process-session`; also in the explorer).],
  table(
    columns: 3,
    align: left,
    table.hline(),
    [Knob], [Units], [What it does],
    table.hline(),
    [`eyeball=X,Y,Z`], [mm], [moves the eyeball (right, down, forward), before or after the kappa fit],
    [`kappa=H,V`], [degrees], [adds an error to the fitted kappa],
    [`scenecam=X,Y,Z`], [mm], [moves the scene camera],
    [`scenetilt=DEG`], [degrees], [tilts the scene camera],
    [`eyetilt=DEG`], [degrees], [tilts the eye camera],
    [`target=X,Y,Z`], [mm], [moves every target],
    [`targetnoise=SD`], [mm], [random error in each target's depth],
    [`ellipse=C,A,ANG`], [px, px, degrees], [random noise on each pupil ellipse's centre, axes and angle, per frame],
    table.hline(),
  ),
) <tab:knobs>

= Every error swept (the E10 test) <app:e10-all>
#figure(
  image("../shared/figures/e10-all.png", width: 100%),
  caption: [All twelve errors of the E10 test, each swept alone from zero to twice its realistic size (green), per board. Note that the vertical scales differ.],
) <fig:e10-all>
