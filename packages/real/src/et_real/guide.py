"""The step machine behind a guided recording (DECISIONS 86).

It has no camera, keyboard or speaker of its own: the recording script feeds
it key presses, the clock and whether the expected tag is visible, and it
answers with events to carry out ("say" text, "tick" sound, "done"). It keeps
the list of recorded segments: which target, from when to when.
"""

from __future__ import annotations

from dataclasses import dataclass

from et_real.protocol import Step

Event = tuple[str, str | None]
NOT_SEEN = "The scene camera can not see that target's tag. Check the board is in view."


@dataclass(frozen=True)
class Segment:
    step: int
    tag_id: int | None  # None = warm-up
    grid_pos: int | None
    distance_m: float | None
    is_calibration: bool
    start: float  # computer clock, s (same clock as the frame timestamps)
    end: float


class Guide:
    def __init__(self, steps: list[Step]):
        self.steps = steps
        self.index = 0
        self.segments: list[Segment] = []
        self._hold_start: float | None = None

    @property
    def done(self) -> bool:
        return self.index >= len(self.steps)

    @property
    def current(self) -> Step:
        return self.steps[self.index]

    @property
    def holding(self) -> bool:
        return self._hold_start is not None

    def start(self) -> list[Event]:
        return [("say", self.current.text)]

    def on_space(self, now: float, tag_seen: bool) -> list[Event]:
        """Start holding the current step, unless its target's tag isn't visible
        (then warn and stay on it). The warm-up has no tag to check."""
        if self.done or self.holding:
            return []
        if self.current.target is not None and not tag_seen:
            return [("say", NOT_SEEN + " " + self.current.text)]
        self._hold_start = now
        return []

    def on_enter(self) -> list[Event]:
        return [] if self.done else [("say", self.current.text)]

    def tick(self, now: float) -> list[Event]:
        start = self._hold_start
        if start is None or now - start < self.current.duration_s:
            return []
        step, t = self.current, self.current.target
        self.segments.append(Segment(
            step=self.index,
            tag_id=t.tag_id if t else None,
            grid_pos=t.grid_pos if t else None,
            distance_m=t.distance_m if t else None,
            is_calibration=step.is_calibration,
            start=start,
            end=start + step.duration_s,
        ))
        self._hold_start = None
        self.index += 1
        events: list[Event] = [("tick", None)]
        events.append(("done", None) if self.done else ("say", self.current.text))
        return events
