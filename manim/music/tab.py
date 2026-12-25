"""Measured 4/4 guitar tablature with duration spacing and rhythm stems."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import accumulate, pairwise
from typing import Any

import numpy as np

from manim.constants import DOWN, ITALIC, RIGHT, UP
from manim.mobject.geometry.line import Line
from manim.mobject.geometry.polygram import Rectangle
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup, VMobject
from manim.typing import Point3D
from manim.utils.color import BLACK, WHITE, ParsableManimColor

from .notation import Tablature
from .palette import BLUE
from .theory import GuitarNote


def _four(ink: ParsableManimColor) -> VMobject:
    """A heavy, open music-type four, in local staff coordinates."""
    outline = [
        (0.32, 1),
        (0.08, 1),
        (-0.46, 0.32),
        (-0.46, 0.24),
        (-0.04, 0.24),
        (-0.04, 0.09),
        (-0.15, 0.07),
        (-0.15, 0),
        (0.42, 0),
        (0.42, 0.07),
        (0.30, 0.09),
        (0.30, 0.24),
        (0.45, 0.24),
        (0.45, 0.34),
        (0.30, 0.34),
        (0.30, 0.67),
        (-0.04, 0.52),
        (-0.04, 0.34),
        (-0.31, 0.34),
        (0.32, 1),
    ]
    return VMobject(
        fill_color=ink, fill_opacity=1, stroke_width=0
    ).set_points_as_corners([x * RIGHT + y * UP for x, y in outline])


class _Measured:
    """Shared spacing and cursor geometry for rhythmic staff and tab systems."""

    def _layout(self, durations, bars, length, spacing, header_width):
        # Weight longer notes sublinearly, leaving room before each downbeat.
        indent = self.bar_padding * spacing
        weights = np.sqrt(durations)
        usable = length - header_width - (len(bars) - 1) * indent
        if usable <= 0:
            raise ValueError("System too short for the header and measures")
        unit = usable / weights.sum()
        self._locations = []
        bar_positions = []
        x = 0.0
        for i, (start, stop) in enumerate(pairwise(bars)):
            bar_positions.append(x)
            x += indent + (header_width if i == 0 else 0)
            for column in range(self.onsets.index(start), self.onsets.index(stop)):
                self._locations.append(x / length)
                x += unit * weights[column]
        return bar_positions

    def _fraction(self, column: int) -> float:
        if type(column) is not int or not 0 <= column < self.columns:
            raise ValueError(f"Column must be an integer from 0 to {self.columns - 1}")
        return self._locations[column]

    def get_cursor(
        self,
        eighth: float = 0,
        *,
        color: ParsableManimColor = BLUE,
        stroke_width: float = 3.5,
    ) -> Line:
        """Make a foreground line at the given playback time in eighth notes.

        Position and style the system first. Add the cursor separately to the
        scene and move it with ``cursor.move_to(system.playhead(t))``.
        """
        span = self.lines[0].get_start() - self.lines[-1].get_start()
        center = self.playhead(eighth)
        cursor = Line(
            center + 0.6 * span,
            center - 0.6 * span,
            color=color,
            stroke_width=stroke_width,
        )
        return cursor.set_z_index(max(mob.z_index for mob in self.get_family()) + 1)

    def playhead(self, eighth: float) -> Point3D:
        """Interpolate playback time through the engraved note positions."""
        fraction = np.interp(eighth, self.onsets, [*self._locations, 1.0])
        return (
            self.lines[0].point_from_proportion(fraction)
            + self.lines[-1].point_from_proportion(fraction)
        ) / 2


def _tab_header(show_header, header_spaces):
    minimum = 4.1 if show_header else 0
    if header_spaces is None:
        return minimum
    if not np.isfinite(header_spaces) or header_spaces < minimum:
        raise ValueError("Leave enough header spaces for the tab and meter")
    return header_spaces


class TabSystem(_Measured, Tablature):
    """One line of 4/4 guitar tab. Durations are measured in eighth notes.

    Supply a duration of 1, 2 or 4 per onset. Split a slide or legato pair
    into two onsets. Chord tones share a column. Call :meth:`add_fret` for
    each note. The system can then be moved or scaled as a single VGroup.

    By default the lines and notation are white on a black scene. Set
    ``show_rhythm=False`` to hide stems, flags and beams without changing
    the system's size or the playhead timing. Toggle them later with
    :meth:`set_rhythm_visible`.

    .. code-block:: python

        tab = TabSystem([1, 1, 2, 4], show_rhythm=False)
        tab.add_fret(GuitarNote(3, 5), 0)
    """

    def __init__(
        self,
        durations: tuple[int, ...] | list[int],
        *,
        first_measure: int = 1,
        bar_padding: float = 1.24,
        show_header: bool = True,
        header_spaces: float | None = None,
        show_rhythm: bool = True,
        length: float = 13,
        spacing: float = 0.29,
        ink: ParsableManimColor = WHITE,
        paper: ParsableManimColor = BLACK,
        rule: ParsableManimColor = WHITE,
        **kwargs: Any,
    ) -> None:
        if not np.isfinite(bar_padding) or bar_padding <= 0:
            raise ValueError("Bar padding must be positive and finite")
        self.bar_padding = bar_padding
        bars = self._measure_grid(durations)
        super().__init__(
            len(durations),
            length=length,
            spacing=spacing,
            line_color=rule,
            label_color=ink,
            background=paper,
            **kwargs,
        )
        self.ink = ink
        self.end_bar.set_stroke(ink, width=2)
        self.lines.set_stroke(width=1.35)
        left = self.lines.get_left()
        header_width = _tab_header(show_header, header_spaces) * spacing
        if show_header:
            self.letters.scale_to_fit_height(3.92 * spacing).move_to(
                left + 1.15 * spacing * RIGHT
            )
            fours = self._meter_mark(ink).arrange(DOWN, buff=0.045)
            self.add(
                fours.scale_to_fit_height(2.83 * spacing).move_to(
                    left + 2.95 * spacing * RIGHT
                )
            )
        else:
            self.remove(self.letters)

        positions = self._layout(durations, bars, length, spacing, header_width)
        self.barlines = VGroup()
        self.measure_numbers = VGroup()
        for i, x in enumerate(positions):
            origin = left + x * RIGHT
            self.barlines.add(
                Line(
                    origin + 2.5 * spacing * DOWN,
                    origin + 2.5 * spacing * UP,
                    color=ink,
                    stroke_width=2,
                )
            )
            number = Text(str(first_measure + i), slant=ITALIC, color=ink)
            self.measure_numbers.add(
                number.scale_to_fit_height(0.7 * spacing).move_to(
                    origin + 3.17 * spacing * UP
                )
            )
        self.add(self.barlines, self.measure_numbers)
        self.rhythm = self._rhythm(durations)
        if not show_rhythm:
            self.set_rhythm_visible(False)
        self.masks = VGroup()
        self.numbers = VGroup()
        self.add(self.rhythm, self.masks, self.numbers)

    def _meter_mark(self, ink):
        return VGroup(_four(ink), _four(ink))

    def _measure_grid(self, durations):
        if not durations or any(
            type(d) is not int or d not in (1, 2, 4) for d in durations
        ):
            raise ValueError("Use durations of 1, 2 or 4 eighth notes")
        self.onsets = (0, *accumulate(durations))
        bars = list(range(0, self.onsets[-1] + 1, 8))
        if self.onsets[-1] % 8 or not set(bars).issubset(self.onsets):
            raise ValueError("Fill each 4/4 measure without crossing a bar line")
        return bars

    @classmethod
    def from_notes(
        cls,
        notes: Sequence[GuitarNote],
        *,
        durations: Sequence[int] | None = None,
        **kwargs: Any,
    ) -> TabSystem:
        """Engrave consecutive positions, e.g. scale.box_notes(), as a measured line."""
        lengths = [2] * len(notes) if durations is None else list(durations)
        if len(lengths) != len(notes):
            raise ValueError("Provide one duration per guitar note")
        tab = cls(lengths, **kwargs)
        for column, note in enumerate(notes):
            tab.add_fret(note, column)
        return tab

    def set_rhythm_visible(self, visible: bool) -> TabSystem:
        """Show or hide only the rhythm marks, keeping their layout space."""
        self.rhythm.set_opacity(1 if visible else 0)
        return self

    def _rhythm(self, durations: tuple[int, ...] | list[int]) -> VGroup:
        gap = self.spacing
        stems = VGroup()
        tips = []
        for i, duration in enumerate(durations):
            start = self.position(i) + DOWN * gap * 3.14
            tip = start + DOWN * gap * (0.95 if duration == 4 else 1.87)
            stems.add(Line(start, tip, color=self.ink, stroke_width=1.8))
            tips.append(tip)
        i = 0
        while i < self.columns:
            if durations[i] != 1:
                i += 1
                continue
            j = i + 1
            while j < self.columns and durations[j] == 1 and self.onsets[j] % 4:
                j += 1
            if j - i > 1:
                beam = Rectangle(
                    width=tips[j - 1][0] - tips[i][0] + 0.035,
                    height=0.25 * gap,
                    fill_color=self.ink,
                    fill_opacity=1,
                    stroke_width=0,
                )
                stems.add(beam.move_to((tips[i] + tips[j - 1]) / 2 + 0.09 * gap * UP))
            else:
                # A single eighth gets an upward curling flag on the downstem.
                p = tips[i]
                flag = VMobject(fill_color=self.ink, fill_opacity=1, stroke_width=0)
                flag.start_new_path(p)
                flag.add_cubic_bezier_curve_to(
                    p + 0.65 * gap * UP,
                    p + gap * (1.15 * RIGHT + 0.55 * UP),
                    p + gap * (0.6 * RIGHT + 1.72 * UP),
                )
                flag.add_cubic_bezier_curve_to(
                    p + gap * (0.92 * RIGHT + 0.78 * UP),
                    p + gap * (0.28 * RIGHT + 0.82 * UP),
                    p + gap * 0.49 * UP,
                )
                stems.add(flag.close_path())
            i = j
        return stems

    def add_fret(self, note: GuitarNote, column: int) -> Text:
        """Insert a fret number, clearing the string only beneath the glyph."""
        number = self.note(note, column, color=self.ink)
        number.set_stroke(width=0, background=True)
        angle = self.lines[0].get_angle()
        center = self.lines[note.string - 1].point_from_proportion(
            self._fraction(column)
        )
        number.rotate(-angle, about_point=center)
        number.scale_to_fit_height(0.89 * self.spacing)
        mask = Rectangle(
            width=number.width + 0.32 * self.spacing,
            height=self.spacing * 0.96,
            stroke_width=0,
            fill_color=self.background,
            fill_opacity=1,
        )
        mask.move_to(center).rotate(angle, about_point=center)
        number.rotate(angle, about_point=center)
        self.masks.add(mask)
        self.numbers.add(number)
        return number
