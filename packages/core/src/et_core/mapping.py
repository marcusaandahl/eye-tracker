"""Fitted gaze mappings: pupil in the eye image -> gaze direction from the scene camera (issue #30,
PRD 08, DECISIONS 249-257). The standard alternative to the geometric pipeline (et_core.gaze).

  in:  the pupil ellipse of each eye frame (undistorted eye image, pixels)
  out: the gaze direction seen from the scene camera, as two angles (degrees):
       horizontal = atan(x / z), + = right; vertical = atan(y / z), + = below (scene frame, y down)

The error is then the angle between the predicted direction and the target's, the same metric
as the geometric pipeline's known-depth error (decision 249).

Inputs (decision 254): x, y = the pupil centre; s, c = how flattened the pupil is and in which
direction, (1 − minor/major)·sin 2θ and ·cos 2θ (0 for a round pupil, no jump at 180°); r = the
pupil's size (mean of the two axes). A polynomial is a list of terms for each output, e.g. "x2y" = x²·y,
"1" = the constant, w = 1/d (the target's depth, #31), "board=2" = 1 on the 2 m board and 0 elsewhere; the literature's models are in POLYNOMIALS (decision 257,
research/2026-12-01-depth-aware-polynomial.md §3, Blignaut 2014 Table 1).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Sequence, TypedDict

import numpy as np

from et_core.ellipse import Ellipse


class _EllipseFeatures(TypedDict):
    x: float  # centre, pixels
    y: float
    s: float  # stretch: (1 − minor/major)·sin 2θ
    c: float  # stretch: (1 − minor/major)·cos 2θ
    r: float  # size: mean of the two axes, pixels


class Features(_EllipseFeatures, total=False):
    """What a polynomial can use from one pupil ellipse, and from where it looks (#31)."""

    w: float  # 1 / the target's measured depth, 1/m (decision 261)
    board: float  # which board (its nominal distance, m), for the per-board constants (decision 263)


def features(e: Ellipse) -> Features:
    flat = 1.0 - e.minor / e.major if e.major > 0 else 0.0
    a = np.radians(2.0 * e.angle)
    return {"x": float(e.center[0]), "y": float(e.center[1]), "s": float(flat * np.sin(a)),
            "c": float(flat * np.cos(a)), "r": float((e.major + e.minor) / 2.0)}


def median_features(fs: Sequence[Features]) -> Features:
    """One fitting point per target: the median of each input over its frames (decision 250)."""
    out = {k: float(np.median([f[k] for f in fs])) for k in ("x", "y", "s", "c", "r")}  # type: ignore[literal-required]
    for k in ("w", "board"):
        if k in fs[0]:
            out[k] = float(np.median([f[k] for f in fs]))  # type: ignore[literal-required]
    return out  # type: ignore[return-value]


_TERM = re.compile(r"([xyscrw])(\d*)")


def parse_term(term: str) -> list[tuple[str, int]]:
    """"x2y" -> [("x", 2), ("y", 1)]; "1" -> []."""
    if term == "1":
        return []
    parts = _TERM.findall(term)
    if "".join(v + p for v, p in parts) != term:
        raise ValueError(f"not a term: {term!r}")
    return [(v, int(p) if p else 1) for v, p in parts]


def term_value(term: str, f: Features) -> float:
    if term.startswith("board="):  # one constant per board (decision 263)
        return 1.0 if f.get("board") == float(term[6:]) else 0.0
    out = 1.0
    for v, e in parse_term(term):
        out *= f[v] ** e  # type: ignore[literal-required]
    return out


Stacked = dict[str, np.ndarray]  # each input over many frames, for fast mapping


def stack(fs: Sequence[Features]) -> Stacked:
    return {k: np.array([f[k] for f in fs], float) for k in fs[0]}  # type: ignore[literal-required]


def _design(terms: tuple[str, ...], st: Stacked) -> np.ndarray:
    n = len(next(iter(st.values())))
    cols = []
    for term in terms:
        if term.startswith("board="):
            cols.append((st["board"] == float(term[6:])).astype(float))
            continue
        col = np.ones(n)
        for v, e in parse_term(term):
            col = col * st[v] ** e
        cols.append(col)
    return np.column_stack(cols)


@dataclass(frozen=True)
class Polynomial:
    name: str
    x_terms: tuple[str, ...]  # terms for the horizontal angle
    y_terms: tuple[str, ...]  # terms for the vertical angle
    source: str = ""

    @property
    def n_terms(self) -> int:
        """The most terms of either output: the fewest targets a fit needs."""
        return max(len(self.x_terms), len(self.y_terms))


def _both(name: str, terms: str, source: str = "") -> Polynomial:
    t = tuple(terms.split())
    return Polynomial(name, t, t, source)


POLYNOMIALS: dict[str, Polynomial] = {p.name: p for p in [
    # on the pupil centre (decision 257)
    _both("linear", "1 x y", "simplest baseline"),
    _both("Hennessey", "1 x y xy", "Hennessey 2008 (Blignaut 2014, model 2)"),
    _both("6-term", "1 x y xy x2 y2", "Mitsugami 2003 / Cerrolaza 2012 (Blignaut 2014, model 3); the main one"),
    _both("7-term", "1 x y xy x2 y2 x2y2", "Mitsugami 2003 (Blignaut 2014, model 4); Pupil Labs"),
    Polynomial("Cerrolaza & Villanueva 2008", ("1", "x", "x2", "y"), ("1", "y", "x2", "xy", "x2y"),
               "Blignaut 2014, model 6"),
    Polynomial("Blignaut & Wium 2013", ("1", "x", "x3", "y2", "xy"), ("1", "x", "x2", "y", "y2", "xy", "x2y"),
               "Blignaut 2014, model 7"),
    Polynomial("Blignaut 2013", ("1", "x", "x2", "x3", "y", "xy", "x2y", "x3y"), ("1", "x", "x2", "y", "y2", "xy", "x2y"),
               "third order; Blignaut 2014, model 8"),
    # on the whole ellipse (decision 254)
    _both("ellipse", "1 x y s c", "centre + stretch"),
    _both("ellipse 7-term", "1 x y s c x2 y2", "centre + stretch"),
    _both("ellipse + size", "1 x y s c r", "centre + stretch + size"),
    _both("ellipse + size 7-term", "1 x y s c r x2 y2", "centre + stretch + size"),
]}
MAIN = "6-term"
THIRD_ORDER = _both("third order", "1 x y x2 xy y2 x3 x2y xy2 y3", "full third order; only with several boards (#31)")
BASE: dict[str, Polynomial] = {**POLYNOMIALS, THIRD_ORDER.name: THIRD_ORDER}  # what #31 adds distance to
DEPTH_TERMS = ("w", "wx", "wy")  # (1/d)·[1, x, y]: Narcizo & Hansen 2015's 1/depth correction as one regression


def with_depth(p: Polynomial) -> Polynomial:
    """p plus (1/d)·[1, x, y] on both outputs (decision 261)."""
    return Polynomial(f"{p.name} + depth", p.x_terms + DEPTH_TERMS, p.y_terms + DEPTH_TERMS, p.source)


def with_board_offsets(p: Polynomial, boards: Sequence[float]) -> Polynomial:
    """p with its constant replaced by one constant per board: a diagnostic for how far the eye moved in
    the image between boards (decision 263, F31)."""
    offsets = tuple(f"board={b:g}" for b in boards)

    def swap(terms: tuple[str, ...]) -> tuple[str, ...]:
        return offsets + tuple(t for t in terms if t != "1")
    return Polynomial(f"{p.name} + board offsets", swap(p.x_terms), swap(p.y_terms), p.source)


def _solve(terms: tuple[str, ...], fs: Sequence[Features], y: np.ndarray) -> np.ndarray:
    A = _design(terms, stack(fs))
    scale = np.linalg.norm(A, axis=0)  # each column to unit length, so x³ in pixels doesn't swamp the fit
    scale[scale == 0] = 1.0
    coef, *_ = np.linalg.lstsq(A / scale, y, rcond=None)
    return coef / scale


@dataclass(frozen=True)
class Mapping:
    polynomial: Polynomial
    coef_h: np.ndarray
    coef_v: np.ndarray

    def predict(self, fs: Sequence[Features]) -> np.ndarray:
        """(N, 2) angles in degrees: horizontal (+ right), vertical (+ below)."""
        return self.predict_stacked(stack(fs))

    def predict_stacked(self, st: Stacked) -> np.ndarray:
        p = self.polynomial
        return np.column_stack([_design(p.x_terms, st) @ self.coef_h, _design(p.y_terms, st) @ self.coef_v])


def fit(p: Polynomial, fs: Sequence[Features], angles_deg: np.ndarray) -> Mapping:
    """Least squares on the fitting points; refused with fewer points than terms (PRD 08)."""
    a = np.asarray(angles_deg, float).reshape(-1, 2)
    if len(fs) < p.n_terms:
        raise ValueError(f"{p.name}: {len(fs)} targets is fewer than its {p.n_terms} terms")
    return Mapping(p, _solve(p.x_terms, fs, a[:, 0]), _solve(p.y_terms, fs, a[:, 1]))


def angles_of(points: np.ndarray) -> np.ndarray:
    """Points in the scene frame (mm) -> (N, 2) angles from the scene camera, degrees."""
    p = np.atleast_2d(np.asarray(points, float))
    return np.degrees(np.column_stack([np.arctan2(p[:, 0], p[:, 2]), np.arctan2(p[:, 1], p[:, 2])]))


def direction_of(angles_deg: np.ndarray) -> np.ndarray:
    """(N, 2) angles -> unit directions in the scene frame."""
    a = np.radians(np.atleast_2d(np.asarray(angles_deg, float)))
    d = np.column_stack([np.tan(a[:, 0]), np.tan(a[:, 1]), np.ones(len(a))])
    return d / np.linalg.norm(d, axis=1, keepdims=True)


def angle_between(a_deg: np.ndarray, b_deg: np.ndarray) -> np.ndarray:
    """The angle (degrees) between two sets of directions given as angles: the error."""
    cos = np.sum(direction_of(a_deg) * direction_of(b_deg), axis=1)
    return np.degrees(np.arccos(np.clip(cos, -1.0, 1.0)))
