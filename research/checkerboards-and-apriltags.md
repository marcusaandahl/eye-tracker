# Checkerboards and AprilTags

Two printed patterns the rig needs, for two different jobs.

## Checkerboard: measuring the lens (camera calibration)

**What it is.** A printed black-and-white chessboard with squares of a known size (ours: 9×6 inner corners, 25 mm squares, from `tools/make_targets.py`).

**What it is for.** Every lens bends the image a little, and every camera has its own focal length and centre. To turn pixels into real directions and millimetres, we need those numbers. They are called the camera's **intrinsics**: the camera matrix `K` (focal length in pixels and the pixel the lens centre hits) plus the **distortion** values (how much straight lines bow).

**How it works.** You photograph the board 15–30 times from different angles and distances. The software finds the corners. It knows they really lie on a flat grid with exact spacing, so it solves for the lens numbers that best explain where the corners appear in the images.

**Where it comes from.** Zhang's method ([Zhang 2000, IEEE TPAMI 22:1330–1334](https://www.microsoft.com/en-us/research/?p=145334)). It is the standard, and OpenCV's `calibrateCamera` implements it.

**How reliable.** The result reports a **reprojection error**: how many pixels the corners land from where the solved lens predicts. Below about 0.5 px is good. Student reproductions of OpenCV get ~0.5–0.7 px ([example](https://pear.wpi.edu/img/teaching/rbe549/spring2024/studentoutputs/hw1/maradanaudaygirish.pdf)). The result is only valid for the focus setting it was taken at, hence the locked focus.

**For us.** One calibration per camera after focus is locked. The eye camera focuses at ~3–5 cm, so it needs a much smaller board (a few mm squares) than the scene camera.

## AprilTag: knowing where the targets are

**What it is.** A printed square black-and-white code, like a simple QR code (family `tag36h11`). Each one carries an ID number.

**What it is for.** Each gaze target gets its own tag. When the scene camera sees a tag, software tells us (1) **which** target it is, from the ID, and (2) **where** it is in 3D relative to the scene camera. The second part needs the printed size of the tag and the camera's intrinsics from the checkerboard step. So we never tape-measure the 36 targets, and every recording segment is labelled automatically.

**Where it comes from.** Robotics: [Olson 2011, ICRA](https://april.eecs.umich.edu/papers/details.php?name=olson2011tags), improved in Wang & Olson 2016 (AprilTag 2). Eye tracking uses it too: Pupil Labs' surface tracker and head-pose tracker use AprilTags of the same `tag36h11` family ([Neon surface tracker](https://docs.pupil-labs.com/neon/neon-player/surface-tracker/), [head pose tracker](https://docs.pupil-labs.com/neon/neon-player/head-pose-tracker), [Core v1.15 switch to AprilTags](https://pupil-labs.com/releases/core-v1-15)). OpenCV detects them out of the box (already working in `tools/camview.py`, key `t`).

**How reliable.**
- **Which tag:** very reliable. A tag is either decoded correctly or not at all.
- **Where it is:** accuracy gets worse with distance and with steep viewing angles ([Abbas et al. 2019, Sensors](https://pmc.ncbi.nlm.nih.gov/articles/PMC6960891); [Kalaitzakis et al. 2021, J. Intell. Robot. Syst.](https://link.springer.com/10.1007/s10846-020-01307-9) compare AprilTag with other markers). The sideways position is good. The **distance** to the tag, taken from its apparent size, is the weakest part. Its error depends on tag size in pixels and on the lens calibration.
- I found no single number that applies to our camera. **We measure it ourselves:** during the tag test, compare the distance the tag reports against a tape measure at 0.5, 1, 2 and 3 m. That error then goes into the error budget like everything else.

## Decided
- The tag test includes the tape-measure check (DECISIONS.md 39).
