# 0001 — Build pye3d from source on Python 3.13 (arm64)

**Status:** accepted, 2026-11-12

## Context
pye3d 0.3.2 only ships ready-made installs for Intel Macs up to Python 3.11. The workspace is Python 3.13 on Apple Silicon (arm64), so pye3d has to be compiled. Its C++ part needs the Eigen library, version 3.x: Homebrew's current `eigen` is 5.0.1 and is rejected by pye3d's build ("requested version 3.3").

## Decision
Build pye3d from source against Homebrew's `eigen@3` (3.4.1, installed alongside `eigen`, not linked):

```sh
brew install eigen@3
export CMAKE_ARGS="-DEigen3_DIR=$(brew --prefix eigen@3)/share/eigen3/cmake"
```

The root `pyproject.toml` sets this for `uv sync` (`[tool.uv.extra-build-variables]`).
pye3d also imports `cv2` without declaring it, so `opencv-python` is a dependency of `core`,
**pinned below 5**: OpenCV 5.0 rejects the flat array pye3d's Kalman filter passes to `KalmanFilter.correct` (found 2026-11-13).

## Consequences
- Verified: pye3d 0.3.2 builds and runs a detection on Python 3.13 arm64; a clean `uv sync --no-cache` rebuilds it in ~12 s (2026-11-13).
- A fresh machine needs `brew install eigen@3` before `uv sync`.
- Rejected: Python 3.11 under Rosetta (slower, and everything else would have to run as Intel too).
