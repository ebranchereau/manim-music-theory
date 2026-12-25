"""Vector annotations whose geometry follows the strings of a live fretboard."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import numpy as np
from scipy.spatial import ConvexHull

from manim.constants import TAU, UP
from manim.mobject.geometry.line import Arrow
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup, VMobject
from manim.utils.color import ParsableManimColor

from .guitar import Fretboard
from .harmony import Interval
from .palette import BLUE, BRASS
from .theory import STANDARD_TUNING, GuitarNote


def _visible(board: Fretboard, note: GuitarNote) -> bool:
    # Do not draw annotations on a cell before its centre enters the viewport.
    return (
        board._left == 0
        if note.fret == 0
        else board._left < note.fret - 0.5 < board._right
    )


class FretOutline(VMobject):
    """Enclose positions in a rounded or straight-sided hull, or separate rings.

    Padding is in string spacings beyond each dot. Use as a separate scene
    object alongside the board. Set follow=False for a freely movable snapshot.
    """

    def __init__(
        self,
        board: Fretboard,
        notes: Iterable[GuitarNote],
        *,
        style: str = "smooth",
        padding: float = 0.14,
        color: ParsableManimColor = BLUE,
        stroke_width: float = 3,
        fill_opacity: float = 0,
        follow: bool = True,
        **kwargs: Any,
    ) -> None:
        self.notes = tuple(dict.fromkeys(notes))
        if not self.notes or not all(isinstance(n, GuitarNote) for n in self.notes):
            raise ValueError("An outline needs one or more GuitarNote positions")
        if style not in ("smooth", "polygon", "rings"):
            raise ValueError("Choose smooth, polygon or rings")
        if not np.isfinite(padding) or padding < 0:
            raise ValueError("Padding must be finite and nonnegative")
        super().__init__(
            color=color, stroke_width=stroke_width, fill_opacity=fill_opacity, **kwargs
        )
        angles = np.arange(48) * TAU / 48
        unit = np.column_stack((np.cos(angles), np.sin(angles), np.zeros_like(angles)))
        if style == "polygon":
            unit = np.array([[x, y, 0] for x in (-1, 1) for y in (-1, 1)])

        def project(path):
            spacing = np.linalg.norm(board.string_step())
            circles = [
                board._point(n)
                + spacing * (0.46 * board._marker_scale(n.fret) + padding) * unit
                for n in path.notes
                if _visible(board, n)
            ]
            if not circles:
                path.clear_points()
                return
            if style == "rings":
                path.clear_points()
                for ring in circles:
                    closed = np.vstack((ring, ring[0]))
                    path.add_subpath(VMobject().set_points_as_corners(closed).points)
            else:
                points = np.vstack(circles)
                indices = ConvexHull(points[:, :2]).vertices
                path.set_points_as_corners(points[np.r_[indices, indices[0]]])

        project(self)
        if follow:
            self.add_updater(project)


class FretInterval(VGroup):
    """An arrow between positions with an optional, independently styled label.

    Pass a GuitarNote destination or an ascending interval on the same string.
    Specify end_string to find that pitch on another string. Buffers are in
    string spacings, and direction places the label relative to the arrow.
    """

    def __init__(
        self,
        board: Fretboard,
        start: GuitarNote,
        end: GuitarNote | Interval | str | int,
        *,
        end_string: int | None = None,
        label: str | None = None,
        show_semitones: bool = False,
        direction=UP,
        label_buff: float = 0.24,
        buff: float = 0.55,
        color: ParsableManimColor = BRASS,
        font_size: float = 26,
        arrow_config: dict | None = None,
        label_config: dict | None = None,
        follow: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        if not isinstance(start, GuitarNote):
            raise TypeError("Start must be a GuitarNote")
        if not np.isfinite([buff, label_buff]).all() or min(buff, label_buff) < 0:
            raise ValueError("Buffers must be finite and nonnegative")
        if isinstance(end, GuitarNote):
            if end_string is not None:
                raise ValueError("Use end_string only with an interval")
            distance = abs(end.midi - start.midi)
            name = str(Interval(distance).name) if distance <= 12 else ""
        else:
            interval = end if isinstance(end, Interval) else Interval(end)
            distance, name = interval.semitones, str(interval.name)
            string = start.string if end_string is None else end_string
            if type(string) is not int or not 1 <= string <= len(STANDARD_TUNING):
                raise ValueError("Invalid end_string")
            end = GuitarNote(
                string, start.midi + distance - start.tuning[string - 1], start.tuning
            )
        if start == end:
            raise ValueError("Choose two distinct positions")
        self.start_note, self.end_note = start, end
        self.semitones = distance
        if label is None:
            label = name
            show_semitones = show_semitones or not name
        if show_semitones:
            units = "semitone" if distance == 1 else "semitones"
            label = (label + "  ·  " if label else "") + f"{distance} {units}"
        arrow_style = {
            "color": color,
            "stroke_width": 3,
            "tip_length": 0.16,
            **(arrow_config or {}),
        }
        text_style = {"color": color, "font_size": font_size, **(label_config or {})}
        self.label = Text(label, **text_style) if label else None

        def make_arrow(a, b, spacing):
            gap = min(buff * spacing, 0.36 * np.linalg.norm(b - a))
            return Arrow(a, b, **{"buff": gap, **arrow_style})

        self.arrow = make_arrow(
            board._point(start), board._point(end), np.linalg.norm(board.string_step())
        )

        def project(group):
            if not all(_visible(board, n) for n in (start, end)):
                group.submobjects = []
                return
            if not len(group):
                group.add(group.arrow)
                if group.label is not None:
                    group.add(group.label)
            a, b = board._point(start), board._point(end)
            spacing = np.linalg.norm(board.string_step())
            geometry = (*a, *b, spacing)
            if geometry != getattr(group, "_last_geometry", None):
                group.arrow.match_points(make_arrow(a, b, spacing))
                group._last_geometry = geometry
            if group.label is not None:
                group.label.next_to(
                    group.arrow,
                    direction,
                    buff=label_buff * spacing,
                )

        project(self)
        if follow:
            self.add_updater(project)


class HarmonicNodes(VGroup):
    """Touch points along a string. Project physical distances onto a live neck."""

    def __init__(
        self,
        board: Fretboard,
        string: int,
        harmonic: int,
        *,
        fret: int = 0,
        radius: float = 0.36,
        color: ParsableManimColor = BRASS,
        stroke_width: float = 3,
        fill_opacity: float = 0.24,
        follow: bool = True,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.note = board.note(string, fret)
        if type(harmonic) is not int or harmonic < 2:
            raise ValueError("Choose the second harmonic or higher")
        if not np.isfinite(radius) or radius <= 0 or not 0 <= fill_opacity <= 1:
            raise ValueError("Use a positive radius and an opacity between 0 and 1")
        self.harmonic = harmonic
        # Fret f leaves 2**(-f/12) of the open length vibrating. Each
        # successive node leaves a fraction (1-i/n) of the remaining length.
        self.fret_positions = tuple(
            fret - 12 * np.log2(1 - i / harmonic) for i in range(1, harmonic)
        )
        self.add(
            *(
                VMobject(
                    stroke_color=color,
                    stroke_width=stroke_width,
                    fill_color=color,
                    fill_opacity=fill_opacity,
                )
                for _ in self.fret_positions
            )
        )
        angles = np.linspace(0, TAU, 65)
        circle = np.column_stack(
            (np.cos(angles), np.sin(angles), np.zeros_like(angles))
        )

        def project(group):
            line = board.strings[string - 1]
            offsets = radius * np.linalg.norm(board.string_step()) * circle
            for mark, f in zip(group, group.fret_positions, strict=True):
                if board._left <= f <= board._right:
                    point = line.get_start() + board._fraction(f) * line.get_vector()
                    mark.set_points_as_corners(point + offsets)
                else:
                    mark.clear_points()

        project(self)
        if follow:
            self.add_updater(project)
