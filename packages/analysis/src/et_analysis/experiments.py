"""The experiment runner (issue #20, PRD 06, DECISIONS 154, 156, 157, 159, 183-188).

    uv run experiment <E#> [sessions...] [--participants data/participants.json] [--pipeline final|original]

One experiment = one question, one function, one plot. The runner gives it the sessions
(default: every full 1-2-3 m session in data/sessions/), leaves out sessions with a
recording fault, and writes into a new figures/experiments/<E#>/<date_time>/:
results.csv (the numbers), figure.png (the plot), about.md (the question, the sessions,
the participants, what was left out and why). It never overwrites.

Real sessions run on the final pipeline (decisions 399, 407) unless --pipeline original
(today's earlier default; #39/#43, Q350); the folder ends in _final or _original.
Simulated sessions keep their own settings on either (no cornea, no iris).

Everything after the image stage is computed in memory: pye3d once per session and
setting, cached (DECISIONS 184). The image stages come from `uv run process-all`.

Statistics are descriptive (DECISIONS 159). Pooled = each person weighs the same
(DECISIONS 187): median per target -> per board per session -> median of a person's
sessions -> median over people; also without the dark-iris participant (DECISIONS 157).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from functools import cache
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

import numpy as np
import plotly.graph_objects as go
from et_core.gaze import ErrorKey, Evaluation, EyeTrack, GazeSettings, evaluate, final_settings, track_eye
from et_core.protocol import solo_protocol
from et_core.gaze import SETTLE_S
from et_core.session import Segment, full_sessions, image_stage_done, load_session

from et_analysis.explorer import _write_png

KNOWN: ErrorKey = "error_known_depth_deg"


# ---- which sessions, and who ----

def default_sessions(data: Path = Path("data")) -> list[Path]:
    """Every full 1-2-3 m session in data/sessions/ (DECISIONS 186)."""
    return full_sessions(data)


@dataclass(frozen=True)
class Participants:
    """data/participants.json (outside git): per subject ID, e.g. {"S04": {"dark_iris": true}}."""

    marks: Mapping[str, Mapping[str, object]]

    @property
    def dark_iris(self) -> set[str]:
        return {s for s, m in self.marks.items() if m.get("dark_iris")}


def load_participants(path: Path = Path("data/participants.json")) -> Participants:
    return Participants(json.loads(Path(path).read_text()) if Path(path).is_file() else {})


# ---- recording faults (DECISIONS 156, 185) ----

def _expected_tags() -> list[int]:
    return [st.target.tag_id for st in solo_protocol() if st.target is not None]


def session_fault(folder: Path) -> str | None:
    """Why a session is left out, or None. Only an incomplete recording excludes a whole
    session; a target never seen is left out on its own (target_faults)."""
    recorded = [g.tag_id for g in load_session(folder).segments if g.tag_id is not None]
    missing = [t for t in dict.fromkeys(_expected_tags()) if t not in recorded]
    return f"incomplete: targets {', '.join(map(str, missing))} not recorded" if missing else None


# ---- one session, in memory ----

TRACK_CACHE_ENV = "ET_TRACK_CACHE"  # "0" turns the disk cache off


@cache
def _code_fingerprint() -> str:
    """et_core's source and pye3d's version: a track computed by other code is never reused."""
    import hashlib
    import importlib.metadata

    import et_core
    h = hashlib.sha1()
    for f in sorted(Path(et_core.__file__).parent.rglob("*.py")):
        h.update(f.name.encode() + f.read_bytes())
    h.update(importlib.metadata.version("pye3d").encode())
    return h.hexdigest()


def _track_file(folder: Path, settings: GazeSettings) -> Path:
    """Where a session's track for these settings is kept: keyed by the settings, the image run's
    files (size and time) and the code, so any change makes a new key (#39 overnight run)."""
    import hashlib
    images = folder / "processed" / settings.image_run
    stamp = [(f.name, f.stat().st_size, f.stat().st_mtime_ns) for f in sorted(images.glob("*.csv"))]
    stamp += [(f.name, f.stat().st_size, f.stat().st_mtime_ns)
              for f in sorted(folder.glob("*.json")) + sorted(folder.glob("*.csv"))]
    key = hashlib.sha1(repr((settings, stamp, _code_fingerprint())).encode()).hexdigest()[:20]
    return folder / "processed" / "tracks" / f"{key}.pkl"


@cache
def _track(folder: Path, settings: GazeSettings) -> EyeTrack:
    """pye3d once per session and setting, kept on disk so other experiments and their worker
    processes reuse it (~30 s a session on the final pipeline, 0.1 s to load)."""
    import pickle
    if os.environ.get(TRACK_CACHE_ENV) == "0":
        return track_eye(folder, settings)
    try:
        path = _track_file(folder, settings)
        if path.is_file():
            return pickle.loads(path.read_bytes())
    except Exception:  # an unreadable cache file is recomputed, never a failure
        path = None
    tr = track_eye(folder, settings)
    if path is not None:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            partial = path.with_name(f"{path.stem}.{os.getpid()}.partial")
            partial.write_bytes(pickle.dumps(tr, protocol=pickle.HIGHEST_PROTOCOL))
            partial.replace(path)  # whole or not at all, even if the run is killed
        except Exception:
            pass
    return tr


PIPELINES = ("final", "original")
PIPELINE_ENV = "ET_PIPELINE"  # the run's pipeline; run_experiment sets it, so the experiments' own calls
#                               and their worker processes (which inherit the environment) follow it


def current_pipeline() -> str:
    return os.environ.get(PIPELINE_ENV, "final")


def default_settings(folder: Path, pipeline: str | None = None) -> GazeSettings:
    """The default run: for real sessions the final pipeline (decisions 399, 407) or the original
    (refraction on, pye3d's own gaze); simulated ones keep refraction off and pye3d's gaze
    (no cornea, findings F2; no iris for the final pipeline's pupil size)."""
    if load_session(folder).info.get("simulated"):
        return GazeSettings(refraction=False)
    pipeline = pipeline or current_pipeline()
    if pipeline not in PIPELINES:
        raise ValueError(f"unknown pipeline {pipeline!r}: use one of {', '.join(PIPELINES)}")
    return final_settings() if pipeline == "final" else GazeSettings(refraction=True)


def track(folder: Path, settings: GazeSettings | None = None) -> EyeTrack:
    """pye3d on a session, once per session and setting (DECISIONS 184)."""
    folder = Path(folder).resolve()
    settings = settings or default_settings(folder)
    if not image_stage_done(folder / "processed" / settings.image_run):
        raise SystemExit(f"No image stage {settings.image_run} in {folder}: run uv run process-all first.")
    return _track(folder, settings)


@dataclass
class SessionData:
    """A session as the experiments see it: who, the default evaluation, and the targets
    left out because their tag or pupil was never found."""

    folder: Path
    subject: str
    dark_iris: bool
    evaluation: Evaluation
    target_faults: dict[int, str] = field(default_factory=dict)
    segments: list[Segment] = field(default_factory=list)  # the recorded steps, for settling times

    @classmethod
    def load(cls, folder: Path, participants: Participants, settings: GazeSettings | None = None) -> SessionData:
        session = load_session(folder)
        subject = str(session.info.get("subject", "?"))
        ev = evaluate(track(folder, settings))
        return cls(Path(folder), subject, subject in participants.dark_iris, ev, target_faults(ev),
                   list(session.segments))


def target_faults(ev: Evaluation) -> dict[int, str]:
    """Grid targets (not the calibration target) whose tag or pupil was never found."""
    faults: dict[int, str] = {}
    for r in ev.results:
        if r["tag_id"] is None or r["is_calibration"]:
            continue
        if not r["tag_seen_frames"]:
            faults[r["tag_id"]] = "tag never found"
        elif not r["frames_used"]:
            faults[r["tag_id"]] = "pupil never found"
    return faults


# ---- signed errors (DECISION 222) ----

def signed_angles(points: np.ndarray, targets: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Signed angles (°) of points from their targets, seen from the scene camera (scene frame, mm):
    horizontal + = right of the target (the image's right = the subject's right), vertical + = below."""
    p, t = np.atleast_2d(np.asarray(points, float)), np.atleast_2d(np.asarray(targets, float))
    h = np.degrees(np.arctan2(p[:, 0], p[:, 2]) - np.arctan2(t[:, 0], t[:, 2]))
    v = np.degrees(np.arctan2(p[:, 1], p[:, 2]) - np.arctan2(t[:, 1], t[:, 2]))
    return h, v


def target_signed(s: SessionData, ev: Evaluation | None = None, which: str = "known") -> dict[int, tuple[float, float]]:
    """Per recorded target step: the median (horizontal, vertical) signed error after settling.
    which: "known" (gaze point at the target's depth) or "assume1m"."""
    ev = ev or s.evaluation
    start = {g.step: g.start for g in s.segments}
    by_step: dict[int, list] = {}
    for g in ev.gaze_rows:
        if g["t"] >= start.get(g["step"], -np.inf) + SETTLE_S:
            by_step.setdefault(g["step"], []).append(g)
    out = {}
    for step, rows in by_step.items():
        p = np.array([[g[f"{which}_x"], g[f"{which}_y"], g[f"{which}_z"]] for g in rows])  # type: ignore[literal-required]
        t = np.array([[g["target_x"], g["target_y"], g["target_z"]] for g in rows])
        h, v = signed_angles(p, t)
        out[step] = (float(np.median(h)), float(np.median(v)))
    return out


def board_signed(s: SessionData, ev: Evaluation | None = None, which: str = "known") -> dict[float, tuple[float, float]]:
    """Per board: the median (horizontal, vertical) signed error of its grid targets, faulty ones left out."""
    ev = ev or s.evaluation
    per = target_signed(s, ev, which)
    boards: dict[float, list[tuple[float, float]]] = {}
    for r in ev.results:
        d = r["distance_m"]
        if r["tag_id"] is None or r["is_calibration"] or r["tag_id"] in s.target_faults or d is None:
            continue
        if r["step"] in per:
            boards.setdefault(d, []).append(per[r["step"]])
    return {d: (float(np.median([x[0] for x in v])), float(np.median([x[1] for x in v])))
            for d, v in sorted(boards.items())}


# ---- statistics (DECISIONS 159, 187) ----

@dataclass(frozen=True)
class BoardMedian:
    subject: str
    session: str
    distance_m: float
    value: float  # median over the board's grid targets, degrees


def board_medians(s: SessionData, key: ErrorKey = KNOWN, ev: Evaluation | None = None) -> list[BoardMedian]:
    """Per board: the median of its grid targets' errors, faulty targets left out."""
    ev = ev or s.evaluation
    by_board: dict[float, list[float]] = {}
    for r in ev.results:
        d, v = r["distance_m"], r[key]
        if r["tag_id"] is None or r["is_calibration"] or r["tag_id"] in s.target_faults or d is None or v is None:
            continue
        if np.isfinite(v):
            by_board.setdefault(d, []).append(v)
    return [BoardMedian(s.subject, s.folder.name, d, float(np.median(v))) for d, v in sorted(by_board.items())]


def per_person(rows: Iterable[BoardMedian]) -> dict[tuple[str, float], float]:
    """(subject, distance) -> median of that person's sessions."""
    groups: dict[tuple[str, float], list[float]] = {}
    for r in rows:
        groups.setdefault((r.subject, r.distance_m), []).append(r.value)
    return {k: float(np.median(v)) for k, v in sorted(groups.items())}


def pooled(rows: Iterable[BoardMedian], leave_out: Iterable[str] = ()) -> dict[float, float]:
    """distance -> median over people (each person once), optionally leaving some out."""
    groups: dict[float, list[float]] = {}
    skip = set(leave_out)
    for (subject, d), v in per_person(rows).items():
        if subject not in skip:
            groups.setdefault(d, []).append(v)
    return {d: float(np.median(v)) for d, v in sorted(groups.items())}


# ---- the runner ----

@dataclass
class ExperimentResult:
    rows: list[dict[str, object]]  # results.csv
    figure: go.Figure  # figure.png
    about: str  # what it shows and how, added to about.md
    extra_figures: dict[str, go.Figure] = field(default_factory=dict)  # name -> <name>.png, when one plot is not enough


ExperimentFn = Callable[[list[SessionData], Participants], ExperimentResult]


@dataclass(frozen=True)
class Experiment:
    name: str
    question: str
    run: ExperimentFn


EXPERIMENTS: dict[str, Experiment] = {}  # filled by the experiment modules, one per issue (#21 onwards)
EXPERIMENT_MODULES = ("et_analysis.e1", "et_analysis.e2", "et_analysis.e5", "et_analysis.e8", "et_analysis.sizes", "et_analysis.e10", "et_analysis.e11", "et_analysis.e6", "et_analysis.cal", "et_analysis.e7", "et_analysis.e7b", "et_analysis.e7d", "et_analysis.e3", "et_analysis.e4", "et_analysis.e7_pccr", "et_analysis.pye3d_check", "et_analysis.e9", "et_analysis.remaining")


def load_experiments() -> None:
    """Import every experiment module, so each registers itself in EXPERIMENTS."""
    import importlib

    for m in EXPERIMENT_MODULES:
        importlib.import_module(m)


def _new_folder(root: Path, suffix: str = "") -> Path:
    base = root / f"{datetime.now():%Y-%m-%d_%H%M%S}{suffix}"
    out, n = base, 2
    while out.exists():
        out, n = base.with_name(f"{base.name}-{n}"), n + 1
    out.mkdir(parents=True)
    return out


def run_experiment(name: str, folders: Sequence[Path], participants: Participants,
                   figures_root: Path = Path("figures"), pipeline: str = "final") -> Path:
    """Run one experiment on the sessions with the given pipeline; write results.csv, figure.png
    and about.md to a new folder <date_time>_<pipeline>."""
    if pipeline not in PIPELINES:
        raise ValueError(f"unknown pipeline {pipeline!r}: use one of {', '.join(PIPELINES)}")
    exp = EXPERIMENTS[name]
    before = os.environ.get(PIPELINE_ENV)
    os.environ[PIPELINE_ENV] = pipeline
    try:
        excluded = {Path(f): fault for f in folders if (fault := session_fault(Path(f))) is not None}
        sessions = [SessionData.load(Path(f), participants) for f in folders if Path(f) not in excluded]
        result = exp.run(sessions, participants)
    finally:
        if before is None:
            os.environ.pop(PIPELINE_ENV, None)
        else:
            os.environ[PIPELINE_ENV] = before
    out = _new_folder(Path(figures_root) / "experiments" / name, f"_{pipeline}")

    with open(out / "results.csv", "w", newline="") as f:
        keys = list(dict.fromkeys(k for r in result.rows for k in r))
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(result.rows)
    _write_png(result.figure, out / "figure.png")
    for name, extra in result.extra_figures.items():
        _write_png(extra, out / f"{name}.png")

    about_pipeline = ("final (decision 399: pye3d on our steady eyeball, pupil size from the iris, gaze from the "
                      "ellipse's shape, cornea turn at 49 mm, tilt towards the boards)" if pipeline == "final"
                      else "original (refraction on, pye3d's own gaze)")
    lines = [f"# {name}: {exp.question}", "", result.about, "", f"Run {datetime.now():%Y-%m-%d %H:%M}.", "",
             f"Pipeline: {about_pipeline}; simulated sessions keep their own settings.", "",
             "## Sessions", ""]
    for s in sessions:
        faults = "; ".join(f"tag {t}: {why}" for t, why in sorted(s.target_faults.items()))
        lines.append(f"- `{s.folder.name}` ({s.subject}{', dark iris' if s.dark_iris else ''})"
                     + (f" — left out: {faults}" if faults else ""))
    if excluded:
        lines += ["", "## Sessions excluded (recording faults, DECISIONS 156)", ""]
        lines += [f"- `{f.name}`: {why}" for f, why in excluded.items()]
    lines += ["", "## Participants", "", f"Subjects: {', '.join(sorted({s.subject for s in sessions}))}. "
              f"Dark iris: {', '.join(sorted(participants.dark_iris)) or 'none'}."]
    (out / "about.md").write_text("\n".join(lines) + "\n")
    return out


def main() -> None:
    load_experiments()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("experiment", help=f"one of: {', '.join(EXPERIMENTS) or '(none yet)'}")
    parser.add_argument("sessions", nargs="*", type=Path, help="default: every full session in data/sessions/")
    parser.add_argument("--participants", type=Path, default=Path("data/participants.json"))
    parser.add_argument("--figures", type=Path, default=Path("figures"))
    parser.add_argument("--pipeline", choices=PIPELINES, default="final",
                        help="real sessions on the final pipeline (decision 407) or the original")
    a = parser.parse_args()
    if a.experiment not in EXPERIMENTS:
        parser.error(f"unknown experiment {a.experiment!r}: use one of {', '.join(EXPERIMENTS) or '(none yet)'}")
    folders = a.sessions or default_sessions()
    out = run_experiment(a.experiment, folders, load_participants(a.participants), a.figures, a.pipeline)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
