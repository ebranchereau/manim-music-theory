"""A circle of fifths with individually addressable sectors and labels."""

from __future__ import annotations

from typing import Any

import numpy as np

from manim.constants import BOLD, PI, TAU
from manim.mobject.geometry.arc import AnnularSector
from manim.mobject.geometry.line import Arrow
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup
from manim.utils.color import ParsableManimColor

from .harmony import Chord, Key, Scale
from .palette import BLUE, BOARD, BRASS, MUTED, PAPER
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
        key: str | Key = "C",
        relative_minors: bool = False,
        key_signatures: bool = False,
        roman_numerals: bool = False,
        diatonic_chords: bool = False,
        modes: bool = False,
        minor_color=BLUE,
        signature_color=MUTED,
        analysis_color=BRASS,
        start="C",
        text_config=None,
        **kwargs: Any,
    ) -> None:
        if radius <= 0:
            raise ValueError("Radius must be positive")
        self.sectors = VGroup()
        self.labels = VGroup()
        self.rings = VGroup()
        self.key = Key(key) if isinstance(key, str) else key
        layers = []
        if relative_minors:
            layers.append(
                ([Key(k).relative.root + "m" for k in self.keys], minor_color)
            )
        if key_signatures:
            layers.append(
                (
                    [
                        "0",
                        *(f"{n}♯" for n in range(1, 7)),
                        *(f"{n}♭" for n in range(5, 0, -1)),
                    ],
                    signature_color,
                )
            )
        if roman_numerals or diatonic_chords or modes:
            from .progression import _roman

            chords = [self.key.chord(i) for i in range(1, 8)]
            names = ["Ion", "Dor", "Phr", "Lyd", "Mix", "Aeo", "Loc"]
            if self.key.mode == "minor":
                names = names[5:] + names[:5]
            for enabled, items in (
                (roman_numerals, [_roman(c, self.key) for c in chords]),
                (diatonic_chords, [c.symbol for c in chords]),
                (modes, names),
            ):
                if enabled:
                    row = [""] * 12
                    for chord, value in zip(chords, items, strict=True):
                        row[self._index(chord.root)] = value
                    layers.append((row, analysis_color))
        self.ring_values = tuple(tuple(values) for values, _ in layers)
        for _ in layers:
            self.rings.add(VGroup())
        depth = min(0.205, 0.78 / (len(layers) + 1)) if layers else 0.34
        self.start = start
        step = TAU / len(self.keys)
        for index, key in enumerate(self.keys):
            angle = PI / 2 - (index - self._index(start)) * step
            ray = np.array([np.cos(angle), np.sin(angle), 0])
            sector = AnnularSector(
                inner_radius=(1 - depth) * radius,
                outer_radius=radius,
                start_angle=angle - 0.49 * step,
                angle=0.98 * step,
                color=fill_color,
            )
            text = Text(
                key, **{"weight": BOLD, "color": label_color, **(text_config or {})}
            )
            text.scale_to_fit_height(min(0.13, 0.65 * depth) * radius)
            text.move_to((1 - depth / 2) * radius * ray)
            self.sectors.add(sector)
            self.labels.add(text)
            for j, (row, paint) in enumerate(layers):
                if row[index]:
                    r = radius * (1 - (j + 1.5) * depth)
                    glyph = Text(
                        row[index].replace("b", "♭").replace("#", "♯"),
                        **{"color": paint, **(text_config or {})},
                    )
                    glyph.scale_to_fit_height(0.5 * depth * radius)
                    if glyph.width > min(r * 0.43, 0.83 * depth * radius):
                        glyph.scale_to_fit_width(min(r * 0.43, 0.83 * depth * radius))
                    self.rings[j].add(glyph.move_to(r * ray))
        super().__init__(self.sectors, self.labels, **kwargs)
        if layers:
            self.add(self.rings)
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

    def progression_path(self, chords, *, radius=0.52, color=BRASS, **kwargs):
        """Connect successive roots inside the wheel at a fraction of label radius."""
        center = self.sectors.get_center()
        points = [
            center + radius * (self.label(Chord.parse(c).root).get_center() - center)
            for c in chords
        ]
        return VGroup(
            *(
                Arrow(
                    a, b, **{"color": color, "stroke_width": 3, "buff": 0.08, **kwargs}
                )
                for a, b in zip(points, points[1:], strict=False)
                if not np.allclose(a, b)
            )
        )

    def rotate_to(self, key, **kwargs):
        """Turn the requested key to twelve o'clock, keeping lettering upright."""
        from manim.animation.composition import AnimationGroup
        from manim.animation.rotation import Rotate
        from manim.animation.transform import Transform

        center = self.sectors.get_center()
        delta = self.label(key).get_center() - center
        angle = np.arctan2(delta[0], delta[1])
        animations = [Rotate(self.sectors, angle, about_point=center)]
        for glyph in [*self.labels, *(g for ring in self.rings for g in ring)]:
            target = glyph.copy().rotate(angle, about_point=center).rotate(-angle)
            animations.append(Transform(glyph, target, path_arc=angle))
        return AnimationGroup(*animations, **kwargs)

    def unroll(self, *, start="C", spacing=0.91, center=None, **kwargs):
        """Replace the wheel with a linked row of twelve fifths."""
        from manim.animation.transform import ReplacementTransform
        from manim.constants import RIGHT

        if spacing <= 0:
            raise ValueError("Spacing must be positive")
        middle = self.sectors.get_center() if center is None else np.asarray(center)
        row = VGroup()
        for i, key in enumerate(self.keys):
            label = self.label(key).copy()
            label.music_note, label.music_column = key, None
            if label.width > 0.85 * spacing:
                label.scale_to_fit_width(0.85 * spacing)
            row.add(
                label.move_to(
                    middle + (((i - self._index(start)) % 12) - 5.5) * spacing * RIGHT
                )
            )
        return ReplacementTransform(self, row, **kwargs)
