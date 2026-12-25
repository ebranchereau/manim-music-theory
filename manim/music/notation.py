"""Aligned treble and tablature staves for short musical examples."""

from __future__ import annotations

from typing import Any

import numpy as np
from svgelements import Path

from manim._config import config
from manim.constants import BOLD, DOWN, LEFT, ORIGIN, RIGHT, UP
from manim.mobject.geometry.arc import Dot, Ellipse
from manim.mobject.geometry.line import Line
from manim.mobject.svg.svg_mobject import VMobjectFromSVGPath
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup
from manim.typing import Point3D
from manim.utils.color import ParsableManimColor

from .harmony import Chord, Scale
from .palette import MUTED, PAPER
from .theory import GuitarNote, _pitch_class, _pitch_name, pitch_name

_INK = PAPER
_RULE = MUTED


class _Staff(VGroup):
    """Reserve the same horizontal space for the clef on both staves."""

    _header = 0.14

    def __init__(
        self,
        count: int,
        columns: int,
        length: float,
        spacing: float,
        line_color: ParsableManimColor,
        **kwargs: Any,
    ) -> None:
        if type(columns) is not int or columns < 1:
            raise ValueError("Columns must be a positive integer")
        if length <= 0 or spacing <= 0:
            raise ValueError("Length and spacing must be positive")
        self.columns = columns
        self.lines = VGroup(
            Line(
                length / 2 * LEFT,
                length / 2 * RIGHT,
                stroke_width=1.5,
                color=line_color,
            ).shift(((count - 1) / 2 - i) * spacing * UP)
            for i in range(count)
        )
        self.end_bar = Line(
            self.lines[0].get_end(),
            self.lines[-1].get_end(),
            color=line_color,
            stroke_width=3,
        )
        super().__init__(self.lines, self.end_bar, **kwargs)

    @property
    def spacing(self) -> float:
        """Current line spacing after positioning and scaling the staff."""
        return float(
            np.linalg.norm(self.lines[0].get_start() - self.lines[1].get_start())
        )

    def _fraction(self, column: int) -> float:
        if type(column) is not int or not 0 <= column < self.columns:
            raise ValueError(f"Column must be an integer from 0 to {self.columns - 1}")
        return self._header + (1 - self._header) * (column + 0.5) / self.columns

    def position(self, column: int) -> Point3D:
        """Center of a zero-based column on the staff's vertical midpoint."""
        fraction = self._fraction(column)
        return (
            self.lines[0].point_from_proportion(fraction)
            + self.lines[-1].point_from_proportion(fraction)
        ) / 2


class Tablature(_Staff):
    """Six lines of guitar TAB with high E on top."""

    def __init__(
        self,
        columns: int = 4,
        *,
        length: float = 7,
        spacing: float = 0.25,
        line_color: ParsableManimColor = _RULE,
        label_color: ParsableManimColor = _INK,
        background: ParsableManimColor | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(6, columns, length, spacing, line_color, **kwargs)
        self.background = config.background_color if background is None else background
        self.letters = VGroup(
            Text(letter, weight=BOLD, color=label_color).scale_to_fit_height(
                spacing * 1.18
            )
            for letter in "TAB"
        ).arrange(DOWN, buff=spacing * 0.3)
        self.add(
            self.letters.move_to(
                self.lines.get_left() + length * self._header / 2 * RIGHT
            )
        )

    def note(
        self, note: GuitarNote, column: int, *, color: ParsableManimColor = _INK
    ) -> Text:
        """Make a fret number on the given string."""
        line = self.lines[note.string - 1]
        center = line.point_from_proportion(self._fraction(column))
        number = Text(str(note.fret), weight=BOLD, color=color)
        number.music_note = note
        number.music_column = column
        number.scale_to_fit_height(0.86 * self.spacing)
        number.set_stroke(color=self.background, width=6, background=True)
        return number.move_to(center).rotate(line.get_angle(), about_point=center)


def _treble_clef(color: ParsableManimColor) -> VGroup:
    # Original curves in staff spaces. The curl wraps around the G line, y = 0.
    curl = Path(
        "M -0.36 -0.53 C -1.32 -0.01 -0.62 1.11 0.13 1.11 "
        "C 1.62 1.11 1.39 -1.15 -0.03 -1.15 "
        "C -1.37 -1.15 -1.83 0.52 -0.84 1.57 "
        "C -0.13 2.37 0.99 3.28 0.34 4.05 "
        "C -0.08 3.89 -0.3 3.43 -0.17 2.48 "
        "C -0.43 3.16 -0.24 4.13 0.29 4.53 "
        "C 1.38 3.14 0.37 2.05 -0.52 1.18 "
        "C -1.5 0.23 -1.17 -1.02 -0.03 -1.02 "
        "C 1.14 -1.02 1.11 0.62 0.11 0.62 "
        "C -0.51 0.62 -0.81 -0.08 -0.36 -0.53 Z"
    )
    tail = Path("M -0.21 2.79 L 0.44 -1.63 C 0.65 -2.91 -0.85 -2.88 -0.62 -1.97")
    return VGroup(
        VMobjectFromSVGPath(curl, fill_color=color, fill_opacity=1, stroke_width=0),
        VMobjectFromSVGPath(tail, stroke_color=color, stroke_width=2.5),
        Dot(0.46 * LEFT + 1.97 * DOWN, radius=0.25, color=color),
    )


def _staff_pitch(midi, flats=False, spelling=None):
    name = pitch_name(midi, flats=flats)
    if spelling is not None:
        name = _pitch_name(spelling)
        if _pitch_class(name) != midi % 12:
            raise ValueError("Spelling does not match the pitch")
    # The written letter determines the octave even for B# and Cb.
    natural = midi - name.count("#") + name.count("b")
    # Half-spaces relative to B4, the middle line.
    steps = (natural // 12 - 5) * 7 + "CDEFGAB".index(name[0]) - 6
    return name, steps


class TrebleStaff(_Staff):
    """Five lines with a treble clef and individually drawn quarter notes.

    Pitches are written MIDI values. Pass a GuitarNote to apply guitar octave transposition automatically.
    Each accidental is shown explicitly, without key signature or measure state.
    """

    def __init__(
        self,
        columns: int = 4,
        *,
        length: float = 7,
        spacing: float = 0.25,
        line_color: ParsableManimColor = _RULE,
        clef_color: ParsableManimColor = _INK,
        **kwargs: Any,
    ) -> None:
        super().__init__(5, columns, length, spacing, line_color, **kwargs)
        self.clef = _treble_clef(clef_color).scale(spacing, about_point=ORIGIN)
        self.add(
            self.clef.shift(
                self.lines[3].get_start() + length * self._header / 2 * RIGHT
            )
        )

    def note(
        self,
        midi: int | GuitarNote,
        column: int,
        *,
        flats: bool = False,
        spelling: str | None = None,
        color: ParsableManimColor = _INK,
    ) -> VGroup:
        """Make a quarter note with any required accidental and ledger lines."""
        sounding = midi
        if isinstance(midi, GuitarNote):
            midi = midi.midi + 12
        name, steps = _staff_pitch(midi, flats, spelling)
        flats = "b" in name
        gap = self.spacing
        middle = self.position(column)
        center = middle + steps * gap / 2 * UP
        result = VGroup()
        result.music_note = sounding
        result.music_column = column
        for level in range(6, abs(steps) + 1, 2):
            ledger = Line(gap * LEFT, gap * RIGHT, color=color, stroke_width=2)
            result.add(
                ledger.move_to(middle + level * gap / 2 * (UP if steps > 0 else DOWN))
            )
        head = (
            Ellipse(
                width=1.34 * gap,
                height=0.93 * gap,
                fill_color=color,
                fill_opacity=1,
                stroke_width=0,
            )
            .rotate(0.36)
            .move_to(center)
        )
        direction = 1 if steps < 0 else -1
        start = center + direction * 0.59 * gap * RIGHT
        stem = Line(
            start, start + direction * 3.4 * gap * UP, color=color, stroke_width=2.7
        )
        result.add(stem, head)
        if len(name) > 1:
            accidental = Text(("♭" if flats else "♯") * (len(name) - 1), color=color)
            accidental.scale_to_fit_height(2.5 * gap)
            # Keep the same clearance for narrow flats, sharps and doubled signs.
            offset = head.width / 2 + 0.25 * gap + accidental.width / 2
            result.add(
                accidental.move_to(
                    center + offset * LEFT + (0.45 * gap if flats else 0) * UP
                )
            )
        return result.rotate(self.lines[0].get_angle(), about_point=middle)

    def notes_for(
        self,
        pattern: Scale | Chord,
        *,
        octave: int = 4,
        column: int = 0,
        color: ParsableManimColor = _INK,
    ) -> VGroup:
        """Write ascending notes in successive columns, preserving diatonic spelling."""
        return VGroup(
            *(
                self.note(midi, column + i, spelling=name, color=color)
                for i, (midi, name) in enumerate(
                    zip(pattern.midi_notes(octave), pattern.notes, strict=True)
                )
            )
        )
