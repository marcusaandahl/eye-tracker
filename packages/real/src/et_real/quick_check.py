"""`uv run quick-check <session>`: a check right after a recording, before the participant leaves (issue #38, PRD 05,
DECISIONS 156, 185, 332-336).

    uv run quick-check data/sessions/<session>                  one session (runs the image stage if missing, ~7 min)
    uv run quick-check data/sessions/<session> --dark-iris      also the dark-iris check (first session of that person)
    uv run quick-check --all                                    every full session: how often the calibration is unusable
    uv run quick-check --status                                 the background queue: queued, running, done (#54)

Reports: complete or not (the only exclusion, decision 185); per target the share of scene frames with its tag, the
share of eye frames (after settling) with a usable pupil and why the others were dropped, and the gaze error at known
depth (> 10° flagged: a failure, a result, not a fault); a verdict. Warnings, while the participant is still there: a
tag or usable pupil in < 50 % of a target's frames; an unusable calibration recording (re-record), with why; a
target where the eye camera ran below 90 % of the session's usual frame rate (dropped frames, decision 414). The
dark-iris check looks at the target frames' "darker inside" contrast (decision 335). Runs the final pipeline
(decision 413). After a recording, record-session runs it in the background (et_real.background).
"""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from et_core.gaze import SETTLE_S, GazeSettings, evaluate, final_settings, track_eye
from et_core.protocol import solo_protocol
from et_core.pupil_checks import MIN_CONTRAST
from et_core.session import full_sessions, image_stage_done, load_session

LOW_SHARE = 0.5  # decision 334
FAILURE_DEG = 10.0
DARK_DROP_SHARE = 0.10  # decision 335
DARK_MEDIAN_FACTOR = 2.0
MIN_FRAME_RATE_SHARE = 0.9  # decision 414: a target's eye frame rate below 90 % of the session's usual one


@dataclass
class Report:
    folder: Path
    verdict: str
    calibration_usable: bool
    calibration_why: str = ""
    targets: list[dict[str, object]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    dark_iris: dict[str, float] | None = None
    frame_rates: dict[int, float] = field(default_factory=dict)  # eye frames per second, per target (tag id)
    usual_fps: float = float("nan")


def _ellipse_rows(images: Path) -> list[dict[str, str]]:
    with open(images / "ellipses.csv", newline="") as f:
        return list(csv.DictReader(f))


def _calibration_why(folder: Path, images: Path) -> str:
    """Why kappa cannot be fitted: the calibration step's tag frames, pupils found, and the checks' drops."""
    s = load_session(folder)
    cal = next((g for g in s.segments if g.is_calibration), None)
    if cal is None:
        return "no calibration step recorded"
    rows = [r for r in _ellipse_rows(images) if cal.start + SETTLE_S <= float(r["t"]) < cal.end]
    found = [r for r in rows if r["found"] == "True"]
    with open(images / "tags.csv", newline="") as f:
        tags = sum(1 for r in csv.DictReader(f) if cal.start <= float(r["t"]) < cal.end and int(r["tag_id"]) == cal.tag_id)
    low_conf = sum(1 for r in found if float(r["confidence"]) < GazeSettings().min_confidence)
    not_darker = sum(1 for r in found if r.get("contrast", "") not in ("",) and float(r["contrast"]) < MIN_CONTRAST)
    parts = [f"{len(rows)} eye frames after settling", f"pupil found in {len(found)}" if found else "no pupil found",
             f"{low_conf} below the confidence gate", f"{not_darker} not darker than around them",
             f"its tag seen in {tags} scene frames" if tags else "its tag never seen"]
    return "; ".join(parts)


def check(folder: Path, dark_iris: bool = False) -> Report:
    folder = Path(folder)
    settings = final_settings(refraction=not load_session(folder).info.get("simulated"))
    images = folder / "processed" / settings.image_run
    if not image_stage_done(images):
        from et_real.image_stages import run_image_stages  # EllSeg: slow to import
        run_image_stages(folder)
    s = load_session(folder)
    recorded = [g.tag_id for g in s.segments if g.tag_id is not None]
    missing = [t for t in dict.fromkeys(st.target.tag_id for st in solo_protocol() if st.target is not None)
               if t not in recorded]
    tr = track_eye(folder, settings)
    try:
        ev = evaluate(tr)
        usable, why, results = True, "", {r["step"]: r for r in ev.results}
    except SystemExit:
        usable, why, results = False, _calibration_why(folder, images), {}
    report = Report(folder, "", usable, why)
    for seg in s.segments:
        if seg.tag_id is None or seg.is_calibration:
            continue
        seen, frames = tr.tag_seen.get(seg.step, (0, 0))
        in_seg = [f for f in tr.frames if seg.start + SETTLE_S <= f.t < seg.end]
        kept = sum(f.kept for f in in_seg)
        drops: dict[str, int] = {}
        for f in in_seg:
            if f.drop is not None:
                drops[f.drop] = drops.get(f.drop, 0) + 1
        r = results.get(seg.step)
        err = None if r is None or r["error_known_depth_deg"] is None else float(r["error_known_depth_deg"])
        err = None if err is None or not np.isfinite(err) else err
        report.targets.append({"tag_id": seg.tag_id, "distance_m": seg.distance_m, "grid_pos": seg.grid_pos,
                               "tag_share": seen / frames if frames else 0.0,
                               "pupil_share": kept / len(in_seg) if in_seg else 0.0, "drops": drops,
                               "error_deg": err, "failure": err is not None and err > FAILURE_DEG})
    left_out = [t for t in report.targets if t["tag_share"] == 0 or t["pupil_share"] == 0]
    if missing:
        report.verdict = f"recording fault: incomplete (targets {', '.join(map(str, missing))} not recorded)"
    elif left_out:
        report.verdict = f"fine, but {len(left_out)} target(s) will be left out: " + ", ".join(
            f"tag {t['tag_id']} ({'tag' if t['tag_share'] == 0 else 'pupil'} never found)" for t in left_out)
    else:
        report.verdict = "fine"
    for t in report.targets:
        if 0 < float(t["tag_share"]) < LOW_SHARE:  # type: ignore[arg-type]
            report.warnings.append(f"tag {t['tag_id']}: its tag seen in only {100 * float(t['tag_share']):.0f} % of frames")  # type: ignore[arg-type]
        if 0 < float(t["pupil_share"]) < LOW_SHARE:  # type: ignore[arg-type]
            report.warnings.append(f"tag {t['tag_id']}: a usable pupil in only {100 * float(t['pupil_share']):.0f} % "  # type: ignore[arg-type]
                                   f"of frames ({', '.join(f'{k}: {v}' for k, v in t['drops'].items())})")  # type: ignore[attr-defined]
    eye_t = np.asarray(s.timestamps["eye"], float)
    for seg in s.segments:
        if seg.tag_id is not None and not seg.is_calibration and seg.end > seg.start:
            n = int(np.sum((eye_t >= seg.start) & (eye_t < seg.end)))
            report.frame_rates[seg.tag_id] = n / (seg.end - seg.start)
    if report.frame_rates:
        report.usual_fps = float(np.median(list(report.frame_rates.values())))
        for tag, fps in report.frame_rates.items():
            if fps < MIN_FRAME_RATE_SHARE * report.usual_fps:
                report.warnings.append(f"tag {tag}: the eye camera ran at {fps:.1f} fps (usual {report.usual_fps:.1f}):"
                                       f" frames were dropped")
    if not usable:
        report.warnings.append(f"the calibration recording is unusable, kappa cannot be fitted: re-record this session "
                               f"({why})")
    if dark_iris:
        report.dark_iris = _dark_iris(s, images)
        d = report.dark_iris
        if d and (d["dropped_share"] > DARK_DROP_SHARE or d["median_contrast"] < DARK_MEDIAN_FACTOR * MIN_CONTRAST):
            report.warnings.append(f"dark iris: the 'darker inside' check is close to its threshold on the targets "
                                   f"(median contrast {d['median_contrast']:.0f}, lowest tenth {d['p10_contrast']:.0f}, "
                                   f"{100 * d['dropped_share']:.0f} % dropped; threshold {MIN_CONTRAST:.0f}): look at "
                                   f"the setting before recording the rest")
    return report


def _dark_iris(s, images: Path) -> dict[str, float] | None:
    """Decision 335: the "darker inside" contrast on the target frames only (after settling)."""
    grid = [g for g in s.segments if g.tag_id is not None and not g.is_calibration]
    vals = [float(r["contrast"]) for r in _ellipse_rows(images) if r["found"] == "True" and r.get("contrast", "")
            and any(g.start + SETTLE_S <= float(r["t"]) < g.end for g in grid)]
    if not vals:
        return None
    v = np.array(vals)
    return {"median_contrast": float(np.median(v)), "p10_contrast": float(np.percentile(v, 10)),
            "dropped_share": float(np.mean(v < MIN_CONTRAST)), "frames": float(len(v))}


def format_report(r: Report) -> str:
    lines = [f"{r.folder.name}: {r.verdict}",
             f"  calibration recording: {'usable' if r.calibration_usable else 'UNUSABLE (' + r.calibration_why + ')'}"]
    for d in (1.0, 2.0, 3.0):
        ts = [t for t in r.targets if t["distance_m"] == d]
        if ts:
            lines.append(f"  {d:g} m: " + "  ".join(
                f"{t['tag_id']}:{100 * float(t['tag_share']):.0f}%/{100 * float(t['pupil_share']):.0f}%"  # type: ignore[arg-type]
                + ("/–" if t["error_deg"] is None else f"/{float(t['error_deg']):.1f}°" + ("!" if t["failure"] else ""))  # type: ignore[arg-type]
                for t in ts))
    lines.append("  (per target: tag seen / usable pupil / gaze error at known depth; ! = above 10°, a failure, not a fault)")
    if np.isfinite(r.usual_fps):
        lines.append(f"  eye camera: {r.usual_fps:.1f} fps on the targets")
    if r.dark_iris:
        lines.append(f"  dark iris (targets): median contrast {r.dark_iris['median_contrast']:.0f}, lowest tenth "
                     f"{r.dark_iris['p10_contrast']:.0f}, {100 * r.dark_iris['dropped_share']:.0f} % below the threshold")
    lines += [f"  WARNING: {w}" for w in r.warnings]
    return "\n".join(lines)


def _print(r: Report) -> None:
    print(format_report(r))


def write_report(r: Report) -> Path:
    """The report in the session folder (decision 412)."""
    path = r.folder / "quick_check.txt"
    path.write_text(format_report(r) + "\n")
    return path


def summary(r: Report) -> str:
    """One spoken line: the session's time, the verdict, and the first warning (decision 412)."""
    when = r.folder.name[11:17]
    when = f"{when[:2]}:{when[2:4]}" if when.isdigit() else r.folder.name
    failures = sum(1 for t in r.targets if t["failure"])
    text = f"Session {when}: {r.verdict}" + (f", {failures} targets above 10 degrees" if failures else "")
    if r.warnings:
        text += f". {len(r.warnings)} warning{'s' if len(r.warnings) > 1 else ''}: {r.warnings[0]}"
    return text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, nargs="?")
    parser.add_argument("--dark-iris", action="store_true", help="also the dark-iris check (decision 335)")
    parser.add_argument("--all", action="store_true", help="every full session: how often the calibration is unusable")
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--status", action="store_true", help="the background queue: queued, running, done (#54)")
    a = parser.parse_args()
    if a.status:
        from et_real.background import status
        print(status(a.data))
        return
    if a.all:
        folders = [f for f in full_sessions(a.data)
                   if image_stage_done(f / "processed" / GazeSettings().image_run)]
        bad = []
        for f in folders:
            r = check(f)
            if not r.calibration_usable:
                bad.append((f.name, r.calibration_why))
        print(f"calibration recording unusable in {len(bad)} of {len(folders)} sessions (a setup flaw, decision 334)")
        for name, why in bad:
            print(f"  {name}: {why}")
        return
    if a.folder is None:
        parser.error("give a session folder, or --all")
    marks = json.loads((a.data / "participants.json").read_text()) if (a.data / "participants.json").is_file() else {}
    subject = str(load_session(a.folder).info.get("subject", ""))
    _print(check(a.folder, dark_iris=a.dark_iris or bool(marks.get(subject, {}).get("dark_iris"))))
