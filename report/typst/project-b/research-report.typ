#import "../shared/preamble.typ": *
// New version of Project B, built from research-project-report.typ (researcher, 14 Dec), bottom up as Project A: structure first, then the main ideas, then one section at a time.
// Structure from the supervisor: 1) introduction, 2) a plain-words description anyone can follow, 3) the problem, including the errors in eye trackers and their description, 4) methodology, simulator, software, 5) implementation, if necessary, 6) results, 7) conclusion.
// Reuse as much of research-project-report.typ as possible, but keep it as simple as possible.
// Define every term before relying on it, as Project A does; above all what a simulator is, since whether one was built depends on that definition.
// More figures, as in Project A (shared/img and shared/figures can be reused).
// Writing rule: one sentence per line, an empty line between paragraphs. No "we" or "I". Be precise: name the exact quantity every time.
// Project B is research: academic structure.

#show: report.with(
  title: "Rebuilding the error: how much of a real eye tracker's error can a simulation reproduce?",
  author: "Research Project MSc Computer Science 2026
  (KIREPRO1PE 7.5 ECTS)
  IT University of Copenhagen

  Marcus Andreas Aandahl (maraa@itu.dk - 21199)\nSupervisor: Dan Witzner Hansen (witzner@itu.dk)

  Project on GitHub:
https://github.com/marcusaandahl/eye-tracker",

  date: "Submitted on " + datetime.today().display()
  )

#pagebreak()

#abstract[ // LOCKED
Gaze methods that are exact in simulation are often several degrees off on real people, but the gap is usually given as one number.
As such, a geometric simulator was built as a copy of a real chin-rest eye tracker, which writes the same data as a real recording, such that simulated and real sessions run through the same processing code.
A perfect simulated session came out exact.

Twelve errors were measured on the real tracker, from five people's repeat sessions, and put into the simulation, first one at a time and then together in 200 simulated people.
On their own, noise in the pupil ellipse's shape and an error in kappa cost the most, about 1.2--1.5° each, whilst the eyeball's position and the rig cost little, as the calibration takes in most of their offsets.
Together, the twelve errors reproduced 61--65% of the real error of 3.3, 3.0 and 2.9° at 1, 2 and 3m, and every error would have to be 1.6--1.7 times larger to match its size.

The real error also has shapes that the simulation cannot make.
These notably include a personal lean set at calibration, a pattern by gaze direction, and a part that differs from target to target without a known source.
What the simulation misses is therefore not mainly larger errors, but errors it does not have, which together must come to 2.2--2.6°.
Every way of fitting the eyeball worked on the simulated eye and failed on the real one, which points at two errors the simulation is missing, those being a pupil that changes size, and the cornea.
]

#pagebreak()

#outline(depth: 2)

#pagebreak()

= Introduction <sec:intro>

== Motivation and research question // LOCKED
An eye tracker is a device that works out where a person is looking, based on a video of their eye.
Its error is the angle between where it says the person looks and where the person really looks.
Makers quote this error to be 0.5--1° under ideal conditions @kassner2014pupil @pupillabs2024core, but in practice it is often more than that.

Eye trackers are often tested on a _simulation_, a program that plays the part of a real eye and tracker, but whose every detail is known @bohme2008simulating.
Simulated eye images are used to train and test pupil detectors @kim2019nvgaze @nair2020riteyes @wood2016unityeyes, and simulated eyes, whose true position and gaze are known, are used to check gaze methods.
Fed such perfect data, a gaze method usually comes out exact, which says little about how it does on real people.
#cite(<mansouryar2016>, form: "prose"), for example, found a gaze method that was exact in simulation, but more than 10° off on real data.

Such gaps between simulation and reality are usually given as one number, and are rarely broken down, error by error, on a real tracker.
A simulation that is wrong in the same way as reality would, however, be useful.
It could predict a design's error before it is built, show which errors are worth fixing, and how much each one costs.

This leads to the research question:

#align(center)[
_What share of a real eye tracker's error, in size and in shape over distance and gaze direction, does a simulation of the same rig reproduce with realistic errors of the same magnitude, and if not all of it, what is then missing in the simulation for it to be possible?_
]

"In shape" means that the simulated error should not only have the same size as the real one, but also grow and change in the same way, over distance and over the direction of gaze.
In this project, a _simulation_ refers to a program that produces the data a real eye tracker would record, such that it can be processed by the exact same software which does gaze estimation.
For it to work, however, it also includes building that software in a way that simulated data can run on it.

== What was built and contributions // LOCKED
To answer the research question, a simulator was built based on a real eye tracker.
The real tracker stands on a table, wherein one camera films the eye from close by, a second camera films what the person sees, and the person rests their chin on a stand, as seen in @fig:setup.

#figure(
  image("../shared/img/rig-simple.svg", width: 100%),
  caption: [The eye tracker seen from the side, not to scale. The person rests their chin on the chin rest and looks at targets on boards at 1, 2 and 3m. The eye camera films the eye, and the scene camera films what the person sees.],
) <fig:setup>

The simulator copies its measurements, its cameras' lenses and the way a recording is made, and writes its data in the same form as a real recording, so that simulated and real recordings go through the same processing code.

The project was carried out in four steps:
+ The simulator was checked to give no error when nothing in it is wrong.
+ The sizes of the real tracker's errors were measured, from five people who were each recorded five times.
+ These errors were put into the simulation, first one at a time and then all together.
+ The error budget and difference that remained between the simulation and reality were studied, both in size and in shape.

With all the measured errors put in, the simulation reproduced about 60--65% of the real error, and the real error had shapes that the simulation could not make.

The project contributes:
- A simulator of the tracker and its recording, which runs through the same processing code as the real recordings.
- Error sizes measured on a real tracker, from five people's repeat recordings.
- The cost of each error on its own, and of all of them together, in 200 simulated people.
- The shape of the error that the simulation cannot reproduce.
- An _explorer_ (shown in @fig:explorer), an interactive page that shows real or simulated recordings in 3D, with sliders that put errors in and show their effect in place.

#figure(
  image("../shared/img/explorer.png", width: 95%),
  caption: [Screenshot of the explorer software visualising a subject's recording.],
) <fig:explorer>

The project was carried out in parallel with a companion project, _"Seeing the error: a physical gaze-estimation pipeline with swappable parts"_, referred to as the companion report.
The two share the tracker, the recordings and the processing code.
The companion project built the tracker and its processing, and measured its real error, which this project uses as the reference.
This project built the simulator, and its study of the eye model helped the companion project find where its processing went wrong on real eyes.

== Structure of the report // LOCKED
This report begins with how an eye works, how it is tracked, which errors an eye tracker has, and what is meant by a simulator (@sec:background).

@sec:method then describes the real tracker and its data, the simulator, the explorer and the software they share, and the tests that were run.
How the simulator computes its data, and how errors are put into it, is described in @sec:implementation.

The results of each test follow (@sec:results), before @sec:discussion considers what they mean and where they fall short.

The report ends by answering the research question, and by pointing to what future work could be done next (@sec:conclusion).


= Background <sec:background>
== The eye <sec:eye> // LOCKED
The eyeball is roughly a sphere, about 24mm across @bekerman2014eyeball.
It is made up of several parts, as can be seen in @fig:eye.

#figure(
  image("../shared/img/eye-parts.svg", width: 60%),
  caption: [Basic anatomy of the eye seen at an angle of 45° -- not to scale.],
) <fig:eye>

At its front sits the _cornea_, a clear dome that light passes through on its way into the eye.
Behind the cornea lies the _iris_, the coloured ring, with the _pupil_ in its middle, an opening that lets the light in.
At the back of the eye, the light lands on a small spot called the _fovea_.

Two axes go through the eye, as depicted in @fig:kappa-eye.
The _optical axis_ runs through the centre of the eyeball and the centre of the pupil.
This is the line a camera can calculate, as it is derived from the pupil.
The _visual axis_ runs through the fovea, and is where the person actually looks.
As the fovea does not sit exactly behind the pupil, the two lines differ by a small angle, called _kappa_.

#figure(
  image("../shared/img/kappa-eye.svg", width: 85%),
  caption: [The eye seen from above, not to scale. The optical axis runs through the eyeball's centre and the pupil's centre. The visual axis runs through the fovea and is where the person looks. The angle between them is kappa (κ).],
) <fig:kappa-eye>

Kappa is about 5° in adults @gharaee2014kappa, but differs from person to person, and it cannot be seen in an image.
This is why an eye tracker needs a _calibration_.
The person looks at a target at a known position, and kappa is set to the angle between the measured optical axis and the true direction of the target.

The cornea also bends the light that passes through it, like a lens.
A camera therefore never sees the pupil itself, but a magnified and shifted image of it, the same effect as when a spoon looks bent in a glass of water.
The further the eye turns away from the camera, the more the pupil is shifted @dierkes2018.

The pupil can also change size.
It narrows in bright light and when the person looks at something near, and widens in the dark.
Its centre moves slightly when it does, which shifts the measured gaze by 0.3--5.2° between a wide and a narrow pupil, even though the eye looks at the same place @drewes2014psa.
This is called the _pupil-size artefact_.

The iris, in contrast, keeps its size at around 11.7mm across in almost everyone @rufer2005.
As its real size is known, it can be used like a ruler held next to the pupil, to estimate how far the eye is from the camera.

Both matter later on, as the simulator built in this project has no cornea, and its pupil keeps one size in all but the eye-model study.

== How a video-based eye tracker works // LOCKED
Most eye trackers today are video-based.
A camera films the eye, and software works out from the video where the person is looking @hansen2010beholder.
This is done as a chain of steps.

First, the eye is found in the image, and the pupil's outline is fitted with an ellipse.
From the ellipse, the direction in which the eye points is worked out, as a line from the pupil called the _gaze ray_.
The gaze ray is then adjusted for the person by the calibration (@sec:eye).
Finally, the point on the gaze ray that the person looks at, the _gaze point_, is found.
This last step needs to know, or guess, how far away the person looks.

Eye trackers differ in where their cameras sit @hansen2010beholder.
A _remote_ tracker has its camera in front of the person, for example a computer webcam, and the person's head is free to move.
A _head-mounted_ tracker is worn like a pair of glasses.
It has an _eye camera_, which films the eye from close by, and a _scene camera_, which films what the person sees.
The gaze point is given as a point in the scene camera's image.
The tracker used in this project lies in between the two.
It is built like a head-mounted tracker, but stands on a table, with a chin rest that keeps the head still (@fig:setup).

Most eye trackers light the eye with infrared light, which the person cannot see.
In infrared light, the pupil stands out clearly from the iris, whatever the colour of the eye @hansen2010beholder.

The error of an eye tracker is given as an angle, as the same angle is a different number of millimetres at different distances.
For example, 1° is about 17mm at 1m, but about 52mm at 3m.
Two kinds of error are told apart.
_Accuracy_ is how far, on average, the gaze point lands from where the person really looks.
_Precision_ is how much the gaze point jitters from one moment to the next, whilst the person looks steadily at one point.
A tracker can be precise but inaccurate, when its gaze point is steady, but steadily in the wrong place (@fig:accuracy).
This report is about accuracy.

#figure(
  image("../shared/img/accuracy-precision.svg", width: 70%),
  caption: [Accuracy and precision.],
) <fig:accuracy>

== Finding the pupil // LOCKED
Before the gaze can be worked out, the pupil must be found in the image of the eye, and its outline fitted with an ellipse.
#cite(<hansen2010beholder>, form: "prose") group the methods for this by what they look for.

Simple detectors look for the pupil's darkness or its round shape, for example by taking the largest dark region in the image, or the circle that the most edges agree on.
They need no training and are fast, but can fail badly, for example when eyelashes cut through the pupil's edge, when the eyelid covers part of it, or when a dark iris is mistaken for the pupil @fuhl2016else @hansen2010beholder.

Neural network methods are instead trained on many eye images, in which the pupil and the iris have been marked by hand.
EllSeg @kothari2021ellseg, used in this project, is such a network.
It outputs both the pupil and the iris as ellipses, even when part of them is hidden behind the eyelid, as seen in @fig:ellseg.
Its median error in the pupil's centre is 0.3--1.7px on public sets of eye images.

#figure(
  image("../shared/figures/pupil-ellseg.png", width: 45%),
  caption: [EllSeg on a person's eye. The pupil is red and the iris is blue.],
) <fig:ellseg>

No detector finds the pupil perfectly.
Its ellipse shakes slightly from one image to the next, here called _noise_.
Now and then, it also misses the pupil or fits the wrong outline, here called a _failure_.
The simulator in this project skips this step and writes the ellipses directly, so it can add noise to them, but cannot make a detector's failures.

== Geometric gaze estimation <sec:geo> // LOCKED
#cite(<hansen2010beholder>, form: "prose") divide the methods that turn the pupil into a gaze into two main families.
_Fitted mappings_ learn a formula from examples, without modelling the eye.
_Geometric_ methods instead compute the gaze from a model of the eye, and are the kind studied in this project.

A circular pupil, seen at an angle, looks like an ellipse.
The rounder that ellipse is, the more directly the pupil faces the camera, so the ellipse's shape tells which way the pupil, and thus the eye, points.
One ellipse alone, however, leaves two questions open, both depicted in @fig:ellipse-issues:
1. Two different tilts, mirrored around the camera's line of sight, give exactly the same ellipse.
2. A small pupil close to the camera looks the same as a larger one further away.

#figure(
  image("../shared/img/ellipse-issues.svg", width: 90%),
  caption: [The two questions that one pupil ellipse leaves open, seen from the camera. (1) The same ellipse fits in two places. (2) The pupils look the same, but one eye is further away and larger than the other.],
) <fig:ellipse-issues>

#cite(<swirski2013>, form: "prose") answer both by looking at many frames at once.
The pupil always sits on the surface of the eyeball, so over many frames, in which the eye looks in different directions, the ellipses together point out the eyeball they move on, as shown in @fig:eyeball-fit.

#figure(
  image("../shared/img/eyeball-fit.svg", width: 55%),
  caption: [Pupil ellipses in the eye image, one per frame, as the eye looks in different directions. Their axes (dashed) meet towards the eyeball's centre (red ring). Many ellipses together therefore give the eyeball (blue dotted circle).],
) <fig:eyeball-fit>

Once the eyeball is known, it decides which of the two tilts is right in each new frame.
The size question is answered by assuming the size of the eyeball.
pye3d, the implementation used in this project, follows this approach @dierkes2019.
It also corrects for the cornea's bending of light, with a correction learned on simulated eyes that sat 26--49mm from the camera @dierkes2018.

With the eyeball known, the gaze ray can be read in two ways.
It can be read from the ellipse's shape, using the eyeball only to choose between the two tilts.
It can also be read from where the pupil sits on the eyeball, as the line from the eyeball's centre through the pupil's centre.
Both give the optical axis but, as @sec:eye-model-results shows, they behave very differently on real images.

== Parallax <sec:parallax> // LOCKED
A gaze ray is a line, and to place the gaze point on it, the tracker must know how far away the person looks.

This matters because the scene camera does not sit at the eye, but above it.
Two points on a person's line of sight, one near and one far, lie in the same direction from the eye, but in two different directions from the scene camera.
This is called _parallax_, and can be seen in @fig:parallax.

#figure(
  image("../shared/img/parallax.svg", width: 90%),
  caption: [Parallax, seen from the side, not to scale. The person looks at the target T on the 3m board. If the gaze point is put at the right depth, it lands on T. If it is put at 1m instead, it lands at P. They are in the same direction from the eye, but in a different direction from the scene camera. The angle between the two, seen from the scene camera, is the parallax error.],
) <fig:parallax>

If the gaze point is put at the calibration depth $d_"cal"$ instead of the target's true depth $d$, the scene camera, a distance $b$ from the eye, sees it off by about $b(1\/d_"cal" - 1\/d)$, in radians @mardanbegi2012parallax.
This _parallax error_ is zero at the calibration depth, and grows away from it.

On the tracker used here, each target's depth is known, as the size of an AprilTag in the scene camera's image gives its distance @olson2011apriltag @wang2016apriltag2.
The gaze point can therefore be put at the right depth, which removes the parallax.
It can also be put at a purposely wrong depth, which makes the parallax error appear, so that it can be measured against the prediction.

== Error sources, their shapes and sizes <sec:shapes> // LOCKED
The gaze error at a target is the angle between the gaze point and the target, seen from the scene camera.
It says how far off the gaze is, but not in which direction.
The _signed_ error, also called the _lean_ in this report, is therefore given beside it, horizontally (positive meaning right of the target) and vertically (positive meaning below the target).
With the lean, an error that always points the same way can be told apart from one that scatters in all directions.

Many things inside a tracker can be slightly wrong, and each is here called a _source of error_.
Its _size_ is how wrong it is, in its own units, such as millimetres for a misplaced eyeball or degrees for a wrong kappa.
Its _cost_ is how much gaze error it causes, in degrees at the targets.

Each source also has a _shape_, defined as the way its cost grows, shrinks or stays the same over distance and over the direction of gaze.
The shape helps to tell the sources apart, even when their costs are similar.
@tab:shapes lists the sources considered in this project, and the shape each is expected to have.

#figure(
  table(
    columns: 3,
    align: left,
    inset: (x: 6pt, y: 6pt),
    table.hline(),
    [Source of error], [Shape], [Why],
    table.hline(),
    [a wrong kappa], [the same at every distance], [a wrong angle at the eye],
    [a wrongly placed eyeball or scene camera], [zero at the calibration distance, growing away from it], [an offset, seen from different distances],
    [the gaze point at the wrong depth], [parallax, $b(1\/d_"cal" - 1\/d)$], [the gap between the eye and the scene camera],
    [a wrongly modelled cornea], [grows with how far the eye turns away from the camera], [the cornea bends light more at a steep angle],
    [noise in finding the pupil], [random from frame to frame], [the detector's own uncertainty],
    [head movement], [changes the above over time], [the eye moves relative to the cameras @niehorster2020slippage],
    table.hline(),
  ),
  caption: figure.caption(position: bottom)[Sources of error and the shape each is expected to have, at the targets' known depths after a calibration at 1m @mardanbegi2012parallax.],
) <tab:shapes>

A wrongly placed eyeball or scene camera is mostly hidden at the calibration distance, as the calibration takes its error into kappa.
Away from that distance, its cost grows in the same way as parallax, as $o(1\/d_"cal" - 1\/d)$, where $o$ is the offset.

== What a simulator is <sec:sim-def> // LOCKED
As defined in @sec:intro, a _simulator_ is here a program that produces the data a real eye tracker would record, such that it can be processed by the same software that estimates the gaze.
Two things follow from this definition.
The simulator must start from a known reference point (reality), namely the eye, the tracker and where the person looks, so that the processed result can be checked against it.
It must also produce its data in the same form as the real tracker at some stage of the processing, so that everything after that stage runs unchanged.

Simulators in eye tracking differ in the stage at which their data enters the processing, as shown in @fig:sim-kinds.
_Image-based_ simulators render eye images, so that pupil detectors can be trained and tested on images whose true pupil is known @kim2019nvgaze @nair2020riteyes @wood2016unityeyes.
_Geometric_ simulators leave out the images, and produce the pupil ellipse directly from a known eye @bohme2008simulating.

#figure(
  image("../shared/img/simulator-kinds.svg", width: 100%),
  caption: [Where the data of a real tracker and of the two kinds of simulator enters the processing. An image-based simulator replaces the camera, whilst a geometric simulator replaces the camera and the pupil detector.],
) <fig:sim-kinds>

By this definition, the simulator built in this project is a geometric simulator.
It generates the pupil ellipses and the targets that the image stage of a real recording would have written, so everything after the pupil detector runs on it, whilst the pupil detector itself is outside it.

Both kinds usually leave out what is hard to model, such as the cornea, the eyelids, a pupil that changes size, and movement of the person.
Gaze methods that are exact in simulation can therefore do much worse on real people.
#cite(<mansouryar2016>, form: "prose") found a geometric method that was exact in simulation more than 10° off on real data, and #cite(<narcizo2021>, form: "prose") report a far higher share of accurate gaze estimates in simulation than on real participants.

= Method <sec:method>

== The physical rig and the real data // LOCKED
The real tracker was built in the companion project, as shown in @fig:setup.
A rigid frame holds both cameras, with a chin rest in front of it that keeps the head still.
The eye camera is an infrared camera with four built-in infrared lights, which sits 8--10cm from the eye, tilted 30° upwards, and records 640$times$480 pixels.
The scene camera is a webcam above it, facing the same way as the person, and records 1280$times$720 pixels.
Both cameras' lenses were calibrated, and the distances between the cameras were measured by hand.

The targets are AprilTags @olson2011apriltag@wang2016apriltag2, square black-and-white patterns that a camera can find and tell apart, with a dot at their centre for the person to look at (@fig:apriltags).
There are nine per board, in a 3$times$3 grid, on boards at 1, 2 and 3m.

#figure(
  image("../shared/figures/apriltags.png", width: 55%),
  caption: [Two of the targets, the top-left (left) and centre (right) AprilTags of the 1m board, each with the dot that the person looks at.],
) <fig:apriltags>

Each tag's position is found from the scene camera's image, to within 2.3mm at 1m on a test image.

A recording, here called a _session_, follows the same steps every time:
+ A _warm-up_ of 10 seconds, in which the person looks around the board, so that the eyeball can be fitted.
+ The _calibration target_, the centre of the 1m board, on which kappa is fitted.
+ The nine targets of the 1m board, each looked at for 3 seconds, here called a _hold_.
+ The 2m and 3m boards in the same way, each with its own warm-up.
Kappa is fitted only once, at 1m, and used at every distance.

Five participants, S01 to S05, recorded five sessions each, totalling 25 sessions.
S02 wears contact lenses, S04 has a dark iris, and S05 moved their head between the second and the third session.

The real sessions are processed with the companion project's final pipeline, in which pye3d is given an eyeball placed with the help of the iris, the specifics of which are explained in the companion report.
A target's error is the median of its frames' errors over the hold, leaving out the first 0.5 seconds, in which the eye is still settling.
A board's error is the median of its nine targets' errors, and when people are pooled, each person's median over their sessions is taken first, so that each person counts once.
On this pipeline, the real error is 3.3, 3.0 and 2.9° at 1, 2 and 3m, which is the reference that the simulation is compared with throughout.

== The simulator <sec:simulator> // LOCKED
The simulator is a copy of the real tracker.
It uses the rig's measured distances and both cameras' calibrated lenses to generate data nearly identical to real life.
As such, it can also share the same recording steps as a real session.

The simulated eye is a sphere with a round pupil on its surface, and a known kappa.
By default, it sits where the final pipeline places S01's eye, about 83mm from the eye camera, with S01's kappa.
For every frame of the eye camera, the simulator works out where the eye looks, and the ellipse that the pupil would make in the eye camera's image, seen through its lens.
For every frame of the scene camera, it works out where the corners of each visible target would be in the image, more specifically, its corners.

The simulator writes these ellipses and corners to the same files that the image stage of a real session writes, together with the _truth_, that being where the eyeball is, and where the eye really looks, in every frame.
Simulated and real sessions then go through the same processing code, from the ellipses onwards, as shown in @fig:sim-and-real.
Any difference between them must therefore come from what goes into that code.

#figure(
  image("../shared/img/sim-and-real.svg", width: 100%),
  caption: [Simulated and real sessions meet in the same files, and from there go through the same processing. Only the simulated session comes with the truth, against which the result can be checked.],
) <fig:sim-and-real>

The simulated eye has no cornea, so pye3d's correction for it is turned off for simulated sessions.
It has neither eyelids nor a head or tracker that moves, and as the simulator writes ellipses rather than images, it has no pupil detector that could fail.

Errors are put into a simulated session through _knobs_, each of which adds one error of a chosen size, such as a wrong kappa or noise on the ellipses, more on which in @sec:implementation.
Random errors are drawn from a numbered _seed_, so that the same random errors can be drawn again.

A _simulated person_ is a simulated eye with its own eyeball position and kappa, drawn around S01's by default, with every error drawn at a chosen size.
The E11 test, described in @sec:e11-results uses 200 of them.

For the eye-model study, the simulator was later given an iris, a pupil that changes size, and a slow drift of the head.

== The explorer <sec:explorer> // LOCKED
The _explorer_ is an interactive page, made for this project, that shows one session, real or simulated, and lets the error-introducing knobs be moved by hand.
It shows the eye, the cameras, the targets and the gaze rays in 3D, the pupil as the eye camera sees it, and the error at every target and over distance.

The knobs are sliders.
Moving one re-runs everything after pye3d with that error put in, and the views update in under a second, next to the result without the error.
Several sessions can be opened at once, so that a simulated session can be compared with a real one under the same knobs.

The explorer is a local web app, written in Python with Dash.
pye3d is run once per session and kept in memory, so moving a knob only re-runs what comes after it.
This includes placing the eyeball, fitting kappa, placing the gaze points and measuring the error.
Every view is drawn by one function of the session and the knobs, and the knobs are the same as in the tests, so anything seen in the explorer can be repeated in a batch run.

The explorer uses the same code as the processing, and never changes the session it shows.
It was used to understand the errors before they were measured in the tests.
A screenshot of the whole page is shown in @fig:explorer, and @fig:explorer-kappa shows one of its views, with the kappa knob moved on a perfect simulated session. More screenshots are included in the Appendix @app:explorer.

#figure(
  image("../shared/figures/explorer-kappa.png", width: 75%),
  caption: [The explorer's error-against-distance view on a perfect simulated session, to showcase the parallax effect, with the kappa knob at 1° sideways.],
) <fig:explorer-kappa>

== The software <sec:software> // LOCKED
The simulator, the explorer and the companion project's processing are one codebase, written in Python and split into four packages, as shown in @fig:packages.
- _core_ holds everything that simulated and real sessions share. This includes the rig's geometry, the lenses, the session files, pye3d, kappa, the gaze points, the knobs and the error.
- _real_ records sessions and runs the image stage on them, that being EllSeg and the tags.
- _sim_ is the simulator, which generates sessions.
- _analysis_ holds the tests, the explorer and the figures.

#figure(
  image("../shared/img/packages.svg", width: 90%),
  caption: [The four packages of the codebase, with arrows meaning "depending on".],
) <fig:packages>

The simulator uses only core, and never the code that processes real images.
Everything after the image stage is therefore the same code for simulated and real sessions, which is what makes the two comparable.
The codebase has 416 automatic tests which, amongst other things, check that a perfect simulated session comes out exact.

#include "../shared/way-of-working-condensed.typ" // LOCKED

== The tests // LOCKED
Six tests were run, each answering one question in turn:
1. Is the simulation exact?
2. How large are the real errors?
3. What does each error cost on its own?
4. What do they cost together?
5. Where does the eye model break?
6. What is the remaining real error made of?

=== The null test
A perfect simulated session, with no errors put in, must come out at zero error at the targets' known depths.
With the gaze point put at 1m instead, it must give exactly the parallax error that @sec:parallax predicts.
This checks that the simulator and the processing add no error of their own.

=== The sizes test
This test measures how large each error is on the real tracker, so that realistic sizes can be put into the simulation.

Kappa and the eyeball are fitted once per session, so their error shows up as how much they differ between a person's five sessions.
This spread is worked out for each person, and the median of the five people's spreads is used as the realistic size.
The spread is given as the standard deviation, and the median absolute deviation times 1.48 (MAD$times$1.48).
The factor 1.48 makes the two equal when the values follow a normal distribution @rousseeuw1993mad, and as one unusual session raises the standard deviation much more than the MAD, a large difference between them shows that one session drives the spread.

The noise of the pupil detector is measured as how much the pupil's ellipse wobbles during a hold.
This is an upper bound, as the eye's own small movements are part of the wobble.

The scene camera's position and tilt, and the targets' depths, cannot be measured from the sessions, so their realistic sizes are assumed instead.
That is 1mm and 1° for the hand-measured scene camera, and 12mm for the targets' depths, the largest AprilTag depth error reported at these distances @wang2016apriltag2.

=== The E10 test: one error at a time
This test gives the cost of each error on its own.
Each error is put into a perfect simulated session, and swept from zero to twice its realistic size.
Errors with a direction, such as kappa, are swept both ways, whilst random errors, such as the ellipse's noise, are drawn with five seeds.
The cost at the realistic size is then compared with the real error.

=== The E11 test: all errors together
This test gives the cost of all errors together.
200 simulated people are made, each with every error drawn at a random realistic size, and their errors are compared with the real sessions in three ways:
+ The real error's _percentile_ among the simulated people, that is the share of simulated people with a smaller error than the real one.
+ The _share explained_, that being the simulated median error divided by the real one.
+ The _factor_ $k$ by which every error size must be multiplied for the simulated median to meet the real one. If the simulated error grows in proportion to the sizes put in, $k$ is expected to be one divided by the share explained (point 2.).

=== The eye-model study
This study asks why pye3d places the eyeball wrongly on real eyes.
Several ways of fitting the eyeball were tried, first on a simulated eye and then on real sessions.
Where a way works in simulation but fails on real images, the difference shows something that the simulation lacks.

=== The remains test
This test asks what the real error that the simulation leaves out is made of, by splitting the real error on the final pipeline into parts.

Following @tab:shapes, each kind of source is expected to show up as a different part of the error.
Noise moves the gaze from frame to frame, so it mostly averages out over a hold.
What stays the same over a hold is a target's _steady_ error, the median of its frames' signed errors.
In the report's context, a _frame_ is one of the images from a video recording.

Kappa is fitted once per session, so an error in it is expected to shift every target of a board in the same way, here called the board's _offset_, the mean of its targets' signed errors.
A wrongly modelled cornea is instead expected to give an error that grows the further the eye turns @dierkes2018, and so is not able to be removed by the board offset alone.

Each part is then compared with what the simulator's knobs can make.

= Implementation <sec:implementation>

== Rendering the simulated eye // LOCKED
The simulator draws no images to be processed.
For each frame, it instead works out, by geometry, what the image stage of a real session would have found in that frame (the ellipse).

A simulated session follows the steps of a real one, with a second's pause between each target, as when the person is given the next instruction.
The simulated eye camera gives 30 frames per second and the scene camera 20, slightly out of step, as the two real cameras are.
During the warm-up, the eye looks in a new random direction within 20° of straight ahead in every frame, and otherwise at the current target.

For each eye frame, the line of sight runs from the eyeball's centre to the target, and the optical axis is turned away from it by kappa.
The pupil is a circle with a radius of 2mm, which sits on the optical axis, 10.39mm from the eyeball's centre, the distance pye3d assumes.
This is done so that the simulated eye matches pye3d's model.
360 separate points on the pupil's rim are projected into the eye camera's image through its calibrated lens, and an ellipse is fitted to them, which is the pupil's ellipse for that frame.
The iris is worked out in the same way, and when the pupil faces away from the camera, the frame is written as one without a pupil.

For each scene frame, the four corners of each of the nine tags on the board in place are projected into the scene camera's image in the same way.

The ellipses and corners are written to the files of the image stage, and the truth beside them.
The truth for every eye frame refers to the eyeball's centre, the optical axis, the line of sight and the target(s).
Images can also be drawn from these, as in @fig:sim-eye, but only for watching a session, never for processing it.

#figure(
  image("../shared/figures/sim-vs-real-eye.png", width: 100%),
  caption: [A real eye frame (left) next to the simulated eye drawn at the same target (right), as the eye camera sees them. The simulated eye is drawn only for watching, and what the simulator writes is the exact ellipse of its pupil.],
) <fig:sim-eye>

== The knobs // LOCKED
Each knob adds one error of a chosen size to a session, as listed in @tab:knobs.
The noise on the pupil's ellipse is added before pye3d, to every ellipse in every frame, so that pye3d fits its eyeball on noisy ellipses, as it would on a real session.
All other knobs act after pye3d, which outputs the eyeball centre and optical axis, and change its eyeball, kappa, the cameras or the targets that the gaze is computed with.

An error in the eyeball's position is added before kappa is fitted, as on a real session, where kappa is fitted with whatever eyeball is in use.
The random knobs draw a new value for every ellipse or target from a numbered seed, so that the same random errors can be drawn again.

The knobs work on real sessions too, where they show how sensitive a real result is to an error, for example a scene camera that is 5mm off.
They are the same in the tests and in the explorer, where each is a slider.

#figure(
  table(
    columns: 3,
    align: left,
    table.hline(),
    [Knob], [Units], [What it does],
    table.hline(),
    [`ellipse=C,A,ANG`], [px, px, degrees], [random noise on each pupil ellipse's centre, axes and angle, per frame, before pye3d],
    [`eyeball=X,Y,Z`], [mm], [moves the eyeball (right, down, forward)],
    [`kappa=H,V`], [degrees], [adds an error to the fitted kappa],
    [`scenecam=X,Y,Z`], [mm], [moves the scene camera],
    [`scenetilt=DEG`], [degrees], [tilts the scene camera],
    [`eyetilt=DEG`], [degrees], [tilts the eye camera],
    [`target=X,Y,Z`], [mm], [moves every target],
    [`targetnoise=SD`], [mm], [random error in each target's depth],
    table.hline(),
  ),
  caption: figure.caption(position: bottom)[The simulator's knobs, each adding one error of a chosen size.],
) <tab:knobs>

The E10 and E11 tests use twelve errors made with these knobs, those being the eyeball's position in three directions, kappa sideways and up or down, the scene camera's height and tilt, the targets' offset and depth noise, and the noise on the ellipse's centre, axes and angle.

= Results <sec:results>

== The null test <sec:null-test> // LOCKED
A perfect simulated session, with S01's eye and kappa on the current rig, came out at 0.00001° or less on every target at the known depths.
Kappa was recovered to within 0.00001° of the truth, and pye3d's eyeball matched the true eyeball's centre in every frame after the warm-up.

With the gaze point put at 1m instead, the error was 0° on the 1m board, 2.7--3.9° on the 2m board and 4.1--5.2° on the 3m board, depending on the target.
This matched the parallax worked out from the true eye, line of sight and target, to within 0.0001° at every target.

The simulator and the processing are therefore exact together, and add no error of their own.
Any error in the following tests comes from the errors put in, and any real error that they do not explain must come from elsewhere.


== The sizes test <sec:sizes-results> // LOCKED
@tab:sizes gives the realistic sizes measured on the real tracker, as the median over the five participants of each person's spread over their five sessions.

#figure(
  table(
    columns: 4,
    align: left,
    table.hline(),
    [Error], [Std. dev.], [MAD$times$1.48], [Expected],
    table.hline(),
    [eyeball sideways / up--down], [2.6 / 3.4mm], [2.1 / 2.0mm], [about 1mm],
    [eyeball depth], [6.4mm], [4.2mm], [about 1mm],
    [kappa sideways / up--down], [0.8 / 0.8°], [0.8 / 0.5°], [below 0.7° @guestrin2006],
    [ellipse centre (within a hold)], [0.60px], [--], [0.3--1.7px @kothari2021ellseg],
    [ellipse axes (within a hold)], [0.45px], [--], [--],
    [ellipse angle (within a hold)], [2.3°], [--], [--],
    table.hline(),
  ),
  caption: figure.caption(position: bottom)[Realistic error sizes as the median over five participants of each person's spread over their five sessions (final pipeline). The wobble of the ellipse is measured within a hold, so it has no MAD.],
) <tab:sizes>

The fitted eyeball moved more between sessions than expected.
No measured value was found in the literature, and about 1mm was expected, whilst it moved by 2--3mm sideways and up or down, and by 6mm in depth.
For the eyeball's height and depth, the standard deviation is well above the MAD, so a single session drives part of that spread.

Kappa varied by 0.8° in both directions for the median person, ranging from 0.4° to 1.3° between people.
This is slightly more than the 0.7° or less that #cite(<guestrin2006>, form: "prose") report after a single-point calibration.

Within a hold, the pupil's ellipse wobbled by 0.6px in its centre, 0.45px in its axes and 2.3° in its angle.
The centre's wobble lies within EllSeg's reported error of 0.3--1.7px @kothari2021ellseg, and as the eye's own small movements are part of it, all three are upper bounds on the pupil detector's noise.

The scene camera and the targets keep the sizes assumed in @sec:method, those being 1mm and 1° for the scene camera, and 12mm for the targets' depths.

== The E10 test -- each error alone <sec:e10-results>
Each of the twelve errors was put alone into a perfect simulated session, at the realistic sizes of @sec:sizes-results.
@tab:e10 gives the cost of each, and its share of the real error, which is 3.3, 3.0 and 2.9° at 1, 2 and 3m.
Every error swept from zero to twice its realistic size is shown in @fig:e10-all in the appendix.

#figure(
  table(
    columns: 5,
    align: left,
    table.hline(),
    [Error (realistic size)], [1m], [2m], [3m], [Share of the real error],
    table.hline(),
    [ellipse angle noise (2.3°)], [1.24°], [1.06°], [0.93°], [32--38%],
    [ellipse axes noise (0.45px)], [0.82°], [0.90°], [0.87°], [25--30%],
    [kappa sideways (0.83°)], [0.88°], [0.84°], [0.84°], [27--29%],
    [kappa up--down (0.75°)], [0.84°], [0.79°], [0.78°], [26--27%],
    [target offset (12mm)], [0.02°], [0.32°], [0.41°], [1--14%],
    [eyeball depth (6.4mm)], [0.07°], [0.12°], [0.14°], [2--5%],
    [the six others], [≤0.09°], [≤0.09°], [≤0.09°], [≤3% each],
    table.hline(),
  ),
  caption: figure.caption(position: bottom)[The E10 test showing the cost of each error on its own, at its realistic size, and its share of the real error at the same distance.],
) <tab:e10>

=== The errors that matter // LOCKED
Four errors each cost about a quarter to a third of the real error on their own, as shown in @fig:e10-large.

#figure(
  image("../shared/figures/e10-large.png", width: 90%),
  caption: [The four largest errors, each swept from zero to beyond its realistic size (green band), per board. The shaded bands around the noise lines show the random spread over five seeds.],
) <fig:e10-large>

Noise in the ellipse's angle, at a realistic 2.3°, cost 0.9--1.2°.
The angle tells which way the pupil is tilted, so an error in it turns the gaze around the eye camera's line of sight to the eye.
As the camera looks up at the eye from below, whilst the eye looks forward, the gaze points far from that line, so even a small turn moves it noticeably, as shown in @fig:angle-noise.
On the calibration target, the gaze is about 40° from that line, so a 2.3° turn of the angle moves the gaze by about 1.5°.

#figure(
  image("../shared/img/angle-noise.svg", width: 75%),
  caption: [Why noise in the ellipse's angle costs so much, in 3D and not to scale. An error in the angle turns the gaze around the eye camera's line of sight to the eye, so the gaze can end anywhere on the shaded cone. The further the gaze is from that line, the wider the cone, and the more a small turn moves the gaze. The turn drawn is exaggerated, so that it can be seen.],
) <fig:angle-noise>

Noise in the ellipse's axes, at 0.45px, cost 0.8--0.9°.
The axes tell how much the pupil is tilted, and with the eye 83mm from the camera, the pupil is only 35--40px across in the image, so 0.45px is more than 1% of its size.

An error in kappa cost about its own size, at every distance, as originally expected.

=== Offsets are absorbed by kappa // LOCKED
An error that moves something by a few millimetres, here called an _offset_, costs little at the calibration distance, and more away from it, as shown in @fig:e10-distance.

#figure(
  image("../shared/figures/e10-distance.png", width: 70%),
  caption: [Four offsets, each swept from zero to twice its realistic size (green band), per board. All cost almost nothing on the 1m board, where kappa is fitted, and more on the 2 and 3m boards.],
) <fig:e10-distance>

Moving every target 12mm up or down cost 0.02° at 1m, 0.32° at 2m and 0.41° at 3m.
Seen from the eye, 12mm at 1m is an angle of about 0.69°, yet it cost almost nothing there, as kappa, fitted at 1m, takes that angle in.
At 2m, the same 12mm is an angle of only 0.34°, so kappa now turns the gaze 0.34° too far, and at 3m, where it is 0.23°, by 0.46°.
This is the shape of a misplaced eyeball or scene camera in @tab:shapes, $o(1\/d_"cal" - 1\/d)$ with $o$ = 12mm, and it lies close to the 0.32 and 0.41° measured.

The offsets of the eyeball and the scene camera behave in the same way, but as they are only a few millimetres, they cost at most 0.14° at their realistic sizes.
Unlike the other offsets, the eyeball's depth, at 6.4mm, the largest of the offsets, is not taken in completely by kappa.
Even at 1m it still costs 0.07°.

=== Direction // LOCKED
The lean (defined in @sec:shapes) shows in which direction each error moves the gaze, as shown in @fig:e10-direction.

#figure(
  image("../shared/figures/e10-direction.png", width: 90%),
  caption: [Each error's cost at its realistic size (grey), and how much of it leans sideways (purple) or up or down (brown), as the mean of the three boards.],
) <fig:e10-direction>

Each fixed error moved the gaze mainly one way.
An error in kappa leaned the gaze along its own direction, by about its full cost, and the eyeball's offsets in the direction they were moved, with its depth leaning the gaze up or down.
Moving the targets or the scene camera up or down leaned the gaze up or down in the same way.

The random errors hardly leaned the gaze.
The noise in the ellipse's angle leaned it by 0.2° sideways and the noise in its axes by 0.2--0.3° up or down, much less than their costs of about 1°.
This is because noise moves the gaze in a new direction in every frame.
A target's error counts how far each frame is off, whatever the direction, whilst its lean takes the median of the signed errors, in which frames off to one side and to the other largely cancel out.
The small lean that is left is likely because the gaze does not respond equally to noise in either direction.

A lean shared by every target of a board must therefore come from a fixed error, such as kappa, rather than from noise.
Noise is drawn anew for every frame and every target, so it cannot push all targets of a board the same way, whilst a fixed error is the same at every target, and so shifts them all alike.

=== Errors do not simply add up <sec:add-up> // LOCKED
The costs in @tab:e10 cannot simply be added up to give the cost of all errors together.
Two independent errors sometimes point the same way and add up, and sometimes point opposite ways and cancel out.
On average, their combined size is therefore not their sum, but the square root of the sum of their squares, the standard rule for combining independent errors @taylor1997error @jcgm2008gum.
Two errors of 1° each, for example, combine to about 1.4°, not 2°.

At 1m, the twelve costs add up to 4.03°, whilst the square root of the sum of their squares is 1.92°.
The E11 test, which puts all twelve errors in at once, measured 1.99° (@sec:e11-results), for which the rule holds much better, although it is only approximate for medians.

The same rule tells what fixing one error is worth.
Removing the largest, the noise in the ellipse's angle at 1.24°, leaves $sqrt(1.92^2 - 1.24^2) approx 1.47°$, a gain of only 0.45°, rather than 1.24°.
With several errors of a similar size, fixing one alone therefore helps little.

== The E11 test -- all errors together <sec:e11-results>
200 simulated people were made, each with their own eye and kappa, and with all twelve errors drawn at their realistic sizes.
@tab:e11 compares their median error with the real error on each board, and @fig:e11 shows them against the 25 real sessions.

#figure(
  table(
    columns: 6,
    align: left,
    table.hline(),
    [Board], [Error, simulated], [Error, real], [Real error's percentile], [Share explained], [$k$],
    table.hline(),
    [1m], [1.99°], [3.26°], [99.5], [61%], [1.68],
    [2m], [1.92°], [3.01°], [99.0], [64%], [1.58],
    [3m], [1.90°], [2.91°], [99.0], [65%], [1.60],
    table.hline(),
  ),
  caption: figure.caption(position: bottom)[The E11 test showing the median of 200 simulated people against the real error, pooled over the five participants.],
) <tab:e11>

#figure(
  image("../shared/figures/e11-report.png", width: 95%),
  caption: [The E11 test. (a) The error of the 200 simulated people per board (boxes) against the 25 real sessions (crosses). (b) The same for the lean, sideways and up or down. (c) The simulated median error when every error is made $k$ times larger, against the real median error (dashed). (d) The same, zoomed in where they meet.],
) <fig:e11>

=== Error // LOCKED
The real error lay at the 99th percentile of the simulated people on every board, so nearly every simulated person had a smaller error than the real sessions, as shown in @fig:e11 (a).
Together, the twelve errors at their measured sizes explained 61--65% of the real error.

For the simulation to match the real error, every error would have to be made 1.6--1.7 times larger than measured (@fig:e11 (c) and (d)).
The simulated error grew almost in proportion to $k$, at 0.97, 1.94, 2.91 and 3.90° on the 1m board for $k$ = 0.5, 1, 1.5 and 2, so $k$ is close to one divided by the share explained.

=== Lean // LOCKED
A board's lean is here the median of its targets' signed errors, sideways and up or down.
Each simulated person's fixed errors are drawn with a random sign, so the simulated people leaned both ways, around zero (@fig:e11 (b)).

Pooled over the five participants, the real lean lay well within the simulated people, between their 17.5th and 77th percentile, so the real sessions do not share an obvious common lean.

Single people did, however.
S01's gaze leaned upward on every board of every session, by up to 2.9° at 1m, as far as the most extreme of the 200 simulated people.

The real boards also leaned more than the simulated ones.
Taking both directions together, the median real board leaned by 1.6°, against 1.1° for the median simulated person, about 40--50% more.

=== Where the missing error lies // LOCKED
The real sessions' error was 1.0--1.3° larger than the simulated people's, whilst their lean was only about 0.5° larger.
A missing error that shifted whole boards would show up in the lean as much as in the error, so only part of what is missing can be such a shift.
The rest must be error that differs from target to target, or more noise than was put in.
Which of the two it is cannot be told from this test, and is what the remains test looks at in @sec:remain-results.


== The eye model -- exact in simulation, wrong on real images <sec:eye-model-results> // LOCKED
On a perfect simulated session, pye3d found the eyeball exactly, and with S01's eye simulated anywhere from 3 to 15cm from the camera, with realistic noise on the ellipses, it found it within 0.1--0.7mm.
On S01's real sessions, it instead placed the eyeball about 32mm from the camera, whilst the rig and the iris put the eye 8--10cm away.
Going from that eyeball along the gaze to where the pupil should be missed the pupil that EllSeg found by 22--462px.

Several causes were ruled out:
+ The eye camera's focal length.
+ The corrections for its lens centre and pixels.
+ pye3d's cornea correction.
+ The warm-up.
+ pye3d's starting point.
+ The shape of the ellipses, on which EllSeg and Hough circles agreed.
Other ways of fitting the eyeball were then tried, from one eyeball per session to one per frame.
On a simulated eye, they all found the eyeball within 0.5mm, also with noise and 1.7mm of head drift.
On real images, they all failed in the same way.
No steady eyeball explained the real ellipses, and fitting every ellipse exactly needed an eyeball that wandered by 9--31mm, which a head on a chin rest does not do.

Two things that the simulation lacked explained at least part of this.
The first is a pupil that changes size, which the model takes for an eye that moves closer or further away.
In simulation, a pupil that changed between 2.4 and 6mm made a fitted eyeball wander by 7.4mm, whilst taking each frame's pupil size from the iris kept it within 0.22mm.
This could be done since the iris is fairly steady in size in relation to the eye and across people, hence why the pupil could be normalized in regards to it.
On real images, this put the eyeball 90--115mm away, where the iris says it is, as shown in @fig:eyeball, and became both this and the companion project's final pipeline.
#figure(
  image("../shared/figures/eyeball-pye3d-vs-iris.png", width: 100%),
  caption: [The same real eye frame of S01 with pye3d's own eyeball (left, blue, about 52mm from the camera in this session) and with the eyeball placed with the help of the iris (right, green, about 93mm). pye3d's eyeball is far larger than the eye, as it sits too close to the camera.],
) <fig:eyeball>
The second is the cornea, through which the real pupil is seen, since the simulated eye has none.
pye3d's own cornea correction, learned for eyes 26--49mm from the camera, did not close the gap on this rig, so whether a cornea explains part of the rest of the error could not be tested.

== The remains test <sec:remain-results>
=== Steady error and noise // LOCKED
Within a hold, the gaze wobbled from frame to frame by 1.0--2.5° in each direction, depending on the participant.
A target's error is, however, the median over many frames, in which most of this wobble cancels out.

A target's steady error was 75--78% of its error for S01, S02, S03 and S05, and 94% for S04, taking the median over each participant's targets.
The noise added only 0.2--1.0° on top of the steady error.
Most of the real error is therefore steady, which noise in the simulation cannot make up for.

=== An offset per session // LOCKED
Kappa and the eyeball are fitted once per session, so any error in them is the same for every target of that session.
Between a person's sessions, kappa varied by 0.3--1.1° in each direction, and the eyeball by 4--10mm, as a standard deviation, depending on the participant.

In the gaze, this showed up as the board's offset, the shift that all targets of a board share.
It varied by 0.5--1.3° in each direction between a person's sessions.

The simulator can make this shape, through its knobs for kappa and the eyeball.
It made less of it than the real sessions showed, however, as the simulated boards leaned less than the real ones.

=== A pattern by gaze direction // LOCKED
Once each board's offset was removed, what was left at a target was largely the same at that grid position, across a person's boards and sessions, as shown in @fig:remain.
How much of what was left the grid position explains differed between participants.
It was 21% for S01, 25% for S05, 53% for S03, 64% for S02 and 79% for S04.

#figure(
  image("../shared/figures/remain.png", width: 85%),
  caption: [The error left at each grid position once each board's offset is removed, per participant. The arrow shows where the gaze lands.],
) <fig:remain>

The patterns were large at some positions.
For S02, the gaze landed up to 4° too high at the top left, and 3--4.5° too low at the bottom.

The participants' patterns were partly alike.
Eight of the ten pairs of participants had patterns that correlate positively, the strongest at +0.72 between S01 and S04, so part of the shape may be shared, whilst its strength is personal.

No knob of the simulator could make this shape.
Kappa turns every target alike, an offset shifts the whole board, and noise is random, so nothing in the simulation shapes the error target by target.

=== What is left unexplained // LOCKED
The rest of what is left once each board's offset is removed, the part that the grid position does not explain, was 21--79% depending on the participant.
It follows neither the board nor the grid position, so it differs from target to target in a way that does not repeat.

Some of it may be noise that is left in each target's median, which @sec:remain-results found to be 0.2--1.0°.
The source of the rest could not be found with these tests, and possible sources are discussed in @sec:unexplained.

= Discussion <sec:discussion>

== How far is the simulation from reality? // LOCKED
With every error the project could measure put in at its measured size, the simulation reproduced 61--65% of the real error, and above 99% of it for the simulated people.
A simulation built from measured errors is therefore clearly too optimistic for this tracker.

The part that is missing is larger than the percentages suggest.
As independent errors combine as the square root of the sum of their squares, the errors that are not simulated must together be about $sqrt(3.26^2 - 1.99^2) approx 2.6°$ at 1m, and 2.3 and 2.2° at 2 and 3m.
This is more than the 1.9--2.0° of all twelve simulated errors together.

Making every simulated error 1.6--1.7 times larger would match the real error in size, but not in shape.
The real error has a personal lean, such as S01's upward lean on every board, and a pattern by gaze direction that no knob can make.
Larger errors are also unlikely, as the noise put in is already an upper bound, measured with the eye's own small movements included.
The gap is thus not mainly errors that were measured too small, but errors that the simulation does not have.

This fits the gaps reported in the literature between simulation and reality @mansouryar2016 @narcizo2021, here broken down, error by error, on a real tracker.


== What must be wrong inside the simulation // LOCKED
@tab:must gathers what the tests found, to answer the research question as far as the data allows.
The upper part lists the errors that the simulator has, with their cost at the sizes measured on the real tracker.
The lower part lists what it does not have, but that the real error shows.

#figure(
  table(
    columns: 5,
    align: left,
    inset: (x: 6pt, y: 6pt),
    table.hline(),
    [What is wrong], [Size on the real tracker], [How it shows], [Simulated?], [Cost at 1 / 2 / 3m],
    table.hline(),
    [noise in the ellipse's shape], [0.6px, 0.45px and 2.3° (upper bounds)], [random, from frame to frame], [yes], [1.49 / 1.39 / 1.27°],
    [kappa from one calibration], [0.8° in each direction], [the same at every target and distance], [yes], [1.22 / 1.15 / 1.15°],
    [the rig and the targets], [1mm, 1° and 12mm (assumed)], [grows away from the calibration distance], [yes], [0.06 / 0.33 / 0.42°],
    [the eyeball's position], [2.6, 3.4 and 6.4mm], [small once kappa is fitted], [yes], [0.08 / 0.16 / 0.19°],
    table.hline(),
    [*all simulated errors together*], [], [], [], [*1.99 / 1.92 / 1.90°*],
    table.hline(),
    [a personal lean], [up to 2.9° (in S01)], [the same over a person's boards], [no], [],
    [a pattern by gaze direction], [21--79% of what is left within a board], [repeats at the same grid position], [no], [],
    [an untraced part], [21--79% of what is left within a board], [differs per target, no pattern], [no], [],
    [a pupil that changes size], [moves a fitted eyeball by 7.4mm], [moves the eyeball], [eye-model study only], [],
    table.hline(),
    [*all errors not simulated together*], [], [], [], [*2.58 / 2.32 / 2.20°*],
    table.hline(),
    [*the real error*], [], [], [], [*3.26 / 3.01 / 2.91°*],
    table.hline(),
  ),
  caption: figure.caption(position: bottom)[What must be wrong in the simulation, with the size on the real tracker, how it shows in the error, whether the simulator has it, and its cost.],
) <tab:must>

The cost of each simulated row comes from the E10 test, with the errors within the row combined as the square root of the sum of their squares, and their total is the E11 test.
What is not simulated cannot be budgeted one by one, but together it must be what the same rule leaves of the real error, $sqrt("real"^2 - "simulated"^2)$, _assuming_ it is independent of the simulated errors.

To match reality, and thus to answer the question, the simulation also needs to be able to reproduce errors that differ from person to person and from target to target, for a total of 2.2--2.6°.

== Which error matters most // LOCKED
Of the simulated errors, the noise in the ellipse's shape and the error in kappa matter most, at about 1.2--1.5° each.
The eyeball's position and the rig matter little, within reason, as kappa takes in most of their offsets at the calibration distance, and only the targets' offset grows to a noticeable 0.4° at 3m.

As errors combine as the square root of the sum of their squares, fixing one of several errors of a similar size helps little.
Even a perfect pupil detector, with no noise at all, would lower the real error at 1m only from 3.3 to about 2.9°, and a perfect kappa only to about 3.0°.
The noise's cost is also an upper bound, as the measured wobble includes the eye's own small movements.

Kappa varied by 0.8° between a person's sessions, more than the 0.7° or less that reported after a single-point calibration @guestrin2006.
Calibrating on one target, at one moment, is therefore a real source of error on this tracker, and the one simulated error that a different protocol could lower.

Taken together, the single largest part of the real error is, however, the 2.2--2.6° that is not simulated.
Which error matters most on this tracker is thus one that the simulation does not have, and also what should be studied next.


== A lean set at the moment of calibration // LOCKED
S01's gaze leaned upward on every board of every session, which a random error in kappa, drawn anew for each session, cannot do.
The companion report found where this lean comes from, which is the moment of calibration.
The calibration target is looked at twice in a session, first to fit kappa and again about 25 seconds later as one of the board's targets.
For S01, kappa from the first look lay 2.4° higher than kappa from the second, whilst for the other participants the difference was 1.2° or less, and none for S03.

The pupil was larger at the first look than at the second in 24 of the 25 sessions.
A pupil that is still narrowing after the warm-up shifts the measured gaze, as the pupil-size artefact predicts @drewes2014psa @choe2016, and how much it does so differs from person to person @hooge2024psa.
This fits the lean being large for one participant and small or absent for the others, although the link was not tested directly.

For the simulation, this means that part of kappa's error is not random, but set by the person and the moment of calibration.
A simulated pupil that changes size, with each person's own artefact, could reproduce it, but was not part of the tests.
This is currently one of the leads to the lean, which future work could investigate to remove up to 0.4--0.7° of the error for a person like S01, as much as calibrating on the second look removed in the companion report, although it did not help for S02.

== Possible sources of the unexplained error <sec:unexplained> // LOCKED
The pattern by gaze direction and the untraced part are the two shapes of the real error with no known source.
The following could explain them, but none was tested:
- *The cornea* bends the light from the pupil more the further the eye turns from the camera @dierkes2018. It would likely give a pattern by gaze direction that is shared in shape, as the physics is the same for everyone, but personal in strength, as corneas differ. pye3d's correction for it was learned for eyes 26--49mm from the camera, not the 83--90mm of this tracker, and the simulator has no cornea at all.
- *The eye model's fixed assumptions*, such as the same distance from the eyeball's centre to the pupil for everyone. A wrong value would also give a pattern by gaze direction that is shared in shape and personal in strength.
- *The perfect shapes of the model.* The pupil is modelled as a circle and the eyeball as a sphere, whilst real ones are only close to that, which could give errors that differ from target to target. The same is the case with the pupil and iris modelled by ellipses.
- *A pupil that changes size* from target to target, with light and distance, moves the measured gaze by its own amount at each target @drewes2014psa, and so could give part of the untraced error.
- *Where the person really looks.* The person is assumed to look exactly at the dot for the whole hold, whilst real eyes drift and correct by small amounts, which would differ from target to target.

The first two would explain the pattern by gaze direction, and the last three the untraced part.
All five are things that the simulator lacks, and a simulation that is exact by construction cannot reveal how much each costs on real eyes.

== Weaknesses // LOCKED
The results are primarily limited in five ways.

*The pupil detector is simulated only by its noise.*
The simulator writes the ellipses directly, so a missed pupil or a badly fitted ellipse never happens in a simulated session.
The noise it adds is only an upper bound, as the wobble it was measured from also holds the eye's own small movements.

*The simulated eye lacks parts of the real one.*
It has neither a cornea nor eyelids, which on a real eye bend the light from the pupil and cover part of it.
Errors that come from either cannot be made by the simulator, which may be part of why the pattern by gaze direction is missing.

*The data is small.*
The error sizes come from five people with five sessions each, so each size is the median of five spreads, each from five values, and some sizes were assumed rather than measured.
The simulated people are built around few people, whilst many more people introduce more variations.

*The errors are drawn independently of each other*, whilst some are linked in reality.
The pupil's size, for example, changes both the ellipse and where a fitted eyeball sits, and can shift kappa at the moment of calibration.
Linked errors can add up to more than independent ones, so the simulation may underestimate their combined cost.

*Some numbers are approximate.*
Combining errors as the square root of the sum of their squares is exact for spreads but only approximate for medians, although the E11 test agrees with it within 0.1°.
The split between steady error and noise, and the sizes of the leans, were worked out from the tests' saved results rather than by the tests themselves.

= Conclusion and future work <sec:conclusion> // LOCKED
A geometric simulator of a real chin-rest eye tracker was built, which writes the same data as a real recording, so that simulated and real sessions run through the same processing code.
A perfect simulated session came out exact, so the simulator and the processing add no error of their own.

The tracker's errors were measured from five people's repeat sessions, and put into the simulation, first one at a time and then all together.
With all twelve errors at their measured sizes, the simulation reproduced 61--65% of the real error of 3.3, 3.0 and 2.9° at 1, 2 and 3m, and every error would have to be 1.6--1.7 times larger for the sizes to match.

The real error also has shapes that the simulation cannot make:
- *A personal lean*, set at the moment of calibration, large for one of the five participants.
- *A pattern by gaze direction*, partly shared between people, with a personal strength.
- *An untraced part* that differs from target to target.

What is missing in the simulation is therefore not mainly larger errors, but errors it does not have.
Together, they must be larger than all the simulated errors, at 2.2--2.6°, and personal or different from target to target.
The eye-model study points at two of them, a pupil that changes size more realistically and the cornea, as every way of fitting the eyeball worked on the simulated eye and failed on the real one.

Future work could therefore start by adding what the simulation is known to lack.
A cornea, and a pupil whose size changes realistically, with each person's own pupil-size artefact, could make the pattern by gaze direction and the lean set at calibration.
Rendering eye images would also let the pupil detector itself run, so that its failures, and not only its noise, become part of the simulation, and drawing linked errors together would show whether they add up to more.

pye3d was hard to work with on this tracker, as its eyeball could not be trusted on real eyes and its cornea correction was learned for another camera distance.
A more open geometric eye model, with a cornea and eyelids, and with the possibility to have its parameters fitted per person, would let both the simulation and the real tracker be improved together.

Finally, the same approach could be applied to a head-mounted tracker worn like a pair of glasses, and to more people, where the slipping of the tracker replaces the person sitting down again between boards.
This report also believes that combining some of these ideas for future work would make sense.

#pagebreak()

#bibliography("../shared/refs.bib", style: "apa")

#pagebreak()

#heading(numbering: none)[Appendix]
#counter(heading).update(0)
#set heading(numbering: "A.1")

= Link to the repository // LOCKED
The code and the decision log can be found at:

#align(center)[
#link("https://github.com/marcusaandahl/eye-tracker")
]

Note that this is the shared codebase with the companion project.

= Every error swept (the E10 test) <app:e10-all> // LOCKED
#figure(
  image("../shared/figures/e10-all.png", width: 100%),
  caption: [All twelve errors of the E10 test, each swept alone from zero to twice its realistic size (green), per board. Note that the vertical scales differ.],
) <fig:e10-all>

= Screenshots of the explorer <app:explorer> // LOCKED
#figure(
  image("../shared/img/explorer-ss/view_3d.png", width: 100%),
  caption: [Example of a session (S05) in the explorer in 3D.],
)

#figure(
  image("../shared/img/explorer-ss/eye_camera.png", width: 100%),
  caption: [Example of a session (S05) in the explorer -- pupil locations for calibration and per target and board.],
)

#figure(
  image("../shared/img/explorer-ss/error_vs_distance.png", width: 100%),
  caption: [Example of a session (S05) in the explorer -- how the error grows based on known against assumed depth.],
)

#figure(
  image("../shared/img/explorer-ss/per_target.png", width: 100%),
  caption: [Example of a session (S05) in the explorer -- error per target, both with known and assumed depth.],
)

#figure(
  image("../shared/img/explorer-ss/error_vs_distance_compared.png", width: 100%),
  caption: [Example of two compared session (S05 and S04) in the explorer -- error per target, both with known and assumed depth.],
)

= Reproducing the results // LOCKED
The code is a Python 3.13 workspace managed with uv, with four packages: `core`, `real`, `sim` and `analysis`.
OpenCV is pinned to version 4, and pye3d to version 0.3.2.
The recordings and the experiments' results are not included in the repository.

Guides on how to use the project are also given in the repository.

The results are reproduced in three steps:
+ `uv sync` installs the workspace.
+ `uv run process-all` runs the image stages (undistortion, EllSeg and the tags) on every session in `data/sessions/`. The flags `--also-crop-off`, `--also-undistort-off`, `--also-crop-glint`, `--also-detector-hough` and `--also-detector-blob` add the image runs that E2, E3 and E4 need.
+ `uv run experiment <name>` runs one experiment on every session, where the name is one of E1, E2--E6, E7a--E7d, E8--E11, PYE3D, CAL, SIZES or REMAIN. It runs on the final pipeline by default, and on the original with `--pipeline original`. Each run writes `results.csv`, `figure.png` and `about.md` to a new folder in `figures/experiments/<name>/`. E10 and E11 simulate their own sessions from the rig's measurements and lenses in `calibration/`, which are in the repository, so they run without any recordings. They run on the cornea-free settings of @sec:simulator on either pipeline.

Recording a single session on the final pipeline can be done with:

```
uv run record-session --subject <ID> --eye right --skip-rig
```

A single session can be processed on the final pipeline with:

```
uv run process-session data/sessions/<session> --pye3d-fit session --pupil-from-iris --pye3d-on-ours shape --pye3d-cornea 49mm --pye3d-tilt boards
```

The report's own figures are made from an experiment's `results.csv` by the scripts `make_*_figure.py` in `report/typst/shared/figures/`.
A simulated session, with S01's eye and kappa on the real 1-2-3m protocol, is made with `uv run simulate-session`, which writes it to `data/sim/`, and processed with `uv run process-session data/sim/<session> --no-refraction`. The numbers of @sec:null-test come from such a session. `uv run null-test` draws the null test step by step, and `uv run explorer` opens the explorer.

= Decision log // LOCKED
Every decision of the project was logged as it was made.
Every result worth reporting is a numbered finding in `research/findings.md`, 51 in all, and the research notes behind the choices are in `research/`.
Project decisions, 429 in all, are numbered in `DECISIONS.md`, each with the reason behind it.
Technical decisions are written as eight architecture decision records (ADRs) in `docs/adr/`:

+ Building pye3d from source on Python 3.13.
+ The coordinate systems.
+ How the gaze error is measured.
+ How the cameras' lenses are calibrated.
+ The format of a recorded session.
+ How a session is processed.
+ The interactive explorer, a local Python app.
+ A fixed eyeball on a chin rest.

`LOG.md` gives a one-line summary of every discussion, with links to the issues and decisions it led to.
