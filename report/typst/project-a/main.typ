#import "../shared/preamble.typ": *
// Budget: 12-30 pages without appendix and references (researcher, 2 Dec). Whatever makes sense, it is most important to be clear and provide unambiguous understand, even if it means more lines written and more images with explanations
// Writing rule (researcher, 8 Dec): one sentence per line, an empty line between paragraphs.
// Marks: \missing = waits for #39 (more people); \note{...#43...} = numbers replaced by the final re-run (#43).
// Style (researcher, 9 Dec): simple and explanatory, even if it takes more sentences; no "we" or "I"; a reader without an eye-tracking background should be able to follow.
// Project A is not a research project: it relays what was done and what was found.
// Purple [Suggestion: ...] marks are Claude's (9 Dec): keep, edit or remove each one.
#show: report.with(title: "Seeing the error: a physical gaze-estimation pipeline with swappable parts", author: "Marcus Aandahl\nIT University of Copenhagen", date: "Draft, " + datetime.today().display())

#pagebreak()

#abstract[
For this project, a chin-rested eye tracker was built.
It includes an infrared eye camera and a scene camera, and uses a geometric gaze pipeline whose parts can be turned off or swapped one at a time.
Participants looked at 3$times$3 grids of AprilTag targets @olson2011apriltag @wang2016apriltag2 at 1, 2 and 3m, and the gaze error was measured at each target's known depth.
The pipeline initially used EllSeg @kothari2021ellseg to detect the pupil, followed by the geometric eye model pye3d @swirski2013 @dierkes2019 to estimate the gaze and the gaze point.
It was quickly found, as expected, that using the two parts off the shelf created large errors, and thus mitigation measures were necessary.

EllSeg takes a 320$times$240 image, so the 640$times$480 eye image was halved and the pupil shrank to about 6px.
Instead a guess of the approximate pupil location was found via a first pass of EllSeg on the whole image, and then following the eye from frame to frame, was given to EllSeg at full resolution.
On the target frames this raised EllSeg's median pupil confidence from 0.93 to 1.00 (from 42% to 100% of frames at 0.95 or above), and without it the error was 10--41° larger.
Thereafter, the pye3d model caused most of the remaining failures. It did so by placing the eyeball wrongly, and on some targets, even flipped the gaze to the opposite tilt of the pupil/eyeball.
This was remedied by first taking EllSeg's pupil and normalising it in terms of a ratio to the iris, then fitting it on a self-modeled eyeball using least squares. This eyeball was then passed on to pye3d to compute the gaze off of it, and keeping the gaze that points towards the targets.
This cut the failed targets from 25 to 2 of 187 for one participant and from 40 to 5 of 135 for the other, and lowered the error on every board. #note[Final numbers for all participants after \#43.]

With these changes, the median error is 3.0--4.0° on each board for both participants, down from 3.4--4.6° before.
About 85% of this remaining error is systematic, and only about 15% is random noise.
The systematic part has two pieces.
The first is an offset that is set once per session, by the calibration and by the eyeball fit, and that changes from one session to the next.
The second is a pattern that depends on where the person looks; the pattern has the same shape for both participants, but a different strength.
The measurements of the rig, the tags and the boards add at most a few tenths of a degree.
]

#pagebreak()

#outline(depth: 2)

#pagebreak()

// =====================================================================
// Introduction is locked in - approved
= Introduction <sec:intro>
Eye trackers are used to see where a person looks.
Manufacturers usually quote an accuracy of 0.5--1° under ideal conditions @kassner2014pupil @pupillabs2024core.
In practice the error is often larger and usually reported as a single number.
That number hides where the error comes from.
This leads to the problem statement:

#align(center)[
_How large is the error of a physical eye tracker, and how much does each part contribute?_
]

The known sources of errors listed in the literature are many: the eye/pupil detector, the model used for gaze estimation, the person-to-person variations, the measured positions of the cameras, and the parallax between the eye and the camera that sees the scene @mardanbegi2012parallax.
They are rarely shown separately, on one physical rig, with the same data.
Without that, it is hard to know which part is worth improving.

This project seeks to build a physical geometric-first eye tracker pipeline in which each part can be swapped or tuned, and seeks to measure each part's error.
I takes a pupil ellipse and transforms it into a 3D eye model, which then is used to find a gaze ray, before then turning it into a point at the target's depth that can be compared with the true target.
#suggest["I takes" looks like a typo for "It takes".]
The participant sits in a chin rest and looks at targets at 1, 2 and 3m.

To answer the problem statement, given the chosen setup, the project ran a sequence of experiments, each answering one question about the error.
First, the total error was measured, per person, per distance and per position on the board.
Then each part of the pipeline was turned off or replaced, one at a time and in combination. More specifically 1. how the eye is found in the image, 2. how the pupil is detected, 3. how the eye is modelled, 4. how the personal calibration is made, and finally 5. how the pupil is turned into a gaze direction.
The parallax between the eye and the camera that sees the scene was measured against its prediction.
Because the eye model turned out to misplace the eyeball on real images, a study of the eye model followed, which led to the final pipeline.
Finally, the error that remains on the final pipeline was split into the part that is noise and the part that is systematic.
Alongside the measurements, the project contributes the physical rig, the recording protocol and a processing pipeline in which every stage can be switched.

The report first introduces the eye, the cameras and the methods for detecting the pupil and estimating the gaze (@sec:background).
It then describes the rig and the processing pipeline (@sec:system) and the methodology and experiments (@sec:method).
Thereafter, the results are presented, from the total error to the final pipeline and what remains of the error (@sec:results).
Finally, the report discusses what contributes to the error (@sec:discussion), answers the problem statement and points to future work (@sec:conclusion).
#suggest[The background now also starts with a short overview of what an eye tracker does and how errors are measured, for a reader new to the field; the first sentence of this paragraph could mention that, e.g. "The report first explains how an eye tracker works, and introduces the eye, ...".]

// =====================================================================
= Background <sec:background>
This section explains the ideas that the rest of the report builds on.
It is written for a reader who has not worked with eye tracking before.
The survey of eye and gaze models by #cite(<hansen2010beholder>, form: "prose") gives a broader overview of the field, and its way of dividing up the methods is followed here.

== What an eye tracker does <sec:chain>
Most eye trackers today are video-based: a camera films the eye, and software works out from the images where the person is looking @hansen2010beholder.
That work can be split into a chain of three steps, where each step uses what the step before it produced (@fig:chain).

+ *Find the pupil in the image of the eye.* This is an image-processing problem: the result is the outline of the pupil, usually described as an ellipse.
+ *Turn the pupil into a direction.* This is a geometry problem: the result is the direction in which the eye points, as a line in 3D that starts at the eye.
+ *Turn the direction into a point.* The result is the point in the world that the person looks at. A direction alone does not say how far along it to go, so this step also needs to know, or guess, the distance to what the person looks at.

#figure(
  image("../shared/img/kappa.pdf", width: 100%),
  caption: [The first two steps of the chain as they are done in this project. EllSeg finds the pupil and fits an ellipse to it (1). pye3d turns many such ellipses into a model of the eyeball, and reads off the direction in which the eye points, its optical axis (2). A personal correction, the angle kappa, turns that into the direction in which the person actually looks, the visual axis (3). Each part is explained in the sections below.],
) <fig:chain>

#cite(<hansen2010beholder>, form: "prose") separate eye trackers by where the camera sits.
A _remote_ tracker has its camera in front of the person, for example below a computer screen, and the person's head is free to move.
A _head-mounted_ tracker is worn like a pair of glasses: it has an eye camera that films the eye from close by, and a _scene camera_ that films what the person sees.
The gaze point is then given as a point in the scene camera's image.
The rig built for this project is in between the two.
It is built like a head-mounted tracker, with an eye camera and a scene camera fixed to one frame, but the frame stands on a table and the person rests their chin on it, so that the head does not move during a recording.

Most trackers light the eye with infrared light, which the person cannot see.
In infrared light the pupil stands out clearly from the iris, whatever the colour of the eye.
If the light shines from right next to the camera, the back of the eye reflects it straight back and the pupil looks bright, like red eyes in a flash photograph; if the light comes from the side, the pupil looks dark @hansen2010beholder.
In the images of this project's eye camera the pupil looks dark.
The infrared lights also leave small, bright reflections on the front surface of the eye, called _glints_.
Glints are useful because they stay almost still when the eye turns, while the pupil moves; they are used later as a reference point for the pupil (@sec:mapping).

=== How the error is measured
The error of an eye tracker is the difference between where the tracker says the person looks and where the person really looks.
It is given as an angle, seen from the eye or the camera, because the same angle is a different number of millimetres at different distances.
One degree is about 17mm at 1m and about 52mm at 3m.
Two words are used for two different kinds of error.
_Accuracy_ is how far, on average, the reported gaze lands from where the person looks.
_Precision_ is how much the reported gaze jitters from one frame to the next while the person looks steadily at one point.
A tracker can be precise but inaccurate: the gaze is steady, but steadily in the wrong place.
This report is mostly about accuracy.

== The eye and kappa <sec:eye>
The eyeball is roughly a sphere, about 24mm across.
At its front sits the _cornea_, a clear dome that bends incoming light.
Behind the cornea is the _iris_, the coloured ring, and in its middle the _pupil_, a hole that lets light into the eye.
At the back of the eye is the _retina_, which senses light, and on it a small spot of sharp vision called the _fovea_.
A person turns their eye so that what they want to see lands on the fovea.

Two lines through the eye matter for eye tracking (@fig:chain, part 3).
The eye's _optical axis_ runs through the centre of the eyeball and the centre of the pupil.
This is the line a camera can measure, because it can see the pupil.
Where a person actually looks is the _visual axis_, the line through the fovea.
The fovea does not sit exactly behind the pupil, so the two lines differ by a small angle, called _kappa_.
#suggest[Strictly, the angle between the optical and the visual axis is called angle alpha, but eye-tracking papers usually call it kappa. A footnote could say so.]
Kappa is about 5° in adults (on average 4.96°, with a standard deviation of 1.38° @gharaee2014kappa).
The visual axis usually points a few degrees towards the nose and about 1.5° upward from the optical axis @guestrin2006.
Kappa differs from person to person, and it cannot be seen in an image.
Every tracker that uses a model of the eye therefore has to measure it in another way.
The usual way is a _calibration_: the person looks at one or more targets at known positions, and kappa is set to the angle between the measured optical axis and the true direction of the target.
In this project one calibration target is used.

The cornea in front of the pupil acts as a lens, focusing incoming light.
This means that the camera never sees the pupil itself, but an image of it that the cornea has bent, much like a spoon looks bent in a glass of water.
The cornea magnifies the pupil and shifts it, and the more the eye turns away from the camera, the more it shifts @dierkes2018.
So the pupil seen in the image is not exactly where the pupil physically is.

The pupil also changes size: it narrows in bright light and when the person looks at something near, and widens in the dark.
Its centre moves slightly when it does, which shifts the measured gaze by 0.3--5.2° between a wide and a narrow pupil, even though the eye has not turned @drewes2014psa @wildenmann2013 @choe2016.
This is known as the _pupil-size artefact_.

The iris, in contrast, keeps its size.
It is about 11.7mm across in almost everyone @rufer2005.
Because its real size is known, its size in the image tells how far the eye is from the camera, like a ruler held next to the eye.
This is used later to place the eyeball (@sec:eye-model).

== Cameras and lenses <sec:cameras>
Both cameras are described with the _pinhole camera model_: every ray of light is assumed to pass through one point, the camera's centre, before it lands on the image.
With this model, every pixel in the image belongs to one direction out of the camera.
To know which direction, two properties of the camera are needed: its _focal length_, which says how strongly it magnifies, and its _lens centre_ (or principal point), the pixel that the camera looks straight through.
They are collected in a small matrix called $K$, the camera's _intrinsics_ @hartley2003.

Real lenses do not follow the pinhole model exactly.
They bend straight lines, most often outward towards the edges of the image (_barrel distortion_), in a way similar to how the cornea bends the image of the pupil.
This bending is described by a few extra numbers, the _distortion coefficients_.
If it is not corrected, a pupil or a target near the edge of the image is seen in the wrong direction.

Both the intrinsics and the distortion coefficients are found by _calibrating_ the camera: a checkerboard with squares of a known size is photographed from many angles, and the numbers are chosen so that the corners of the squares land where they are seen @zhang2000 @hartley2003.
Once they are known, every image can be _undistorted_, so that it follows the pinhole model.

The cameras' positions relative to each other (how far apart they are and how they are turned) are a separate set of numbers.
On this rig they were measured by hand (@sec:system).

== Finding the pupil <sec:pupil>
#cite(<hansen2010beholder>, form: "prose") group the methods for finding the eye and the pupil by what they look for: the eye's shape, simple features such as a dark region or bright glints, or the eye's overall appearance, learned from many example images.

Classical methods look for the pupil's shape or darkness.
The simplest ones keep every pixel that is darker than a chosen threshold, and take the largest dark blob as the pupil.
Another simple method is the _Hough circle transform_: every edge in the image votes for all the circles it could be part of, and the circle with the most votes wins.
More refined methods search for the edges in the image, throw away the edges that cannot belong to a pupil, and fit an ellipse to the rest @fuhl2016else.
These methods need no training and are fast.
Their errors, though, are uneven: most of the time they are close, but sometimes they are far off, for example when eyelashes cut through the pupil's edge, when the eyelid covers part of the pupil, or when a dark part of the iris is mistaken for the pupil.

Learned methods are instead trained on many labelled eye images, and learn to mark which pixels belong to the pupil, the iris and the rest of the eye.
EllSeg @kothari2021ellseg is such a method.
It is trained to output the whole pupil and the whole iris as ellipses, even when part of them is hidden behind the eyelid.
On public datasets its median error in the pupil's centre is 0.3--1.7px at its input size of 320$times$240 pixels.
The project uses EllSeg as its main pupil detector, and compares it with the two simple methods (a dark blob and Hough circles).

== From the pupil to a gaze direction <sec:gaze>
#cite(<hansen2010beholder>, form: "prose") divide the methods that turn eye features into gaze into two main families.
_Model-based_ methods use the geometry of the eye and the cameras to compute the direction in which the eye points.
_Regression-based_ (or interpolation-based) methods skip the geometry and learn a formula that maps what is seen in the eye image straight to a gaze point, from examples.
A third family uses the eye image as a whole, without first finding the pupil; it is not used here.
The project's main pipeline is model-based; the regression-based family is used as a comparison.

=== The geometric eye model <sec:model>
A pupil seen from straight ahead is a circle.
Seen at an angle, it looks like an ellipse, and the rounder the ellipse, the more directly the pupil faces the camera.
The ellipse's shape therefore tells how much the pupil is tilted, and in which direction.
Two problems remain.
First, two different tilts give exactly the same ellipse, mirrored around the line of sight, so one ellipse cannot tell which of the two is right.
Second, a small circle close to the camera and a large circle further away give the same ellipse, so one ellipse cannot tell how far away the pupil is.

#cite(<swirski2013>, form: "prose") solve both problems by looking at many frames at once.
From each ellipse they work out the two circles that could have produced it.
The pupil always sits on the surface of the eyeball and faces away from its centre, so across many frames, in which the eye looks in different directions, there is one eyeball sphere that fits the pupils best.
Once that sphere is known, it decides which of the two tilts is right in each frame: the one that faces away from the eyeball's centre.
The size problem is solved by assuming the size of the eyeball.

pye3d, the implementation used in Pupil Labs' software, follows this approach.
It assumes that the pupil's centre sits 10.39mm from the eyeball's centre.
It also adds a correction for the cornea's bending of light @dierkes2018 @dierkes2019.
That correction was found by simulating eyes with a cornea, running the plain model on them, recording how wrong it was, and then subtracting that mistake on real eyes.

Once the eyeball is known, each new pupil ellipse gives a gaze direction.
That direction can be read in two ways, and the difference matters later (@sec:eye-model).
It can be read from the _ellipse's shape_, as the pupil's tilt, using the eyeball only to choose between the two possible tilts.
Or it can be read from _where the pupil sits on the eyeball_, as the line from the eyeball's centre through the pupil's centre.
Both give the optical axis.
Kappa, found with the calibration target, then turns the optical axis into the visual axis.

=== The fitted mapping <sec:mapping>
Instead of modelling the eye, a regression-based method learns how the eye image relates to the gaze point from examples @hansen2010beholder.
The person looks at a set of calibration targets, for example a grid of nine, and the pupil's position in the eye image is recorded for each.
A simple formula, usually a polynomial, is then fitted so that it maps the pupil's position in the eye image to the target's position @blignaut2014 @narcizo2021.
After that, the formula is applied to every new frame.
Such a mapping is simple and fast, and needs no model of the eye or the cameras.

The pupil alone has a weakness: if the whole eye moves relative to the camera, the pupil moves in the image even though the eye has not turned, and the mapping reads that as a change of gaze.
A common remedy is to use the vector from a glint to the pupil's centre instead of the pupil alone.
This is called _pupil-centre corneal reflection_ (PCCR) @guestrin2006 @hansen2010beholder.
When the eye only shifts, the pupil and the glint move together and the vector stays almost the same; when the eye turns, the pupil moves while the glint stays almost still, and the vector changes.
The glint thus acts as a reference point that separates the eye moving from the eye turning.

A mapping is exact only at the distance it was fitted at, because of the parallax described in @sec:parallax.
Distance can be added in two ways.
#cite(<narcizo2015depth>, form: "prose") add a correction to the mapped point that grows with one divided by the target's distance, following the geometry of the gap between the eye and the scene camera; the target's distance must then be known.
#cite(<mansouryar2016>, form: "prose") instead calibrate at several distances and fit one mapping over all of them, which needed at least two calibration distances.
The project tried a version of both ideas: the target's distance, as one divided by the distance, added as an extra input to the polynomial (experiment E7b, @sec:method).

The same weakness explains a known problem of head-worn trackers, _slippage_.
A mapping is fitted once and describes how the eye sat relative to the camera at that moment.
If the tracker then slips on the head, the eye moves in the image without turning, and a method that does not model where the eye sits relative to the camera reads that movement as gaze.
When the wearers of head-worn trackers moved them by 1--2cm on purpose, some trackers' errors grew by 5.9--25°, while trackers that model the eye's position relative to the camera stayed within 0.8° @niehorster2020slippage.
On a chin rest the tracker cannot slip, but the person can sit down slightly differently, which, as the results show, has a similar effect (@sec:results).

== Parallax and the expected shape of each error <sec:parallax>
The scene camera does not sit at the eye.
On this rig it sits about 16--20cm above it.
That gap makes the distance to the target matter, as @fig:parallax shows.
Imagine two points on the person's line of sight, one near and one far.
From the eye, they lie in exactly the same direction.
From the scene camera, which looks from a different place, they lie in two different directions.
So, to place the gaze in the scene camera's image, the tracker must know how far away the person looks.

#figure(
  image("../shared/img/parallax.pdf", width: 100%),
  caption: [Parallax, seen from the side (not to scale). The person looks at the target T on the 3m board. If the gaze point is put at the right depth, it lands on T. If it is instead put at 1m, the calibration depth, it lands at P: in the same direction from the eye, but in a different direction from the scene camera, which sits a distance $b$ above the eye. The angle between the two, seen from the scene camera, is the parallax error.],
) <fig:parallax>

If the gaze point is put at the calibration depth $d_"cal"$ instead of the target's true depth $d$, the scene camera, a distance $b$ from the eye, sees it shifted by about $b (1\/d_"cal"-1\/d)$ (in radians) @mardanbegi2012parallax.
The error is zero at the calibration depth and grows away from it.
On this rig, with a calibration at 1m, the prediction is about 4.3° at 2m and about 5.8° at 3m.
In this project the targets' distances are known, so the gaze point can be put at the right depth and parallax removed; putting it at 1m instead shows how large the parallax is (experiment E8).

Each error source has its own shape: it grows, shrinks or stays the same in its own way over distance and over the direction of gaze.
The shape helps to tell the sources apart, even when their sizes are similar (@tab:shapes).
For example, a wrong kappa turns every gaze direction by the same angle, so its error is the same at every distance.
A wrongly placed eyeball, on the other hand, is a small offset in millimetres; the calibration at 1m hides it there, but it shows up at other distances.

#figure(
  caption: [Error sources and the shape each should have over distance, at a target's known depth after a one-point calibration at 1m (from the simulator of Project B, and @mardanbegi2012parallax).],
  table(
    columns: 3,
    align: left,
    table.hline(),
    [Source], [Shape over distance], [Why],
    table.hline(),
    [kappa wrong], [constant], [a direction error at the eye],
    [eyeball position wrong (absorbed by kappa at 1m)], [zero at 1m, grows away from it], [an offset seen from different depths],
    [scene camera position wrong], [zero at 1m, grows away from it], [the same, at the other end],
    [gaze put at the wrong depth (parallax)], [$b (1\/d_"cal"-1\/d)$], [the eye--camera offset],
    [cornea mismodelled], [grows with the eye's turn, not with distance], [refraction depends on the angle],
    [pupil detection noise], [random per frame], [reduced by the median over a hold],
    table.hline(),
  ),
) <tab:shapes>

// =====================================================================
= System <sec:system>
This section describes what was built: the rig, how the cameras and targets were calibrated, how a recording is made, how it is processed into a gaze error, and the switches that make each part replaceable.

== The rig
The rig (@fig:rig) is a rigid frame with a chin rest.
The chin rest keeps the head still, so that the head's movement does not add an error of its own, and the remaining errors can be studied one at a time.
An infrared eye camera (640$times$480 pixels, about 30 frames per second, with built-in infrared lights) sits below the eye and is tilted 30° upward, so that it sees the eye from below at about 8--10cm.
A Logitech C525 webcam (1280$times$720 pixels) looks forward as the scene camera, 195.7mm above the eye camera's tilt axis.
The offsets between the cameras were measured by hand and are stored with every session.

#figure(
  image("../shared/img/rig.svg", width: 75%),
  caption: [The rig, seen from the side, with the measured offsets.],
) <fig:rig>

== Calibration of the cameras and the targets
Both lenses were calibrated with checkerboards (@sec:cameras).
A calibration can look good and still be unreliable: the usual quality number, the reprojection error, says how well the corners fit, but a low value can hide a focal length that would come out quite differently from another set of photos.
The calibrations were therefore also checked for stability: each was repeated on two halves of the photos, and the results had to agree.
Both lenses turned out to have strong barrel distortion.
The eye camera's lens centre was 54.5px away from the middle pixel of the image; pye3d assumes that the two are the same, so this had to be corrected (@sec:pipeline).

The targets are _AprilTags_ @olson2011apriltag @wang2016apriltag2: printed black-and-white square codes, similar to QR codes, that software finds reliably in an image.
Each tag has its own number, and its four corners can be located precisely.
If the camera's lens is calibrated and the tag's printed size is known, the corners also give the tag's position and orientation in 3D.
The tags were printed at 76.8 and 164mm, nine per board in a 3$times$3 grid, with boards at 1, 2 and 3m.
Each target's 3D position comes from its tag's position as seen by the scene camera, scaled by the measured print size.
How the corners are located turned out to matter: with OpenCV's default corner refinement, a tag in a rendered test image came out 14mm too far away at 1m, while the AprilTag library's own refinement brought this down to 2.3mm, so the latter is used.

== Recording protocol <sec:protocol>
A session starts with a _warm-up_ in which the participant looks around the corners of the board.
The warm-up gives the eye model frames in many different directions, which it needs to fit the eyeball (@sec:model).
Then follows the _calibration target_, the centre of the 1m board, which is used to find kappa.
Then the participant looks at the nine targets of each board in turn, and holds the gaze on each for 3 seconds.
The board is changed between distances.
Meanwhile the participant leaves the chin rest, and afterwards _re-seats_ in it and does a fresh warm-up.
Re-seating means the head never sits in exactly the same place twice, which matters later (@sec:results, E7).
Every frame of both cameras is time-stamped.
A quick check, run right after a recording, reports missing targets, unusable calibrations and how often the tags and the pupil were found, so that a failed recording can be redone at once.

== Processing pipeline <sec:pipeline>
A recording is processed in a fixed sequence of stages.
The description below is the final pipeline (decision 399 in the project's decision log); the experiments in @sec:results show how it came to be.

+ *Undistort and crop.* The eye image is undistorted, and a region around the eye is cut out so that EllSeg sees the eye at full resolution. EllSeg takes a 320$times$240 image, so giving it the whole 640$times$480 image would mean halving it, which shrinks the pupil to only a few pixels. The region is found with a first pass of EllSeg on the whole image, and then follows the eye from frame to frame.
+ *Find the pupil and the iris.* EllSeg fits an ellipse to the pupil and one to the iris. Two simple checks drop pupils that are clearly wrong: a pupil must be darker than its surroundings, and must be smaller than half the iris.
+ *Fit the eyeball.* The project's own eyeball fit runs once per session. It searches for the position of an eyeball, with a pupil disc on its surface, whose image in the eye camera matches EllSeg's pupil ellipses as closely as possible (a _least-squares fit_). The pupil changes size during a session (@sec:eye), so each frame's pupil size is not left free but set from the iris: 11.7mm @rufer2005 times the ratio between the pupil's and the iris's width in the image.
+ *Compute the gaze.* pye3d runs on the pupil ellipses, with corrections for the lens centre and for the camera's pixels not being exactly square. On every frame, pye3d's own eyeball is replaced by the one from step 3, and pye3d computes the pupil's tilt and the gaze direction from the ellipse's shape. The cornea's bending of the gaze is corrected with pye3d's correction. That correction was only learned for eyeballs 26--49mm from the camera, while this eye sits about 90mm away, so it is evaluated at 49mm, the edge of its range. Of the pupil's two possible tilts (@sec:model), the one that points towards the boards is kept.
+ *Calibrate and place the gaze point.* The gaze is moved into the rig's coordinates, kappa is fitted on the calibration target, and the gaze point is put at the target's known depth (or at 1m, to measure parallax).

The image stages (1--2) take about 7 minutes per session.
Everything after them reads small result files and takes seconds, which makes it cheap to try many variants of the later stages.

== Error metric <sec:metric>
The error is the angle, seen from the scene camera, between the gaze point and the target.
For each target, the error is the median over the frames of the 3-second hold, after the first 0.5 seconds are skipped to let the eye settle on the target.
The median is used instead of the mean, because it is hardly moved by a few bad frames, such as a blink.

The angle alone says how far off the gaze is, but not in which direction.
Signed errors are therefore reported alongside it: horizontal (+ means right of the target, as the participant sees it) and vertical (+ means below the target).
With signs, an error that always leans the same way, such as a constant offset upward, can be told apart from an error that scatters in all directions.

== Swappable parts
Every stage has a switch, so that one part can be turned off or replaced while the rest stays the same (@tab:switches).
Comparing the error with and without a part shows what that part is worth.

#figure(
  caption: [The switches used in the experiments, and the experiments that use them.],
  table(
    columns: 3,
    align: left,
    table.hline(),
    [Part], [Off or replaced by], [Experiment],
    table.hline(),
    [crop around the eye], [the whole image (EllSeg halves it)], [E2, E3, E9],
    [glint crop], [a crop centred on the glints], [E3, E9],
    [pupil detector], [Hough circles; a dark blob], [E4, E9],
    [pupil checks], [off], [E2],
    [undistortion, lens centre, square pixels], [off], [E2],
    [refraction (cornea)], [off (Świrski's model)], [E2],
    [eyeball], [re-fitted all the time; fresh per board; own fit from the iris], [E5, E9, @sec:eye-model],
    [calibration], [1--27 targets; progressive], [E6],
    [mapping], [polynomials on the pupil; PCCR], [E7, E9],
    [depth], [known; assume 1m], [E8],
    table.hline(),
  ),
) <tab:switches>

// =====================================================================
= Method <sec:method>
#include "../shared/way-of-working.typ"

== Participants and data
The participants sit in the chin rest and record 5--6 full sessions each, every session covering the 1, 2 and 3m boards, in one visit.
The right eye is recorded, and participants do not wear glasses.
The rig is not changed between people.
So far two people have been recorded: S01 (the researcher, 7 sessions) and S02 (5 sessions, wearing contact lenses, and unsure which eye is dominant).
#missing  Three more participants (\#39).

Every valid session counts.
A session is left out only for a recording fault, such as a session that stopped before the end.
A target whose tag or pupil is never found is left out on its own.
A target on which the method fails stays in, and is counted as a failure if its error is above 10°.
Only the researcher's eye images are shown in this report.

== Checking the code
Before any real data was trusted, the processing code was checked on a simulated session.
The simulated eye is perfect: a circular pupil on a sphere, with no cornea and no noise, written in the same file format as a real recording and processed by the same code.
It came out at 0.0002° on every target, with kappa found exactly.
So everything after the image stages adds no error of its own, and the errors on real data come from the images, the measurements and the eye.

Several pitfalls in the off-the-shelf parts were found on the way, and are part of the result.
pye3d cannot handle a pupil image that is perfectly symmetric.
Its confidence thresholds would have left its eyeball model without most of EllSeg's frames.
It assumes square pixels and a lens centre in the middle of the image, neither of which holds for this camera.
And version 5 of OpenCV breaks it, so version 4 is used.

== Statistics
The statistics are descriptive: they describe the data, without tests of significance.
The numbers are built up in steps.
Each target's error is the median over its hold; each board's error is the median over its targets; each person's error is the median over their sessions; and when people are pooled, each person counts once.

How much a person's sessions differ is given as the standard deviation, with a second measure beside it, the median absolute deviation multiplied by 1.48 (MAD$times$1.48).
The two are equal when the values are spread evenly, but one unusual session raises the standard deviation much more than the MAD.
When the two differ a lot, one session is driving the spread.

A target is counted as failed when its error is above 10°.
On the early recordings, no target fell between 9.2 and 13.5°, so the exact choice of the line does not change which targets count as failed.
With only a few people, no significance tests are made.

== Experiments
Each experiment answers one question, and is run with one command (`uv run experiment <name>`), which writes its numbers, a figure and a description of how they were made.

/ E1 Total error: How large is the error, per person, per distance and per position on the board?
/ E2 One part at a time: How much does each part matter? Each switch is turned off in turn, and the change in the error and in kappa is measured.
/ E3 Glint crop: Is a crop around the glints better than EllSeg's own crop around the eye, or than the whole image?
/ E4 A simple pupil detector: How do Hough circles and a dark blob compare with EllSeg?
/ E5 The eyeball: Should pye3d's eyeball be left to update itself, be fixed after the warm-up, or be fitted fresh for each board?
/ E6 Kappa from more targets: Does kappa get better when it is fitted on more targets (1--27), measured on the targets left out?
/ E7 Polynomial vs geometry: Does a fitted mapping do better than the eye model? (a) at the same distance; (b) with distance as an input; (c) at the wrong distance, against the mapping's own error plus parallax; (d) do the predictions for parallax of #cite(<mardanbegi2012parallax>, form: "prose") hold? Each with the pupil alone and with PCCR.
/ E8 Parallax: When the gaze point is put at 1m instead of the known depth, does it move by the predicted parallax? A least-squares fit finds the gap $b$ and a constant offset from the data.
/ E9 How the methods interact: Does the best choice in one stage depend on the choice in another? Each image run is crossed with each mapping.
/ The eye model: Why does pye3d's eyeball not match the eye on real images, and what fixes it (issues \#45--\#52)?
/ REMAIN: Why does about 3--3.5° remain on the final pipeline, and how much of it is noise?

E1--E9 were run on S01's seven sessions, with the pipeline of the time (pye3d's own eyeball, fixed after the warm-up).
They are re-run on every participant with the final pipeline in \#43.

// =====================================================================
= Results <sec:results>
#note[E1--E9 below: S01's 7 sessions, the pipeline before the eye-model study (pye3d's own eyeball, fixed).
Re-run on all participants and the final pipeline in \#43.]

The results follow the order in which the work was done.
E1 measures the total error; E2--E9 take the pipeline apart; the eye-model study builds the final pipeline; and REMAIN explains what is left.

== E1: Total error
The first question was how large the error is overall.
The median error was 4.3° at 1m, 4.6° at 2m and 4.3° at 3m (@fig:e1).
It was flat over distance, as it should be when the targets' depths are known, since parallax is then removed.

The signed errors show that the gaze leaned upward and slightly to the right.
Horizontally the lean was +1.1, +0.5 and -0.2° at 1, 2 and 3m, and vertically -2.6, -2.6 and -1.9°.
25 of the 187 targets failed, almost all of them in two sessions (13:35 and 25 Nov 12:07).

The position on the board mattered on every board.
The corners were worst (4.8--5.3°), the edges next (4.3--4.9°) and the centre best (3.4--4.1°).
The upward lean was not one constant shift either: on the top row the gaze overshot upward by 3--5°, and on the middle and bottom rows by 1--3°.
That looks like a vertical range that is stretched, on top of a constant offset.

#figure(
  image("../shared/figures/e1.png", width: 100%),
  caption: [E1: the error per distance and grid position, combined and signed (S01, pipeline before the eye-model study).],
) <fig:e1>

== E2: What each part is worth
E2 turned each part off in turn and measured what changed.

*The crop decides whether the pipeline works at all.*
Without the crop around the eye, the error became 10--41° worse, and 36--48 more targets failed on each board.
EllSeg then sees the whole image halved, the pupil shrinks to a few pixels, and EllSeg picks a dark patch of the iris instead.

*Some parts mattered for single sessions, not on average.*
Without the fixed eyeball, three sessions flipped, with errors 47--86° larger, while the session 13:35 became 51° better.
Without the lens-centre correction, one whole session flipped, while the others changed by less than 0.5°.
They changed so little because kappa, fitted on the calibration target, absorbed most of the error.

*One part's error can hide in another.*
Turning the cornea correction off made the error slightly smaller at 2--3m and halved the upward lean.
But it also moved kappa by 8.4° vertically.
The cornea correction's effect did not disappear; kappa took it over.
This is why the experiments look at kappa and the signed errors, and not only at the combined error.

*Some parts made no measurable difference.*
The square-pixel correction and the pupil checks changed the error by 0.1° or less.

== E3: Glint crop
E3 asked whether a crop centred on the glints, instead of EllSeg's own crop, finds the eye better.
It did not: it was as good as EllSeg's own crop, with 0.15--0.35° more error, a slightly smaller upward lean, and no frames lost and no failures.

E3 also showed where the glints can be used.
The glints were found on 82--100% of the frames of every middle- and bottom-row target, but on none of the top-row targets.
When the eye looks up, the reflection leaves the cornea or hides under the upper eyelid.
This is a property of the rig, and it limits every glint-based method on it to the lower two rows.

== E4: A simple pupil detector
E4 compared EllSeg with two simple detectors: Hough circles and a dark blob.
On ten frames where the pupil was marked by hand, both were as precise as EllSeg, within 0.6px of the hand-marked pupil.
Over whole sessions, though, they found a usable pupil less often: Hough in 61% of the eye frames, the dark blob in 71%, and EllSeg in 93%.
Hough cost 0.5--1.1° more than EllSeg, and the dark blob 2.5--3.4° more; with the dark blob, one session could not be calibrated at all.
The simple detectors use a fixed threshold, tuned on one session, and that threshold does not follow the changes in light and pupil size between sessions.

== E5: The eyeball
E5 compared ways of handling pye3d's eyeball.
By default, pye3d keeps updating its eyeball as new frames arrive.
Fixing it after the first warm-up was best: 4.3, 4.6 and 4.3° at 1, 2 and 3m, with 6, 10 and 9 failures.
pye3d as is gave 4.7, 14.5 and 4.9°, with 20, 36 and 25 failures, because its eyeball moved after the participant re-seated and whole boards flipped.
A fresh pye3d for each board placed the eyeball 80--106mm from the camera instead of about 32mm, and did worse.

The eyeball's depth could be far off without the gaze being far off, because with a fixed eyeball the gaze is read from the ellipse's shape (@sec:model), and the shape does not depend on the eyeball's depth.
@sec:eye-model returns to the eyeball, because it turned out that the 80--106mm placements were the physically right ones.

== E6: Kappa from more targets
E6 asked whether kappa improves when it is fitted on more than the one calibration target.

Kappa from the dedicated calibration recording left a constant upward offset of about 2.5°.
Kappa fitted on any single target from the grids removed it (the vertical offset went from -2.48 to +0.01°), and lowered the error at 2 and 3m (from 4.58 to 3.73° and from 4.27 to 3.32°).
More targets helped little beyond one: the best number of targets, 13, gave 3.38° against 3.73° for one.

A follow-up experiment (CAL) looked for the cause of the offset.
The calibration recording differed from the same target looked at 25 seconds later.
The pupil was larger during the calibration in all seven sessions, and kappa shifted most where the pupil shrank most.
This is what the pupil-size artefact predicts (@sec:eye, @drewes2014psa).
The timing within the hold, the settling time and the eye model did not explain it.

A _progressive_ calibration, where kappa is updated from every target looked at so far, gained about 0.5° once ten targets were known, at no extra calibration time.

On S02, however, the calibration recording showed no upward lean, and calibrating on the 1m centre target, or on both together, added 6--14 failures (@sec:remaining).
The lean belongs to S01's calibration moment, not to the method.

== E7: Polynomial mapping vs geometry
E7 compared the eye model with the fitted mapping (@sec:mapping).

*At the same distance, the mapping wins.*
Fitted and tested on the same board, every simple polynomial beat the geometric model: 1.4--2.1° against 3.3--4.1°, measured on one target left out of the fit (E7a).
The simplest polynomials were the most robust.
Third-order and seven-term polynomials overfitted the nine points, as the literature warns @blignaut2014: they fit the calibration targets very well and the other targets badly.

*At another distance, the pupil-only mapping fails, and not because of depth.*
A pupil-only polynomial fitted on one board and used on another was 9--16° further off vertically than its own error plus the predicted parallax (E7c, @fig:e7c).
The reason was re-seating.
Between boards the participant re-seated (@sec:protocol), and the pupil for each board's centre target sat 10--52px apart in the eye image, while the whole 3$times$3 grid spans only about 100px.
The polynomial read the eye's movement in the image as a change of gaze, as in slippage (@sec:mapping).
Distance as an input worked on a perfect simulated eye, but could not model this shift on real data (E7b).
One constant offset per board did better (1.9--2.5°).

*With the glints, the mapping copes.*
With PCCR, the glints carry the eye's position in the image (@sec:mapping).
The error at the wrong distance fell from about 30° to about 5°.
On the middle and bottom rows of the board it was fitted on, PCCR was the most accurate method measured (0.5--1.2°).

*The parallax predictions.*
The predictions of #cite(<mardanbegi2012parallax>, form: "prose") held in simulation.
On real data, only the first of them could be seen through the re-seating: the error grows away from the calibration distance, in the predicted direction (E7d).

#figure(
  image("../shared/figures/e7c.png", width: 100%),
  caption: [E7c: a polynomial fitted at one distance and tested at another, against its own error plus the predicted parallax.],
) <fig:e7c>

== E8: Parallax
E8 checked that parallax behaves as predicted (@sec:parallax).
When the gaze point was put at 1m instead of the known depth, it moved by about 9% less than the predicted parallax: 3.9° at 2m (predicted 4.3°) and 5.3° at 3m (predicted 5.8°).

A least-squares fit of the signed vertical error found the gap $b$ and a constant offset $c$ from the data.
It gave $b = 149$mm, against 159mm measured on the rig, and $c = -2.4°$ at every distance.
Horizontally it gave $b = -13$mm (the rig: 0) and $c = +1.2°$.
So the rig's geometry was right to about a centimetre.

The fit also showed that comparing error sizes alone would have hidden the parallax.
Because the gaze already leaned upward by about 2.4°, the parallax first cancelled that lean and then overshot it, so the combined error looked smaller than the parallax alone (@fig:e8).

#figure(
  image("../shared/figures/e8.png", width: 100%),
  caption: [E8: the shift from known depth to 1m, the signed errors, and the fit of $b$ and $c$.],
) <fig:e8>

== E9: How the methods interact
E9 crossed five image runs (different crops and pupil detectors) with five mappings, to see whether the best choice in one stage depends on the choice in another.
It does.
The pupil detector and the crop mattered a great deal for the geometric model and hardly at all for PCCR.
With the geometric model, the dark blob doubled the error and the whole image failed (27--53°).
With PCCR, every detector gave 1.2--1.5° at 1m, because the glints carry the eye's position.
The geometric model was the steadiest across distance (4.0--4.6°).
PCCR was the most accurate near the distance it was calibrated at, but worse at 3m (7.5°), and it cannot be used on the top row.

== The eye model <sec:eye-model>
=== pye3d's eyeball does not match the eye
Drawing pye3d's eyeball on top of the eye video showed that it did not match the eye.
Taking pye3d's eyeball centre and going 10.39mm along its gaze should land on the pupil; instead, it missed the pupil that EllSeg found by 22--462px.

On a perfect simulated eye, the same code missed by only 1.2px.
With S01's eye simulated at 3--15cm from the camera, and with realistic noise on the ellipses, pye3d found the eyeball within 0.1--0.7mm at every distance.
On real images, though, pye3d placed the eyeball about 32mm from the camera.
At that distance the 18px pupil would only be 0.7mm across, while the rig puts the eye 8--10cm away.

The possible causes were ruled out one by one: the focal length, the image corrections, the cornea correction, the gaze pattern of the warm-up, pye3d's starting point and the ellipses' shape.
The cause lies in something the real images have and the simulated ones do not: the cornea, the eyelids, or a bias in the ellipses.

=== The iris gives the eye's distance
EllSeg finds the iris as well as the pupil, in every frame.
The iris is about 11.7mm across in almost everyone @rufer2005, and does not change size, so its width in the image gives the eye's distance (@sec:eye).
On S01's sessions this gave 86--99mm, which agrees with the rig.

pye3d's own eyeball fit cannot use the pupil's size, because it scales every ellipse to the same size before fitting.
The project's own fit therefore fits an eyeball and a pupil disc to EllSeg's ellipses, with each frame's pupil size set from the iris (@sec:pipeline, step 3).
In simulation, this kept the eyeball still even when the pupil changed size: the median error was 0.22mm, against 7.4mm when one pupil size was used for the whole session.
On real images, it put the eyeball where the iris says it is, 90--115mm away.

=== Where the eye is against where it looks
That eyeball looked right on the video, but the gaze read from it was far worse: 15, 44 and 41° at 1, 2 and 3m.
Swapping the parts showed why (@tab:eye-mix).
The two ways of reading the gaze (@sec:model) behave very differently.

With pye3d's gaze, read from the ellipse's shape, the eyeball's position barely mattered: the iris-based eyeball with pye3d's gaze gave 4.67, 4.33 and 4.29°, with the same 25 failures as before.
The gaze read from where the pupil sits on the eyeball failed with either eyeball.
The pupil sits 10.4mm from the eyeball's centre, so an eyeball that is off by 1mm turns the gaze by about 5.5°, and the fitted eyeball moved by 4--11mm between targets.

#figure(
  caption: [Where the eye is against where it looks (S01, 7 sessions): the eyeball from one model, the gaze from the other.],
  table(
    columns: 4,
    align: left,
    table.hline(),
    [Eyeball], [Gaze], [1 / 2 / 3m], [Failures],
    table.hline(),
    [pye3d (≈32mm)], [pye3d (ellipse shape)], [4.34 / 4.58 / 4.27°], [25],
    [own fit from the iris (≈95mm)], [pye3d (ellipse shape)], [4.67 / 4.33 / 4.29°], [25],
    [pye3d], [own (pupil on the eyeball)], [15.3 / 43.5 / 41.2°], [139],
    [own fit from the iris], [own (pupil on the eyeball)], [15.2 / 43.7 / 41.3°], [140],
    table.hline(),
  ),
) <tab:eye-mix>

=== The final pipeline
pye3d's gaze, however, still depended on pye3d's own misplaced eyeball in one way: pye3d uses the eyeball to choose between the pupil's two possible tilts.
On S02 this choice went wrong on two targets, and the gaze pointed 60--70° down.
The final step therefore gave pye3d the iris-based eyeball, and let it compute everything else itself.

With pye3d's gaze read from the ellipse's shape, and its cornea correction evaluated at 49mm, S02's flips were fixed.
With the iris-based eyeball fitted once per session, and the tilt that points towards the boards kept, nearly every failure was gone (@tab:final).
Reading the gaze from the pupil's place on the eyeball failed in every variant that was tried.
pye3d's own cornea correction could not be used as is with an eyeball outside its 26--49mm training range.

#figure(
  caption: [The final pipeline against the pipeline of E1--E9, per participant (combined error per board; failures = targets above 10°).],
  table(
    columns: 5,
    align: left,
    table.hline(),
    [], table.cell(colspan: 2)[S01 (7 sessions, 187 targets)], table.cell(colspan: 2)[S02 (5 sessions, 135 targets)],
    [Pipeline], [1 / 2 / 3m], [Failures], [1 / 2 / 3m], [Failures],
    table.hline(),
    [pye3d's own eyeball, fixed (E1--E9)], [4.34 / 4.58 / 4.27°], [25], [4.21 / 3.44 / 3.79°], [40],
    [pye3d on the iris-based eyeball, updated every frame, its own tilt choice], [4.46 / 3.87 / 3.91°], [44], [3.48 / 3.46 / 2.82°], [9],
    [*final*: iris-based eyeball fixed per session, tilt towards the boards], [*3.98 / 3.12 / 3.26°*], [*2*], [*3.43 / 3.01 / 3.01°*], [*5*],
    table.hline(),
  ),
) <tab:final>
#suggest[The middle row was "pye3d on our drifting eyeball"; check that "updated every frame" describes it correctly.]

The final pipeline is better on every board for both participants, by 0.4--1.5°, and S01's upward lean shrinks from -2.6° to between -1.9 and -0.9°.
Choosing the tilt that points towards the boards uses knowledge of the task: that the participant looks at the boards.
That is fair here, but it is a limitation for general use, where the tracker does not know what the person looks at.
#note[To be re-run with every participant in \#43.]

== Why about 3--3.5° remains <sec:remaining>
The final pipeline leaves a median error of 3.6° (S01) and 3.1° (S02) per target.
REMAIN asks what this error is made of, per participant, on all twelve sessions.
It splits the error into noise and systematic parts, and checks the rig.

=== It is not noise
During a hold, the gaze wobbles from frame to frame by about 2° (standard deviation: 2.1 and 1.9° horizontally, 2.4° vertically).
But a target's error is the median over 53--90 frames, and a median over many frames averages most of the wobble away.
What survives is about 1.2533 times the wobble divided by the square root of the number of frames (the standard error of a median): 0.43° for S01 and 0.57° for S02.
So about 85% of each target's error is systematic: it is a real offset, not a random wobble.

=== An offset set once per session
Kappa and the iris-based eyeball are each set once per session, from short recordings of noisy ellipses.
Whatever error they have is then frozen into every target of that session.
Kappa varies by 1.2° horizontally and 1.1° vertically between S01's sessions (0.4 and 0.9° for S02), and the eyeball by 3--7mm.
In the gaze, this shows up as an offset per board: the mean signed error of a board's targets varies by 0.5--1.3° between sessions.

=== A pattern by where the person looks
When each board's offset is removed, the error that is left repeats at the same grid position across boards and sessions (@fig:remain).
The grid position explains 22% of what is left for S01 and 64% for S02.
For S02, the vertical range is stretched: the gaze lands up to 4° above the target at the top left, and 3--4.5° below it at the bottom corners.

The two participants' patterns are similar: they correlate at +0.64.
A shared shape points at the eye model's fixed assumptions, which are the same for everyone, such as the borrowed cornea correction and the fixed eyeball radius.
The strength of the pattern differs about threefold between the two, which fits eyes that differ in their cornea, their size and how squarely they face the camera.

#figure(
  image("../shared/figures/remain.png", width: 100%),
  caption: [REMAIN: the error left at each grid position once each board's offset is removed, per participant. The arrow shows where the gaze lands; 1° is drawn as 0.1 of the spacing between targets.],
) <fig:remain>

=== The rig is not the source
The rig's measurements were tested by changing them on purpose and re-running the final pipeline.
A 5° error in either camera's tilt, or a 10mm error in the cameras' offset along any axis, moves the error by at most 0.3°.
The tags and boards were measured consistently: neighbouring tags were 269, 425 and 535mm apart on the three boards, varying by 0.4--1.5mm between sessions.
A 2% error in the tags' size moves the error by at most 0.1°.

=== The error budget
@tab:budget summarises what the remaining error is made of.
Each part is marked with how certain it is: _shown_ (measured on this project's data), _supported_ (consistent with the data and the literature, but not isolated) or _open_ (not tested).

#figure(
  caption: [Why 3--3.5° remains on the final pipeline (S01 / S02).],
  table(
    columns: 4,
    align: left,
    table.hline(),
    [Source], [Size], [Kind], [Certainty],
    table.hline(),
    [frame-to-frame wobble], [0.43 / 0.57° left in a median], [noise], [shown],
    [offset set once per session (kappa, eyeball)], [kappa ±1.1--1.2 / ±0.4--0.9°; boards ±0.5--1.3°], [systematic, per session], [shown],
    [pattern by gaze direction], [22 / 64% of what is left], [systematic, per person], [shown],
    [#h(1em) its shared shape (the model's assumptions)], [patterns correlate +0.64], [systematic], [supported],
    [#h(1em) its personal strength (each eye)], [about 3$times$ apart], [systematic], [supported],
    [S01's calibration moment], [-1.15° vertical (S02: +0.38)], [systematic], [shown],
    [rig measurements], [≤0.3°], [--], [shown],
    [tags and boards], [≤0.1°], [--], [shown],
    [left at a position after the pattern], [78 / 36% of what is left], [unclear], [open],
    table.hline(),
  ),
) <tab:budget>

// =====================================================================
= Discussion <sec:discussion>

== How large is the error, and what contributes?
On this rig the error is 3.0--4.0° per board.
That is well above the 0.5--1° often quoted for ideal conditions @kassner2014pupil, and above the 1--2° that Pupil Labs gives for its 3D pipeline @pupillabs2024core.

The parts fall into three groups.
The crop around the eye decides whether the pipeline works at all: without it, the error is tens of degrees.
The eye model and the calibration decide the remaining few degrees, and they decide it differently for each session and each person.
The rig and the targets matter by tenths of a degree.

== One part's error can hide in another
Several switches changed little on average, because kappa absorbed their error at the calibration target.
This happened with the lens centre, with the cornea correction (which moved kappa by 8.4°) and with the eyeball's depth.
A part that looks unimportant when it is turned off can still be wrong.
An error budget therefore has to look at kappa and the signed errors, not only at the combined error.

== The eye model
pye3d's gaze survived its own misplaced eyeball, because it reads the gaze from the ellipse's shape, which does not depend on where the eyeball is.
Its failures were flips, where its eyeball chose the wrong one of the pupil's two possible tilts.
Giving pye3d an eyeball that sits where the eye is, found from the iris, fixed most of them, and choosing the tilt towards the boards fixed the rest.
Why pye3d places the eyeball at about 32mm on real images is still open.
The cornea is the most likely cause, since every simulated eye, none of which has a cornea, works.

== The calibration moment is personal
S01's calibration recording left a constant upward lean, which a later look at the same target did not.
This fits a pupil that was still narrowing after the warm-up @drewes2014psa @choe2016.
S02 had no such lean, and calibrating on other targets hurt S02: a single bad recording, calibration or not, pulls kappa off.
What helps one person may not help another, which is why the results are reported per participant.

== Polynomials and re-seating
Fitted mappings beat the eye model at the distance they were fitted at.
But on a chin rest the participant re-seats between boards, and the eye moves in the image by more than the parallax; a pupil-only mapping reads that movement as gaze.
This is a chin rest's version of the slippage of head-worn trackers @niehorster2020slippage.
PCCR copes with it, at the cost of the top row, where the glints are lost.

== What remains
About 85% of the remaining error is systematic.
It is an offset set once per session, and a pattern by gaze direction whose shape is shared and whose strength is personal.
A better pupil detector would not remove it.
A cornea model that is valid at this camera distance, and eye parameters fitted for each person, might.

== Limitations
Two participants so far, a chin rest, three distances, the right eye only, and one rig measured by hand.
The final pipeline's choice of tilt uses knowledge of the task, and its cornea correction is borrowed from another camera setup and evaluated at the edge of its range.
E1--E9 were run on the earlier pipeline. #note[\#43 re-runs them.]

// =====================================================================
= Conclusion and future work <sec:conclusion>
A physical eye tracker built from standard parts reaches 3.0--4.0° at 1--3m on this rig, with almost no failed targets once the eye model is fixed.

The parts contribute very unequally.
The crop around the eye is the difference between working and not working.
The eye model and the calibration set the last few degrees.
The rig and the targets contribute tenths of a degree.

pye3d, used off the shelf, misplaces the eyeball on these images.
An eyeball found from the iris, given to pye3d, with the tilt chosen towards the boards, removes the flips that caused most failures.
What remains is mostly systematic, set per session and per person, and not noise.
#missing  The answer across all participants follows \#39 and \#43.

Several directions could take the work further:
- a cornea model that is valid at this camera distance;
- eye parameters fitted for each person at calibration;
- a calibration that uses more than one recording, without letting a bad one through;
- a live view of the gaze during recording;
- learned mappings;
- a head-mounted version, where slippage replaces re-seating;
- more participants;
- a check of the error against video that is annotated by hand.

#pagebreak()

#bibliography("../shared/refs.bib", style: "apa")

#pagebreak()

#counter(heading).update(0)
#set heading(numbering: "A.1")
= Reproducing the results
`uv run process-all` runs the image stages on every session; `uv run experiment E1` … `E9`, `PYE3D`, `CAL`, `SIZES` and `REMAIN` reproduce each result, writing `results.csv`, `figure.png` and `about.md` to `figures/experiments/<name>/<date_time>/`.
The final pipeline is `process-session <session> --pye3d-fit session --pupil-from-iris --pye3d-on-ours shape --pye3d-cornea 49mm --pye3d-tilt boards`.
OpenCV is pinned to 4.x, because OpenCV 5 breaks pye3d 0.3.2.
The full list of commands is in `docs/components.md`.

= Decision log
#missing  A summary of `DECISIONS.md` (409 decisions) and the eight ADRs: the coordinate frames, the angular error metric, the lens calibration, the session format, the processing pipeline, the explorer and the fixed eyeball.
