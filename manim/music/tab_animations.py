"""Drawing and following engraved tablature."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..animation.animation import Animation
from ..animation.composition import AnimationGroup, LaggedStart, Succession
from ..animation.creation import Write
from ..animation.fading import FadeIn, FadeOut
from ..animation.growing import GrowFromPoint
from ..animation.transitions import TraceLines
from ..constants import UP
from ..mobject.types.vectorized_mobject import VGroup
from ..utils.rate_functions import linear

if TYPE_CHECKING:
    from ..mobject.geometry.line import Line
    from .tab import TabSystem


def _header_and_bars(tab: TabSystem) -> VGroup:
    return VGroup(
        *(
            part
            for part in tab
            if part not in (tab.lines, tab.rhythm, tab.masks, tab.numbers)
        )
    )


class DrawTab(Succession):
    """Trace the strings, then reveal headers, masked fret numbers and rhythm."""

    def __init__(self, tab: TabSystem, **kwargs: Any) -> None:
        if hasattr(tab, "row_starts"):
            super().__init__(*(DrawTab(row) for row in tab), **kwargs)
            return
        marks = [
            Write(_header_and_bars(tab), stroke_width=1.2, run_time=0.72),
        ]
        if len(tab.rhythm):
            marks.append(
                LaggedStart(
                    *(GrowFromPoint(mark, mark.get_top()) for mark in tab.rhythm),
                    lag_ratio=0.13,
                    run_time=1.16,
                )
            )
        if len(tab.numbers):
            marks.append(
                LaggedStart(
                    *(
                        FadeIn(mask, digit, scale=0.6)
                        for mask, digit in zip(tab.masks, tab.numbers, strict=True)
                    ),
                    lag_ratio=0.19,
                    run_time=1.16,
                )
            )
        super().__init__(
            TraceLines(tab.lines, lag_ratio=0.08, run_time=0.75),
            AnimationGroup(*marks),
            **kwargs,
        )


class EraseTab(Succession):
    """Clear the notation before retracting the strings."""

    def __init__(self, tab: TabSystem, **kwargs: Any) -> None:
        if hasattr(tab, "row_starts"):
            super().__init__(*(EraseTab(row) for row in reversed(tab)), **kwargs)
            return
        super().__init__(
            FadeOut(
                _header_and_bars(tab),
                tab.rhythm,
                tab.masks,
                tab.numbers,
                shift=UP * 0.3,
                run_time=0.48,
            ),
            TraceLines(tab.lines, erase=True, run_time=0.78),
            **kwargs,
        )


class MoveTabCursor(Animation):
    """Move a cursor returned by ``tab.get_cursor()`` between two eighth-note offsets."""

    def __init__(
        self, cursor: Line, tab: TabSystem, start: float, end: float, **kwargs: Any
    ) -> None:
        self.tab = tab
        self.start = start
        self.end = end
        kwargs.setdefault("rate_func", linear)
        super().__init__(cursor, **kwargs)

    def interpolate_mobject(self, alpha: float) -> None:
        t = self.get_sub_alpha(alpha, 0, 1)
        self.mobject.move_to(
            self.tab.playhead(self.start + t * (self.end - self.start))
        )
