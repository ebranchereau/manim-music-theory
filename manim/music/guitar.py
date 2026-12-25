"""A horizontal guitar neck, viewed with the high E string at the top."""

from __future__ import annotations

from itertools import pairwise
from typing import Any

import numpy as np

from manim.constants import BOLD, DOWN, LEFT, RIGHT, UP
from manim.mobject.geometry.arc import Dot
from manim.mobject.geometry.line import Line
from manim.mobject.geometry.polygram import Rectangle
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup
from manim.typing import Point3D
from manim.utils.color import ParsableManimColor

from .palette import BOARD, BRASS, MUTED, PAPER, SLATE, STAGE, WIRE
from .theory import STANDARD_TUNING, GuitarNote, pitch_name


class FretMarker(VGroup):
    """A finger position with a note name and the underlying guitar position."""

    def __init__(
        self, note: GuitarNote, dot: Dot, label: Text, text_color: ParsableManimColor
    ):
        self.note = note
        self.text_color = text_color
        super().__init__(dot, label)

    def set_label(self, label: Text) -> None:
        """Replace the label without changing the finger position."""
        self.remove(self[1])
        self.add(label.set_z_index(self[0].z_index).move_to(self[0].get_center()))


class Fretboard(VGroup):
    """Standard six-string guitar with equal-tempered fret spacing.

    Set uniform_frets=True for equally sized cells in teaching diagrams.
    Use numbers_below=True to leave space for annotations above the strings.
    The first visible fret defaults to 1. Set first_fret=4 and frets=6
    to show frets 4 through 9 with no nut. Fret 0 always uses the tuning label.
    Position and scale the neck before creating markers, or add the markers
    to the neck to move them together.
    """

    def __init__(
        self,
        frets: int = 6,
        *,
        first_fret: int = 1,
        length: float = 6.4,
        spacing: float = 0.4,
        uniform_frets: bool = False,
        numbers_below: bool = False,
        wood_opacity: float = 1,
        wood_color: ParsableManimColor = BOARD,
        string_color: ParsableManimColor = PAPER,
        label_color: ParsableManimColor = MUTED,
        **kwargs: Any,
    ) -> None:
        if not 0 <= wood_opacity <= 1:
            raise ValueError("Wood opacity must be between zero and one")
        if type(frets) is not int or frets < 1:
            raise ValueError("Frets must be a positive integer")
        if type(first_fret) is not int or first_fret < 1:
            raise ValueError("First fret must be a positive integer")
        self.first_fret = first_fret
        if length <= 0 or spacing <= 0:
            raise ValueError("Length and spacing must be positive")

        if uniform_frets:
            ends = [length * i / frets for i in range(frets + 1)]
        else:
            # The twelfth fret halves the remaining vibrating string length.
            scale_length = length / (1 - 2 ** (-frets / 12))
            ends = [scale_length * (1 - 2 ** (-i / 12)) for i in range(frets + 1)]
        number_direction = DOWN if numbers_below else UP
        self._centers = [(a + b) / (2 * length) for a, b in pairwise(ends)]
        half = 2.85 * spacing
        wood = Rectangle(
            width=length,
            height=2 * half,
            fill_color=wood_color,
            fill_opacity=wood_opacity,
            stroke_width=0,
        ).shift(length / 2 * RIGHT)
        self.wood = wood
        self.wires = wires = VGroup()
        self.inlays = inlays = VGroup()
        self.numbers = VGroup()
        for index, end in enumerate(ends):
            fret = first_fret + index - 1
            wire = Line(half * DOWN, half * UP, color=WIRE, stroke_width=3)
            if fret == 0:
                wire.set_stroke(color=string_color, width=8)
            wires.add(wire.shift(end * RIGHT))
            if index == 0:
                continue
            center = self._centers[index - 1] * length * RIGHT
            number = Text(str(fret), font="Sans", color=label_color)
            number.scale_to_fit_height(spacing * 0.45)
            self.numbers.add(
                number.move_to(center + (half + 0.56 * spacing) * number_direction)
            )
            if fret % 12 in (3, 5, 7, 9, 0):
                for offset in (-1, 1) if fret % 12 == 0 else (0,):
                    inlays.add(
                        Dot(
                            center + offset * spacing * UP,
                            radius=0.13 * spacing,
                            color=SLATE,
                        )
                    )

        self.strings = VGroup()
        self.labels = VGroup()
        for index, midi in enumerate(STANDARD_TUNING):
            start = (2.5 - index) * spacing * UP
            self.strings.add(
                Line(
                    start,
                    start + length * RIGHT,
                    color=string_color,
                    stroke_width=1.3 + 0.42 * index,
                )
            )
            label = Text(pitch_name(midi), font="Sans", weight=BOLD, color=label_color)
            label.scale_to_fit_height(spacing * 0.48)
            self.labels.add(label.move_to(start + spacing * LEFT))
        super().__init__(
            wood, inlays, wires, self.strings, self.labels, self.numbers, **kwargs
        )
        self.center()

    def position(self, note: GuitarNote) -> Point3D:
        """Return the world coordinates of a fretted or open note."""
        if note.fret == 0:
            return self.labels[note.string - 1].get_center()
        index = note.fret - self.first_fret
        if not 0 <= index < len(self._centers):
            raise ValueError(f"Fret {note.fret} is outside this fretboard")
        string = self.strings[note.string - 1]
        return string.point_from_proportion(self._centers[index])

    def marker(
        self,
        note: GuitarNote,
        *,
        label: str | None = None,
        color: ParsableManimColor = BRASS,
        text_color: ParsableManimColor = STAGE,
    ) -> FretMarker:
        """Make a dot labeled with its pitch or a custom string such as a scale degree."""
        spacing = float(np.linalg.norm(self.string_step()))
        dot = Dot(radius=0.46 * spacing, color=color).rotate(
            self.strings[0].get_angle()
        )
        text = self.pitch_label(note.name if label is None else label, text_color)
        return FretMarker(note, dot, text, text_color).move_to(self.position(note))

    def pitch_label(self, name: str, color: ParsableManimColor) -> Text:
        """Size a pitch name to the current neck scale and orientation."""
        spacing = float(np.linalg.norm(self.string_step()))
        label = Text(name.replace("#", "♯"), font="Sans", weight=BOLD, color=color)
        label.scale_to_fit_height(0.47 * spacing)
        if label.width > 0.76 * spacing:
            label.scale_to_fit_width(0.76 * spacing)
        return label.rotate(self.strings[0].get_angle())

    def string_step(self) -> Point3D:
        """Displacement toward the next higher string."""
        return self.strings[0].get_start() - self.strings[1].get_start()
