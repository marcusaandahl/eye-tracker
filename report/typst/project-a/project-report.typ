#import "../shared/preamble.typ": *
// New version of Project A, built from main.typ (researcher, 13 Dec): structure first, then the main ideas, then one section at a time.
// Budget (researcher, 13 Dec): compact, about 10-15 pages rather than 30. Clear and unambiguous above all.
// Writing rule: one sentence per line, an empty line between paragraphs. No "we" or "I". Be precise: name the exact quantity every time.
// Style: simple and explanatory; a reader without an eye-tracking background should be able to follow.
// Project A is not a research project: it relays what was done and what was found.
// Section headings LOCKED (researcher, 13 Dec): no heading added, removed or renamed without the researcher.
// #idea marks (13 Dec): one planned idea each, to be written into prose and then removed.

#show: report.with(
  title: "Seeing the error: a physical gaze-estimation pipeline with swappable parts",
  author: "Project MSc Computer Science 2026
  IT University of Copenhagen
  
  Marcus Andreas Aandahl (maraa@itu.dk)\nSupervisor: Dan Witzner Hansen (witzner@itu.dk)
  
  Project can be seen on GitHub:
https://github.com/marcusaandahl/eye-tracker",

  date: "Draft, " + datetime.today().display()
  )

#pagebreak()

#abstract[
An eye tracker's error is usually given as one number, which says little about where it comes from.
For this project, an eye tracker was built from open components, on a self-built rig with an eye camera, a scene camera and a chin rest, such that the component at each stage of its pipeline can be turned off or swapped.
Five participants looked at grids of targets at 1, 2 and 3m, five sessions each, and the error was measured at every target.

Off the shelf, the components did not work together, and three fixes made them do so.
Those were 1. a crop around the eye, 2. an eyeball placed from the iris, and 3. the pupil's tilt chosen towards the targets.
The final pipeline's error was 3.3, 3.0 and 2.9° at 1, 2 and 3m, with 13 of 673 targets failed, against 4.0, 3.4 and 3.8° and 123 failed targets before all the fixes.

Swapping the components showed that finding the eye decides whether the pipeline works at all, the pupil detector decides it for some people, and the eye model decides the failures.
More calibration targets lowered the error by only about 0.2°, and the rig's measurements changed it by tenths of a degree.
About 3° remains, of which the source was not found, but a fitted mapping on the glints removed about 2.5° of it, pointing at the eye model as the place to improve.
]

#pagebreak()

#outline(depth: 2)

#pagebreak()

// =====================================================================
= Introduction <sec:intro>

== Motivation and Problem Statement // LOCKED
// Introduction: plain words only, for a reader who knows nothing about eye trackers; technical terms wait for the background (researcher, 13 Dec).
An eye tracker is a device that works out where a person is looking, based on a video feed of their eye(s).
Its error is often measured as the angle between where it says the person looks and where the person really looks.
Makers quote this error to be of 0.5--1° under ideal conditions @kassner2014pupil @pupillabs2024core.
In practice, the error is larger, and it is usually given as one number, which says nothing about where it comes from.

There are many ways to build an eye tracker.
It commonly is built as a chain of steps.
First, the eye is found in the video, followed by the pupil#footnote[the small, round black area at the centre of the eye].
From the pupil, the direction in which the eye points is worked out, and then adjusted for the person.
Finally, the point that the person looks at is worked out.

For each of these steps, freely available _open_ software exists.
How these pieces behave together on a real, self-built tracker is, however, rarely reported.

This project splits the chain into five such steps, building on the survey by #cite(<hansen2010beholder>, form: "prose"), which divides eye tracking into finding the eye and estimating the gaze.
Here, the chain is called the _pipeline_, each step a _stage_, and the method used at one or more stage, a _component_.
The pipeline is built such that the component at each stage can be swapped for another, which makes it possible to compare components.
This leads to the problem statement:

#align(center)[
_How can a physical eye tracker be built from open components, such that each stage of its pipeline can be swapped, and how much does each component change the pipeline's total error?_
]

== What was built and measured // LOCKED
To try and answer the problem statement, an eye tracker was built that stands on a table.
One camera films the eye from close by, lit by infrared light that the person cannot see, and a second camera films what the person sees, as seen in @fig:setup.
The person rests their chin on a stand, which keeps the head still.

#figure(
  image("../shared/img/rig-simple.svg", width: 100%),
  caption: [The eye tracker seen from the side, not to scale. The person rests their chin on the chin rest and looks at targets on boards at 1, 2 and 3m. The eye camera films the eye, and the scene camera films what the person sees.],
) <fig:setup>

Five people were recorded, five times each, each looking at printed targets at 1, 2 and 3m.
As the targets' positions are known, due to the use of AprilTags @olson2011apriltag@wang2016apriltag2, the error can be measured at every target.

When using non-modified open components, the tracker often failed badly: 123 of the 673 targets were more than 10° off.
This was mostly because one component misjudged where the eyeball sits.
Placing the eyeball with the help of the iris#footnote[the round, coloured part that surrounds the pupil of the eye, which is nearly the same size in everyone], and assuming that the person looks towards the targets, fixed most of the failures, leaving 13 of the 673 targets.
The final error was 3.3, 3.0 and 2.9° at 1, 2 and 3m, and most of what remains is a steady error rather than random jitter.

Some components are used at more than one stage, so the stages are not fully independent of each other.
The report points out where this matters.

The project was carried out in parallel with a companion project. The two share the rig, the recordings and the processing code.
The companion project's report is referred to as the companion report within this report..

== Structure of the report // LOCKED
This report begins with how an eye tracker works, and with the words used for its parts (@sec:background).

With common background knowledge in place, @sec:method tells how the project was carried out, starting from how the tracker was built, what went wrong along the way, how it was fixed, finishing which experiments were run.

The tracker and its final pipeline are then described stage by stage, together with the components that can be swapped at each stage (@sec:system).
The results then follow, showing how much each component changes the error (@sec:results), before @sec:discussion considers what they mean and where they fall short.

The report ends by attempting to answer the problem statement, and by pointing to what future work could be done next in extension to this project (@sec:conclusion).

// =====================================================================
// Background: anyone without an eye-tracking background must be able to follow it (researcher, 13 Dec).
= Background <sec:background>

== What an eye tracker does <sec:chain> // LOCKED
Most eye trackers today are video-based.
A camera films the eye and software works out from the video where the person is looking @hansen2010beholder.
The chain of steps used in project and report are as follows.

First, the eye is found in the image, and the pupil is outlined.
From the pupil's outline, the direction in which the eye points is worked out in the form of a line originating from the eye, commonly called the _gaze ray_.
As every person's eye is slightly different (more on why in @sec:eye), the gaze ray is then adjusted for the person by a _calibration_, in which the person looks at a target whose position is known.
Finally, the point on the gaze ray that the person looks at, the _gaze point_, is found.
This last step thus needs to know, or guess, how far away the person looks.

Eye trackers differ based on where their cameras sit @hansen2010beholder.
A _remote_ tracker has its camera in front of the person, for example a computer webcam, and the person's head is free to move.
A _head-mounted_ tracker is worn like a pair of glasses or similarly.
It has an _eye camera_, which films the eye from close by, and a _scene camera_, which films what the person sees.
The gaze point is given as a point in the scene camera's image.
The tracker built for this project lies in between the two.
Although it is built like a head-mounted tracker, and this report primarily characterises it as such, it does still stand on a table, with a chin rest that keeps the head still, as seen in @fig:setup.

Most eye trackers light the eye with infrared light, which the person cannot see.
In infrared light, the pupil stands out clearly from the iris, whatever the colour of the eye @hansen2010beholder.
The lights also leave small, bright reflections on the front of the eye, called _glints_. This project uses four infrared lights pointing in the same direction as the eye-camera, and also tests it on a dark-pupiled subject.

The error of an eye tracker is given as an angle. This is due to the same angle is a different number of millimetres at different distances, making it a more robust metric. For example, 1° is about 17mm at 1m, but about 52mm at 3m.
Two kinds of error are told apart.
_Accuracy_ is how far, on average, the gaze point lands from where the person really looks.
_Precision_ is how much the gaze point jitters from one moment to the next, whilst the person looks steadily at one point.
A tracker can be precise but inaccurate, when its gaze point is steady, but steadily in the wrong place (@fig:accuracy).
This report is about accuracy.

#figure(
  image("../shared/img/accuracy-precision.svg", width: 70%),
  caption: [Accuracy and precision.],
) <fig:accuracy>

== The eye <sec:eye> // LOCKED
The eyeball is roughly a sphere, about 24mm across @bekerman2014eyeball.
It is made up of multiple components, as can be seen in @fig:eye.

#figure(
  image("../shared/img/eye-parts.svg", width: 60%),
  caption: [Basic anatomy of the eye seen at an angle of 45° -- not to scale.],
) <fig:eye>

At its front sits the _cornea_, a clear dome that light passes through on its way into the eye.
Behind the cornea lies the _iris_, the coloured ring, with the _pupil_ in its middle, an opening that lets the light in.
At the back of the eye, the light lands on a small spot of sharp vision, the _fovea_, and a person turns their eye so that what they want to see lands there.

There are two axis goes through the eye, as depicted in @fig:kappa-eye.
The _optical axis_ runs through the centre of the eyeball and the centre of the pupil.
This is the line a camera can calculate, as it is derived from the pupil.
The _visual axis_ runs through the fovea, and is where the person actually looks.
As the fovea does not sit exactly behind the pupil, the two lines differ by a small angle, called _kappa_.

#figure(
  image("../shared/img/kappa-eye.svg", width: 85%),
  caption: [The eye seen from above, not to scale. The optical axis runs through the eyeball's centre and the pupil's centre. The visual axis runs through the fovea and is where the person looks. The angle between them is kappa (κ).],
) <fig:kappa-eye>

Kappa is about 5° in adults @gharaee2014kappa but differs from person to person and it cannot be seen in an image.
This is why an eye tracker needs a calibration.
The person looks at a target at a known position, and kappa is set to the angle between the measured optical axis and the true direction of the target.

Another characteristic of the eye, the cornea bends the light that passes through it, like a lens.
The camera therefore never sees the pupil itself, but a magnified and shifted image of it.
This is the same effect as when a spoon looks bent in a glass of water.
The further the eye turns away from the camera, especially at a sharper angle, the more the pupil is shifted @dierkes2018.

The pupil can also changes size.
It narrows in bright light and when the person looks at something near, but in the dark, it widens.
Its centre moves slightly when it does, which shifts the measured gaze by 0.3--5.2° between a wide and a narrow pupil, even though the eye is looking the same place @drewes2014psa.
This is called the _pupil-size artefact_.

The iris, in contrast, keeps its size at around 11.7mm in diameter in almost everyone @rufer2005.
As its real size is more or less known, it can be used as a guideline to estimate how far away the eye is from the camera.
It can basically act almost like a ruler held next to the pupil.

== Cameras and lenses <sec:cameras> // LOCKED
Both cameras of the tracker are described with the _pinhole camera model_ @hartley2003.
This assumes every ray of light is passing through one point, the camera's centre, before it lands on the image.
Every pixel thus belongs to one direction out of the camera.
Which direction depends on two properties of the camera, thos being its _focal length_ which says how strongly it magnifies, and its _lens centre_ which is the pixel that the camera looks straight through.
Together, they are called the camera's _intrinsics_.

Real lenses do not follow the pinhole model exactly.
Most bend straight lines, more so towards the edges of the image.
This is called called _barrel distortion_, as can be seen in @fig:distortion.
If this is not corrected, a pupil or a target near the edge of the image is seen in the wrong direction.
#figure(
  image("../shared/img/lens-distortion.svg", width: 85%),
  caption: [Barrel distortion. Left contains a grid of straight lines. Right contains the same grid as the camera's lens sees it. The lines bend, more so towards the edges of the image.]
) <fig:distortion>

Both the intrinsics and the bending are found by _calibrating_ the camera.
This is done via a checkerboard with squares of a known size, photographed from many angles.
The corners of its squares are found in each photo, as can be seen in @fig:checkerboard.
The intrinsics and the bending of the lens are then chosen such that the corners land where they are seen @zhang2000.
Once they are known, every image can be _undistorted_, so that it follows the pinhole model.

#figure(
  image("../shared/img/checkerboard-views.svg", width: 90%),
  caption: [Calibrating a camera via the same checkerboard, photographed from different angles. The corners of its squares (red) are found in each photo, and the camera's intrinsics and bending are chosen such that the corners land where they are seen.],
) <fig:checkerboard>

Regarding calibarting the eye and scene in regards to one another, are a separate set of numbers, which is measured by hand on this rig. More on this in @sec:system.

== Finding the pupil <sec:pupil> // LOCKED
Before the gaze can be worked out, the pupil must be found in the image of the eye, and its outline modelled after an ellipse.
#cite(<hansen2010beholder>, form: "prose") group the methods for this by what they look for.
They look either for simple features, such as a dark region or a round edge, or for the eye's overall appearance, which is learned from many example images

Simple detectors look for the pupil's darkness or its round shape.
The simplest keeps every pixel that is darker than a chosen threshold, and takes the largest dark _blob_ as the pupil. This can be seen in @fig:blob.

#figure(
  image("../shared/figures/pupil-blob.png", width: 100%),
  caption: [The dark blob on an image of a person's eye. Left shows the original image. Middle shows the pixels darker than the threshold, with any blob that touches the image's edge removed. Right shows the largest round blob, taken as the pupil (red).],
) <fig:blob>

Another uses _Hough circles_.
Every edge in the image votes for all the circles it could be part of, and the circle with the most votes wins @duda1972hough. This can be seen in @fig:hough.
#figure(
  image("../shared/figures/pupil-hough.png", width: 100%),
  caption: [Hough circles on the an image of a person's eye, step by step, from left to right. First the original image, then the image blurred, some more processing, then every edge votes for the centres of the circles it could be part of (bright means many votes). Finally the circles with enough votes (yellow), of which the darkest is taken as the pupil (red).],
) <fig:hough>
Such detectors need no training and are fast.
However, they can fail badly, for example when eyelashes cut through the pupil's edge, when the eyelid covers part of the pupil, or when a dark iris is mistaken for the pupil @fuhl2016else@hansen2010beholder.

Neural networks are instead trained on many eye images, in which the pupil and the iris have been marked by hand.
EllSeg @kothari2021ellseg is such a network.
It outputs both the pupil and the iris as ellipses, even when part of them is hidden behind the eyelid.
Its median error in the pupil's centre is 0.3--1.7px on public sets of eye images.
@fig:ellseg shows EllSeg on the image of a persons's eye.

#figure(
  image("../shared/figures/pupil-ellseg.png", width: 45%),
  caption: [EllSeg on a person's eye. The pupil is red and the iris is blue.],
) <fig:ellseg>

The infrared lights also leave four _glints_ on the cornea, one for each light, as can be seen in @fig:glints.
#figure(
  image("../shared/figures/glints.png", width: 70%),
  caption: [The four glints that the tracker's four infrared lights leave on the cornea.],
) <fig:glints>
As the cornea is round @guestrin2006, the glints stay almost still when the eye turns, whilst the pupil moves.
The glints can therefore serve as a fixed point from which to measure the pupil's movement or find the cornea.

== From the pupil to a gaze ray <sec:gaze> // LOCKED
#cite(<hansen2010beholder>, form: "prose") divide the methods that turn the pupil into a gaze into two main families.
_Geometric_ methods compute the gaze from a model of the eye.
_Fitted mappings_ instead learn a formula from examples, without modelling the eye.

A circular pupil, seen at an angle, looks like an ellipse.
The rounder that ellipse is, the more directly the pupil faces the camera.
The ellipse's shape therefore tells the pupil's orientation, and thus direction.
One ellipse alone, however, leaves two questions open, both depicted in @fig:ellipse-issues:
1. Two different tilts, mirrored around the camera's line of sight, give exactly the same ellipse.
2. A small pupil close to the camera looks the same as a larger one further away.

#figure(
  image("../shared/img/ellipse-issues.svg", width: 90%),
  caption: [The two questions that one pupil ellipse leaves open, seen from the camera. (1) The same ellipse fits in two places. (2) The pupils are the same, but one eyeball is futher/smaller than the other.],
) <fig:ellipse-issues>

#cite(<swirski2013>, form: "prose") answer both by looking at many frames at once.
The pupil always sits on the surface of the eyeball, so over many frames, in which the eye looks in different directions, the ellipses together point out the eyeball they move on. This is also show in @fig:eyeball-fit.
#figure(
  image("../shared/img/eyeball-fit.svg", width: 55%),
  caption: [Pupil ellipses in the eye image, one per frame, as the eye looks in different directions. Their axis (dashed) meet towards the eyeball's centre (red ring). Many ellipses together therefore give the eyeball (blue dotted circle).],
) <fig:eyeball-fit>
Once the eyeball is known, it decides which of the two pupil tilts is right in each new frame.
For the sake of the project, the chosen pupil tilt/axis is always towards the targets.
The pupil size question is answered by assuming the size of the eyeball.
pye3d, the implementation used in this project, follows this approach, and adds a correction for the cornea's bending of light @dierkes2018 @dierkes2019.

With the eyeball known, the gaze ray can be read in two ways.
One way is to use the ellipse's shape, thus the pupil's orientation, alone to choose between the two possible tilts.
The other way is to read it from where the pupil sits on the eyeball, as the line from the eyeball's centre through the pupil's centre.
Both technically give the optical axis (@sec:eye), but, as @sec:results shows, they behave very differently on real images.

On the other hand, fitted mappings instead learns how the eye images are ampped to the gaze point, via learned examples @hansen2010beholder.
The person looks at a few targets at known positions, for example a grid of nine, and the pupil's position in the eye image is recorded for each.
A formula, usually a polynomial, is then fitted to map the pupil's position to the target's position @blignaut2014.
It needs no model of the eye or the cameras, but it is only right for the setup that it was fitted in.

If the whole eye shifts in the image, the pupil moves even though the eye has not turned, and a mapping on the pupil alone reads this as a change of gaze.
The glints (@sec:pupil) help here.
The vector from a glint to the pupil's centre, called _pupil-centre corneal reflection_ (PCCR), hardly changes when the eye shifts, since the glint moves with it.
It does change, however, when the eye turns, as the glint stays almost still @guestrin2006. This can be seen in @fig:pccr.

#figure(
  image("../shared/img/pccr.svg", width: 85%),
  caption: [PCCR showcased.],
) <fig:pccr>

Such a shift is a known problem of head-worn trackers, which can slip on the head @niehorster2020slippage.
On a chin rest, the tracker cannot slip as easily, but the person can sit down slightly differently each time, with the same effect.

== From a gaze ray to a gaze point <sec:parallax> // LOCKED
A gaze ray is a line, and to place the gaze point on it, the tracker must know how far away the person looks.

This matters because the scene camera does not sit at the eye, but above it.
Two points maybe lie on a person's line of sight, one near and one far, but be in two different places from the point of view of the scene camera
This is called _parallax_, and can be seen in @fig:parallax.

#figure(
  image("../shared/img/parallax.svg", width: 90%),
  caption: [Parallax, seen from the side, not to scale. The person looks at the target T on the 3m board. If the gaze point is put at the right depth, it lands on T. If it is put at 1m instead, it lands at P. They are in the same direction from the eye, but in a different direction from the scene camera. The angle between the two, seen from the scene camera, is the parallax error.],
) <fig:parallax>

If the gaze point is put at the calibration depth $d_"cal"$ instead of the target's true depth $d$, the scene camera, a distance $b$ from the eye, sees it off by about $b(1\/d_"cal" - 1\/d)$, in radians @mardanbegi2012parallax.
This _parallax error_ is zero at the calibration depth, and grows away from it.
With a calibration at 1m, it is predicted to be 3.3--4.0° at 2m and 4.4--5.3° at 3m on this rig, depending on where the eye is placed (described in @sec:results).

In this project, the targets' depths are known within about 1--12mm at 1--3m @wang2016apriltag2, which on a test image at 1m was 2.3mm for this project's tags.
This is possible since the size of an AprilTag in the scene image gives its distance @olson2011apriltag@wang2016apriltag2.
The gaze point can therefore be put at practically the right depth, which mitigates the parallax.
Inversely, it can be put at a purposely wrong $d_"cal"$, which then invokes the parallax error for measuring.

The _shape_ of an error is defined by the way it grows, shrinks or stays the same over distance and over the direction of gaze.
Each source of error has its own (@tab:shapes).
The shape helps to tell the sources apart, even when their sizes are similar.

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
    table.hline(),
  ),
  caption: figure.caption(position: bottom)[Sources of error and the shape each is expected to have, at the targets' known depths after a calibration at 1m @mardanbegi2012parallax.],
) <tab:shapes>

// =====================================================================
// Method before the system (researcher, 13 Dec): how the project unfolded.
= Method <sec:method>

#include "../shared/way-of-working-condensed.typ" // LOCKED

== From the first recording to the final pipeline // LOCKED
The first part of the project was spent on getting an overview of the state of the field and formulating an objective for the project.
Before the scope was agreed on 30 October, smaller experiments were run to get components such as EllSeg, Hough circles and pye3d working.

The eye camera was collected the same day, which initiated the design of the rig.
The rig was designed on 10 November, and 3D-printed and built the day after.
On 13 November, the first real session was recorded, and the error was measured against distance for the first time.

The first version of the rig was changed twice.
Its scene camera, a second infrared camera, could only read the targets up to about 1m, so on 20 November it was replaced by a webcam.
The same day, the eye camera was tilted from 40° to 30° upward, so that the eye sits in the middle of its image.

As the parts were put together, several of them did not work as they came.
The pupil detector, EllSeg, takes a small image, so the eye camera's image had to be halved, which shrank the pupil to a few pixels.
To avoid this, a region around the eye is cut out first, so that EllSeg sees only the eye, at full size.

The eye model, pye3d, assumed that the camera looks straight through the middle of its image, and that the camera magnifies equally sideways and up or down.
Neither held for the eye camera.
The pixel it looks straight through was 54.5px from the middle of the image, and it magnifies slightly more up or down than sideways.
The lens calibration had measured both, but pye3d cannot take them into account, so the pupil ellipses are adjusted before pye3d is given them.
A newer version of the image library OpenCV also broke pye3d, so an older one is used.

On the first session with all three distances, the gaze on eight of the nine 2m targets pointed steeply downward, 47--90° off the target.
pye3d keeps re-fitting its eyeball as new images arrive, and when the person sat back down in the chin rest before the 2m board, that eyeball moved by about 10mm.
As the gaze was read from where the pupil sat on this moving eyeball, the gaze moved with it.
The solution was in two parts.
First, lock the position of, also referred to as "fixing", the eyeball after the first warm-up, in which the person looks around the board before the targets in order to make the geometric model
Together, these brought the 2m board from 66° down to 5.1°.

Between 27 November and 1 December, the experiments E1 to E9 were planned and approved, and they were first run on the seven real sessions recorded during development.
On 5 December, drawing pye3d's eyeball on top of the eye video showed that it was in the wrong place on real images.

A study of the eye model followed, and on 7 December, it led to the final pipeline, in which the eyeball is placed with the help of the iris (described in @sec:pipeline).

Between 6 and 9 December, four more participants were recorded.
Every experiment was then run again on all five participants, both on the original pipeline and on the final one.

== Participants and data // LOCKED
Five participants were recorded, S01 to S05.
Each recorded five full sessions in one visit, with every session covering the boards at 1, 2 and 3m, which makes 25 sessions in all.
The right eye was recorded, no participant wore glasses, and the rig was not changed between people.

Amongst the subjects, S02 wears contact lenses, S04 has a dark iris, and S05 moved their head between the second and the third session.

A session is left out only for a recording fault, such as a session that stopped before the end, which did not happen in any of the 25.
A target whose tag or pupil is never found is left out on its own, which happened to one target in two of S01's sessions, leaving 673 of the 675 targets.
A target on which the pipeline fails stays in, as the failure is part of the result.

== Experiments // LOCKED
A small range of experiments were undertaken, each with the aim of answering one question.
Most of them swap or turn off the component at one stage of the pipeline, and measure how much the total error changes:

/ E1, total error: How large is the error, per person, per distance and per position on the board?
/ E2, one component at a time: How much does the error change when each component is turned off in turn?
/ E3, glint crop: Is the eye found better by a crop around the glints than by EllSeg's own crop, or than by no crop?
/ E4, simple pupil detectors: How do the dark blob and Hough circles compare with EllSeg?
/ E5, the eyeball: Should pye3d's eyeball keep updating itself, be fixed after the warm-up, or be fitted again for each board?
/ E6, calibration: Does kappa improve when it is fitted on more targets than the one calibration target?
/ E7, fitted mappings: Does a fitted mapping, on the pupil alone or with the glints (PCCR), do better than the eye model, at the distance it was fitted at and at other distances?
/ E8, parallax: When the gaze point is put at 1m instead of the target's depth, does it move by the predicted parallax?
/ E9, combinations: Does the best component at one stage depend on the component chosen at another?

Two studies followed from these.
The _eye-model study_ asked why pye3d's eyeball does not match the eye on real images, and what fixes it.
The _remains_ study asked what the error left on the final pipeline is made of.
Both are used primarily for the companion report, but also in an attempt to mitigate and undestand the error as part of this project.

Every experiment was run on two pipelines.
The _original pipeline_ uses pye3d's own eyeball, fixed after the warm-up.
The _final pipeline_ places the eyeball with the help of the iris (explained @sec:pipeline).
The results give the numbers of both.

// =====================================================================
= The Pipeline <sec:system>

== The setup // LOCKED
The tracker is built around a rigid frame that holds both cameras, with a chin rest in front of it, as to keep the head still (@fig:setup).

The eye camera is an infrared camera with four built-in infrared lights, sitting 8--10cm away from the eye, tilted 30° upwards, which records 640$times$480 pixels.

The scene camera is a Logitech C525 webcam facing the same direction as the subject, and records 1280$times$720 pixels at about 15 frames per second.
It sits 195.7mm above the eye camera's tilt axis, and is fixed to the frame.

The distances between the cameras were measured by hand.
These measurements are stored with every session such that changes to the rig are possible.

== Calibration of the cameras and the targets // LOCKED
Both lenses were calibrated with checkerboards, as described in @sec:cameras.
The eye camera was calibrated with 49 photos of a board with 4mm squares, and the scene camera's with 57 photos of a board with 24.4mm squares.
On both, the corners of the squares landed within half a pixel of where they were seen (0.44 and 0.35px).

The eye camera's lens has strong barrel distortion, whilst the scene camera's bends much less.
How the eye camera's lens centre and focal lengths are handled for pye3d is described in @sec:pipeline.

The targets are AprilTags @olson2011apriltag@wang2016apriltag2, nine per board in a 3$times$3 grid, on boards at 1, 2 and 3m.
They were measured by-hand, edge to edge, at 76.8mm on the 1m board and 163.7mm on the 2 and 3m boards.
As the scene camera's lens is calibrated and the tags' sizes are known, the four corners of each tag give its position and orientation in 3D, and thus the target's position.

How the corners are located turned out to matter.
Whilst OpenCV's default way of refining the corners was seen to put the tag 14mm too far away, the AprilTag library's own refinement put it 2.3mm off, so the latter is used.

== Recording protocol <sec:protocol> // LOCKED
A session is guided by spoken and written instructions, and the participant presses a key whenever they look at the dot of a target.
It starts with a _warm-up_ of 10 seconds, in which the participant looks around the corners of the 1m board, so that pye3d can fit the eyeball.
Then follows the _calibration target_, the centre of the 1m board, on which kappa is fitted (@sec:eye).
After that, the participant looks at the nine targets of the 1m board in turn, holding the gaze on each for 3 seconds.

The 2m and 3m boards follow in the same way, each with its own warm-up of 10 seconds before its nine targets.
Kappa is fitted only once, on the 1m calibration target, and used at every distance.
Between boards, the session only continues once a tag of the new board is seen by the scene camera.

S01, who recorded alone, left the chin rest to set up each new board and sat back down afterwards, so the head never sat in exactly the same place twice.
Whether the other participants left the chin rest between boards was not recorded, by design, as it was believed that this eye tracker should be able to handle either situation.

Every frame of both cameras is time-stamped.
Right after a recording, a quick check reports whether every target was recorded, whether the calibration target is usable, and how often each target's tag and the pupil were found.
This was done to quickly notify of erroneous recordings.

== Processing pipeline <sec:pipeline>
=== Target detection // LOCKED
Each target is an AprilTag with a small dot printed at its centre, which is what the participant looks at.
As the scene camera's lens is calibrated and each tag's printed size is known, the four corners of a tag give its position in 3D, relative to the scene camera.
This is done via AprilTag's own library.

A target's position is then taken as the median of its tag's positions over the 3 seconds that it is looked at.
The median is used, as it is hardly moved by the few images in which a corner is found slightly wrong.

=== Pupil detection // LOCKED
Each eye image is first undistorted, so that it follows the pinhole model.

EllSeg takes an image of 320$times$240 pixels.
As to avoid shrinking the image and the pupil to about 6 pixels, EllSeg is rather given a crop around the eye at full resolution.
To place the crop, EllSeg is first run on the whole image, halved, wherein the iris is usually found as starting point to crop.
From then on, the crop follows the iris from one image to the next, and the whole image is only used again after an image without a usable pupil.

A pupil is then dropped if 1. EllSeg is less than 80% confident 2. the pupil is clearly not darker than its iris 3. it is more than half as wide as the iris.
This is done to avoid feeding errouneous pupils to the gaze estimator, as to catch closed eyes, glints, or dark patches mistaken for the pupil.

=== Gaze ray // LOCKED
pye3d needs two corrections before it can use the ellipses, as its camera model does not match the eye camera.
Each ellipse is transformed to match pye3d's model, which is done by shifting and stretching it slightly.

Instead of leaving the eyeball to pye3d, the project fits it itself, once per session, by searching for the eyeball model whose pupil, drawn into the image, best matches EllSeg's pupil ellipses.
As a larger pupil would otherwise look like a closer eye, each image's pupil size is set based on the iris, which keeps its size steady.
That size is 11.7mm @rufer2005 times the ratio between the pupil's and the iris's long axis in the image, taken as the median over one second of images in which both are found reliably.

pye3d is then given this improved eyeball, and reads the gaze ray from each ellipse's shape.
Of the two tilts that an ellipse allows, the one that points towards the boards is kept.
The cornea's bending of the gaze is corrected with pye3d's own correction, which was only learned for eyes 26--49mm from the camera.
This was likely a factor by bad raw pye3d performance, since the eyes usually were about 90mm away.

=== Gaze ray to gaze point // LOCKED
The gaze ray is moved from the eye camera's point of view to that of the scene camera, using the measured positions of the two cameras relative to one another.
Kappa is then fitted on the calibration target by calculating the angle between the infered gaze ray and the true target location.
The first 0.5 seconds of the hold are left out, as the eye is still settling on the target.

Finally, the gaze point is put where the gaze ray reaches the target's known depth.
To measure the parallax, it can instead be put at 1m, the calibration target's depth, or another arbitrary distance.

== Error metric <sec:metric> // LOCKED
The error of each image of the eye camera, here called a _frame_, is the angle between its gaze point and the target, seen from the scene camera.
A target counts as _failed_ when its error is above 10°.

It's error is the median of its frames' errors over the 3 seconds that it is looked at, leaving out the first 0.5 seconds, in which the eye is still settling.
The median is used, as it is hardly moved by a few bad frames, such as a blink.
A board's error is the median of its nine targets' errors, leaving out the calibration target.
A person's error on a board is the median over their five sessions, and when people are pooled, the median is over the five people such that each person counts once.

The error alone says how far off the gaze is, but not in which direction.
The _signed_ error is therefore given beside it, horizontally (positive meaning right of the target) and vertically (positive meaning below the target).
With signs, an error that always leans the same way can be told apart from one that scatters in all directions.

With only five people, the numbers describe the data, and no tests of significance are made.
How much a person's sessions differ from each other is given as the standard deviation, with the median absolute deviation times 1.48 (MAD$times$1.48) beside it.
The factor 1.48 makes the two equal when the values follow a normal distribution @rousseeuw1993mad.
Since one unusual session raises the standard deviation much more than the MAD, a large difference between them shows that one session drives the spread.

== Swappable parts <sec:swappable> // LOCKED
Every stage of the pipeline has a switch, so that its component can be turned off or replaced whilst the rest of the pipeline stays the same.
Comparing the error with and without a component then shows how much that component changes the total error.
@tab:switches lists the components of the final pipeline, what each can be replaced by, and the experiments that do so.

#figure(
  table(
    columns: 4,
    align: left,
    inset: (x: 6pt, y: 6pt),
    table.hline(),
    [Stage], [Final pipeline], [Turned off or replaced by], [Experiments],
    table.hline(),
    [finding the eye], [a crop around the eye, following the iris], [the whole image; a crop around the glints], [E2, E3, E9],
    [detecting the pupil], [EllSeg with three checks], [Hough circles; dark blob; checks turned off; no undistortion], [E2, E4, E9],
    [modelling the eye], [pye3d based on the project's own eyeball, gaze from the ellipse's shape], [pye3d's own eyeball, unfixed; fixed after the warm-up; fitted for each board; pye3d's lens-centre, pixel or cornea correction turned off], [E2, E5, eye-model study],
    [calibrating], [kappa from the calibration target], [kappa from more targets; kappa updated with every target], [E6],
    [placing the gaze point], [at the target's known depth], [at 1m], [E8],
    table.hline(),
    [modelling, calibrating and placing], [--], [a fitted polynomial on the pupil; PCCR], [E7, E9],
    table.hline(),
  ),
  caption: figure.caption(position: bottom)[The components of the final pipeline at each stage, what they can be turned off or replaced by, and the experiments that do so.],
) <tab:switches>

A fitted mapping replaces three stages at once, as it goes straight from the pupil's position in the image to a point on the board.
It therefore has no kappa and no depth of its own, and is compared with the whole of the geometric chain, not with one stage.
E9 crosses the components of different stages, to see whether the best component at one stage depends on the one chosen at another.

// =====================================================================
// Results grouped by pipeline step, to fit 10-15 pages (experiment numbers kept in the text).
= Results <sec:results>

== Total error (E1) // LOCKED
With the original pipeline, the error pooled over the five participants was 4.0, 3.4 and 3.8° at 1, 2 and 3m, and with the final pipeline at 3.3, 3.0 and 2.9° respectively.
On both, the error stayed roughly the same over distance, as it should when the targets' depths are known and the parallax is thus removed.
This can be seen in @fig:e1.

#figure(
  image("../shared/figures/e1-report.png", width: 100%),
  caption: [E1 on the original and the final pipeline. Top show the error against distance. Bottom show the failed targets (more than 10° off) per participant.],
) <fig:e1>

The original pipeline failed often: 123 of the 673 targets were more than 10° off.
The failures were personal and came in groups.
114 of them fell in eight of the 25 sessions, where the gaze flipped, which is the phenomenon described in @sec:gaze.
The final pipeline brought this down to 13 failures, 12 of them on the 1m board.

The final pipeline was better than the original for every participant on every board, with one exception: S03 at 3m, where it was 0.01° worse.
The gain was smallest for S03, whose sessions hardly flipped, and largest for S05, whose sessions flipped the most.
This is also showcased in @tab:e1.

#figure(
  table(
    columns: 5,
    align: left,
    inset: (x: 6pt, y: 5pt),
    table.hline(),
    [], table.cell(colspan: 2)[Original pipeline], table.cell(colspan: 2)[Final pipeline],
    [Participant], [1 / 2 / 3m], [Failures], [1 / 2 / 3m], [Failures],
    table.hline(),
    [S01], [4.34 / 4.58 / 4.27°], [19], [4.14 / 3.34 / 3.36°], [2],
    [S02 (contact lenses)], [4.21 / 3.44 / 3.79°], [40], [3.43 / 3.01 / 3.01°], [5],
    [S03], [2.79 / 3.04 / 2.90°], [2], [2.75 / 2.94 / 2.91°], [0],
    [S04 (dark iris)], [3.42 / 3.44 / 2.98°], [15], [3.26 / 3.11 / 2.76°], [5],
    [S05 (head moved)], [3.97 / 7.70 / 6.68°], [47], [2.34 / 1.83 / 2.48°], [1],
    table.hline(),
    [*Pooled*], [*3.97 / 3.44 / 3.79°*], [*123*], [*3.26 / 3.01 / 2.91°*], [*13*],
    table.hline(),
  ),
  caption: figure.caption(position: bottom)[The error per participant and board as a median of their five sessions on both pipelines, and their failed targets.],
) <tab:e1>

Where on the board the target sat also mattered.
On the final pipeline, pooled over the participants, the corner targets were worst (3.2--3.8°), the edges next (2.9--3.5°), and the centre target was best (2.5--2.8°).

Each participant's gaze leaned its own way.
On the final pipeline, S01's gaze leaned upward by 0.9--2.4°, S03's to the right by 0.7--1.8°, and S04's downward by about 1.3° on the 2 and 3m boards.
S05's gaze landed below the targets on most boards in the first two sessions, and above them on every board in the last three, after the head had moved.

Pooled over the participants, these leans nearly cancel out, to at most 0.7° in either direction, so a small pooled lean can hide larger personal ones.

== The pupil (E3, E4) // LOCKED
Without a crop around the eye, the error was 10--14° on both pipelines (E3).
The alternative is de-scaling the image, for which the pupil is then too small to be found reliably.

Whilst a centred crop using an initial EllSeg run brought it down to 3.3, 3.0 and 2.9° at 1, 2 and 3m boards, the final glints-based cropping brought it down to 3.1, 2.9 and 2.9° with a slight improvement on the final pipeline.
The glints, however, were not always there.
On the middle and bottom rows of a board, they were found in a median of 96--100% of a target's frames for four of the five participants, but in only 39% for S05.
On the top row, they were never found for S01 and S03, and only rarely for S05 (0--30%), whilst for S02 (37--98%) and S04 (89--100%) they were (coincidentally also both the only female subjects).

When the eye looks up, the reflections can fall off the cornea or hide under the upper eyelid.
Methods that rely on the glints are therefore limited to the lower rows for most participants.

E4 swapped EllSeg for the two simple detectors, those being the dark blob detector and Hough circles (@sec:pupil).
Both were tuned once, on ten frames of S01's eye on which EllSeg's pupil had been judged correct by eye, and they found that pupil within 0.6px on all ten.
Over whole sessions, however, they did much worse, and differently for each person, as seen in @fig:e4.

#figure(
  image("../shared/figures/e4-report.png", width: 100%),
  caption: [The error per participant with each pupil detector on the final pipeline (the median of the three boards). Where a detector could not find a usable pupil on the calibration target, the session could not be calibrated.],
) <fig:e4>

For S02, who wears contact lenses, neither simple detector found a usable pupil on the calibration target in any of the five sessions, so no session could be calibrated.
The dark blob failed in the same way in all five of S05's sessions and one of S01's, and Hough in two of S05's.

Where they did work, however, they were mostly worse than EllSeg.
Taking the median of the three boards, Hough was 1.2° worse for S01, 0.5° worse for S03 and 2.4° worse for S05, and the dark blob 2.2° worse for S01.

The dark iris did not make the pupil harder to find.
For S04, all three detectors gave about the same error (3.0--3.1°), and EllSeg's error for S04 was close to the other participants'.

Pooled over the participants, the simple detectors look closer to EllSeg than they are (3.6--4.1° for Hough and 3.0--3.7° for the dark blob, against 2.9--3.3° for EllSeg), because the pool only counts the participants for whom they worked.
Both use a fixed threshold, tuned on one person's frames, and it does not follow the changes in light, pupil size and eye between people, which likely contributed to them not being as effective as they might have been able to be.

== The eyeball and the eye model (E5) <sec:eye-model> // LOCKED
E5 compared three ways of handling pye3d's own eyeball on the original pipeline.
Left as it is, pye3d keeps updating its eyeball as new images arrive, and the error was 4.3, 5.2 and 6.2° at 1, 2 and 3m.
This included 76--87 failed targets per board, likely due to the eyeball moving due to participant movement.
Fixing the eyeball after the first warm-up was best, at 4.0, 3.4 and 3.8°, with 36--50 failures per board.
Fitting a fresh eyeball for each board was worst on the 2 and 3m boards (13.8 and 13.0°, 121 failures each).
On the final pipeline, pye3d's own eyeball is replaced by the project's, so how pye3d handles its eyeball no longer matters.
Either of the three mentioned ways gave the same error, within 0.1°.

pye3d's fixed eyeball was, however, in the wrong place.
Going from the eyeball's centre along the gaze by the distance to the pupil should land on the pupil that EllSeg found, but on S01's development sessions it missed by 22--462px.
pye3d placed the eyeball about 32mm from the camera on those sessions, and about 57mm pooled over the five participants, whilst it was 8--10cm away in reality.
The code was deemed not the cause.
On a perfect simulated eye, it missed the pupil by only 1.2px, and with S01's eye simulated anywhere from 3 to 15cm away, with realistic noise on the ellipses, it found the eyeball within 0.1--0.7mm.
What pulls pye3d's eyeball in on real images is still open.

As the iris keeps more-or-less its size, its width in the image can give the eye's distance, which on S01's sessions was 86--99mm.
The project's own eyeball fit, with each image's pupil size set from the iris and fitted to match EllSeg's pupil, put the eyeball 90--115mm away, around where the iris also says it is.

The eyeball that looked right, however, did not give a better gaze on its own, as the results show in @tab:eye-mix.
The difference is the way the gaze is read, as described in @sec:gaze.
Read from the ellipse's shape, the position of the eyeball did not matter.
However, read from the pupil's place on the eyeball, both eyeball models failed.

This is assumed to be becuase the eyeball's centre and the pupil are only 10.4mm apart, so the line through them is very sensitive to where the centre is.
Moving it 1mm sideways turns the gaze by about 5.5°.
The fitted eyeball moved by 4--11mm between targets, which turned the gaze by tens of degrees.
This likely resulted in reading from the ellipse to give better results.

Furthermore, the gaze being close to the same with two different eyeballs, but still with notable error could point the cause of the error being from an unknown source.
In such case, once that source was found out and mitigated, there might be more notable variation in the use in different eyeballs.

#figure(
  table(
    columns: 4,
    align: left,
    inset: (x: 6pt, y: 5pt),
    table.hline(),
    [Eyeball], [Gaze read from], [1 / 2 / 3m], [Failures],
    table.hline(),
    [pye3d's (about 32mm)], [the ellipse's shape (pye3d)], [4.34 / 4.58 / 4.27°], [25],
    [the project's, from the iris (about 95mm)], [the ellipse's shape (pye3d)], [4.67 / 4.33 / 4.29°], [25],
    [pye3d's], [the pupil's place on the eyeball], [15.3 / 43.5 / 41.2°], [139],
    [the project's, from the iris], [the pupil's place on the eyeball], [15.2 / 43.7 / 41.3°], [140],
    table.hline(),
  ),
  caption: figure.caption(position: bottom)[Where the eyeball is against how the gaze is read, on S01's seven development sessions.],
) <tab:eye-mix>

pye3d's gaze still depended on its own eyeball in one way, that being to choose between the two tilts that an ellipse allows.
On S02, this choice went wrong on two targets, and the gaze pointed 60--70° down.

Therefore, the final pipeline seeked to fix this, by giving pye3d a pre-modelled iris-based eyeball, from which it read the gaze from the ellipse's shape, and kept the tilt that points towards the boards
This brought the failures down from 123 to 13 of the 673 targets.
Choosing the tilt pointing towards the boards uses knowledge of the task, namely that the participant looks at the boards, which is fair here, but a limitation for general use.

== Calibration (E6) // LOCKED
E6 asked whether kappa improves when it is fitted on more targets than the one calibration target, measuring the error on the targets that were not used for the fit.
On the final pipeline, kappa from a arbitrary single grid target was worse than from the calibration target.
The arbitary one showed 3.9, 3.3 and 3.3° at 1, 2 and 3m, against 3.3, 3.0 and 2.9°.
More targets helped.
With all 26 other targets, the error was 3.1, 2.8 and 2.7°.
More calibration targets was thus measured to lower the error by about 0.2°, which is small next to the 3° that remain.

The calibration target itself turned out to be a special moment.
The centre of the 1m board is looked at twice in a session, first as the calibration target, and again about 25 seconds later, as one of the board's nine targets.
As it is the same target, kappa should come out the same from both looks.
It was attempted to run sessions calibrated with both the first and the second look.
Calibrating on the first look cause the gaze to land abut 2.5° above every other target, whilst calibrating on the second look did not.

A follow-up test looked for the cause.
The pupil was larger in the first look that in second for 24 of the 25 sessions and for every participant.
A pupil that is still narrowing after the warm-up could shift the measured gaze as the pupil-size artefact predicts @drewes2014psa.

The shift was, however, personal.
On the final pipeline, kappa from the calibration target lay higher than kappa from the later look by a median of 2.4° for S01, 1.2° for S05, 0.7° for S02 and 0.4° for S04, and not at all for S03.

It was attempted to give more time for the pupil to settle before calibrating, within the original window of calibration, and trying to fit on different eyeball models as mentioned above, none of which improved the issue in more than 2 of the 25 sessions.
It seems that the calibration on one recording thus freezes whatever the pupil's size does at that moment, and how much that matters differs from person to person.

== Mapping and parallax (E7, E8) // LOCKED
E7 replaced the eye model with fitted mappings.
The mapping is a polynomial, which can take inputs such as the pupil's position in the image, the vector from a glint to the pupil (PCCR), or even distance.

@tab:e7 compares different mappings with the eye model.
As the glints are only found on the middle and bottom rows of a board for most participants (E3), every number in it is measured on those six targets.

#figure(
  table(
    columns: 5,
    align: left,
    inset: (x: 6pt, y: 6pt),
    table.hline(),
    [Method], [Input], [Same board \ 1 / 2 / 3m], [Fitted at 1m \ 2 / 3m], [Fitted on the two other boards \ 1 / 2 / 3m],
    table.hline(),
    [eye model], [the pupil's shape], [3.7 / 3.5 / 3.3°], [--], [--],
    [linear mapping], [pupil position], [2.9 / 1.2 / 1.2°], [23.2 / 30.2°], [17.6 / 6.8 / 9.1°],
    [linear mapping], [glint-to-pupil vector], [1.0 / 1.1 / 0.5°], [4.8 / 7.2°], [5.7 / 2.1 / 4.5°],
    [linear mapping, with distance], [pupil position], [--], [--], [40.3 / 6.6 / 10.3°],
    [linear mapping, with distance], [glint-to-pupil vector], [--], [--], [3.5 / 1.1 / 1.2°],
    table.hline(),
  ),
  caption: figure.caption(position: bottom)[The eye model (baseline) and the mappings on the middle and bottom rows of each board (final pipeline).],
) <tab:e7>

On the same board, the mappings beat the eye model, and the linear mapping on the glint-to-pupil vector was the most accurate method in the project, at 0.5--1.1°.
Polynomials with more terms than the linear one mostly did worse, as they fitted their few targets too closely and the remaining one badly @blignaut2014.

On another board, the mapping on the pupil position failed.
Fitted at 1m, it was 23.2 and 30.2° off at 2 and 3m, whilst the parallax predicted only 3.3 and 4.4°.
The eye sat in a slightly different place in the eye image on each board, and a mapping on the pupil position reads this movement as gaze.
The glint-to-pupil vector hardly changes when the eye only moves, so the same mapping on it was 4.8 and 7.2° off.

The distance terms only helped the glint-to-pupil vector, which then reached 1.1 and 1.2° on the 2 and 3m boards, and 3.5° on the 1m board.
For the pupil position, they did not help, as the eye's movement in the image was still read as gaze.

E8 tested the last stage, placing the gaze point, by putting it at 1m, the calibration distance, instead of at the target's known depth.
Parallax predicts that this moves the gaze point by nothing at 1m, and by 3.3 and 4.4° at 2 and 3m.
It moved by 3.3 and 4.5°, as predicted.
Fitting the prediction to the measured errors also gave the gap between the eye and the scene camera as 137mm, against the 126mm measured on the rig, which shows that the rig's measurements are right to about a centimetre.

The pipeline therefore puts the gaze point at the target's known depth, found from the AprilTag.
This keeps the error at 3.0 and 2.9° at 2 and 3m, where an assumed 1m would give 3.8 and 5.6°.
This thus also becomes a limitation of the rig.

== How the parts combine (E2, E9) // LOCKED
E2 turned the components off one at a time, and measured how much the error, the failures and kappa changed.
The results are shown in @tab:e2.

#figure(
  table(
    columns: 5,
    align: left,
    inset: (x: 6pt, y: 5pt),
    table.hline(),
    [Turned off], [Original pipeline \ change in error, 1 / 2 / 3m], [Extra failures], [Final pipeline \ change in error, 1 / 2 / 3m], [Kappa moved (final) \ sideways / up--down],
    table.hline(),
    [crop around the eye], [+4.1 / +4.5 / +4.4°], [301], [+7.8 / +8.3 / +8.2°], [-0.9 / +7.3°],
    [fixed eyeball], [+0.4 / +2.5 / +3.2°], [123], [0.0 / 0.0 / 0.0°], [0.0 / 0.0°],
    [lens-centre correction], [0.0 / +0.2 / +0.3°], [67], [0.0 / 0.0 / +0.1°], [+1.8 / -4.1°],
    [undistortion], [+0.3 / 0.0 / +0.5°], [11], [+0.5 / 0.0 / +0.3°], [+1.2 / +0.5°],
    [cornea correction], [+0.5 / 0.0 / -0.4°], [-65], [+0.2 / +0.2 / +0.2°], [+0.2 / +4.7°],
    [square-pixel correction], [0.0 / 0.0 / 0.0°], [2], [0.0 / +0.1 / 0.0°], [0.0 / +0.3°],
    [pupil check: darker than its ring], [0.0 / 0.0 / 0.0°], [-17], [0.0 / 0.0 / 0.0°], [0.0 / 0.0°],
    [pupil check: smaller than half the iris], [0.0 / 0.0 / 0.0°], [1], [0.0 / 0.0 / 0.0°], [0.0 / 0.0°],
    table.hline(),
  ),
  caption: figure.caption(position: bottom)[E2 -- what changes when one component is turned off, pooled over the five participants. A positive change means a larger error without the component.],
) <tab:e2>

The crop decides whether the pipeline works at all.
Without it, the error grew by 4--8°, with 91--135 more failed targets per board.
The fixed eyeball mattered on the original pipeline, where pye3d's own eyeball otherwise moved and flipped, but not on the final one, which does not use pye3d's eyeball.
The lens-centre correction changed the pooled error by 0.3° or less, but flipped single sessions on the original pipeline, adding 67 failures.

Some components looked unimportant only because kappa took over their error.
Turning off the cornea correction changed the error by 0.5° or less, but moved kappa by 4.7° up or down, and turning off the lens-centre correction moved it by 4.1°.
Kappa is fitted on the calibration target, so it absorbs any error that is the same there as everywhere else, and the error at the targets hardly changes.
A component that seems not to matter can therefore still be wrong, which is why kappa and the signed errors are reported beside the error.
The square-pixel correction and the pupil checks made no measurable difference.

E9 crossed the components of two stages: ways of finding the eye and the pupil, with ways of turning the pupil into a gaze.
On the middle and bottom rows, with the mappings fitted at 1m, the best component at one stage depended on the one chosen at the other.
With PCCR, every way of finding the pupil, except using the whole image, gave 1.0--1.7° at 1m, as the glints carry the eye's position, and the dark blob was even the best, at 1.0°.
With the eye model, the same dark blob was the worst, at 4.6°, against 3.6--3.8° for EllSeg with either crop.
Without a crop, the eye model failed with every detector (12.7--13.5°), whilst PCCR still reached 4.0° at 1m.

== Why about 3° remains <sec:remaining> // LOCKED
The final pipeline leaves a median target's error of 2.4--3.7°, depending on the participant, with an unknown definite cause.

This reports doubts that it is mostly noise.
A target's error is the median over many frames, and the frame-to-frame noise, primarily discussed in the companion report, added only 0.2--1.0° to it.

Nor is it the rig.
Changing the rig's measurements on purpose, by 5° in a camera's tilt, 10mm in the cameras' offset or 2% in the tags' size, moved the error by at most 0.3°.

The error is thus likely from another source, and follows where the person looks.
On each board, the gaze points share a common shift, the mean of their signed errors, called that board's _offset_.
Once each board's offset is removed, the grid position explains 21--79% of what is left, depending on the participant, as seen in @fig:remain.

#figure(
  image("../shared/figures/remain.png", width: 100%),
  caption: [The error left at each grid position once each board's offset is removed, per participant, on the final pipeline. The arrow shows where the gaze lands.],
) <fig:remain>

A fitted mapping removes most of it, hence why PCCR performed better than the eye model.
Even the mapping on the pupil position alone gave 1.2--2.9°, from the same pupils as the eye model.

About 2.5° of the eye model's error is therefore steady enough for a simple fit to remove, but not for kappa, which turns every gaze by the same angle.
What the mapping captures that the eye model does not is still open.

// =====================================================================
= Discussion <sec:discussion>

== How large is the error, and what contributes? // LOCKED
The final pipeline's error was 2.9--3.3° per board pooled over the participants, and 1.8--4.1° per participant and board.
This is above the 0.5--1° quoted for ideal conditions @kassner2014pupil, and above the 1--2° Pupil Labs gives for its own 3D pipeline @pupillabs2024core.

Not every component contributed equally.
The crop around the eye decides whether the pipeline works at all, as without it the error was above 10°.
The pupil detector is decisive for some participants, as the simple detectors could not calibrate any of S02's sessions.
The eye model was also a big factor, as the flips caused most of the 123 failed targets on the original pipeline.
The rig's measurements and the targets only change the error by tenths of a degree.

The last few degrees are left to the eye model and the calibration.
More calibration targets lowered the error by only about 0.2°, whilst a fitted mapping removed about 2.5° on the same targets.
This project therefore argues that much of the remaining error likely lies between the pupil and the gaze, in a part that a fitted mapping can absorb, but a single kappa cannot (at least entirely).

== One part's error can hide in another // LOCKED
Kappa is fitted so that the gaze lands on the calibration target.
Any error from another part that turns the gaze the same way everywhere is therefore taken into kappa, and disappears from the error.

This was seen in E2.
Turning off the cornea correction changed the error by 0.2° or less on the final pipeline, but moved kappa by 4.7° up or down, and turning off the lens-centre correction moved it by 4.1°.
A component that seems not to matter when turned off can therefore still be wrong.

Kappa only hides an error where it is the same as at the calibration target.
Parallax is an example of this, as seen in E8 (with the \~1cm offset between real and predicted eye and scene camera offset), where it is taken into kappa at 1m, and comes back at 2 and 3m as predicted.
The pattern by gaze direction also differs from target to target, and is thus why a single kappa can barely move any of it.

The combined error alone therefore says little about whether each part is right.
Kappa and the signed errors have to be looked at beside it, which is why both are reported here.

== The eye model and the calibration moment // LOCKED
In the final pipeline, the pye3d eyeball no longer decides the gaze, it only helps choose between the pupil's two tilts.
The gaze therefore rests on the ellipse's shape alone, and the three-dimensional model adds little beyond preventing flips.
However, this relies on knowing that the participant looks at the boards, which an eye tracker can generally not assume.

The misplaced eyeball is, however, a sign that the model does not fit the real eye.
The simulated eyes, which follow the model exactly, were found within a millimetre, so the gap lies between the model and the real eye.
The cornea is the most likely part of that gap, as the real pupil is seen through it, and pye3d's correction for it was learned for eyes 26--49mm from the camera, not the 90mm of this rig.
A cornea that bends the light more the further the eye turns could also give a pattern by gaze direction, such as the one described in @sec:remaining.
One wrongly modelled part could therefore explain both open findings, though this was not tested.

The calibration showed that when kappa is fitted can matter more than how.
More calibration targets changed the error by about 0.2°, whilst calibrating on the first or the second look at the same target changed S01's kappa by 2.4°.
Waiting longer within the calibration window did not help, so the pupil seems to keep changing for longer than the warm-up allows.

As the pupil was larger at calibration for nearly everyone, but only some participants leaned, the pupil's size alone does not predict the lean.
This fits the literature, where the pupil-size artefact differs in size and direction between people @drewes2014psa@hooge2024psa.
A calibration spread over the session, rather than taken from one moment, would likely help average this out.

== Polynomials and re-seating // LOCKED
A fitted mapping was the most accurate method in the project, but only on the board it was fitted on.
Its weakness was not the distance, but the person moving between sessions.
Each time the head is moved, even though a chin rest was used, the eye sits slightly differently in the eye image, and a mapping on the pupil's position reads this as gaze.
A chin rest therefore does not remove the problem of a head-worn tracker slipping @niehorster2020slippage, it only makes it smaller.

PCCR copes with this, as the glints move with the eye.
It also made the pupil detector matter less, as seen in E9, as even the simple dark blob did well with it.
Its cost is coverage, as the glints were lost on the top row for three of the five participants.
Furthermore, as mentioned, the pupil detector might matter more as other error sources become alleviated.

Neither method is thus better outright.
The eye model covers the whole board from one calibration target, but leaves about 3°.
PCCR reaches about 1°, but needs several fitting targets, ideally at each distance, and only works where the glints are found.

Generally, this report believes that they each are their own tool, best for their own job, but that an eye-model based eye tracker is more versatile, aligning more with this report's philosophy.

== What remains // LOCKED
The remaining error was characterised as primarily steady.
This means it may call for a better model rather than better measurements.
A better pupil detector would mostly lower the noise, which was the smaller part, and the rig was already ruled out.

The seen steady pattern by gaze direction points at the eye model.
Eight of the ten pairs of participants had patterns that correlate positively, so part of its shape is shared, whilst its strength differs from person to person.
A shared shape fits the model's fixed assumptions, which are the same for everyone, such as one eyeball size and a borrowed cornea correction.
A personal strength fits eyes that differ in exactly those things.
A cornea model valid at a larger or different range of camera distance, and eye parameters fitted per person, could therefore possibly remove part of it.
This would also fit why a fitted mapping, which is fitted per person, removed about 2.5° where kappa could not.

Each board's offset likely belongs to what is fitted once per session, kappa and the eyeball, and so to the calibration moment discussed above.
The part that follows neither is still unexplained, and may be in large part noise currently hidden in consistent errors sources.
It may come from where the person really looks, as a hold on a target is never perfectly still, or from the pupil changing size from target to target, but neither was tested.

== Limitations // LOCKED
The data is small.
Five participants were recorded on one rig, with the right eye only, at three linear distances, and with the head on a chin rest.
The numbers therefore strongly describe these five people on this rig, and not as much how it would carry over to other people, to free head movement or to a head-mounted version.

The final pipeline was not tested on an independent group.
It came out of experiments on S01's sessions, and was then measured on the same five participants, so its numbers may be slightly better than they would be on new people.
The simple pupil detectors were likewise tuned on S01's frames only, which may have favoured the subject's eyes over the others'.

Two parts of the final pipeline are fitted to this setup.
Forcing the gaze orientation via the eye model towards the boards uses the knowledge that the participant looks at the boards, which a general eye tracker does not have.
The cornea correction is borrowed from pye3d, which learned it for eyes 26--49mm from the camera, and is used at the very edge of that range.

Lastly, the rig was measured by hand.
E8 and the rig checks put these measurements within about a centimetre, and showed that such errors change the error by tenths of a degree, but the rig was never measured with a more precise method.

// =====================================================================
= Conclusion and future work <sec:conclusion> // LOCKED
A physical eye tracker was built from a self-built rig with two cameras and a chin rest.
It then utilised a pipeline of open components such as AprilTags for the targets, EllSeg for the pupil and pye3d for the eye model.
Every stage has a switch, so its component can be turned off or swapped whilst the rest stays the same.
Off the shelf, the components did not work together, and three primariy fixes made them do so.
That was 1. a crop around the eye for EllSeg, 2. an eyeball placed from the iris for pye3d, and 3. the pupil's tilt chosen towards the boards.

The final pipeline's error was 3.3, 3.0 and 2.9° at 1, 2 and 3m, with 13 of 673 targets failed, against 4.0, 3.4 and 3.8° and 123 failed targets on the original pipeline, which even already had some of the fixes implemented.

Each stage changed the total error in its own way:
- *Finding the eye* decides whether the pipeline works at all, as without the crop, the error was above 10°.
- *Detecting the pupil* decides it for some people, as the simple detectors could not calibrate any of S02's sessions.
- *Modelling the eye* decides the failures, as its flips caused most of them.
- *Calibrating* on more targets lowered the error by only about 0.2°, but the moment of calibration set a personal lean.
- *Placing the gaze point* at the wrong depth added the predicted parallax of about 3--5°.
The rig's measurements and the targets changed the error by only tenths of a degree.

About 3° remains, of which the source is not known, but a fitted mapping removed about 2.5° of it, pointing at the eye model.

Future work could therefore start with an improved eye model.
That new model might have an improved cornea model valid at wider camera distance range.
It may even be able to fit eye parameters per person.
Generally, this reports deems pye3d to be very black-box to work with, and would encourage exploring a more open solution.

A calibration from more than one recording could remove the personal lean, or different protocols.
Finally, this report encourages taking the methodology and applying it to a head-mounted version, possibly with more participants.

#pagebreak()

#bibliography("../shared/refs.bib", style: "apa")

#pagebreak()

#heading(numbering: none)[Appendix] // LOCKED
#counter(heading).update(0)
#set heading(numbering: "A.1")

= Link to the repository // LOCKED
The code and the decision log can be found at: // insert the URL

Note that this is the shared codebased with the companion project.

= Reproducing the results // LOCKED
The code is a Python 3.13 workspace managed with uv, with four packages: `core`, `real`, `sim` and `analysis`.
OpenCV is pinned to version 4, and pye3d to version 0.3.2.
The recordings and the experiments' results are not included in the repository.

Guides of how to use the project is also described in the repository.

The results are reproduced in three steps:
+ `uv sync` installs the workspace.
+ `uv run process-all` runs the image stages (undistortion, EllSeg and the tags) on every session in `data/sessions/`. The flags `--also-crop-off`, `--also-undistort-off`, `--also-crop-glint`, `--also-detector-hough` and `--also-detector-blob` add the image runs that E2, E3 and E4 need.
+ `uv run experiment <name>` runs one experiment on every session, where the name is one of E1--E6, E7a--E7d, E8, E9, PYE3D, CAL, SIZES or REMAIN. It runs on the final pipeline by default, and on the original with `--pipeline original`. Each run writes `results.csv`, `figure.png` and `about.md` to a new folder in `figures/experiments/<name>/`.

Recording a single session on the final pipeline can be done with with:

```
uv run record-session --subject S05 --eye right --skip-rig
```

A single session can be processed on the final pipeline with:

```
uv run process-session data/sessions/<session> --pye3d-fit session --pupil-from-iris --pye3d-on-ours shape --pye3d-cornea 49mm --pye3d-tilt boards
```

The report's own figures are made from an experiment's `results.csv` by the scripts `make_*_figure.py` in `report/typst/shared/figures/`.

= Decision log // LOCKED
Every decision of the project was logged as it was made.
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
