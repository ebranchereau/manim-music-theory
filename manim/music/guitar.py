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

from .theory import STANDARD_TUNING, GuitarNote, pitch_name


class Fretboard(VGroup):
    """Standard six-string guitar with equal-tempered fret spacing.

    The nut is on the left. Fret 0 markers cover the open-string label.
    Position and scale the neck before creating markers, or add the markers
    to the neck to move them together.
    """

    def __init__(
        self,
        frets: int = 6,
        *,
        length: float = 6.4,
        spacing: float = 0.4,
        wood_color: ParsableManimColor = "#302C2D",
        string_color: ParsableManimColor = "#E8DAC1",
        label_color: ParsableManimColor = "#C4CED6",
        **kwargs: Any,
    ) -> None:
        if type(frets) is not int or frets < 1:
            raise ValueError("Frets must be a positive integer")
        if length <= 0 or spacing <= 0:
            raise ValueError("Length and spacing must be positive")

        # The twelfth fret halves the remaining vibrating string length.
        scale_length = length / (1 - 2 ** (-frets / 12))
        ends = [scale_length * (1 - 2 ** (-i / 12)) for i in range(frets + 1)]
        self._centers = [(a + b) / (2 * length) for a, b in pairwise(ends)]
        half = 2.85 * spacing
        wood = Rectangle(
            width=length,
            height=2 * half,
            fill_color=wood_color,
            fill_opacity=1,
            stroke_width=0,
        ).shift(length / 2 * RIGHT)
        wires = VGroup()
        inlays = VGroup()
        self.numbers = VGroup()
        for fret, end in enumerate(ends):
            wire = Line(half * DOWN, half * UP, color="#928E89", stroke_width=3)
            if fret == 0:
                wire.set_stroke(color=string_color, width=8)
            wires.add(wire.shift(end * RIGHT))
            if fret == 0:
                continue
            center = self._centers[fret - 1] * length * RIGHT
            number = Text(str(fret), font="Sans", color=label_color)
            number.scale_to_fit_height(spacing * 0.45)
            self.numbers.add(number.move_to(center + (half + 0.56 * spacing) * UP))
            if fret % 12 in (3, 5, 7, 9, 0):
                for offset in (-1, 1) if fret % 12 == 0 else (0,):
                    inlays.add(
                        Dot(
                            center + offset * spacing * UP,
                            radius=0.13 * spacing,
                            color="#695F57",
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
        if note.fret > len(self._centers):
            raise ValueError(f"Fret {note.fret} is outside this fretboard")
        string = self.strings[note.string - 1]
        return string.point_from_proportion(self._centers[note.fret - 1])

    def marker(
        self,
        note: GuitarNote,
        *,
        color: ParsableManimColor = "#FFCB6B",
        text_color: ParsableManimColor = "#101820",
    ) -> VGroup:
        """Make a separate, labeled dot to add or animate on the neck."""
        spacing = float(
            np.linalg.norm(self.strings[0].get_start() - self.strings[1].get_start())
        )
        dot = Dot(radius=0.46 * spacing, color=color)
        label = Text(
            note.name.replace("#", "♯"), font="Sans", weight=BOLD, color=text_color
        )
        label.scale_to_fit_height(0.47 * spacing)
        if label.width > 0.76 * spacing:
            label.scale_to_fit_width(0.76 * spacing)
        return (
            VGroup(dot, label)
            .rotate(self.strings[0].get_angle())
            .move_to(self.position(note))
        )
