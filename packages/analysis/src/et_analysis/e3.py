"""E3: where EllSeg looks — the whole image, today's EllSeg crop, or a crop centred on the glints (issue #33, PRD 07,
DECISIONS 143, 162, 276-283).

    uv run process-all --also-crop-off --also-crop-glint     (the image runs, once)
    uv run experiment E3 [sessions...]

Per crop: the error per board (combined, signed horizontal, signed vertical), the share of target frames the pupil
checks drop, and how often each crop's fallback levels were used. For the glint crop also how often the LEDs' cluster
was found (full 2×2 square / pair / none) per person, board and grid position: glints are prioritised but not relied
on (decision 282); on our rig they show more for some targets than others.
"""

from __future__ import annotations

import csv
import json
from dataclasses import replace
from pathlib import Path
from typing import Callable

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from et_analysis.experiments import (EXPERIMENTS, Experiment, ExperimentResult, Participants, SessionData,
                                     board_medians, board_signed, default_settings, evaluate, pooled, target_faults,
                                     track)
from et_core.gaze import SETTLE_S, GazeSettings
from et_core.protocol import POSITION_NAMES
from et_core.session import image_stage_done

CROPS: dict[str, dict[str, bool]] = {"whole image": {"eye_crop": False}, "EllSeg crop": {},
                                     "glint crop": {"glint_crop": True}}
CROP_COLOURS = {"whole image": "#7f7f7f", "EllSeg crop": "#1f77b4", "glint crop": "#d62728"}
BOARDS = (1.0, 2.0, 3.0)


def fallback_shares(images: Path, crop: str) -> dict[str, float]:
    """Each crop's fallback levels (decision 278), as shares of the eye frames, from the image run's info.json."""
    info = json.loads((images / "info.json").read_text()) if (images / "info.json").is_file() else {}
    passes, n = info.get("ellseg_passes", {}), info.get("eye_frames", 0)
    if not n:
        return {}
    if crop == "glint crop":
        return {k: passes.get(k, 0) / n for k in ("glint", "last pupil", "whole image")}
    if crop == "EllSeg crop":  # a frame starting from the whole image also runs the crop after it
        return {"previous frame's iris": (n - passes.get("whole", 0)) / n, "whole image": passes.get("whole", 0) / n}
    return {"whole image": 1.0}


def glint_hits(s: SessionData, images: Path) -> list[dict[str, object]]:
    """Per board and grid position: the share of target frames (after settling) with a full square, a pair, none."""
    path = images / "glints.csv"
    if not path.is_file():
        return []
    with open(path, newline="") as f:
        rows = [(float(r["t"]), r["kind"]) for r in csv.DictReader(f)]
    t = np.array([r[0] for r in rows])
    kinds = np.array([r[1] for r in rows])
    out = []
    for seg in s.segments:
        if seg.tag_id is None or seg.is_calibration or seg.distance_m is None or seg.grid_pos is None:
            continue
        k = kinds[(t >= seg.start + SETTLE_S) & (t < seg.end)]
        if len(k):
            out.append({"subject": s.subject, "session": s.folder.name, "distance_m": seg.distance_m,
                        "grid_pos": seg.grid_pos, "frames": int(len(k)), "full": float(np.mean(k == "full")),
                        "pair": float(np.mean(k == "pair")), "none": float(np.mean(k == ""))})
    return out


def _dropped_share(ev, d: float) -> float:
    rs = [r for r in ev.results if r["distance_m"] == d and r["tag_id"] is not None and not r["is_calibration"]]
    frames = sum(r["eye_frames"] for r in rs)
    dropped = sum(r["dropped_low_confidence"] + r["dropped_not_darker"] + r["dropped_too_big"] for r in rs)
    return dropped / frames if frames else float("nan")


def _person_median(vals: dict[tuple[str, str], float]) -> float:
    """Median per person (over their sessions), then over people."""
    per: dict[str, list[float]] = {}
    for (subject, _), v in vals.items():
        if np.isfinite(v):
            per.setdefault(subject, []).append(v)
    return float(np.median([np.median(v) for v in per.values()])) if per else float("nan")


def _failures(ev, d: float) -> int:
    """Grid targets on the board with error above 10° (E1's failures)."""
    return sum(1 for r in ev.results if r["distance_m"] == d and r["tag_id"] is not None and not r["is_calibration"]
               and r["error_known_depth_deg"] is not None and float(r["error_known_depth_deg"]) > 10.0)


def compare(sessions: list[SessionData], variants: dict[str, dict[str, object] | None], key: str,
            on_session: Callable[[str, SessionData, Path], None] | None = None
            ) -> tuple[list[dict[str, object]], dict[str, list[str]]]:
    """Per variant (setting overrides on each session's default settings; None = the default run itself): per
    session and board, then pooled, the combined and signed errors, the share of target frames dropped and the
    failures (> 10°). `on_session(name, s, images)` is called for each session a variant has. Variants without an
    image run are left out and listed."""
    rows: list[dict[str, object]] = []
    missing: dict[str, list[str]] = {}
    for name, overrides in variants.items():
        combined, signed_h, signed_v, dropped, fails = [], {}, {}, {}, {}
        for s in sessions:
            st = replace(default_settings(s.folder), **(overrides or {}))  # type: ignore[arg-type]
            images = s.folder / "processed" / st.image_run
            if not image_stage_done(images):
                missing.setdefault(name, []).append(s.folder.name)
                continue
            try:
                ev = s.evaluation if overrides is None else evaluate(track(s.folder, st))
            except SystemExit as err:  # e.g. no usable pupil at the calibration target: a failed run (decisions 156, 227)
                rows.append({"level": "failed", key: name, "subject": s.subject, "session": s.folder.name,
                             "why": str(err)})
                continue
            data = replace(s, evaluation=ev, target_faults=target_faults(ev))
            meds = board_medians(data, ev=ev)
            combined += meds
            sg = board_signed(data, ev)
            for m in meds:
                k = (s.subject, s.folder.name)
                signed_h.setdefault(m.distance_m, {})[k] = sg.get(m.distance_m, (np.nan, np.nan))[0]
                signed_v.setdefault(m.distance_m, {})[k] = sg.get(m.distance_m, (np.nan, np.nan))[1]
                dropped.setdefault(m.distance_m, {})[k] = _dropped_share(ev, m.distance_m)
                fails.setdefault(m.distance_m, {})[k] = float(_failures(ev, m.distance_m))
                rows.append({"level": "session", key: name, "subject": s.subject, "session": s.folder.name,
                             "distance_m": m.distance_m, "combined_deg": m.value,
                             "signed_h_deg": signed_h[m.distance_m][k], "signed_v_deg": signed_v[m.distance_m][k],
                             "dropped_share": dropped[m.distance_m][k], "failures": fails[m.distance_m][k]})
            if on_session is not None:
                on_session(name, s, images)
        for d, v in pooled(combined).items():
            rows.append({"level": "pooled", key: name, "distance_m": d, "combined_deg": v,
                         "signed_h_deg": _person_median(signed_h.get(d, {})),
                         "signed_v_deg": _person_median(signed_v.get(d, {})),
                         "dropped_share": _person_median(dropped.get(d, {})),
                         "failures": _person_median(fails.get(d, {}))})
    return rows, missing


def _failed_note(rows: list[dict[str, object]], key: str) -> str:
    failed = [r for r in rows if r["level"] == "failed"]
    if not failed:
        return ""
    return ("\n\n**Runs that could not be calibrated** (counted as failed, left out): " +
            "; ".join(f"{r[key]}: {r['session']}" for r in failed))


def run(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    hits: list[dict[str, object]] = []
    falls: dict[str, list[dict[str, float]]] = {}

    def extra(crop: str, s: SessionData, images: Path) -> None:
        falls.setdefault(crop, []).append(fallback_shares(images, crop))
        if crop == "glint crop":
            hits.extend(glint_hits(s, images))
    variants: dict[str, dict[str, object] | None] = {c: (None if c == "EllSeg crop" else dict(o)) for c, o in CROPS.items()}
    rows, missing = compare(sessions, variants, "crop", extra)
    for crop, fs in falls.items():
        for level in sorted({k for f in fs for k in f}):
            rows.append({"level": "fallback", "crop": crop, "fallback": level,
                         "share": float(np.median([f.get(level, 0.0) for f in fs]))})
    rows += [{"level": "glint hits, session", **h} for h in hits]
    summary = []
    for subject in sorted({str(h["subject"]) for h in hits}):
        for d in BOARDS:
            for g in range(9):
                hs = [h for h in hits if h["subject"] == subject and h["distance_m"] == d and h["grid_pos"] == g]
                if hs:
                    summary.append({"level": "glint hits", "subject": subject, "distance_m": d, "grid_pos": g,
                                    "position": POSITION_NAMES[g], "sessions": len(hs),
                                    **{k: float(np.median([float(h[k]) for h in hs])) for k in ("full", "pair", "none")}})  # type: ignore[arg-type]
    rows += summary
    about = ABOUT + ("" if not missing else "\n\n**Missing image runs** (left out): " +
                     "; ".join(f"{c}: {', '.join(v)}" for c, v in missing.items())) + _failed_note(rows, "crop")
    return ExperimentResult(rows, figure(rows), about)


def figure(rows: list[dict[str, object]]) -> go.Figure:
    fig = make_subplots(rows=2, cols=3, horizontal_spacing=0.08, vertical_spacing=0.2, specs=[
        [{}, {}, {}], [{"colspan": 2}, None, {}]], subplot_titles=(
        "1. Combined error per board", "2. Signed error per board (solid horizontal + right, dashed vertical + below)",
        "3. Target frames dropped by the pupil checks", "4. Glints found (full 2×2 or pair), per target",
        "5. Where each crop came from"))
    sess = [r for r in rows if r["level"] == "session"]
    pool = [r for r in rows if r["level"] == "pooled"]
    for i, crop in enumerate(CROPS):
        c = CROP_COLOURS[crop]
        p = sorted((r for r in pool if r["crop"] == crop), key=lambda r: float(r["distance_m"]))  # type: ignore[arg-type]
        x = [r["distance_m"] for r in p]
        ys = [float(r["combined_deg"]) for r in p]  # type: ignore[arg-type]
        fig.add_trace(go.Scatter(x=x, y=[min(y, 14.5) for y in ys], mode="lines+markers+text", line=dict(color=c, width=3),
                                 marker=dict(size=[12 if y > 15 else 6 for y in ys],
                                             symbol=["triangle-up" if y > 15 else "circle" for y in ys]),
                                 text=[f"{y:.1f}°" if y > 15 else "" for y in ys], textposition="bottom center",
                                 name=crop, legendgroup=crop), 1, 1)
        ss = [r for r in sess if r["crop"] == crop]
        fig.add_trace(go.Scatter(x=[float(r["distance_m"]) + 0.06 * (i - 1) for r in ss],  # type: ignore[arg-type]
                                 y=[min(float(r["combined_deg"]), 14.5) for r in ss], mode="markers",  # type: ignore[arg-type]
                                 marker=dict(color=c, size=6, opacity=0.5, symbol=["triangle-up" if float(r["combined_deg"])  # type: ignore[arg-type]
                                             > 15 else "circle" for r in ss]), showlegend=False, legendgroup=crop), 1, 1)
        fig.add_trace(go.Scatter(x=x, y=[r["signed_h_deg"] for r in p], mode="lines+markers", line=dict(color=c),
                                 showlegend=False, legendgroup=crop), 1, 2)
        fig.add_trace(go.Scatter(x=x, y=[r["signed_v_deg"] for r in p], mode="lines+markers",
                                 line=dict(color=c, dash="dash"), showlegend=False, legendgroup=crop), 1, 2)
        fig.add_trace(go.Bar(x=[f"{float(r['distance_m']):g} m" for r in p], y=[100 * float(r["dropped_share"]) for r in p],  # type: ignore[arg-type]
                             marker_color=c, showlegend=False, legendgroup=crop), 1, 3)
    hits = [r for r in rows if r["level"] == "glint hits"]
    if hits:
        z, text = [], []
        for d in BOARDS:
            zr, tr = [], []
            for g in range(9):
                hs = [h for h in hits if h["distance_m"] == d and h["grid_pos"] == g]
                full = float(np.median([float(h["full"]) for h in hs])) if hs else np.nan  # type: ignore[arg-type]
                pair = float(np.median([float(h["pair"]) for h in hs])) if hs else np.nan  # type: ignore[arg-type]
                zr.append(100 * (full + pair))
                tr.append(f"{100 * (full + pair):.0f}%<br>({100 * full:.0f} full)")
            z.append(zr)
            text.append(tr)
        fig.add_trace(go.Heatmap(z=z, x=POSITION_NAMES, y=[f"{d:g} m" for d in BOARDS], text=text, texttemplate="%{text}",
                                 colorscale="Greens", zmin=0, zmax=100, showscale=False), 2, 1)
    fb = [r for r in rows if r["level"] == "fallback"]
    levels = ["glint", "previous frame's iris", "last pupil", "whole image"]
    colours = {"glint": "#d62728", "previous frame's iris": "#1f77b4", "last pupil": "#ff7f0e", "whole image": "#7f7f7f"}
    for level in levels:
        fig.add_trace(go.Bar(x=list(CROPS), y=[100 * float(next((r["share"] for r in fb if r["crop"] == c and  # type: ignore[arg-type]
                                                                   r["fallback"] == level), 0.0)) for c in CROPS],
                             name=f"crop from: {level}", marker_color=colours[level]), 2, 3)
    fig.update_layout(barmode="stack")
    fig.update_xaxes(title_text="board (m)", tickvals=list(BOARDS), row=1, col=1)
    fig.update_xaxes(title_text="board (m)", tickvals=list(BOARDS), row=1, col=2)
    fig.update_yaxes(title_text="median error (°)", range=[0, 15], row=1, col=1)
    fig.update_yaxes(title_text="signed error (°)", row=1, col=2)
    fig.update_yaxes(title_text="% of target frames", row=1, col=3)
    fig.update_yaxes(title_text="% of eye frames", range=[0, 100], row=2, col=3)
    fig.add_hline(y=0, line=dict(color="#999", width=1), row=1, col=2)  # type: ignore[arg-type]
    fig.update_layout(title="E3 · Where EllSeg looks: whole image, EllSeg crop, glint crop", width=1700, height=1150,
                      template="plotly_white", margin=dict(t=200, b=150),
                      legend=dict(orientation="h", y=1.04, yanchor="bottom", font=dict(size=12)))
    fig.add_annotation(text="<b>How to read:</b> 1–3: lines pooled (median per person, then over people), dots sessions "
                            "(▲ above 15°, drawn at the edge; the value written under a pooled ▲).<br>4: share of a target's frames (after settling) where the LEDs' cluster was "
                            "found inside the last iris, median over sessions; glints are prioritised, not relied on.<br>"
                            "5: per crop, where each frame's crop came from (the glint crop falls back to the last good "
                            "pupil, then the whole image).",
                       xref="paper", yref="paper", x=0, y=-0.08, yanchor="top", xanchor="left", showarrow=False,
                       align="left", font=dict(size=12, color="#444"))
    return fig


ABOUT = """**What it shows.** E3: whether choosing where EllSeg looks matters — the whole eye image (halved to
EllSeg's input), today's crop around the previous frame's iris, or a crop centred on the LEDs' glints — and how often
the glints are there to use.

**How it is computed.** Each crop is its own image run (`uv run process-all --also-crop-off --also-crop-glint`),
then the same gaze pipeline. Per session and board: the median error of the grid targets (combined) and the median
signed errors (horizontal + right, vertical + below); the share of target frames the pupil checks drop. Per crop:
the share of eye frames whose crop came from each fallback level (decision 278). Glints: per target, the share of
frames after settling with a full 2×2 square, a pair, or none, found inside the last good iris (decision 283).
Pooled: the median per person, then over people.

**results.csv.** `level` session / pooled (per crop and board), fallback (per crop and level), glint hits, session /
glint hits (per person, board and grid position)."""


EXPERIMENTS["E3"] = Experiment("E3", "Does a crop centred on the glints find the pupil better than today's crop?", run)
