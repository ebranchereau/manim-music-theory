"""A horizontal guitar neck, viewed with the high E string at the top."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import numpy as np

from manim.constants import BOLD, DOWN, LEFT, RIGHT, UP
from manim.mobject.geometry.arc import Dot
from manim.mobject.geometry.line import Line
from manim.mobject.geometry.polygram import Rectangle
from manim.mobject.mobject import override_animate
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup
from manim.typing import Point3D
from manim.utils.color import ParsableManimColor

from .harmony import Box, Chord, Interval, Scale
from .palette import BLUE, BOARD, BRASS, MUTED, PAPER, SLATE, STAGE, WIRE
from .theory import STANDARD_TUNING, GuitarNote, _tuning, pitch_name

if TYPE_CHECKING:
    from .annotations import FretInterval, FretOutline, HarmonicNodes
    from .zoom import ChangeFretPattern, ZoomFretboard


def _inlay_offsets(fret: int) -> tuple[int, ...]:
    if fret % 12 == 0:
        return (-1, 1)
    return (0,) if fret % 12 in (3, 5, 7, 9) else ()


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
    By default the average fret width is fret_aspect times the string spacing,
    up to a total length of 9.6 units. Set length to choose an exact size.
    Use numbers_below=True to leave space for annotations above the strings.
    The first visible fret defaults to 1. Set first_fret=4 and frets=6
    to show frets 4 through 9 with no nut. Fret 0 always uses the tuning label.
    Position and scale the neck before creating markers, or add the markers
    to the neck to move them together. Use ``set_pattern(scale)`` for a managed
    layer of notes and ``board.animate.set_fret_range(1, 17)`` to zoom out.
    """

    def __init__(
        self,
        frets: int = 6,
        *,
        first_fret: int = 1,
        tuning: tuple[int, ...] = STANDARD_TUNING,
        length: float | None = None,
        fret_aspect: float = 2.1,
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
        self.tuning = _tuning(tuning)
        self.first_fret = first_fret
        if not np.isfinite(fret_aspect) or fret_aspect <= 0:
            raise ValueError("Fret aspect must be positive and finite")
        if length is None:
            length = min(9.6, frets * spacing * fret_aspect)
        if not np.isfinite([length, spacing]).all() or length <= 0 or spacing <= 0:
            raise ValueError("Length and spacing must be positive")

        self.last_fret = first_fret + frets - 1
        self.uniform_frets = uniform_frets
        self._left = first_fret - 1
        self._right = self.last_fret
        self.pattern: Scale | Chord | None = None
        self.pattern_labels = "notes"
        self.markers = VGroup()
        number_direction = DOWN if numbers_below else UP
        # The wood has a margin, but each fret ends at the outer strings.
        half_span = (len(self.tuning) - 1) * spacing / 2
        wood_half_height = half_span + 0.35 * spacing
        wood = Rectangle(
            width=length,
            height=2 * wood_half_height,
            fill_color=wood_color,
            fill_opacity=wood_opacity,
            stroke_width=0,
        ).shift(length / 2 * RIGHT)
        self.wood = wood
        self.wires = wires = VGroup()
        self.inlays = inlays = VGroup()
        self.numbers = VGroup()
        for fret in range(first_fret - 1, self.last_fret + 1):
            end = self._fraction(fret) * length
            wire = Line(half_span * DOWN, half_span * UP, color=WIRE, stroke_width=3)
            if fret == 0:
                wire.set_stroke(color=string_color, width=8)
            wires.add(wire.shift(end * RIGHT))
            if fret == first_fret - 1:
                continue
            center = self._center_fraction(fret) * length * RIGHT
            number = Text(str(fret), color=label_color)
            number.scale_to_fit_height(spacing * 0.45)
            self.numbers.add(
                number.move_to(
                    center + (wood_half_height + 0.56 * spacing) * number_direction
                )
            )
            for offset in _inlay_offsets(fret):
                inlays.add(
                    Dot(
                        center + offset * spacing * UP,
                        radius=0.13 * spacing,
                        color=SLATE,
                    )
                )

        self.strings = VGroup()
        self.labels = VGroup()
        for index, midi in enumerate(self.tuning):
            start = (half_span - index * spacing) * UP
            self.strings.add(
                Line(
                    start,
                    start + length * RIGHT,
                    color=string_color,
                    stroke_width=1.3 + 0.42 * index,
                )
            )
            label = Text(pitch_name(midi), weight=BOLD, color=label_color)
            label.scale_to_fit_height(spacing * 0.48)
            self.labels.add(label.move_to(start + spacing * LEFT))
        super().__init__(
            wood,
            inlays,
            wires,
            self.strings,
            self.labels,
            self.numbers,
            self.markers,
            **kwargs,
        )
        for fret, number in enumerate(self.numbers, first_fret):
            number.scale(self._marker_scale(fret))
        self.center()

    def _fraction(self, fret: float) -> float:
        width = self._right - self._left
        if self.uniform_frets:
            return (fret - self._left) / width
        return (1 - 2 ** ((self._left - fret) / 12)) / (1 - 2 ** (-width / 12))

    def _center_fraction(self, fret: int) -> float:
        return (self._fraction(fret - 1) + self._fraction(fret)) / 2

    def _marker_scale(self, fret: int) -> float:
        if fret == 0:
            return 1
        width = self._fraction(fret) - self._fraction(fret - 1)
        cell = width * self.strings[0].get_length()
        return min(1.0, float(cell / np.linalg.norm(self.string_step())))

    def set_fret_range(self, first_fret: int, last_fret: int) -> Fretboard:
        """Show an inclusive range in place, keeping string endpoints fixed."""
        from .zoom import ZoomFretboard

        zoom = ZoomFretboard(self, first_fret, last_fret)
        zoom.begin()
        zoom.finish()
        return self

    @override_animate(set_fret_range)
    def _animate_range(
        self, first_fret: int, last_fret: int, anim_args=None
    ) -> ZoomFretboard:
        from .zoom import ZoomFretboard

        return ZoomFretboard(self, first_fret, last_fret, **(anim_args or {}))

    def set_pattern(
        self,
        pattern: Scale | Chord | None,
        *,
        box: Box | None = None,
        labels: str = "notes",
    ) -> Fretboard:
        """Attach a scale or chord map. Use labels="degrees" or pass None to clear."""
        self.pattern = self._pattern_for(pattern, box, labels)
        self.pattern_labels = labels
        self.markers.remove(*self.markers)
        self.markers.add(*self._pattern_markers(self.first_fret, self.last_fret))
        return self

    @override_animate(set_pattern)
    def _animate_pattern(
        self, pattern, *, box=None, labels="notes", anim_args=None
    ) -> ChangeFretPattern:
        from .zoom import ChangeFretPattern

        return ChangeFretPattern(
            self, pattern, box=box, labels=labels, **(anim_args or {})
        )

    @staticmethod
    def _pattern_for(
        pattern: Scale | Chord | None, box: Box | None, labels: str
    ) -> Scale | Chord | None:
        if labels not in ("notes", "degrees"):
            raise ValueError("Choose notes or degrees for marker labels")
        if pattern is not None and not isinstance(pattern, (Scale, Chord)):
            raise TypeError("Use a Scale, Chord or None")
        if box is None:
            return pattern
        if not isinstance(pattern, Scale):
            raise ValueError("Choose boxes on a pentatonic scale")
        return replace(pattern, box=box)

    def _pattern_markers(self, first: int, last: int) -> list[FretMarker]:
        pattern = self.pattern
        if pattern is None:
            return []
        names = pattern.notes if self.pattern_labels == "notes" else pattern.degrees
        labels = dict(zip(pattern.pitch_classes, names, strict=True))
        root = pattern.pitch_classes[pattern.degrees.index("1")]
        notes = pattern.guitar_notes(
            0
            if first == 1 and isinstance(pattern, Scale) and pattern.box is not None
            else first,
            last,
            tuning=self.tuning,
        )
        return [
            self._make_marker(
                n, labels[n.midi % 12], BRASS if n.midi % 12 == root else BLUE, STAGE
            ).set_z_index(self.z_index + 1)
            for n in notes
        ]

    def note(self, string: int, fret: int) -> GuitarNote:
        """Create a position in this board's tuning."""
        return GuitarNote(string, fret, self.tuning)

    def position(self, note: GuitarNote) -> Point3D:
        """Return the world coordinates of a fretted or open note."""
        if note.tuning != self.tuning:
            raise ValueError("GuitarNote tuning must match the fretboard")
        if note.fret == 0:
            return self.labels[note.string - 1].get_center()
        if not self._left < note.fret <= self._right:
            raise ValueError(f"Fret {note.fret} is outside this fretboard")
        return self._point(note)

    def _point(self, note: GuitarNote) -> Point3D:
        if note.fret == 0:
            return self.labels[note.string - 1].get_center()
        string = self.strings[note.string - 1]
        return (
            string.get_start() + self._center_fraction(note.fret) * string.get_vector()
        )

    def harmonic_nodes(
        self, string: int, harmonic: int, **kwargs: Any
    ) -> HarmonicNodes:
        """Create touch markers that follow neck zooms, including fractional frets."""
        from .annotations import HarmonicNodes

        return HarmonicNodes(self, string, harmonic, **kwargs)

    def outline(self, notes: Iterable[GuitarNote], **kwargs: Any) -> FretOutline:
        """Create a separate outline that tracks these positions across zooms."""
        from .annotations import FretOutline

        return FretOutline(self, notes, **kwargs)

    def interval(
        self, start: GuitarNote, end: GuitarNote | Interval | str | int, **kwargs: Any
    ) -> FretInterval:
        """Connect two positions, or specify an ascending interval from start."""
        from .annotations import FretInterval

        return FretInterval(self, start, end, **kwargs)

    def marker(
        self,
        note: GuitarNote,
        *,
        label: str | None = None,
        color: ParsableManimColor = BRASS,
        text_color: ParsableManimColor = STAGE,
    ) -> FretMarker:
        """Make a dot labeled with its pitch or a custom string such as a scale degree."""
        self.position(note)
        return self._make_marker(
            note, note.name if label is None else label, color, text_color
        )

    def _make_marker(
        self,
        note: GuitarNote,
        label: str,
        color: ParsableManimColor,
        text_color: ParsableManimColor,
    ) -> FretMarker:
        spacing = float(np.linalg.norm(self.string_step()))
        dot = Dot(radius=0.46 * spacing, color=color).rotate(
            self.strings[0].get_angle()
        )
        text = self.pitch_label(label, text_color)
        return (
            FretMarker(note, dot, text, text_color)
            .scale(self._marker_scale(note.fret))
            .move_to(self._point(note))
        )

    def pitch_label(self, name: str, color: ParsableManimColor) -> Text:
        """Size a pitch name to the current neck scale and orientation."""
        spacing = float(np.linalg.norm(self.string_step()))
        if name.lstrip("b").isdigit() or (
            name and name[0] in "ABCDEFG" and not name[1:].strip("b")
        ):
            name = name.replace("b", "♭")
        label = Text(name.replace("#", "♯"), weight=BOLD, color=color)
        label.scale_to_fit_height(0.47 * spacing)
        if label.width > 0.76 * spacing:
            label.scale_to_fit_width(0.76 * spacing)
        return label.rotate(self.strings[0].get_angle())

    def string_step(self) -> Point3D:
        """Displacement toward the next higher string."""
        return self.strings[0].get_start() - self.strings[1].get_start()
