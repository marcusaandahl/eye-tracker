"""The gaze stage of processing (issue #4, PRD 03, DECISIONS 98-105): shared by real
and simulated sessions (PRD 04).

  in:  processed/images_undistort-<on|off>/ellipses.csv and tags.csv
       (real: et_real.image_stages from the video; simulated: written by et_sim)
  out: processed/<run>/: gaze.csv (per frame on a target), results.csv (per target), kappa.json,
       settings.json, eyeball.csv (pye3d's eyeball centre on every kept frame, warm-up included)

  ellipses + tags -> pye3d -> kappa -> rig -> both depths -> errors

Split in two (DECISIONS 123): track_eye (pye3d and target positions, slow, once)
and evaluate (kappa onwards, fast, in memory, writes nothing), so the knobs, errors
put in on purpose after pye3d, can be moved live in the explorer (ADR 0007).

Frames: the eye frame is the clock; each gets the target of the step it falls in.
Coordinates: rig frame for kappa, scene-camera frame for the gaze points and the
main error (ADR 0002, 0003).
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Literal, Mapping, Sequence, TypedDict

import numpy as np

from et_core.ellipse import Ellipse
from et_core.error import (
    error_at_eye,
    error_at_scene_camera,
    gaze_point_at_depth,
    per_window_median,
)
from et_core.eye_model import EyeModel
from et_core.kappa import Kappa
from et_core.named_types import Direction, PointMM, Seconds, TagCorners
from et_core.pupil_checks import DropReason, failed_check
from et_core.rig_geometry import RigGeometry
from et_core.session import Segment, Session, load_session
from et_core.tag_geometry import tag_position

SETTLE_S = 0.5  # the eye is still settling right after Space (PRD 03)
ASSUMED_DEPTH_MM = 1000.0  # the calibration target's distance (DECISIONS 51)


@dataclass(frozen=True)
class Knobs:
    """Errors put in on purpose, after pye3d (DECISIONS 123, issue #10). All off by default."""

    eyeball_offset_mm: tuple[float, float, float] = (0.0, 0.0, 0.0)  # added to pye3d's eyeball, level rig frame
    eyeball_offset_before_kappa: bool = True  # True: the kappa fit sees it (real); False: the raw error
    kappa_error_deg: tuple[float, float] = (0.0, 0.0)  # added to the fitted kappa (horizontal, vertical)
    scene_camera_offset_mm: tuple[float, float, float] = (0.0, 0.0, 0.0)  # added to the rig's scene pivot
    scene_camera_tilt_error_deg: float = 0.0  # added to the rig's scene camera tilt
    eye_camera_tilt_error_deg: float = 0.0  # added to the rig's eye camera tilt (#50)
    target_offset_mm: tuple[float, float, float] = (0.0, 0.0, 0.0)  # added to every target, scene frame (DECISIONS 208)
    target_noise_sd_mm: float = 0.0  # random error in each target's depth, drawn per target (DECISIONS 208)
    seed: int = 0  # for the random knobs (DECISIONS 209)

    @property
    def is_off(self) -> bool:
        return replace(self, seed=0) == Knobs(eyeball_offset_before_kappa=self.eyeball_offset_before_kappa)

    @property
    def name(self) -> str:
        """Run-folder suffix, e.g. "_knob-eyeball2,0,0-afterkappa_knob-kappa0.5,0"; "" when off."""
        def v(xs: tuple[float, ...]) -> str:
            return ",".join(f"{x:g}" for x in xs)
        parts = []
        if self.eyeball_offset_mm != (0.0, 0.0, 0.0):
            parts.append(f"eyeball{v(self.eyeball_offset_mm)}" + ("" if self.eyeball_offset_before_kappa
                                                                   else "-afterkappa"))
        if self.kappa_error_deg != (0.0, 0.0):
            parts.append(f"kappa{v(self.kappa_error_deg)}")
        if self.scene_camera_offset_mm != (0.0, 0.0, 0.0):
            parts.append(f"scenecam{v(self.scene_camera_offset_mm)}")
        if self.scene_camera_tilt_error_deg:
            parts.append(f"scenetilt{self.scene_camera_tilt_error_deg:g}")
        if self.eye_camera_tilt_error_deg:
            parts.append(f"eyetilt{self.eye_camera_tilt_error_deg:g}")
        if self.target_offset_mm != (0.0, 0.0, 0.0):
            parts.append(f"target{v(self.target_offset_mm)}")
        if self.target_noise_sd_mm:
            parts.append(f"targetnoise{self.target_noise_sd_mm:g}-seed{self.seed}")
        return "".join(f"_knob-{p}" for p in parts)


KNOB_HELP = ("an error put in on purpose (issues #10, #25); repeatable: eyeball=X,Y,Z (mm, level rig frame: right, "
             "down, forward), kappa=H,V (deg), scenecam=X,Y,Z (mm), scenetilt=DEG, eyetilt=DEG, target=X,Y,Z (mm, every target), "
             "targetnoise=SD (mm, each target's depth), ellipse=CENTRE_SD,AXES_SD,ANGLE_SD (px, px, deg; before "
             "pye3d); random ones use --seed")


def split_ellipse_noise(specs: list[str]) -> tuple[list[str], tuple[float, float, float]]:
    """Take `ellipse=CENTRE_SD,AXES_SD,ANGLE_SD` out of the `--knob` values: it acts before pye3d,
    so it is a setting (GazeSettings.ellipse_noise), not an after-pye3d knob (DECISIONS 207)."""
    rest, noise = [], (0.0, 0.0, 0.0)
    for spec in specs:
        name, _, raw = spec.partition("=")
        if name != "ellipse":
            rest.append(spec)
            continue
        nums = tuple(float(x) for x in raw.split(","))
        if len(nums) != 3:
            raise ValueError(f"knob ellipse takes 3 numbers (centre, axes, angle SD), got {raw!r}")
        noise = (nums[0], nums[1], nums[2])
    return rest, noise


def parse_knobs(specs: list[str], eyeball_after_kappa: bool = False, seed: int = 0) -> Knobs:
    """`--knob` values, e.g. ["eyeball=2,0,0", "kappa=0.5,0"], as Knobs."""
    fields = {"eyeball": ("eyeball_offset_mm", 3), "kappa": ("kappa_error_deg", 2),
              "scenecam": ("scene_camera_offset_mm", 3), "scenetilt": ("scene_camera_tilt_error_deg", 1),
              "eyetilt": ("eye_camera_tilt_error_deg", 1),
              "target": ("target_offset_mm", 3), "targetnoise": ("target_noise_sd_mm", 1)}
    values: dict = {"eyeball_offset_before_kappa": not eyeball_after_kappa, "seed": seed}
    for spec in specs:
        name, _, raw = spec.partition("=")
        if name not in fields:
            raise ValueError(f"unknown knob {name!r}: use one of {', '.join(fields)}")
        field, n = fields[name]
        nums = tuple(float(x) for x in raw.split(","))
        if len(nums) != n:
            raise ValueError(f"knob {name} takes {n} number(s), got {raw!r}")
        values[field] = nums[0] if n == 1 else nums
    return Knobs(**values)


@dataclass(frozen=True)
class GazeSettings:
    refraction: bool = True  # DECISIONS 102
    lens_centre_correction: bool = True
    square_pixel_correction: bool = True  # DECISIONS 106
    undistort: bool = True  # DECISIONS 105
    eye_crop: bool = True  # EllSeg on a crop around the eye (DECISIONS 143)
    glint_crop: bool = False  # the crop centred on the LEDs' glints instead (issue #33, DECISIONS 277-283)
    detector: str = "ellseg"  # or a non-ML one: "hough", "blob" (issue #35, DECISIONS 291-294)
    pye3d_move: bool = False  # pye3d never fixed, its eyeball moved onto EllSeg's pupils (issue #46, DECISIONS 337-342)
    pye3d_on_ours: str = ""  # #52: pye3d computes its gaze on our fitted eyeball: "shape" or "place" (DECISIONS 391)
    pye3d_tilt: str = "pye3d"  # #52: the pupil's tilt by pye3d's test, "previous", "boards", "boards+previous" (396)
    pye3d_cornea: str = "pye3d"  # #52: with pye3d_on_ours: "pye3d" (its correction as is) or "49mm" (DECISIONS 392)
    fit_mix: str = ""  # #50: "pye3d-gaze" (our eyeball, pye3d's gaze) or "pye3d-eye" (DECISIONS 370)
    cornea: bool = False  # #49: the fitted gaze turned by pye3d's cornea correction (DECISIONS 363-366)
    pupil_from_iris: bool = False  # #47: each frame's pupil size from the iris in the pye3d_fit (DECISIONS 354-358)
    pye3d_fit: str = ""  # pye3d's model fitted to EllSeg's whole ellipses (issue #46): "free" / "fixed" (one eyeball
    # per board, DECISIONS 343-345), "session" (one per session), "per-frame" (exact per frame, DECISION 347)
    min_confidence: float = 0.8  # DECISIONS 99
    check_darker: bool = True  # drop pupils not darker than around them (DECISIONS 145)
    check_size: bool = True  # drop pupils more than half the iris's width (DECISIONS 145)
    fixed_eyeball: bool = True  # eyeball fixed after the first warm-up, gaze from ellipse shape (DECISIONS 150)
    fresh_per_board: bool = False  # a new pye3d at each board's warm-up; fixed after each one if fixed_eyeball (DECISIONS 199)
    ellipse_noise: tuple[float, float, float] = (0.0, 0.0, 0.0)  # SD of centre (px), axes (px), angle (deg) (DECISIONS 207)
    seed: int = 0  # for the ellipse noise (DECISIONS 209)
    knobs: Knobs = Knobs()  # errors put in on purpose (issue #10)

    @property
    def run_name(self) -> str:
        return (f"{'pye3d' if self.refraction else 'swirski'}_lenscentre-{'on' if self.lens_centre_correction else 'off'}"
                f"_undistort-{'on' if self.undistort else 'off'}"
                + ("" if self.square_pixel_correction else "_squarepx-off") + ("" if self.eye_crop else "_crop-off")
                + ("_crop-glint" if self.glint_crop else "")
                + ("" if self.detector == "ellseg" else f"_detector-{self.detector}")
                + ("_pye3d-moved" if self.pye3d_move else "")
                + (f"_pye3d-fit-{self.pye3d_fit}" if self.pye3d_fit else "")
                + ("_iris-pupil" if self.pupil_from_iris else "")
                + ("_cornea" if self.cornea else "")
                + (f"_mix-{self.fit_mix}" if self.fit_mix else "")
                + (f"_pye3d-on-ours-{self.pye3d_on_ours}" + ("-cornea49" if self.pye3d_cornea == "49mm" else "")
                   + (f"-tilt-{self.pye3d_tilt.replace('+', '-')}" if self.pye3d_tilt != "pye3d" else "")
                   if self.pye3d_on_ours else "")
                + ("" if self.check_darker else "_darker-off") + ("" if self.check_size else "_size-off")
                + ("" if self.fixed_eyeball else "_fixed-off")
                + ("_fresh-per-board" if self.fresh_per_board else "")
                + (f"_noise-ellipse{','.join(f'{x:g}' for x in self.ellipse_noise)}_seed{self.seed}"
                   if any(self.ellipse_noise) else "")
                + self.knobs.name)

    @property
    def image_run(self) -> str:
        return (f"images_undistort-{'on' if self.undistort else 'off'}" + ("" if self.eye_crop else "_crop-off")
                + ("_crop-glint" if self.glint_crop else "")
                + ("" if self.detector == "ellseg" else f"_detector-{self.detector}"))


# ---- what the gaze stage passes around ----

@dataclass(frozen=True)
class EyeSample:
    """What pye3d gave for one kept eye frame, in the eye camera frame."""

    warmed_up: bool  # pye3d has had WARM_UP_S of frames, so its eyeball can be trusted
    eye_cam: PointMM  # the eyeball centre
    optical_cam: Direction  # the optical axis (where the eyeball points)
    ellipse: Ellipse  # the pupil ellipse pye3d was given
    pupil_centre_cam: PointMM | None = None  # pye3d's own 3D pupil circle (issue #45)
    pupil_radius_mm: float = float("nan")
    model_confidence: float = float("nan")
    ellseg_confidence: float = float("nan")  # the detector's own confidence for this ellipse (issue #46)
    pye3d_eye_cam: PointMM | None = None  # pye3d's eyeball before the move (issue #46); None = not moved
    pye3d_optical_cam: Direction | None = None  # pye3d's own gaze and pupil before the fit (issue #46)
    pye3d_pupil_cam: PointMM | None = None
    pye3d_pupil_radius_mm: float = float("nan")
    fit_residual_px: float = float("nan")  # #46: the leftover ellipse mismatch after the fit (RMS px)
    iris_major_px: float = float("nan")  # EllSeg's iris width (issue #47)


@dataclass(frozen=True)
class TrackedFrame:
    """One eye frame after track_eye: kept (with pye3d's result) or dropped (with why)."""

    frame: int  # the eye video's frame number
    t: Seconds
    drop: DropReason | None  # None = kept
    eye: EyeSample | None  # None = dropped

    @property
    def kept(self) -> bool:
        return self.eye is not None


@dataclass(frozen=True)
class RigSample:
    """One kept frame's eye, turned into the level rig frame, with the knobs applied."""

    warmed_up: bool
    eye_true_rig: PointMM  # pye3d's eyeball centre
    eye_rig: PointMM  # the same plus the eyeball knob (equal to eye_true_rig without knobs)
    optical_rig: Direction


@dataclass(frozen=True)
class EvaluatedFrame:
    """One eye frame inside evaluate: which step it falls in, and its eye in the rig frame."""

    frame: int
    t: Seconds
    drop: DropReason | None
    seg: Segment | None  # the recorded step this frame falls in; None between steps
    eye: RigSample | None  # None = dropped


class GazeRow(TypedDict):
    """One eye frame on a target (a row of gaze.csv). Scene camera frame, mm."""

    frame: int
    t: Seconds
    step: int
    tag_id: int
    eye_x: float  # the eyeball centre
    eye_y: float
    eye_z: float
    sight_x: float  # the line of sight (unit vector)
    sight_y: float
    sight_z: float
    target_x: float  # the target (the tag's centre)
    target_y: float
    target_z: float
    known_x: float  # the gaze point at the target's depth
    known_y: float
    known_z: float
    assume1m_x: float  # the gaze point at 1 m
    assume1m_y: float
    assume1m_z: float
    error_known_depth_deg: float
    error_assume_1m_deg: float
    error_at_eye_deg: float


class ResultRow(TypedDict):
    """One recorded step (a row of results.csv). The target-only fields are None for a warm-up."""

    step: int
    tag_id: int | None  # None = warm-up
    grid_pos: int | None
    distance_m: float | None
    is_calibration: bool
    eye_frames: int  # eye frames in the step
    dropped_low_confidence: int  # of those, dropped and why
    dropped_not_darker: int
    dropped_too_big: int
    tag_seen_frames: int | None  # scene frames where the target's tag was found
    scene_frames: int | None  # scene frames in the step
    target_x: float | None  # median tag position, scene frame, mm; None if the tag was never seen
    target_y: float | None
    target_z: float | None
    error_known_depth_deg: float | None  # median after SETTLE_S; NaN if no frame was usable
    error_assume_1m_deg: float | None
    error_at_eye_deg: float | None
    frames_used: int | None  # eye frames behind those medians


class EyeballRow(TypedDict):
    """pye3d's eyeball centre on one kept frame, scene frame, mm (a row of eyeball.csv)."""

    frame: int
    t: Seconds
    warmed_up: bool
    eye_x: float
    eye_y: float
    eye_z: float
    gaze_x: float  # pye3d's optical axis, scene frame (issue #45)
    gaze_y: float
    gaze_z: float
    pupil_x: float  # pye3d's own 3D pupil circle: centre (scene frame) and radius
    pupil_y: float
    pupil_z: float
    pupil_radius_mm: float
    model_confidence: float
    eye_before_x: float  # pye3d's own eyeball before the move (issue #46); = eye_* when not moved
    eye_before_y: float
    eye_before_z: float
    gaze_before_x: float  # pye3d's own gaze, pupil centre and radius before the fit (issue #46); = the fitted ones
    gaze_before_y: float  # when not fitted
    gaze_before_z: float
    pupil_before_x: float
    pupil_before_y: float
    pupil_before_z: float
    pupil_before_radius_mm: float


ErrorKey = Literal["error_known_depth_deg", "error_assume_1m_deg", "error_at_eye_deg"]


@dataclass
class GazeResult:
    folder: Path  # the run folder written: processed/<run>/
    kappa: Kappa
    results: list[ResultRow]


@dataclass
class EyeTrack:
    """The slow part of the gaze stage, done once: pye3d on every frame (eye-camera
    frame, as pye3d gives it) and each target's position (scene-camera frame, from
    its tag). Everything the knobs act on comes after this (DECISIONS 123)."""

    session: Session
    settings: GazeSettings
    frames: list[TrackedFrame]  # every eye frame, in time order
    targets: dict[int, PointMM | None]  # step -> median tag position, scene frame; None if never seen
    tag_seen: dict[int, tuple[int, int]]  # step -> (frames the tag was seen, scene frames)


@dataclass
class Evaluation:
    """The fast part, in memory: kappa, gaze points and errors for one set of knobs."""

    kappa: Kappa
    gaze_rows: list[GazeRow]  # every kept, warmed-up eye frame on a target
    results: list[ResultRow]  # one per recorded step
    eyeball_rows: list[EyeballRow]  # every kept eye frame
    cal_frames: int  # frames kappa was fitted on


def _read_ellipses(path: Path) -> list[dict[str, str]]:
    """ellipses.csv as text, one dict per eye frame (columns: see et_real.image_stages)."""
    with open(path, newline="") as f:
        return [r for r in csv.DictReader(f)]


def _read_tags(path: Path) -> list[tuple[Seconds, int, TagCorners]]:
    """tags.csv: (time, tag ID, corners) for every tag found in every scene frame."""
    with open(path, newline="") as f:
        return [(float(r["t"]), int(r["tag_id"]),
                 np.array([float(r[f"{a}{i}"]) for i in range(4) for a in "xy"]).reshape(4, 2))
                for r in csv.DictReader(f)]


FINAL_PIPELINE: dict[str, object] = {"pye3d_fit": "session", "pupil_from_iris": True, "pye3d_on_ours": "shape",
                                      "pye3d_cornea": "49mm", "pye3d_tilt": "boards"}  # decision 399


def final_settings(refraction: bool = True) -> GazeSettings:
    """The final pipeline (decision 399): pye3d on our steady, iris-based eyeball, the tilt towards the boards."""
    return replace(GazeSettings(refraction=refraction), **FINAL_PIPELINE)  # type: ignore[arg-type]


PREVIOUS_GAP_S = 0.2  # decision 396: "previous" only looks back this far (within one fixation)


def _pye3d_on_ours(frames: list[TrackedFrame], model: EyeModel, settings: GazeSettings, s: Session
                   ) -> list[TrackedFrame]:
    """Issue #52 (decisions 391-392): on every kept frame, pye3d's eyeball is set to our fitted (green) eyeball and
    pye3d computes the pupil's tilt, the pupil and the gaze itself; the gaze replaces ours. pye3d's result is kept
    in the pye3d_* fields (its eyeball = ours) for the red overlay in the video (decision 393)."""
    rule = settings.pye3d_tilt
    if rule not in ("pye3d", "previous", "boards", "boards+previous"):
        raise ValueError(f"unknown pye3d_tilt {rule!r}")
    assert s.rig is not None
    forward = np.asarray(RigGeometry.from_rig(s.rig).scene_dir_to_eye([0.0, 0.0, 1.0]), float)  # towards the boards
    last: tuple[float, np.ndarray] | None = None

    def choose(gazes: list[np.ndarray], pick: int) -> int:
        def ang(a: np.ndarray, b: np.ndarray) -> float:
            return float(np.arccos(np.clip(a @ b / np.linalg.norm(a) / np.linalg.norm(b), -1, 1)))
        if rule in ("previous", "boards+previous") and last is not None and t_now - last[0] <= PREVIOUS_GAP_S:
            return int(np.argmin([ang(g, last[1]) for g in gazes]))
        if rule in ("boards", "boards+previous"):
            return int(np.argmin([ang(g, forward) for g in gazes]))
        return pick

    out = []
    t_now = 0.0
    for f in frames:
        e = f.eye
        if e is None:
            out.append(f)
            continue
        t_now = f.t
        got = model.gaze_on_eyeball(e.ellipse, f.t, np.asarray(e.eye_cam, float),
                                    from_shape=settings.pye3d_on_ours == "shape", cornea=settings.pye3d_cornea,
                                    choose=None if rule == "pye3d" else choose)
        if got is None:  # pye3d gives no circle (rare): the frame keeps the green version's gaze
            out.append(f)
            continue
        n, pc, r = got
        last = (f.t, np.asarray(n, float))
        out.append(replace(f, eye=replace(e, optical_cam=n, pye3d_eye_cam=np.asarray(e.eye_cam, float),
                                          pye3d_optical_cam=n, pye3d_pupil_cam=pc, pye3d_pupil_radius_mm=r)))
    return out


def track_eye(folder: Path, settings: GazeSettings = GazeSettings()) -> EyeTrack:
    folder = Path(folder)
    s = load_session(folder)
    if s.rig is None:
        raise SystemExit(f"Rig file not usable: {s.rig_problem}")
    if s.tag_sizes is None:
        raise SystemExit(f"No tags.json in {folder}: copy calibration/tags.json in with the measured sizes.")
    images = folder / "processed" / settings.image_run

    # where each target is: median tag position over its step, scene frame (DECISIONS 101)
    scene_dist = None if settings.undistort else s.scene_lens.distortion
    tags = _read_tags(images / "tags.csv")
    targets: dict[int, PointMM | None] = {}
    tag_seen: dict[int, tuple[int, int]] = {}
    for seg in s.segments:
        if seg.tag_id is None:
            continue
        hits = [tag_position(c, s.scene_lens.K, scene_dist, s.tag_sizes.measured_mm(tid))
                for t, tid, c in tags if seg.start <= t < seg.end and tid == seg.tag_id]
        frames = sum(1 for t in s.timestamps["scene"] if seg.start <= t < seg.end)
        tag_seen[seg.step] = (len(hits), frames)
        targets[seg.step] = np.median(hits, axis=0) if hits else None

    # pye3d on every kept frame, in time order (warm-up first); confidence gate is ours (DECISIONS 99)
    def new_model() -> EyeModel:
        return EyeModel(s.eye_lens, refraction=settings.refraction,
                        lens_centre_correction=settings.lens_centre_correction,
                        square_pixel_correction=settings.square_pixel_correction)

    model = new_model()
    # chin rest: the eyeball is fixed once the first warm-up is over (DECISIONS 150); with
    # fresh_per_board, a new model starts at each later board's warm-up and is fixed after it (DECISIONS 199)
    warm_ups = [g for g in s.segments if g.tag_id is None]
    restarts = [g.start for g in warm_ups[1:]] if settings.fresh_per_board else []
    fix_times = ([g.end for g in (warm_ups if settings.fresh_per_board else warm_ups[:1])]
                 if settings.fixed_eyeball and not settings.pye3d_move and settings.pye3d_fit != "free" else [])  # #46
    board = 0  # which warm-up's model is running
    noise_rng = np.random.default_rng(settings.seed)  # ellipse noise, drawn per kept frame in order (DECISIONS 207)
    c_sd, a_sd, ang_sd = settings.ellipse_noise
    tracked: list[TrackedFrame] = []
    for r in _read_ellipses(images / "ellipses.csv"):
        t = float(r["t"])
        if board < len(restarts) and t >= restarts[board]:
            model, board = new_model(), board + 1
        if board < len(fix_times) and t >= fix_times[board] and not model.eyeball_fixed:
            model.fix_eyeball()

        def measure(key: str, r: dict[str, str] = r) -> float | None:  # older image runs lack the column
            v = r.get(key, "")
            return None if v == "" else float(v)

        drop: DropReason | None = "low_confidence" if r["found"] != "True" else failed_check(
            float(r["confidence"]), measure("contrast"), measure("size_ratio"), settings.min_confidence,
            settings.check_darker, settings.check_size)
        sample = None
        if drop is None:
            e = Ellipse((float(r["cx"]), float(r["cy"])), float(r["major"]), float(r["minor"]), float(r["angle"]))
            if any(settings.ellipse_noise):
                dx, dy, dmaj, dmin, dang = noise_rng.normal(0.0, [c_sd, c_sd, a_sd, a_sd, ang_sd])
                major, minor = sorted((max(e.major + dmaj, 0.1), max(e.minor + dmin, 0.1)), reverse=True)
                e = Ellipse((e.center[0] + dx, e.center[1] + dy), major, minor, e.angle + dang)
            est = model.update(e, t, confidence=1.0)
            sample = EyeSample(est.warmed_up, np.asarray(est.eyeball_centre_mm, float),
                               np.asarray(est.gaze_direction, float), e, np.asarray(est.pupil_centre_mm, float),
                               est.pupil_radius_mm, float(est.model_confidence), float(r["confidence"]),
                               iris_major_px=float(measure("iris_major") or float("nan")))
        tracked.append(TrackedFrame(int(r["frame"]), t, drop, sample))
    if settings.pye3d_move:  # issue #46: pye3d free, its eyeball moved onto EllSeg's pupils
        from et_core.eye_move import move_eyeballs
        tracked = move_eyeballs(tracked, s.eye_lens.K)
    if settings.pye3d_fit:  # issue #46: pye3d's model fitted to EllSeg's whole ellipses
        from et_core.eye_fit import fit_ellipses
        from et_core.eye_fit import FOLLOW_PX_PER_MM
        scope = "session" if settings.pye3d_fit in ("session", "per-frame") else "board"  # follow: per board (360)
        tracked = fit_ellipses(tracked, list(s.segments), s.eye_lens.K, scope=scope,
                               per_frame=settings.pye3d_fit == "per-frame",
                               follow=FOLLOW_PX_PER_MM if settings.pye3d_fit == "follow" else None,
                               iris_size=settings.pupil_from_iris, cornea=settings.cornea)
        if settings.fit_mix:  # issue #50: the eyeball from one model, the gaze from the other
            from et_core.eye_fit import mix_models
            tracked = mix_models(tracked, settings.fit_mix)
        if settings.pye3d_on_ours:  # issue #52: pye3d computes its gaze with our eyeball as its own
            tracked = _pye3d_on_ours(tracked, model, settings, s)
    return EyeTrack(s, settings, tracked, targets, tag_seen)


def _moved_targets(targets: dict[int, PointMM | None], knobs: Knobs) -> dict[int, PointMM | None]:
    """The target knobs (DECISIONS 208): a fixed offset, then each target's depth (its distance from
    the scene camera) off by its own random amount, drawn in step order from the seed."""
    if knobs.target_offset_mm == (0.0, 0.0, 0.0) and not knobs.target_noise_sd_mm:
        return targets
    rng = np.random.default_rng(knobs.seed)
    moved: dict[int, PointMM | None] = {}
    for step in sorted(targets):
        t = targets[step]
        if t is None:
            moved[step] = None
            continue
        t = np.asarray(t, float) + np.asarray(knobs.target_offset_mm, float)
        if knobs.target_noise_sd_mm:
            n = float(np.linalg.norm(t))
            t = t * (n + rng.normal(0.0, knobs.target_noise_sd_mm)) / n
        moved[step] = t
    return moved


def evaluate(track: EyeTrack, knobs: Knobs = Knobs(), kappa_steps: Sequence[int] | None = None,
             kappa_window: tuple[float, float] | None = None) -> Evaluation:
    """Kappa, gaze points and errors with the knobs applied. Writes nothing."""
    s, targets = track.session, _moved_targets(track.targets, knobs)
    rig = s.rig
    if rig is None:  # track_eye refuses such a session already
        raise SystemExit(f"Rig file not usable: {s.rig_problem}")
    if knobs.scene_camera_offset_mm != (0.0, 0.0, 0.0) or knobs.scene_camera_tilt_error_deg \
            or knobs.eye_camera_tilt_error_deg:
        x, y, z = np.add(rig.scene_pivot_from_eye_pivot_mm, knobs.scene_camera_offset_mm)
        rig = replace(rig, scene_pivot_from_eye_pivot_mm=(float(x), float(y), float(z)),
            scene_camera_tilt_deg=rig.scene_camera_tilt_deg + knobs.scene_camera_tilt_error_deg,
            eye_camera_tilt_deg=rig.eye_camera_tilt_deg + knobs.eye_camera_tilt_error_deg)
    geo = RigGeometry.from_rig(rig)
    offset = np.asarray(knobs.eyeball_offset_mm, float)

    def step_of(t: Seconds) -> Segment | None:
        return next((g for g in s.segments if g.start <= t < g.end), None)

    frames: list[EvaluatedFrame] = []
    for f in track.frames:
        eye = None
        if f.eye is not None:
            eye_rig = geo.eye_to_rig(f.eye.eye_cam)
            eye = RigSample(f.eye.warmed_up, eye_rig, eye_rig + offset, geo.eye_dir_to_rig(f.eye.optical_cam))
        frames.append(EvaluatedFrame(f.frame, f.t, f.drop, step_of(f.t), eye))

    # kappa from the calibration target, after settling (DECISIONS 100); the eyeball offset is
    # seen by the fit (what really happens) unless switched to after it (DECISIONS 123).
    # kappa_steps: fit on these recorded steps instead, the median per target then over targets (DECISION 230);
    # kappa_window: only the frames this many seconds after each step starts (default: after SETTLE_S) (#41)
    fit_segs = ([g for g in s.segments if g.step in set(kappa_steps)] if kappa_steps is not None
                else [next(g for g in s.segments if g.is_calibration)])
    per_target: list[Kappa] = []
    fit_frames = 0  # frames kappa was fitted on
    for seg in fit_segs:
        target = targets.get(seg.step)
        if target is None:
            continue
        target_rig = geo.scene_origin + geo.scene_R @ target
        lo, hi = kappa_window if kappa_window is not None else (SETTLE_S, np.inf)  # seconds after the step starts
        eyes = [r.eye for r in frames if r.eye is not None and r.eye.warmed_up and r.seg is seg
                and seg.start + lo <= r.t < seg.start + hi]
        if eyes:
            per_target.append(Kappa.fit([e.optical_rig for e in eyes],
                                        [target_rig - (e.eye_rig if knobs.eyeball_offset_before_kappa else e.eye_true_rig)
                                         for e in eyes]))
            fit_frames += len(eyes)
    if not per_target:
        raise SystemExit("No calibration target's tag or pupil was usable: kappa can't be measured.")
    fitted = Kappa(float(np.median([k.horizontal_deg for k in per_target])),
                   float(np.median([k.vertical_deg for k in per_target])))
    kappa = Kappa(fitted.horizontal_deg + knobs.kappa_error_deg[0], fitted.vertical_deg + knobs.kappa_error_deg[1])

    # every frame on a target: line of sight, gaze points at both depths, errors
    gaze_rows: list[GazeRow] = []
    for f in frames:
        seg, eye = f.seg, f.eye
        if eye is None or not eye.warmed_up or seg is None or seg.tag_id is None:
            continue
        target = targets.get(seg.step)
        if target is None:
            continue
        eye_s = geo.rig_to_scene(eye.eye_rig)
        sight_s = geo.rig_dir_to_scene(kappa.apply(eye.optical_rig))
        p_known = gaze_point_at_depth(eye_s, sight_s, target[2])
        p_1m = gaze_point_at_depth(eye_s, sight_s, ASSUMED_DEPTH_MM)
        gaze_rows.append({
            "frame": f.frame, "t": f.t, "step": seg.step, "tag_id": seg.tag_id,
            "eye_x": eye_s[0], "eye_y": eye_s[1], "eye_z": eye_s[2],
            "sight_x": sight_s[0], "sight_y": sight_s[1], "sight_z": sight_s[2],
            "target_x": target[0], "target_y": target[1], "target_z": target[2],
            "known_x": p_known[0], "known_y": p_known[1], "known_z": p_known[2],
            "assume1m_x": p_1m[0], "assume1m_y": p_1m[1], "assume1m_z": p_1m[2],
            "error_known_depth_deg": error_at_scene_camera(eye_s, sight_s, target, depth=target[2]),
            "error_assume_1m_deg": error_at_scene_camera(eye_s, sight_s, target, depth=ASSUMED_DEPTH_MM),
            "error_at_eye_deg": error_at_eye(eye_s, sight_s, target),
        })

    # per target: median after settling (DECISIONS 71), with every count reported
    results: list[ResultRow] = []
    t_g = np.array([g["t"] for g in gaze_rows])
    for seg in s.segments:
        in_seg = [r for r in frames if r.seg is seg]
        row: ResultRow = {
            "step": seg.step, "tag_id": seg.tag_id, "grid_pos": seg.grid_pos, "distance_m": seg.distance_m,
            "is_calibration": seg.is_calibration, "eye_frames": len(in_seg),
            "dropped_low_confidence": sum(r.drop == "low_confidence" for r in in_seg),
            "dropped_not_darker": sum(r.drop == "not_darker" for r in in_seg),
            "dropped_too_big": sum(r.drop == "too_big" for r in in_seg),
            "tag_seen_frames": None, "scene_frames": None, "target_x": None, "target_y": None, "target_z": None,
            "error_known_depth_deg": None, "error_assume_1m_deg": None, "error_at_eye_deg": None,
            "frames_used": None}
        if seg.tag_id is not None:
            row["tag_seen_frames"], row["scene_frames"] = track.tag_seen[seg.step]
            tgt = targets[seg.step]
            if tgt is not None:
                row["target_x"], row["target_y"], row["target_z"] = float(tgt[0]), float(tgt[1]), float(tgt[2])
            keys: tuple[ErrorKey, ...] = ("error_known_depth_deg", "error_assume_1m_deg", "error_at_eye_deg")
            for key in keys:
                vals = np.array([g[key] if g["step"] == seg.step else np.nan for g in gaze_rows])
                med, n = per_window_median(t_g, vals, {seg.step: (seg.start, seg.end)}, SETTLE_S)[seg.step]
                row[key] = med
                row["frames_used"] = n
        results.append(row)

    eyeball_rows: list[EyeballRow] = []
    for f, tf in zip(frames, track.frames):
        if f.eye is not None and tf.eye is not None:
            e = geo.rig_to_scene(f.eye.eye_rig)
            g = geo.rig_dir_to_scene(f.eye.optical_rig)
            pc = tf.eye.pupil_centre_cam
            before = geo.eye_to_scene(tf.eye.pye3d_eye_cam) if tf.eye.pye3d_eye_cam is not None else e
            if pc is not None and tf.eye.pye3d_eye_cam is not None and track.settings.pye3d_move:  # moves with the eyeball
                pc = np.asarray(pc) + np.asarray(tf.eye.eye_cam) - np.asarray(tf.eye.pye3d_eye_cam)
            p = geo.eye_to_scene(pc) + (e - geo.rig_to_scene(f.eye.eye_true_rig)) if pc is not None else np.full(3, np.nan)
            eyeball_rows.append({"frame": f.frame, "t": f.t, "warmed_up": f.eye.warmed_up,  # type: ignore[typeddict-item]
                                 "eye_x": float(e[0]), "eye_y": float(e[1]), "eye_z": float(e[2]),
                                 "gaze_x": float(g[0]), "gaze_y": float(g[1]), "gaze_z": float(g[2]),
                                 "pupil_x": float(p[0]), "pupil_y": float(p[1]), "pupil_z": float(p[2]),
                                 "pupil_radius_mm": tf.eye.pupil_radius_mm, "model_confidence": tf.eye.model_confidence,
                                 "eye_before_x": float(before[0]), "eye_before_y": float(before[1]),
                                 "eye_before_z": float(before[2]),
                                 **_before_pupil(geo, tf.eye, g, p)})
    return Evaluation(kappa, gaze_rows, results, eyeball_rows, fit_frames)


def _before_pupil(geo: RigGeometry, eye: EyeSample, gaze_s: np.ndarray, pupil_s: np.ndarray) -> dict[str, float]:
    """pye3d's own gaze and pupil before #46's fit, scene frame (the fitted ones when there was no fit)."""
    if eye.pye3d_optical_cam is None:
        g, p, r = gaze_s, pupil_s, eye.pupil_radius_mm
    else:
        g = geo.eye_dir_to_scene(eye.pye3d_optical_cam)
        p = geo.eye_to_scene(eye.pye3d_pupil_cam) if eye.pye3d_pupil_cam is not None else np.full(3, np.nan)
        r = eye.pye3d_pupil_radius_mm
    return {"gaze_before_x": float(g[0]), "gaze_before_y": float(g[1]), "gaze_before_z": float(g[2]),
            "pupil_before_x": float(p[0]), "pupil_before_y": float(p[1]), "pupil_before_z": float(p[2]),
            "pupil_before_radius_mm": float(r)}


def process_gaze(folder: Path, settings: GazeSettings = GazeSettings()) -> GazeResult:
    """track_eye + evaluate with the settings' knobs, saved in processed/<run>/."""
    folder = Path(folder)
    ev = evaluate(track_eye(folder, settings), settings.knobs)
    out_dir = folder / "processed" / settings.run_name
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(out_dir / "eyeball.csv", ev.eyeball_rows)
    _write_csv(out_dir / "gaze.csv", ev.gaze_rows)
    _write_csv(out_dir / "results.csv", ev.results)
    (out_dir / "kappa.json").write_text(json.dumps({**ev.kappa.as_dict(), "fitted_on_frames": ev.cal_frames,
                                                    "frame": "Fick angles in the level rig frame (DECISIONS 100)"},
                                                   indent=2))
    (out_dir / "settings.json").write_text(json.dumps({**asdict(settings), "settle_s": SETTLE_S,
                                                       "assumed_depth_mm": ASSUMED_DEPTH_MM}, indent=2))
    return GazeResult(out_dir, ev.kappa, ev.results)


def _write_csv(path: Path, rows: Sequence[Mapping[str, object]]) -> None:
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in keys})
