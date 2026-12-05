"""pye3d's model fitted to EllSeg's whole pupil ellipses (issue #46, decisions 343-345; the researcher's idea after
#45, F38).

The model: per board an eyeball centre E and a 3D pupil radius r, per frame a gaze g; the pupil is the circle of
radius r centred at E + R·g (R = pye3d's 10.39 mm) facing along g. Projected through the eye lens it is an ellipse,
fitted to EllSeg's (centre, axes, angle) by least squares: the centres pin E sideways and up/down, the shapes each
frame's gaze, the sizes together with the board's range of gaze the depth. (E, r) from several starting depths
(the fit has local minima), then (E, r) and the picked frames' gazes jointly; then every frame's gaze given (E, r).
Only frames with EllSeg confidence ≥ MIN_CONFIDENCE fit (E, r).
pye3d's own result (free or fixed) is only the starting point. Eye-camera frame, mm; undistorted pixels.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Callable

import numpy as np

from et_core.ellipse import Ellipse
from et_core.pupil_miss import PYE3D_SPHERE_MM

if TYPE_CHECKING:
    from et_core.gaze import TrackedFrame
    from et_core.session import Segment

MIN_CONFIDENCE = 0.95
N_POINTS = 12  # points around each projected pupil circle
MAX_SHARED_FRAMES = 120  # confident frames used to fit (E, r), evenly picked
DEPTH_MM = (15.0, 250.0)
_T = np.linspace(0.0, 2 * np.pi, N_POINTS, endpoint=False)


def _basis(n: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    a = np.cross(n, [0.0, 1.0, 0.0]) if abs(n[1]) < 0.9 else np.cross(n, [1.0, 0.0, 0.0])
    a /= np.linalg.norm(a)
    return a, np.cross(n, a)


def circle_points(E: np.ndarray, g: np.ndarray, r: float, K: np.ndarray) -> np.ndarray:
    """The pupil circle (centre E + R·g, normal g, radius r) projected: N_POINTS image points."""
    g = g / np.linalg.norm(g)
    a, b = _basis(g)
    P = E + PYE3D_SPHERE_MM * g + r * (np.cos(_T)[:, None] * a + np.sin(_T)[:, None] * b)
    q = (K @ P.T).T
    return q[:, :2] / q[:, 2:3]


def projected_ellipse(E: np.ndarray, g: np.ndarray, r: float, K: np.ndarray) -> tuple[float, float, float, float, float]:
    """The exact image of the pupil circle (centre E + R·g, normal g, radius r): (cx, cy, major, minor, angle°), full
    axis lengths, the major axis's angle in [0, 180). From the circle's plane through the camera's homography."""
    g = g / np.linalg.norm(g)
    a, b = _basis(g)
    H = np.asarray(K, float) @ np.column_stack([a, b, E + PYE3D_SPHERE_MM * g])
    Hi = np.linalg.inv(H)
    Q = Hi.T @ np.diag([1.0, 1.0, -r * r]) @ Hi  # the image conic x^T Q x = 0
    M = Q[:2, :2]
    c = np.linalg.solve(M, -Q[:2, 2])
    f = float(Q[2, 2] + Q[:2, 2] @ c)
    w, V = np.linalg.eigh(M / -f)  # (x-c)^T (M/-f) (x-c) = 1
    w = np.maximum(w, 1e-12)
    semi = 1.0 / np.sqrt(w)  # w ascending: the larger semi-axis first
    angle = float(np.degrees(np.arctan2(V[1, 0], V[0, 0])) % 180.0)
    return float(c[0]), float(c[1]), float(2 * semi[0]), float(2 * semi[1]), angle


def ellipse_params_residual(E: np.ndarray, g: np.ndarray, r: float, K: np.ndarray, e: Ellipse) -> np.ndarray:
    """Pixels: centre x, centre y, major and minor axis, and the angle weighted by how flat the ellipse is (so a
    near-round pupil's poorly defined angle counts little)."""
    cx, cy, ma, mi, ang = projected_ellipse(E, g, r, K)
    d = np.radians(((ang - e.angle + 90.0) % 180.0) - 90.0)
    return np.array([cx - e.center[0], cy - e.center[1], ma - e.major, mi - e.minor,
                     (e.major - e.minor) / 2.0 * np.sin(2 * d)])


def ellipse_residual(pts: np.ndarray, e: Ellipse) -> np.ndarray:
    """Approximate pixel distance of each point from the ellipse e."""
    th = np.radians(e.angle)
    d = pts - np.asarray(e.center)
    u = d[:, 0] * np.cos(th) + d[:, 1] * np.sin(th)
    v = -d[:, 0] * np.sin(th) + d[:, 1] * np.cos(th)
    A, B = e.major / 2.0, e.minor / 2.0
    return (np.sqrt((u / A) ** 2 + (v / B) ** 2) - 1.0) * np.sqrt(A * B)


def _lm(f: Callable[[np.ndarray], np.ndarray], x0: np.ndarray, iters: int = 20, h: float = 1e-4,
        clip: Callable[[np.ndarray], np.ndarray] = lambda x: x) -> np.ndarray:
    """Levenberg-Marquardt with a forward-difference Jacobian."""
    x, lam = np.asarray(x0, float).copy(), 1e-3
    r = f(x)
    cost = float(r @ r)
    for _ in range(iters):
        J = np.stack([(f(x + h * np.eye(len(x))[i]) - r) / h for i in range(len(x))], axis=1)
        A = J.T @ J
        step = np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-12), -J.T @ r)
        trial = clip(x + step)
        rt = f(trial)
        ct = float(rt @ rt)
        if ct < cost:
            x, r, cost, lam = trial, rt, ct, lam / 3
            if np.linalg.norm(step) < 1e-7:
                break
        else:
            lam *= 4
    return x


def fit_gaze(E: np.ndarray, r: float, g0: np.ndarray, e: Ellipse, K: np.ndarray) -> np.ndarray:
    """One frame's gaze, given the eyeball and pupil radius, started from g0."""
    g0 = g0 / np.linalg.norm(g0)
    a, b = _basis(g0)

    def g_of(p: np.ndarray) -> np.ndarray:
        g = g0 + p[0] * a + p[1] * b
        return g / np.linalg.norm(g)
    p = _lm(lambda p: ellipse_params_residual(E, g_of(p), r, K, e), np.zeros(2))
    return g_of(p)


def fit_shared(gazes: list[np.ndarray], ellipses: list[Ellipse], K: np.ndarray, E0: np.ndarray, r0: float
               ) -> tuple[np.ndarray, float]:
    """The eyeball and pupil radius, given each frame's gaze. The radius is fitted as its logarithm (always positive,
    no hard floor to get stuck on); only the depth is kept within DEPTH_MM."""
    def f(x: np.ndarray) -> np.ndarray:
        return np.concatenate([ellipse_params_residual(x[:3], g, float(np.exp(x[3])), K, e)
                               for g, e in zip(gazes, ellipses)])

    def clip(x: np.ndarray) -> np.ndarray:
        x = x.copy()
        x[2] = np.clip(x[2], *DEPTH_MM)
        return x
    x = _lm(f, np.array([*E0, np.log(max(r0, 1e-3))]), iters=40, clip=clip)
    return x[:3], float(np.exp(x[3]))


def fit_joint(gazes: list[np.ndarray], ellipses: list[Ellipse], K: np.ndarray, E0: np.ndarray, r0: float,
              iters: int = 60, h: float = 1e-5) -> tuple[np.ndarray, float, list[np.ndarray]]:
    """The eyeball, the pupil radius and every frame's gaze at once (Levenberg-Marquardt). A gaze only touches its own
    frame's 5 residuals, so the Jacobian is filled block by block."""
    n = len(gazes)
    base = [g / np.linalg.norm(g) for g in gazes]
    bases = [_basis(g) for g in base]

    def gaze(i: int, p: np.ndarray) -> np.ndarray:
        g = base[i] + p[0] * bases[i][0] + p[1] * bases[i][1]
        return g / np.linalg.norm(g)

    def frame_res(i: int, E: np.ndarray, logr: float, p: np.ndarray) -> np.ndarray:
        return ellipse_params_residual(E, gaze(i, p), float(np.exp(logr)), K, ellipses[i])

    x = np.concatenate([np.asarray(E0, float), [np.log(max(r0, 1e-3))], np.zeros(2 * n)])

    def all_res(x: np.ndarray) -> np.ndarray:
        return np.concatenate([frame_res(i, x[:3], x[3], x[4 + 2 * i:6 + 2 * i]) for i in range(n)])
    r = all_res(x)
    cost, lam = float(r @ r), 1e-3
    for _ in range(iters):
        J = np.zeros((5 * n, 4 + 2 * n))
        for k in range(4):  # the shared numbers touch every frame
            dx = np.zeros_like(x)
            dx[k] = h
            J[:, k] = (all_res(x + dx) - r) / h
        for i in range(n):  # each gaze its own frame
            for k in range(2):
                p = x[4 + 2 * i:6 + 2 * i].copy()
                p[k] += h
                J[5 * i:5 * i + 5, 4 + 2 * i + k] = (frame_res(i, x[:3], x[3], p) - r[5 * i:5 * i + 5]) / h
        A = J.T @ J
        step = np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-12), -J.T @ r)
        trial = x + step
        trial[2] = np.clip(trial[2], *DEPTH_MM)
        rt = all_res(trial)
        ct = float(rt @ rt)
        if ct < cost:
            x, r, cost, lam = trial, rt, ct, lam / 3
            if np.linalg.norm(step) < 1e-8:
                break
        else:
            lam *= 4
    return x[:3], float(np.exp(x[3])), [gaze(i, x[4 + 2 * i:6 + 2 * i]) for i in range(n)]


START_DEPTHS_MM = (30.0, 50.0, 75.0, 100.0, 150.0)  # several starts: the fit has local minima (pupil shrinking)


def fit_shared_multistart(gazes: list[np.ndarray], ellipses: list[Ellipse], K: np.ndarray, E0: np.ndarray
                          ) -> tuple[np.ndarray, float, float]:
    """fit_shared from pye3d's eyeball and from START_DEPTHS_MM along the camera's line through it; the best fit
    (lowest cost) wins. Returns (eyeball, radius, cost)."""
    u = np.asarray(E0, float) / np.linalg.norm(E0)
    best = (np.asarray(E0, float), 1.0, np.inf)
    for start in [np.asarray(E0, float), *[u * d for d in START_DEPTHS_MM]]:
        E, r = fit_shared(gazes, ellipses, K, start, radius_from_size(start, gazes, ellipses, K))
        c = float(np.sum(np.concatenate([ellipse_params_residual(E, g, r, K, e)
                                         for g, e in zip(gazes, ellipses)]) ** 2))
        if c < best[2] and r > 0.3:  # a collapsed pupil is not a fit
            best = (E, r, c)
    return best


def radius_from_size(E: np.ndarray, gazes: list[np.ndarray], ellipses: list[Ellipse], K: np.ndarray) -> float:
    """The 3D pupil radius the ellipses' size implies at the eyeball E (a starting point for the fit)."""
    return float(np.median([(e.major / 2) * (E + PYE3D_SPHERE_MM * g / np.linalg.norm(g))[2] / K[0, 0]
                            for e, g in zip(ellipses, gazes)]))


def _boards(segments: list[Segment]) -> list[float]:
    """Start times of each board's period (its warm-up)."""
    return sorted(g.start for g in segments if g.tag_id is None)


def fit_frame_exact(E0: np.ndarray, g0: np.ndarray, r: float, K: np.ndarray, e: Ellipse) -> tuple[np.ndarray, np.ndarray, float]:
    """Decision 347 (p): this frame's eyeball and gaze (5 numbers) solved so its pupil circle of radius r projects
    exactly onto the ellipse e (5 numbers); returns (eyeball, gaze, leftover RMS px)."""
    g0 = g0 / np.linalg.norm(g0)
    a, b = _basis(g0)

    def unpack(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        g = g0 + x[3] * a + x[4] * b
        return x[:3], g / np.linalg.norm(g)

    def f(x: np.ndarray) -> np.ndarray:
        E, g = unpack(x)
        return ellipse_params_residual(E, g, r, K, e)
    x = _lm(f, np.array([*E0, 0.0, 0.0]), iters=40, h=1e-6)
    E, g = unpack(x)
    return E, g, float(np.sqrt(np.mean(f(x) ** 2)))


FOLLOW_PX_PER_MM = 10.0  # decision 349: how much an eyeball move costs against the ellipse match (set in simulation)


def fit_frame_follow(E_prev: np.ndarray, g0: np.ndarray, r: float, K: np.ndarray, e: Ellipse, weight: float
                     ) -> tuple[np.ndarray, np.ndarray, float]:
    """Decision 349: this frame's eyeball and gaze, matching its ellipse while paying `weight` px per mm the eyeball
    moves from the previous frame's: the eyeball follows the head slowly. Returns (eyeball, gaze, ellipse RMS px)."""
    g0 = g0 / np.linalg.norm(g0)
    a, b = _basis(g0)

    def unpack(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        g = g0 + x[3] * a + x[4] * b
        return x[:3], g / np.linalg.norm(g)

    def f(x: np.ndarray) -> np.ndarray:
        E, g = unpack(x)
        return np.concatenate([ellipse_params_residual(E, g, r, K, e), weight * (E - E_prev)])
    x = _lm(f, np.array([*E_prev, 0.0, 0.0]), iters=30, h=1e-6)
    E, g = unpack(x)
    return E, g, float(np.sqrt(np.mean(ellipse_params_residual(E, g, r, K, e) ** 2)))


def fit_ellipses(frames: list[TrackedFrame], segments: list[Segment], K: np.ndarray,
                 min_confidence: float = MIN_CONFIDENCE, scope: str = "board", per_frame: bool = False,
                 follow: float | None = None) -> list[TrackedFrame]:
    """Every kept frame's eyeball and gaze replaced by the fit; pye3d's own kept for the video. scope "board": one
    eyeball per board; "session": one for the whole session (decision 347 a). per_frame: then each frame solved
    exactly with the fitted pupil size, its eyeball free (decision 347 p)."""
    starts = (_boards(segments) or [-np.inf]) if scope == "board" else [-np.inf]
    out = list(frames)
    kept = [(i, f) for i, f in enumerate(frames) if f.eye is not None]
    for k, start in enumerate(starts):
        end = starts[k + 1] if k + 1 < len(starts) else np.inf
        board = [(i, f) for i, f in kept if (start if k else -np.inf) <= f.t < end]
        if not board:
            continue
        conf = [(i, f) for i, f in board if float(f.eye.ellseg_confidence) >= min_confidence]  # type: ignore[union-attr]
        if len(conf) < 10:
            continue
        pick = [conf[j] for j in np.linspace(0, len(conf) - 1, min(MAX_SHARED_FRAMES, len(conf))).astype(int)]
        E = np.median([np.asarray(f.eye.eye_cam) for _, f in board], axis=0)  # type: ignore[union-attr]
        gazes = {i: np.asarray(f.eye.optical_cam, float) for i, f in board}  # type: ignore[union-attr]
        r = radius_from_size(E, [gazes[i] for i, _ in pick], [f.eye.ellipse for _, f in pick], K)  # type: ignore[union-attr]
        pg, pe = [gazes[i] for i, _ in pick], [f.eye.ellipse for _, f in pick]  # type: ignore[union-attr]
        E, r, _ = fit_shared_multistart(pg, pe, K, E)  # a start for the depth (local minima)
        E, r, fitted = fit_joint(pg, pe, K, E, r)  # then everything together
        for (i, _), g in zip(pick, fitted):
            gazes[i] = g
        prev_E, prev_g = E.copy(), None
        for i, f in board:
            eye = f.eye
            assert eye is not None
            g = fit_gaze(E, r, gazes[i], eye.ellipse, K)
            Ef = E.copy()
            res = float(np.sqrt(np.mean(ellipse_params_residual(E, g, r, K, eye.ellipse) ** 2)))
            if per_frame:  # start from the previous frame (settles the two-way tilt), the session's eyeball first
                Ef, g, res = fit_frame_exact(prev_E, g if prev_g is None else g, r, K, eye.ellipse)
                prev_E, prev_g = Ef, g
            elif follow is not None:  # decision 349: the eyeball follows slowly from the session's
                Ef, g, res = fit_frame_follow(prev_E, g, r, K, eye.ellipse, follow)
                prev_E = Ef
            out[i] = replace(f, eye=replace(eye, eye_cam=Ef, optical_cam=g, pupil_centre_cam=Ef + PYE3D_SPHERE_MM * g,
                                            fit_residual_px=res,
                                            pupil_radius_mm=r, pye3d_eye_cam=np.asarray(eye.eye_cam),
                                            pye3d_optical_cam=np.asarray(eye.optical_cam),
                                            pye3d_pupil_cam=eye.pupil_centre_cam,
                                            pye3d_pupil_radius_mm=eye.pupil_radius_mm))
    return out
