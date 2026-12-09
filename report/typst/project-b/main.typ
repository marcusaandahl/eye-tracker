#import "../shared/preamble.typ": *
// Budget: 12-30 pages without appendix and references (researcher, 2 Dec). Whatever makes sense, it is most important to be clear and provide unambiguous understand, even if it means more lines written and more images with explanations
// Writing rule (researcher, 8 Dec): one sentence per line, an empty line between paragraphs.
// Marks: \missing = waits for #39 (more people); \note{...#43...} = numbers replaced by the final re-run (#43).
// Style (researcher, 9 Dec): simple and explanatory, even if it takes more sentences; no "we" or "I"; a reader without an eye-tracking background should be able to follow.
// Project B is a research project: academic structure (question, related work, method, results, discussion, threats to validity).
// Purple [Suggestion: ...] marks are Claude's (9 Dec): keep, edit or remove each one.
#show: report.with(title: "How far is a perfect simulation from a real eye tracker?", author: "Marcus Aandahl\nIT University of Copenhagen", date: "Draft, " + datetime.today().display())

#pagebreak()

// LOCKED
#abstract[
A perfect simulation of a physical eye tracker gives a near-zero error, while the real tracker it copies is 3--5° off.
To find out what explains the difference, a simulator was built as a copy of a home-made chin-rest rig, so that simulated and real sessions run through the same processing code.
Errors were measured on the real rig, from repeat sessions of the same person, and then put into the simulation, first one at a time and then all together.
When each error is put into the simulation on its own, only two come near the real error: a wrong kappa #footnote[The personal angle between where the eye points and where the person looks - explained in @sec:kappa.] and noise in the angle of the pupil ellipse.

When all the measured errors are put in together, the simulation explains about half of the real error.
The simulated error grows almost in proportion to the size of the errors put in, and every error would have to be about 1.9 times larger than measured for the simulation to match the real tracker.

However, scaling the errors up is not enough.
The real error also has shapes the simulation cannot make, such as a constant lean set at the moment of calibration, and a pattern by gaze direction that repeats across boards and sessions and differs in strength between people.
Every eye-model method tried worked on the simulated eye and failed in the same way on real sessions, which points at what the simulation is missing: the cornea, and a pupil that changes size.
#note[Numbers on the final pipeline and for all participants follow \#39 and \#43.]
]

#pagebreak()

#outline(depth: 2)

#pagebreak()

// =====================================================================
= Introduction <sec:intro>

== Motivation // LOCKED
An eye tracker reports where a person is looking.
Its error is defined as _the angle between where it says the person looks and where the person really looks_.
Whilst usually only a few degrees in practice, it is often only reported as one number.

The use of simulations is common practice in eye tracking @bohme2008simulating. Synthetic eyes are used to train and test pupil detectors @kim2019nvgaze@nair2020riteyes@wood2016unityeyes, and simulated eyes, whose true position and gaze are known, are used to develop and check geometric gaze methods.
Geometric gaze methods are a subset which involve relying on modelling the eye to predict gaze, geometrically. This is explained further in @sec:geo.
When fed perfect simulated data, their predicted gaze usually comes out exact, parallax (explained in @sec:parallax) included.
This says very little of how good the tracker will fare in a real-life setting.

This gap is known from the literature.
#cite(<mansouryar2016>, form: "prose") found that a fully geometric gaze method removed parallax in simulation, but was more than 10° off on real data.
#cite(<swirski2013>, form: "prose") reached 1.7--2.2° on rendered eye images.
Such numbers are rarely compared, error by error on a real rig.

A simulation that is wrong in the same way as reality would be useful, as it could predict a design's error before being built.
It would be able to give an error budget, and show which errors are worth fixing.

== Research question // LOCKED
This project thus asks:

#align(center)[
_What has to be wrong inside a simulation before it is as wrong as a real eye tracker, and wrong in the same shape?_
]

"Wrong in the same shape" refers to the fact that the error should not only have the same size, but also behave and grow in the same way.
The ideal output of this project is a list of the things that must be wrong, with their sizes, checked in a simulated environment against real measurements.

== Approach // LOCKED
The approach has four steps.

Firstly, a simulator is built as a copy of the real rig, wherein a perfect session is run/simulated. This means no errors at all of any kind.
This is done to ensure that the simulator and the code add no error of their own.
It is imporant that they are run through the same processing code, so that any difference comes from the input, not how each was programmed.

Secondly, realistic error sizes are measured on the real rig.
This is done due to the literature seemingly not giving a size for every error, and the given error might be specific to their setup.
This is done by having multiple recorded sessions of the same person so figure out the error size, shape and spread via standard data analysis methods.

Thirdly, these errors are put into the simulation, one at a time and all together.

Finally, the gap that remains between simulation and reality is measured, both in size and in shape.

== Contributions // LOCKED
The project seeks to contribute with:
+ A simulator of the rig and its recording protocol, whose perfect sessions output a near-zero error through the real pipeline.
+ Realistic error sizes, measured from multiple person's repeat sessions.
+ The cost of each error on its own as part of a budget.
+ The errors aggregated over 200 simulated people, compared with a real person, and the factor by which every simulated error would have to grow to match the real one.
+ A confirmation of the literature, that the mentioned eye models do fare well a simulation versus the real world, in which they fail the same way.
+ The shape of the error that remains on the final pipeline, and which parts of it the simulation can and cannot make.

It is worth noting that this project was built in tandem with another one, _"Seeing the error: a physical gaze-estimation pipeline with swappable parts"_ which contributes with the built rig and the real measurements.
That project's report is considered a companion report to this one.

== Structure of the report // LOCKED
The report will first seek to explain how an eye tracker works, which errors it has, and how simulation is used in the field. This will be done in @sec:background, before then describing the built simulator itself in @sec:simulator.
Thereafter, @sec:method will describe the methodology and experiments undertaken.
Finally, @sec:results will present the results, whilst @sec:discussion discusses what they mean and what limits them.
@sec:conclusion will then seek to answer the research question.

// =====================================================================
= Background and related work <sec:background>
// LOCKED
This section tries to convey the background knowledge needed to follow the report, for a reader who has not worked with eye tracking before.
For a broader overview of the field, the reader is referred to the survey by #cite(<hansen2010beholder>, form: "prose").

== How a video eye tracker works // LOCKED
Most eye trackers today are video-based.
A common pipeline starts with a camera filming the eye, and ends with software working out where the person looks @hansen2010beholder.
This is usually done more categorically in a chain of three steps (@fig:chain):
1. The pupil is found in the image of the eye, and an ellipse is fitted to its outline. This is because a circle, like the pupil, at an angle projects to an ellipse. In @fig:chain, this task is performed by EllSeg, a ellipse segmentation model for pupils.
2. The pupil ellipse is then turned into a direction -- the way the eye points. This is usually call this the _gaze ray_. In @fig:chain, this task is performed by pye3d, which is what we call a _geometric model_, which is further explain in @sec:geo.
3. That direction is in turn mapped into a point in the world, which requires knowing, or predicting, how far away the person looks. This is called the _gaze point_. The project investigates both aforementioned ways of finding the gaze point.
#figure(
  image("../shared/img/kappa.pdf", width: 100%),
  caption: [The first two steps of the chain as they are done on the project's rig. The last step is personal correction, the angle kappa, unique from person-to-person, which skews the optical axis, turning it into the visual axis.],
) <fig:chain>

The rig used here is built like a _head-mounted_ tracker defined by having an eye camera which films the eye from close by, and a _scene camera_ films what the person sees @hansen2010beholder.
Unlike a worn tracker, the frame stands on a table, and the person rests their chin on a mount such that their head moves minimally during a recording.
The eye is lit with 4 small infrared lights, in which the pupil stands out clearly whatever the colour of the eye. This project also confirms this with a dark-eyed subject.

== The eye, kappa and the cornea <sec:kappa> // LOCKED
The eye's _optical axis_ runs in a line through the centre of the eyeball and the centre of the pupil -- this is what a camera can measure.
Where a person actually looks is called the _visual axis_, through the _fovea_, the small spot of sharp vision at the back of the eye.
The two differ by an angle called _kappa_, about 5° in adults @gharaee2014kappa.
Kappa differs between people and cannot be seen in an image. As such, it is measured, usually via a calibration.
The person looks at a target at a known position, and kappa is set to the angle between the measured optical axis and the true direction of the target.

The _cornea_, the clear dome at the front of the eye, bends light like a lens (also called refraction).
The camera therefore sees a magnified and shifted image of the pupil, the difference of which grows as the eye turns away from the camera @dierkes2018.
The pupil also changes size with light and with viewing distance, and its centre moves slightly when it does.
This shifts the measured gaze even though the eye has not turned, an effect called the _pupil-size artefact_ @drewes2014psa.

== Geometric gaze estimation, in short <sec:geo> // LOCKED
A circular pupil seen at an angle looks like an ellipse, and the ellipse's shape tells how the pupil is tilted.
Over many frames, in which the eye looks in different directions, the ellipses together determine the eyeball sphere on which the pupil ellipse moves @swirski2013.
Once the eyeball is known, each new ellipse gives the pupil's tilt, and thus the optical axis.
pye3d, the implementation primarily used in the project, adds a correction for the cornea's bending of light, learned on simulated eyes with a cornea @dierkes2018 @dierkes2019.
Kappa, fitted on a calibration target, then turns the optical axis into the visual axis, and the gaze point is put at a chosen depth.

The specifics of how this is implemented is described in the companion project which builds the rig.

== Parallax <sec:parallax> // LOCKED
_Parallax_ is the apparent shift of an object's position when it is seen from two different places.
In eye tracking, the two places are the eye and the scene camera, and the _parallax error_ is the error caused by the scene camera seeing the world from a different place than the eye does @mardanbegi2012parallax.

The scene camera does not sit at the eye.
Rather, on this rig, it sits about 16--20cm above it.

Given two points on the person's line of sight, one near and one far, although they lie in the same direction from the eye, they seem to be in two different directions from the scene camera (@fig:parallax).
If the gaze point is put at the calibration depth $d_"cal"$ instead of the target's true depth $d$, the scene camera, a distance $b$ from the eye, sees it shifted by about $b (1\/d_"cal"-1\/d)$ @mardanbegi2012parallax.
The parallax error is therefore zero at the calibration depth, and grows away from it.

#figure(
  image("../shared/img/parallax.pdf", width: 100%),
  caption: [Parallax, seen from the side and not to scale. A person looks at the target T on the 3m board. If the gaze point is put at the right depth, it lands on T, but if it is put at 1m, it lands at P. From the point of view of the eye, the two gaze points lie in the same direction, but from the scene camera, a distance $b$ above the eye, they do not. #note[Remove the legend at the bottom - the figure caption compensates for it]]
) <fig:parallax>

== Simulation in eye tracking <sec:sim-lit> // LOCKED
Simulations in eye tracking are usually of one of two kinds.

1. _Image-based_ simulation renders synthetic images of the eye region, such that a pupil detector can be trained and tested on images whose answers are known. Examples include the NVGaze @kim2019nvgaze and RIT-Eyes @nair2020riteyes datasets, and EllSeg's errors on them are part of its evaluation @kothari2021ellseg.
2. _Geometric_ simulation leaves out the images and instead produces the features directly, such as the pupil ellipse from an eye whose position and gaze are known @bohme2008simulating. This is enough to test everything after the pupil detector, and is the kind of simulation built in this project.

Both kinds have their strength, but also usually leave out what is hard to model:
- The cornea's bending of light (@sec:kappa).
- The eyelids.
- A pupil that changes size.
- Movement in a subject.

However, simulations have also been used to correct real trackers.
pye3d's cornea correction, mentioned in @sec:geo, was found by simulating eyes with a cornea, measuring how wrong the plain model was on them, and then subtracting that mistake on real eyes @dierkes2018 @dierkes2019.
Such a correction can only fix the parts of reality that the simulation contains.

Where simulated and real data have been compared, the real error was larger.
#cite(<mansouryar2016>, form: "prose") found that a fully geometric method, which in simulation removed parallax, was more than 10° off on real data. It was also found that a fitted mapping calibrated at several distances usually did better.
Similarly, #cite(<narcizo2021>, form: "prose") report a far higher share of accurate gaze estimates in simulation than on real participants for their fitted mapping.

These gaps are, however, usually reported as a single number, without saying which missing error makes up the difference.
This is the gap that this project seeks to fill.

== Error sources and their expected shapes <sec:shapes> // LOCKED
Each error source has its own _shape_, which is defined as the way it grows, shrinks or stays the same over distance and over the direction of gaze.
The shape is what "wrong in the same shape" in the research question refers to.

The sources of error considered in this project include:
- *A wrong kappa* (@sec:kappa) turns every gaze direction by the same angle, so its error is the same at every distance.
- *A wrongly placed eyeball or scene camera* is a small offset in millimetres. The calibration hides it at the calibration distance, but it grows away from that distance. #note[Why is the error hidden at calibration distance? Even in the corners? I would say it gets baked into kappa, which is an angle, and thus grows as the angular distance to the calibration target grows - this needs checking ]
  #suggest[Checked: it does get baked into kappa, but it grows with distance from the calibration depth, not with the angle from the calibration target. An eyeball that is off sideways or up/down by a few mm makes every target on the 1m board look off by nearly the same angle (the offset divided by 1m). Kappa, fitted on the 1m centre target, corrects exactly that angle, so the whole 1m board is corrected, corners included, up to a tiny leftover. On the 2m and 3m boards the same offset is a smaller angle (offset divided by 2m or 3m), but kappa still corrects the 1m angle, so the leftover is the offset × (1/1m − 1/d), the same form as parallax. E10 confirms it: a sideways or up/down eyeball error costs ≤0.06° on every board. An error in the eyeball's depth is the exception: it changes the angle to off-centre targets differently from the centre, which is why it costs 0.27° already at 1m (and 0.46 / 0.56° at 2 / 3m). e.g. "The calibration absorbs it on the calibration board, and what is left grows with how far the target's depth is from the calibration depth."]
- *A gaze point put at the wrong assumed depth* gives the parallax error in the format $b (1\/d_"cal"-1\/d)$ (@sec:parallax).
- *A mismodelled cornea* gives an error that grows with how far the eye turns away from the camera #note[could you even say with the angle of refraction?].
  #suggest[Yes, in effect: the bending at the cornea grows with the angle at which the camera looks into the eye, so the two grow together. "The angle between the eye's direction and the camera" is the easier one to picture, since it is what the participant changes by looking around; e.g. "... grows with how far the eye turns away from the camera, because the cornea bends the light more the more obliquely the camera looks through it."]
- *Noise in the pupil detection* is random from frame to frame.
- *A tracker that slips* on the head moves all of the above over time @niehorster2020slippage #note[what does this mean? makes no sense].
  #suggest[The meaning: on a head-worn tracker, the cameras can slide on the head after the calibration. The eye then sits somewhere else relative to the cameras than it did when kappa and the eyeball were fitted, so the eyeball-position error (and with it the others) changes during the recording. On the chin rest, the cameras cannot slip, but re-seating between boards does something similar. e.g. "*A tracker that slips* on the head after calibration moves the eye relative to the cameras, so the eyeball-position error changes over time @niehorster2020slippage. The chin rest prevents this, but re-seating between boards has a similar effect." Or remove the bullet, since slipping is not simulated.]

Comparing the shapes, and not just the sizes, is what can tell the sources apart.

== Realistic sizes in the literature <sec:lit-sizes> // LOCKED
To put an error into a simulation, its size must be known.
The literature gives realistic sizes for some of the errors above:

- *Kappa* is 4.96±1.38° across adults @gharaee2014kappa, and a one-point calibration of a glint-based tracker mitigates it to 0.6--1° @guestrin2006.
  #suggest["mitigates it to" changes the meaning: the calibration does not make kappa smaller, it estimates it, and 0.6--1° is the gaze error left after that estimate. e.g. "... and after a one-point calibration, a glint-based tracker is left with an error of 0.6--1° \@guestrin2006."]
- *EllSeg*'s median error in the pupil's centre is 0.3--1.7px on public datasets @kothari2021ellseg.
- *AprilTag* positions are accurate to about 1--12mm at 1--3m @wang2016apriltag2.
- The *pupil-size artefact* (@sec:kappa) moves the measured gaze by 0.3--5.2° between a wide and a narrow pupil @drewes2014psa, and by up to 0.5° within an ordinary calibration @hooge2024psa.

No measured value was found for how wrong a fitted eyeball centre typically is, because it is very complicated to find a real eye's centre of rotation.

// =====================================================================
= The simulator <sec:simulator> // LOCKED
This section describes the simulator built for the project.
It depicts how it copies the real rig, what its perfect eye looks like, how errors are put into it, and what it leaves out.

== A copy of the real rig // LOCKED
The simulator uses the real rig's measurements, and both cameras' calibrated lenses.
It follows the real recording protocol, which is as follows:
1. A _warm-up_ in which the eye looks around the board, such that the geometric model can fit the eyeball (@sec:geo).
2. A _calibration target_, which is used to find kappa (@sec:kappa).
3. The nine targets of each of the 1, 2 and 3m boards, each held for 3 seconds.

The simulated eye originally sat where pye3d placed the eye of the participant.
However, it was later in the other project found out that pye3d consistently misplaced the eyeball.
As such, as mitigation attempt was implemented, which more consistently fit the eyeball.
This is described in details in the companion report.
As a result, the eyeball is fairly consistently placed at around 90mm away form the eye camera, hence the baseline for eye-to-camera distance chosen being that.
#suggest[Not yet accurate: the simulator still puts the eye where pye3d placed S01's eye on the real sessions, (5.3, −0.7, 31.4)mm in the eye camera's frame, i.e. about 31mm away (S01_EYE_MM in the code). All of the sizes, E10 and E11 results use that position. Moving it to ~90mm is planned for \#43, not done. Until then, e.g.: "The simulated eye sits where pye3d placed the eye of participant S01 on the real sessions, about 31mm from the eye camera. The companion report later found that pye3d misplaced the eyeball, and that the eye really sits about 90mm away; the simulator is moved there in the final re-run." ("form" → "from")]

From there, the participant's kappa is randomised #note[check this is accurate], and the simulation is run.
#suggest[Checked: not randomised in general. The simulated eye uses S01's fitted kappa, (−2.26, −1.96)° horizontally and vertically (S01_KAPPA_DEG). Only in the E11 test is each simulated person's kappa drawn at random around S01's, with the spread measured in the sizes test. e.g. "The simulated eye is given S01's fitted kappa; in the E11 test, each simulated person instead gets their own kappa, drawn around S01's (@sec:method)."]
The simulator writes the same session files as a real recording, plus a file with the truth.
This includes the eyeball's position, the gaze and the target on every frame.

== The perfect eye // LOCKED
The simulated eye has a circular pupil on a sphere, which is seen by the eye camera through its calibrated lens.
The targets are tags whose corners are computed exactly.
No images are rendered.
Instead, the simulator writes the pupil ellipses and the tag corners directly, making it a geometric simulation (@sec:sim-lit).

The eye has no cornea, so simulated sessions are processed with pye3d's cornea correction turned off.
Turning it on for an eye without a cornea was seen to give 4--12° of error, since it applied a correction of refraction that never happened.

== The same processing code // LOCKED
Simulated and real sessions go through the same processing code, from the pupil ellipse onwards.
Any difference between them therefore comes from the inputs, not from the code.

#note[Can you explain to me where and when we did this? and how can we simulate a slow arndom drift of the head when the simulation is static? or is it even static? Also, what is it being attempted to be said here below?]
#suggest[Where and when: issues \#46 and \#47 (5--6 Dec), in the study of the eye model; they are arguments of `simulate_session` (`head_drift_mm_per_s`, `pupil_radius_range_mm`). The simulation is not static: it is a sequence of frames, 30 per second, just like a recording, and in each frame the eye is turned towards the current target. The head drift moves the eyeball's centre by a small random step in every frame (a _random walk_), so over a session it wanders slowly. The pupil size swings slowly between two sizes, one cycle per minute. What the paragraph tries to say: the six eyeball fits failed on real data, so the simulator was given things real eyes have, but the perfect eye did not, to see whether any of them made the fits fail in simulation too. e.g. "For the study of the eye model (@sec:eye-model-results), three things that real eyes have were added to the simulator, to test whether they explain why the eyeball fits failed on real data:" followed by the list.]
For the study of the eye model (@sec:eye-model-results), the simulator later gained three additional inputs:
1. An _iris_, a 11.7mm circle around the pupil, in the same plane.
2. A pupil whose size may changes slowly over a session.
3. A slow, random drift of the head.

== Putting errors in: the knobs <sec:knobs> // LOCKED
Errors are put into the simulation through _knobs_, each of which adds one error of a chosen size (@tab:knobs in the appendix).
The knobs act at two places in the pipeline.

Firstly, one knob acts before pye3d.
This is the knob for random noise on each pupil ellipse's centre, axes and angle, in every frame.
This imitates the noise of a real pupil detector.
#note[add how is the noise generated?]
#suggest[Checked in the code: on every frame, a random number is added to each of the ellipse's five values (the centre's x and y, the two axes and the angle). The numbers follow a normal (Gaussian) distribution centred on zero, with a chosen standard deviation (e.g. 0.6px for the centre), and are drawn from their own numbered seed. e.g. "On every frame, a small random amount is added to each of the ellipse's five values. The amounts are drawn from a normal distribution centred on zero, so most are small and a few are larger, with a chosen standard deviation."]

#note[i changed this - check if it is accurate - i am nto sure]
#suggest[Checked against the code (@tab:knobs): there are six knobs after pye3d, not eight. The first three bullets are one knob: an offset of the eyeball, which by default is added before the kappa fit (so the fit sees it, as in reality), or optionally after it. "An offset in the kappa fit" and "An error in kappa" are the same knob. The eye camera has only a tilt knob, no position knob. Suggested list: "- An offset of the eyeball, either added before the kappa fit, so that the fit sees it as it would in reality, or after it. - An error in kappa. - An error in the scene camera's position and tilt. - An error in the eye camera's tilt. - An offset of every target. - Random noise in each target's depth."]
The remaining knobs act after pye3d:
- An offset of the eyeball in reality.
- An offest in the kappa fit.
- An offset of the eyeball added after it calibration.
- An error in kappa.
- An error in the scene camera's position and tilt.
- An error in the eye camera's position and tilt.
- An offset of every target
- Random noise at each target's depth.

Random knobs are repeatable, because they are drawn from a numbered _seed_.
An interactive explorer shows a session with live knobs, such that their effect can be seen directly.

== What it leaves out // LOCKED
It is worth noting what the simulator does not contain.
It leaves out the eye images, and with them the pupil detector itself.
This is compensated in a limited capacity for via having the detector's noise simulated.
The simulator also leaves out the cornea, the eyelids, lens distortion in the eye image, and a tracker that slips.

Leaving these sources of errors as knobs out was done either for a matter of what is realistic within the time scope of the project, but also on what was emphasized.
#suggest[Grammar: e.g. "These sources of error were left out both because of what was realistic within the time of the project, and because of what the project chose to focus on."]

// =====================================================================
= Method <sec:method>// LOCKED
This section describes the data, and the experiments undertaken to answer the research question.
The experiments follow the approach of @sec:intro:
1. The perfect simulation is checked (the _null_ test).
2. Realistic error sizes are measured on real data (the _sizes_ test).
3. Errors are put into the simulation one at a time (the E10 test).
4. Errors are put into the simulation all together (the E11 test).
5. The error gap that remains is studied in the eye model and in the shape of the remaining error (the _remains_ test).

#include "../shared/way-of-working.typ" // LOCKED

== Real data
The real data comes from the sessions recorded for the companion report.
So far, two participants have been recorded:
- S01, the researcher, with 7 sessions.
- S02, wearing contact lenses, with 5 sessions.

Each session is a full recording of the 1, 2 and 3m boards on the chin rest. #missing  Three more participants (\#39).

The real error per person and board is used both in size and in _signed_ direction.
The signed errors are horizontal (+ means right of the target) and vertical (+ means below the target).
With signs, an error that always leans the same way can be told apart from an error that scatters in all directions.

== The null result // LOCKED
Before any errors are put in, the simulator must be shown to be exact.
This is the null test.
A perfect simulated session -- with no errors at all -- is run through the real pipeline, and must come out at zero error at the targets' known depths.
With the gaze put at 1m instead, it must give exactly the parallax error predicted by geometry (@sec:parallax).

== Measuring realistic sizes <sec:sizes-method> // LOCKED
The error sizes in the literature (@sec:lit-sizes) do not cover every error, and come from other trackers.
Realistic sizes are therefore also measured on the real rig.
This is the _sizes_ test.

Multiple person's repeat sessions in the same chin rest give the realistic size of the errors that are set once per session.
#suggest[The sizes test was run on S01's seven sessions only, so "Multiple person's" is not accurate until \#43; e.g. "A person's repeat sessions ...". Next line: "as they we expected" → "as they were expected". The sentence on errors the data cannot measure (scene camera position and tilt, target depth, taken from the literature) was removed, but @tab:sizes still shows them as "not measurable" with literature values; suggest keeping it.]
In particular, how much the fitted eyeball and kappa differ between sessions, as they we expected to be the main source of error.
The spread is given as the standard deviation, with the _median absolute deviation_ times 1.48 (MAD$times$1.48) beside it.
The two agree when the values are spread evenly, and differ when one session drives the spread.

The wobble of the pupil ellipse during a hold gives an upper bound on the pupil detector's noise.
It is an upper bound, because the eye's own small movements during a fixation are part of it.

== E10: One error at a time // LOCKED
The E10 test measures what each error costs on its own.
Each error is swept from zero to twice its realistic size, on a perfect simulated session.
Fixed errors are swept in both directions, and random ones over five seeds.

From there, a realistic size for the given error can be reported, along with its per-board (1/2/3m) contribution, and its share of the total real error.

== E11: All errors together // LOCKED
The E11 test measures how close the simulation comes to a real recorded session, when every measured error is present at once.
For this, 200 simulated people are made.
Each has their own true eye (spread by 1.6mm around S01's), their own kappa, and every error at once, each drawn at its realistic size from its own seed.

Their spread of error per board is compared with a real person in three ways:
1. The share of simulated people with an error smaller that the given real person. This gives the real person's _percentile_ among the simulated people.
2. The simulated median error divided by the real one. This gives the share or the simulated error that can be explained by the real one. #note[i am unsure of this rewording - you need to check it]
   #suggest[The direction is reversed: it is the share of the real error that the simulation explains. e.g. "The simulated median error divided by the real one. This gives the share of the real error that the simulated errors can explain; 50% means the simulation makes half of the real error."]
3. The _factor_ $k$ -- every error size is multiplied by the same factor $k$, the simulation is run again for a range of $k$, and $k$ is read off where the simulated median meets the real one. $k = 1$ would mean that the measured sizes are enough, whilst $k = 2$ would mean that every error must be twice as large as measured.
3. #note[point 3 needs to be re-written. it is hard to understand, both how it works and why it is done - imagine explaining it to a person without knowledge of math or statistics - obviously don't use analogies]
   #suggest[Proposed point 3, replacing both "3." lines: "The _factor_ $k$. The measured error sizes might simply be too small to explain the real error. To find out by how much, every error size is multiplied by the same number, called $k$, and the 200 simulated people are made again. This is repeated for $k$ = 0.5, 1, 1.5, 2, 3 and 4. The larger $k$ is, the larger the simulated error becomes. The value of $k$ at which the simulated median error is equal to the real one is then read off, between the two nearest values tried. If $k$ is 1, the measured sizes are already enough to explain the real error. If $k$ is 2, every error would have to be twice as large as measured. A $k$ far above 1 therefore means that the measured errors are not enough on their own."]

== The eye model as a test of the simulation // LOCKED
The companion report's study of the eye model tried six ways of fitting the eyeball to the pupil ellipses.
Each was tested first on a simulated eye, and thereafter on the real sessions.
Where a method works in simulation but fails on real images, the difference between the two shows something the simulation lacks.

== The shape of what remains // LOCKED
On the final pipeline, the companion report splits the remaining error into three parts: noise, an offset set once per session, and a pattern by grid position.
Here, those shapes are compared with the shapes the simulator's knobs can produce (@sec:knobs).
This is called the _remains_ test.

// =====================================================================
= Results <sec:results>
#note[Sizes, E10 and E11 tests: S01's 7 sessions with the pipeline before the eye-model study (pye3d's own eyeball, fixed after the warm-up).
Re-run on all participants and the final pipeline in \#43.]

This section presents the results in the same order as the tests in @sec:method.

== The null test
A perfect simulated session came out at 0.0002° or less on every target.
Kappa was recovered exactly, and pye3d's eyeball was within 0.5mm of the truth on every frame.

With the gaze put at 1m instead of the known depth, the simulator gave exactly the parallax error that geometry predicts (@sec:parallax).
This was 0° on the 1m board, 4.1--5.6° at 2m and 6.3--7.6° at 3m, all within 5% of the prediction.
The parallax error is large on this rig, as the eye sits about 20cm below and 11cm behind the scene camera, whilst a head-mounted tracker has it only a few centimetres away.

As such, the simulator and the pipeline are exact together.
A perfect simulation of the rig has no error, and all the error of the real rig must therefore come from somewhere else.

== The sizes test
@tab:sizes gives the error sizes measured on S01's seven sessions, next to the sizes found in the literature (@sec:lit-sizes).

Kappa varied by 1.3--1.5° between sessions.
This is at or above the 0.6--1° that the literature gives for a one-point calibration.

pye3d's eyeball varied by 1.6--1.7mm sideways and up and down, but by 23mm in depth.
By MAD, the depth varied by 12mm, meaning that one or two sessions drive that spread.
Even so, it is far beyond the millimetre or so that the literature would assume.

Within a hold, the pupil ellipse wobbled by 0.6px in its centre, 0.5px in its axes and 3° in its angle.
The wobble was the same at the centre and at the corners of the board.

#figure(
  caption: [Realistic error sizes (S01, 7 sessions), and the range the E10 test sweeps.],
  table(
    columns: 5,
    align: left,
    table.hline(),
    [Error], [SD], [MAD×1.48], [Literature], [E10 sweeps to],
    table.hline(),
    [eyeball sideways / up--down], [1.6 / 1.7mm], [1.3 / 0.4mm], [$tilde$1mm], [3.1 / 3.3mm],
    [eyeball depth], [22.8mm], [11.7mm], [$tilde$1mm], [45.6mm],
    [kappa horizontal / vertical], [1.5 / 1.3°], [1.1 / 0.9°], [0.6--1°], [3.1 / 2.6°],
    [ellipse centre (within a hold)], [0.61px], [--], [0.3--1.7px], [3.4px],
    [ellipse axes], [0.47px], [--], [--], [3.4px],
    [ellipse angle], [3.0°], [--], [--], [10°],
    [scene camera position / tilt; target depth], [not measurable], [], [1mm / 1° / 12mm], [2mm / 2° / 24mm],
    table.hline(),
  ),
) <tab:sizes>

== The E10 test: each error alone
At their realistic sizes, only three errors came near the real error of 4.3° (@tab:e10, @fig:e10):
1. *Kappa.* A kappa error cost about its own size at every distance, about 1.5°. This is a third of the real error.
2. *The ellipse's angle.* Noise in the angle cost about 1.5° as well, because the gaze is read from the ellipse's shape (@sec:geo). Its measured size is an upper bound (@sec:sizes-method), so this is a worst case.
3. *The eyeball's depth.* Even at 23mm, it cost at most 0.6°.

Every other error cost at most 0.4°.

Each error moved the gaze in the direction that geometry predicts (@sec:shapes).
A kappa error moved it only along its own axis.
Eyeball and scene-camera errors moved it mostly up and down, because the scene camera sits above the eye.

#figure(
  caption: [The E10 test: each error alone at its realistic size (S01's rig).],
  table(
    columns: 5,
    align: left,
    table.hline(),
    [Error (realistic size)], [1m], [2m], [3m], [Share of the real 4.3°],
    table.hline(),
    [kappa horizontal (1.5°)], [1.57°], [1.53°], [1.54°], [36%],
    [kappa vertical (1.3°)], [1.41°], [1.35°], [1.33°], [32%],
    [ellipse angle noise (2.9°)], [1.73°], [1.52°], [1.35°], [40%],
    [eyeball depth (23mm)], [0.27°], [0.46°], [0.56°], [13%],
    [target vertical offset (12mm)], [0.02°], [0.32°], [0.42°], [10%],
    [ellipse axes noise (0.47px)], [0.19°], [0.19°], [0.20°], [5%],
    [target depth noise (12mm)], [0.07°], [0.04°], [0.04°], [2%],
    [eyeball sideways and up--down; scene camera; ellipse centre noise], [≤0.06°], [], [], [≤1% each],
    table.hline(),
  ),
) <tab:e10>

#figure(
  image("../shared/figures/e10.png", width: 100%),
  caption: [The E10 test: each error swept alone, and its share of the real error.],
) <fig:e10>

== The E11 test: all errors together
With every measured error at its realistic size, the 200 simulated people had a median error of 2.2--2.4° per board, against the real 4.3--4.6° (@tab:e11, @fig:e11).
The real person sat at the 97.5--99th percentile of the simulated people.
This means that almost every simulated person had a smaller error than the real one.
The measured errors thus explain about half of the real error.

For the simulation to match, every error would have to be about 1.9 times larger than measured ($k = 1.84$--1.98).
The simulated median grew almost in proportion to $k$.

The signed errors tell more.
The real person's horizontal lean was within what the random errors give (the 48--76th percentile).
The vertical lean was not.
The real lean of -1.9 to -2.6° (upward) sat at the 5.5--11th percentile, whilst the simulated people centred on zero.
The upward lean is therefore a systematic error that the simulated errors do not contain, and not an unlucky draw.

#figure(
  caption: [The E11 test: 200 simulated people with every measured error, against the real person (S01).],
  table(
    columns: 6,
    align: left,
    table.hline(),
    [Board], [Real median], [Simulated median], [Real's percentile], [Share explained], [$k$ to match],
    table.hline(),
    [1m], [4.34°], [2.37°], [97.5], [55%], [1.84],
    [2m], [4.58°], [2.19°], [99.0], [48%], [1.98],
    [3m], [4.27°], [2.17°], [98.0], [51%], [1.93],
    table.hline(),
  ),
) <tab:e11>

#figure(
  image("../shared/figures/e11.png", width: 100%),
  caption: [The E11 test: the simulated people against the real person, and the factor $k$.],
) <fig:e11>

== The eye model: exact in simulation, wrong on real images <sec:eye-model-results>
=== pye3d's eyeball
On the simulated eye, pye3d's eyeball, projected along its gaze, landed on the pupil within 1.2px.
With S01's eye simulated anywhere from 3 to 15cm from the camera, and with realistic ellipse noise, pye3d found the eyeball within 0.1--0.7mm.

On the real sessions, however, the same code placed the eyeball about 32mm from the camera, whilst the rig and the iris put it at 8--10cm.
Projected along its gaze, it missed the pupil by 22--462px.
The focal length, the image corrections, the cornea correction (on or off), the gaze pattern of the warm-up, pye3d's starting point and the ellipses' shape were all ruled out as causes.

=== Six fits of the eyeball
The companion report then fitted the eyeball itself, in six ways.
On a simulated eye, every way worked.
The eyeball was found within 0.5mm, also with realistic ellipse noise and 1.7mm of simulated head drift.

On real images, none did, and they all failed in the same way: the eyeball could not be made to match the real ellipses whilst also staying still.
A single eyeball per session left 0.9--2px of mismatch with the ellipses, and broke the gaze.
Matching every ellipse exactly needed an eyeball that wandered by 9--31mm, which a head on a chin rest does not do.

=== What the simulation lacked
Two things that the simulation lacked explain the difference.

Firstly, the pupil changes size (@sec:kappa).
On real images, the fitted eyeball moved closer and further away as the pupil grew and shrank, because a larger pupil looks like a closer one.
When the simulator was given a pupil that changes size, a fit with one pupil size per session let the eyeball wander by 7.4mm (median).
With each frame's pupil size taken from the iris, which does not change size, it stayed within 0.22mm.
On real images, that fit put the eyeball where the iris says it is, 90--115mm away.

Secondly, the cornea.
The fits project the pupil through a plain camera, whilst the real pupil is seen through the cornea, which magnifies and shifts it more as the eye turns (@sec:kappa).
The simulator has no cornea, which is why every fit worked there.

== The remains test <sec:remain-results>
On the final pipeline of the companion report, about 85% of each target's error is systematic.
Frame-to-frame noise leaves only 0.43--0.57° in a target's median, because the median over many frames averages most of the noise away.
The systematic part has two shapes.

The first is an _offset_ that is the same for every target of a session, and changes between sessions.
Kappa varies by 0.4--1.2° between a person's sessions, the fitted eyeball by 3--7mm, and each board's mean error by 0.5--1.3°.
The simulator can make this shape.
It is what the kappa and eyeball knobs do when they are drawn once per simulated session (@sec:knobs).

The second is a _pattern by gaze direction_, which repeats at the same grid position across boards and sessions (@fig:remain).
With each board's offset removed, the grid position explains 22% of what is left for S01, and 64% for S02.
For S02 the vertical range is stretched: the gaze lands up to 4° too high at the top left, and 3--4.5° too low at the bottom corners.
The two people's patterns correlate (+0.64), meaning the shape is shared, whilst the strength is personal.

No knob makes this second shape (@sec:shapes):
- A kappa error is the same for every target.
- Eyeball and camera errors shift the whole board, by an amount that changes with distance.
- Ellipse noise is random.

Only a mismodelled cornea, whose effect grows with how far the eye turns away from the camera, would give a pattern by gaze direction.

#figure(
  image("../shared/figures/remain.png", width: 100%),
  caption: [The error left at each grid position once each board's offset is removed, per participant, on the final pipeline (the remains test, from the companion report). The arrow shows where the gaze lands. No simulator knob produces this shape.],
) <fig:remain>

// =====================================================================
= Discussion <sec:discussion>
This section discusses what the results mean for the research question, and what limits them.

== How far is the simulation from reality?
With the errors measured on the real rig, the simulation explains about half of the real error.
Every error would have to be about 1.9 times larger to explain all of it.
Scaling every error up is, however, not the answer, because the real error has shapes the simulation cannot make (@sec:remain-results).

== What must be wrong inside the simulation
@tab:must answers the research question as far as the data allows.
It lists what must be wrong for the simulation to be as wrong as reality, with the sizes measured on the real rig, how each error shows up, and whether the simulator can put it in.

#figure(
  caption: [What must be wrong in the simulation, with sizes measured on the real rig, and whether the simulator can put it in.],
  table(
    columns: 4,
    align: left,
    table.hline(),
    [What is wrong], [Size (measured)], [How it shows up], [In the simulator?],
    table.hline(),
    [kappa from one recording], [0.4--1.5° between sessions], [constant over targets and distance], [yes],
    [the eyeball's position], [3--7mm (iris-based), 23mm in depth (pye3d)], [small once kappa is fitted], [yes],
    [the pupil ellipse's angle], [3° within a hold (upper bound)], [random, ≈1.5°], [yes],
    [the calibration moment (pupil still changing size)], [≈2.5° upward for S01, none for S02], [a constant lean, per person], [no],
    [the cornea], [a pattern up to 4.5° (S02)], [grows with the eye's turn; shared shape, personal strength], [no],
    [the pupil changing size], [enough to move a fitted eyeball 7mm], [moves a size-based eyeball], [since \#47],
    [re-seating between boards], [the eye moves 10--52px in the image], [breaks pupil-only mappings], [no],
    [rig and targets], [≤0.3°], [small], [yes],
    table.hline(),
  ),
) <tab:must>

== Which errors matter
At realistic sizes, a wrong kappa and noise in the ellipse's angle dominate.
The eyeball's position and the rig matter little.
This is because the gaze is read from the ellipse's shape (@sec:geo), and because kappa absorbs much of the rest at the calibration target.
Kappa's spread between sessions is larger than the literature's 0.6--1°, meaning the one-point calibration is a real source of error, and not a formality.

== What random errors cannot explain
The real upward lean sat at the edge of the simulated people's range.
It comes from the moment of calibration.
Kappa fitted on the first look at the calibration target after the warm-up leaves the lean, whilst any later look at the same target does not, as shown in the companion report.
The leading explanation is the pupil-size artefact (@sec:kappa) @drewes2014psa @hooge2024psa @choe2016.
The pupil was larger during the calibration in all of S01's sessions, and a one-point calibration freezes whatever shift the pupil's size causes at that moment.
S02 shows no lean, so the effect is personal.
A simulator would thus need a pupil that changes size, and each person's response to it.

== The eye model as evidence
That every eye-model method worked on the simulated eye, and failed on real images in the same way, is itself a result.
A simulation that is exact by construction cannot reveal a method's weaknesses on real eyes.
The cornea and the changing pupil, which the simulator left out, were exactly what the real images needed.
This matches the gaps between simulated and real results reported in the literature (@sec:sim-lit) @mansouryar2016.

== Measured against literature sizes
The fitted eyeball's depth moved by centimetres between sessions, where the literature would assume a millimetre, yet it cost little.
Kappa, on the other hand, varied more than the literature suggests.
Measured sizes, not assumed ones, are thus needed for a realistic error budget.

== Threats to validity
The results are limited in the following ways:
- *No images.* The simulator has no eye images, so the pupil detector's own failures are not simulated -- only its noise.
- *Missing physics.* The simulator has no cornea and no eyelids.
- *Few people.* The sizes come from S01's repeat sessions, and the E10 and E11 tests compare with S01 only. The shape of what remains comes from two people.
- *Independent errors.* The errors are drawn independently, whilst in reality some are linked. For example, the pupil's size moves both the ellipse and the calibration.
- *The simulated eye's position.* The simulated eye sits where pye3d placed S01's eye, about 31mm from the eye camera, whilst the companion report found it to be about 90mm away.
- *Earlier pipeline.* The sizes, E10 and E11 tests were run on the pipeline before the eye-model study, and on S01 only. #note[\#43 re-runs them.]

// =====================================================================
= Conclusion and future work <sec:conclusion>
This project asked what has to be wrong inside a simulation before it is as wrong as a real eye tracker, and wrong in the same shape.

A perfect simulation of the rig is exact, whilst the real tracker is 3--5° off.
The errors measured on the real rig explain about half of that when they are put into the simulation.
A simulation would need every error to be about 1.9 times larger to match.

More importantly, the real error has shapes the simulation cannot make.
These are a lean set at the moment of calibration, and a pattern by gaze direction whose shape is shared between people and whose strength is personal.
What must be wrong inside the simulation, beyond the errors it already has, is thus the cornea, a pupil that changes size, and the person's own calibration moment.
#missing  The answer across all participants follows \#39 and \#43.

Several directions could close the gap further:
- A cornea in the simulator, with the same refraction the real eye has.
- A pupil whose size follows light and viewing distance, with a pupil-size artefact for each person.
- Rendered eye images, such that the pupil detector itself runs.
- Errors drawn together rather than independently.
- Other rigs, such as a head-mounted one, where slippage replaces re-seating.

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
    [`eyeball=X,Y,Z`], [mm], [moves the eyeball (level rig frame: right, down, forward), seen by the kappa fit (or after it, with `--knob-after-kappa`)],
    [`kappa=H,V`], [degrees], [adds an error to the fitted kappa],
    [`scenecam=X,Y,Z`], [mm], [moves the scene camera from its measured position],
    [`scenetilt=DEG`], [degrees], [tilts the scene camera from its measured tilt],
    [`eyetilt=DEG`], [degrees], [tilts the eye camera from its measured tilt],
    [`target=X,Y,Z`], [mm], [moves every target (scene frame)],
    [`targetnoise=SD`], [mm], [random error in each target's depth, per target],
    [`ellipse=C,A,ANG`], [px, px, degrees], [random noise on each pupil ellipse's centre, axes and angle, per frame, before pye3d],
    table.hline(),
  ),
) <tab:knobs>
Random knobs repeat with `--seed`.
`uv run experiment SIZES`, `E10` and `E11` reproduce the results, writing to `figures/experiments/<name>/<date_time>/`; `uv run simulate-session` writes a simulated session; the additions of the eye-model study (a pupil that changes size, head drift) are arguments of `simulate_session` in Python (`pupil_radius_range_mm`, `head_drift_mm_per_s`).
