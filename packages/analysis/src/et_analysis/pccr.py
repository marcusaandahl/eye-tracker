"""PCCR: the vector from the LEDs' glint cluster to the pupil centre (issue #36, PRD 08, DECISIONS 163, 297-302).

The glints are reflections on the cornea, so when the eye moves in the image they move with it, and the vector from
them to the pupil hardly changes: the image-only way to cope with the eye moving (decision 289). The cluster's centre
per frame comes from the glint image run's glints.csv (issue #33):

    full square   its centre
    pair          which side of the square it is cannot be told from the pair alone (half a side, ~4 px, ~1-2°), so
                  it is matched to the side of the last full square (within 1 s) it moved least from, both dots
                  within 3 px; ambiguous (two sides about as close) or too far: dropped, never guessed (decision 298);
                  a horizontal pair with no square in the last 1 s is taken as the top row where that is the
                  session's rule (≥ 85 % of its resolvable horizontal pairs; the lower lid hides the bottom row,
                  decision 303)
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np

Point = tuple[float, float]
WITHIN_S = 1.0  # how old the last full square may be
DOT_TOL_PX = 3.0  # each pair dot within this of the shifted side's dot
MAX_MOVE_PX = 6.0  # how far the cluster may have moved since the square
MIN_MARGIN_PX = 2.0  # the best side must beat the other candidate by this much
TOP_RULE = 0.85  # a session's resolvable horizontal pairs this often the top row: unresolved ones default to it
SIDE_PX = 9.0  # the square's vertical side when the session has no full square to measure it (decision 276)


@dataclass(frozen=True)
class GlintRow:
    frame: int
    t: float
    kind: str  # "full", "pair" or "" (none)
    dots: tuple[Point, ...]


def load(images: Path) -> list[GlintRow]:
    rows = []
    with open(Path(images) / "glints.csv", newline="") as f:
        for r in csv.DictReader(f):
            dots = tuple((float(r[f"x{i}"]), float(r[f"y{i}"])) for i in range(4) if r.get(f"x{i}", "") != "")
            rows.append(GlintRow(int(r["frame"]), float(r["t"]), r["kind"], dots))
    return rows


def _square_sides(sq: tuple[Point, ...]) -> list[tuple[str, tuple[Point, Point]]]:
    """The square's four sides, each as (orientation, (dot, dot)) sorted left→right or top→bottom."""
    ps = sorted(sq, key=lambda p: p[1])
    top, bottom = sorted(ps[:2]), sorted(ps[2:])
    left = tuple(sorted([top[0], bottom[0]], key=lambda p: p[1]))
    right = tuple(sorted([top[1], bottom[1]], key=lambda p: p[1]))
    return [("h", (top[0], top[1])), ("h", (bottom[0], bottom[1])), ("v", left), ("v", right)]  # type: ignore[list-item]


def _orientation(pair: tuple[Point, ...]) -> str:
    return "h" if abs(pair[0][0] - pair[1][0]) > abs(pair[0][1] - pair[1][1]) else "v"


def resolve(rows: list[GlintRow]) -> dict[int, Point]:
    """frame -> the cluster's centre, for full squares, resolved pairs and top-row defaults (frames in time order)."""
    return resolve_detailed(rows)[0]


def resolve_detailed(rows: list[GlintRow]) -> tuple[dict[int, Point], set[int]]:
    """The centres, and the frames whose centre is a top-row default (decision 303)."""
    centres, sides = _resolve(rows)
    defaulted: set[int] = set()
    h_sides = [s for s in sides.values() if s in ("top", "bottom")]
    if h_sides and sum(s == "top" for s in h_sides) / len(h_sides) >= TOP_RULE:
        squares = [r.dots for r in rows if r.kind == "full" and len(r.dots) == 4]
        side = float(np.median([np.mean(sorted(p[1] for p in d)[2:]) - np.mean(sorted(p[1] for p in d)[:2])
                                for d in squares])) if squares else SIDE_PX
        last_full = -np.inf
        for r in rows:
            if r.kind == "full":
                last_full = r.t
            elif (r.kind == "pair" and len(r.dots) == 2 and r.frame not in centres and _orientation(r.dots) == "h"
                  and r.t - last_full > WITHIN_S):
                centres[r.frame] = (float(np.mean([p[0] for p in r.dots])),
                                    float(np.mean([p[1] for p in r.dots])) + side / 2)
                defaulted.add(r.frame)
    return centres, defaulted


def _resolve(rows: list[GlintRow]) -> tuple[dict[int, Point], dict[int, str]]:
    out: dict[int, Point] = {}
    sides: dict[int, str] = {}  # frame -> which side a resolved pair was
    last: tuple[float, tuple[Point, ...]] | None = None  # (time, dots) of the last full square
    for r in rows:
        if r.kind == "full" and len(r.dots) == 4:
            last = (r.t, r.dots)
            out[r.frame] = (float(np.mean([p[0] for p in r.dots])), float(np.mean([p[1] for p in r.dots])))
        elif r.kind == "pair" and len(r.dots) == 2 and last is not None and r.t - last[0] <= WITHIN_S:
            o = _orientation(r.dots)
            key = (lambda p: p[0]) if o == "h" else (lambda p: p[1])
            pair = sorted(r.dots, key=key)
            fits = []
            for (orient, side), name in zip(_square_sides(last[1]), ("top", "bottom", "left", "right")):
                if orient != o:
                    continue
                shift = np.mean(pair, axis=0) - np.mean(side, axis=0)
                if all(np.hypot(*(np.asarray(pair[i]) - np.asarray(side[i]) - shift)) <= DOT_TOL_PX for i in (0, 1)):
                    fits.append((float(np.hypot(*shift)), shift, name))
            fits.sort(key=lambda f: float(f[0]))
            if not fits or fits[0][0] > MAX_MOVE_PX or (len(fits) > 1 and fits[1][0] - fits[0][0] < MIN_MARGIN_PX):
                continue
            c = np.mean(last[1], axis=0) + fits[0][1]
            out[r.frame] = (float(c[0]), float(c[1]))
            sides[r.frame] = fits[0][2]
    return out, sides


def shares(rows: list[GlintRow], centres: dict[int, Point]) -> dict[str, float]:
    """Of the frames with a cluster: full squares, resolved pairs, top-row defaults, dropped pairs (decisions 298, 303)."""
    found = [r for r in rows if r.kind in ("full", "pair")]
    if not found:
        return {"full": 0.0, "resolved pair": 0.0, "top-row default": 0.0, "dropped": 0.0}
    n = len(found)
    defaulted = resolve_detailed(rows)[1]
    full = sum(r.kind == "full" for r in found)
    default = sum(r.kind == "pair" and r.frame in centres and r.frame in defaulted for r in found)
    resolved = sum(r.kind == "pair" and r.frame in centres for r in found) - default
    return {"full": full / n, "resolved pair": resolved / n, "top-row default": default / n,
            "dropped": (n - full - resolved - default) / n}
