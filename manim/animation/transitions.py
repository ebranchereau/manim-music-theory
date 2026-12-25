"""Entrances, exits and transitions that work with ordinary Manim scenes."""

from __future__ import annotations

__all__ = ["SweepIn", "SweepOut", "ChangeCaption", "TraceLines", "TransferAlongArcs"]

from typing import TYPE_CHECKING, Any

from ..constants import DOWN, LEFT, UP
from .composition import LaggedStart, Succession
from .creation import Create, Uncreate, Write
from .fading import FadeIn, FadeOut
from .transform import ReplacementTransform

if TYPE_CHECKING:
    from collections.abc import Iterable

    from ..mobject.mobject import Mobject
    from ..mobject.types.vectorized_mobject import VMobject


class SweepIn(FadeIn):
    """Bring an object onstage along a curved path, growing to its final size.

    Pass the same options as :class:`~.FadeIn`, including ``shift``, ``scale``
    and ``path_arc``. The object's current position is its destination.
    """

    def __init__(self, *mobjects: Mobject, **kwargs: Any) -> None:
        if "target_position" not in kwargs:
            kwargs.setdefault("shift", 2.2 * UP + 0.6 * LEFT)
        kwargs.setdefault("scale", 0.63)
        kwargs.setdefault("path_arc", -0.46)
        kwargs.setdefault("run_time", 1.35)
        super().__init__(*mobjects, **kwargs)


class SweepOut(FadeOut):
    """Shrink and fade along a curved exit path, then remove the object."""

    def __init__(self, *mobjects: Mobject, **kwargs: Any) -> None:
        if "target_position" not in kwargs:
            kwargs.setdefault("shift", 1.4 * DOWN + LEFT)
        kwargs.setdefault("scale", 0.68)
        kwargs.setdefault("path_arc", 0.35)
        kwargs.setdefault("run_time", 1.1)
        super().__init__(*mobjects, **kwargs)


class ChangeCaption(Succession):
    """Lift one caption clear before writing the next at its chosen position."""

    def __init__(self, old: VMobject, new: VMobject, **kwargs: Any) -> None:
        super().__init__(
            FadeOut(old, shift=0.16 * UP, run_time=0.32),
            Write(new, stroke_width=1.1, run_time=0.68),
            **kwargs,
        )


class TraceLines(LaggedStart):
    """Draw a sequence of vector paths in order, or erase them in reverse."""

    def __init__(
        self,
        lines: Iterable[VMobject],
        *,
        erase: bool = False,
        lag_ratio: float = 0.1,
        **kwargs: Any,
    ) -> None:
        draw = Uncreate if erase else Create
        order = reversed(list(lines)) if erase else lines
        super().__init__(*(draw(line) for line in order), lag_ratio=lag_ratio, **kwargs)


class TransferAlongArcs(LaggedStart):
    """Move objects into a new diagram with one curved path per pair.

    Each argument is a ``(source, target, angle)`` tuple. The angle is in
    radians. Use zero for a straight path. The targets replace the sources.
    """

    def __init__(
        self,
        *paths: tuple[Mobject, Mobject, float],
        lag_ratio: float = 0.1,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            *(ReplacementTransform(a, b, path_arc=angle) for a, b, angle in paths),
            lag_ratio=lag_ratio,
            **kwargs,
        )
