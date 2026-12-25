"""A circle of fifths with individually addressable sectors and labels."""

from __future__ import annotations

from typing import Any

import numpy as np

from manim.constants import BOLD, PI, TAU
from manim.mobject.geometry.arc import AnnularSector
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup
from manim.utils.color import ParsableManimColor

from .harmony import Chord, Key, Scale
from .palette import BOARD, PAPER
from .theory import _pitch_class


class CircleOfFifths(VGroup):
    """Twelve major keys in clockwise fifths, starting at C at twelve o'clock.

    Use ``wheel.sector("F#")`` and ``wheel.label("Gb")`` to animate the same key.
    Both accessors also accept a sounding MIDI pitch.
    """

    keys = ("C", "G", "D", "A", "E", "B", "F♯", "D♭", "A♭", "E♭", "B♭", "F")

    def __init__(
        self,
        radius: float = 2.5,
        *,
        fill_color: ParsableManimColor = BOARD,
        label_color: ParsableManimColor = PAPER,
        **kwargs: Any,
    ) -> None:
        if radius <= 0:
            raise ValueError("Radius must be positive")
        self.sectors = VGroup()
        self.labels = VGroup()
        step = TAU / len(self.keys)
        for index, key in enumerate(self.keys):
            angle = PI / 2 - index * step
            sector = AnnularSector(
                inner_radius=0.66 * radius,
                outer_radius=radius,
                start_angle=angle - 0.49 * step,
                angle=0.98 * step,
                color=fill_color,
            )
            text = Text(key, weight=BOLD, color=label_color)
            text.scale_to_fit_height(0.13 * radius)
            text.move_to(0.83 * radius * np.array([np.cos(angle), np.sin(angle), 0]))
            self.sectors.add(sector)
            self.labels.add(text)
        super().__init__(self.sectors, self.labels, **kwargs)
        # Animating a subset of wedges can bring it to the front of a scene.
        self.labels.set_z_index(self.z_index + 1)

    @staticmethod
    def _index(key: str | int | Key) -> int:
        # Multiplication by seven is its own inverse modulo twelve.
        return (_pitch_class(key.root if isinstance(key, Key) else key) * 7) % 12

    def sector(self, key: str | int | Key) -> AnnularSector:
        """Return the wedge behind a key."""
        return self.sectors[self._index(key)]

    def label(self, key: str | int | Key) -> Text:
        """Return the text on a key's wedge."""
        return self.labels[self._index(key)]

    def sectors_for(self, pattern: Scale | Chord) -> VGroup:
        """Reference the original wedges in scale or chord order for animation."""
        return VGroup(*(self.sector(n) for n in pattern.notes))
