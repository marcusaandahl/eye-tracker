"""What the subject is asked to look at, in order (PRD 02, DECISIONS 44, 85, 86).

Targets: a 3×3 grid per distance. Grid positions 0–8 run row by row from the
subject's top-left (4 = centre). Tag ID = distance number × 9 + grid position,
with distance numbers 0.5 m -> 0, 1 m -> 1, 2 m -> 2, 3 m -> 3.
"""

from __future__ import annotations

from dataclasses import dataclass

DISTANCES_M: tuple[float, ...] = (0.5, 1.0, 2.0, 3.0)
CALIBRATION_DISTANCE_M = 1.0
CALIBRATION_GRID_POS = 4  # centre of the 1 m board -> tag 13
HOLD_S = 3.0  # DECISIONS 142 (was 5 s, DECISIONS 110; 2 s before that)
WARM_UP_S = 10.0
POSITION_NAMES: list[str] = [
    "top left", "top middle", "top right",
    "middle left", "centre", "middle right",
    "bottom left", "bottom middle", "bottom right",
]


def tag_id(distance_m: float, grid_pos: int) -> int:
    return DISTANCES_M.index(distance_m) * 9 + grid_pos


@dataclass(frozen=True)
class Target:
    distance_m: float
    grid_pos: int

    @property
    def tag_id(self) -> int:
        return tag_id(self.distance_m, self.grid_pos)

    @property
    def name(self) -> str:
        return POSITION_NAMES[self.grid_pos]


@dataclass(frozen=True)
class Step:
    text: str  # spoken and shown
    target: Target | None  # None = warm-up or board change
    duration_s: float
    is_calibration: bool = False
    board_change_m: float | None = None  # get up and set up this board; nothing is recorded

    @property
    def expected_tags(self) -> set[int]:
        """Tags that count as "seen" for Space: the target's own tag, any tag of the
        new board for a board change, nothing for a warm-up."""
        if self.target is not None:
            return {self.target.tag_id}
        if self.board_change_m is not None:
            return set(board_tags(self.board_change_m))
        return set()


RECORDING_DISTANCE_ORDER_M: tuple[float, ...] = (1.0, 0.5, 2.0, 3.0)  # DECISIONS 44
GRID_HALF_ANGLE_DEG: dict[float, float] = {0.5: 15.0, 1.0: 15.0, 2.0: 15.0, 3.0: 10.0}  # DECISIONS 28


def recording_order() -> list[tuple[Target, bool]]:
    """Every target of a full recording, in order, with whether it is the calibration
    target: the centre of the 1 m board first, then the 1 m, 0.5 m, 2 m and 3 m grids
    (DECISIONS 44). The spoken steps for a full recording come with #6."""
    order = [(Target(CALIBRATION_DISTANCE_M, CALIBRATION_GRID_POS), True)]
    for d in RECORDING_DISTANCE_ORDER_M:
        order += [(Target(d, pos), False) for pos in range(9)]
    return order


SOLO_DISTANCES_M: tuple[float, ...] = (1.0, 2.0, 3.0)  # DECISIONS 139 (no 0.5 m), 147


def board_tags(distance_m: float) -> list[int]:
    return [tag_id(distance_m, pos) for pos in range(9)]


def _warm_up(board: str) -> Step:
    return Step(f"Warm up. Press space, then look slowly at each corner of {board}, one after another, "
                "until you hear the tick.", None, WARM_UP_S)


def _grid(distance_m: float) -> list[Step]:
    return [Step(f"Look at the dot on the {t.name} target, then press space and keep looking until the tick.",
                 t, HOLD_S) for t in (Target(distance_m, pos) for pos in range(9))]


def solo_protocol(distances_m: tuple[float, ...] = SOLO_DISTANCES_M) -> list[Step]:
    """A solo run (no helper, DECISIONS 138): warm-up, the calibration target and the
    1 m grid; then for each further board: get up and set it up, sit back in the chin
    rest, a fresh warm-up (the eye has moved a little, DECISIONS 147) and its grid.
    Kappa is measured once, at 1 m (DECISIONS 148)."""
    if distances_m[0] != CALIBRATION_DISTANCE_M:
        raise ValueError("a solo run starts at the 1 m board, where the calibration target is")
    steps = solo_1m_protocol()
    for d in distances_m[1:]:
        steps += [Step(f"Get up and set up the {d:g} m board. Sit back in the chin rest, then press space.",
                       None, 0.0, board_change_m=d),
                  _warm_up(f"the {d:g} m board"), *_grid(d)]
    return steps


def solo_1m_protocol() -> list[Step]:
    """Warm-up, the calibration target, then the 9 targets of the 1 m board (DECISIONS 47, 86)."""
    warm_up = _warm_up("the board")
    calibration = Target(CALIBRATION_DISTANCE_M, CALIBRATION_GRID_POS)
    steps = [
        warm_up,
        Step(
            f"Calibration target. Look at the dot in the {calibration.name} of the board, then press space "
            "and keep looking until the tick.",
            calibration,
            HOLD_S,
            is_calibration=True,
        ),
    ]
    return steps + _grid(1.0)
