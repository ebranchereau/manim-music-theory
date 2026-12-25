"""Guitar articulations. A marker can be reused across consecutive gestures."""

from __future__ import annotations

from typing import Any

import numpy as np

from manim.animation.animation import Animation
from manim.mobject.types.vectorized_mobject import VGroup
from manim.utils.rate_functions import ease_in_out_sine, linear, smooth

from .guitar import Fretboard, FretMarker
from .theory import pitch_name
from .tuning import PitchCurve


class Slide(Animation):
    """Slide to a fret on the same string, updating pitch as each fret is crossed."""

    def __init__(
        self, board: Fretboard, marker: FretMarker, to_fret: int, **kwargs: Any
    ) -> None:
        self.board = board
        self.marker = marker
        self.destination = board.note(marker.note.string, to_fret)
        board.position(self.destination)
        super().__init__(marker, **kwargs)

    def _progress(self, alpha: float) -> float:
        return float(np.clip(self.get_sub_alpha(alpha, 0, 1), 0, 1))

    def pitch_curve(self, *, resolution: int = 120) -> PitchCurve:
        """Capture the pitch change from the marker's current fret before playing."""
        distance = 100 * (self.destination.fret - self.marker.note.fret)
        return PitchCurve.sample(
            lambda t: distance * self._progress(t), resolution=resolution
        )

    def begin(self) -> None:
        self.source = self.marker.note
        self.direction = 1 if self.destination.fret >= self.source.fret else -1
        self.notes = [
            self.board.note(self.source.string, f)
            for f in range(
                self.source.fret, self.destination.fret + self.direction, self.direction
            )
        ]
        self.points = [self.board.position(n) for n in self.notes]
        self.scales = [self.board._marker_scale(n.fret) for n in self.notes]
        self.original_width = self.marker[0].width
        self.labels = [
            self.board.pitch_label(n.name, self.marker.text_color).scale(scale)
            for n, scale in zip(self.notes, self.scales, strict=True)
        ]
        super().begin()

    def interpolate_mobject(self, alpha: float) -> None:
        t = self._progress(alpha)
        index = t * (len(self.notes) - 1)
        i = int(index)
        j = min(i + 1, len(self.notes) - 1)
        self.marker.move_to(
            self.points[i] + (index - i) * (self.points[j] - self.points[i])
        )
        size = self.scales[i] + (index - i) * (self.scales[j] - self.scales[i])
        if size != self.scales[0] or self.marker[0].width != self.original_width:
            self.marker[0].scale_to_fit_width(
                self.original_width * size / self.scales[0]
            )
        k = round(index)
        if self.marker.note != self.notes[k]:
            self.marker.set_label(self.labels[k])
            self.marker.note = self.notes[k]


class HammerOn(Slide):
    """Strike a higher fret without sliding through intervening pitches."""

    def _progress(self, alpha: float) -> float:
        return float(self.get_sub_alpha(alpha, 0, 1) >= 0.32)

    def _validate(self) -> None:
        if self.destination.fret <= self.source.fret:
            raise ValueError("A hammer-on needs a higher destination fret")

    def begin(self) -> None:
        self.source = self.marker.note
        self._validate()
        super().begin()

    def interpolate_mobject(self, alpha: float) -> None:
        t = self.get_sub_alpha(alpha, 0, 1)
        landing = bool(self._progress(alpha))
        k = -1 if landing else 0
        if self.marker.note != self.notes[k]:
            self.marker.set_label(self.labels[k])
            self.marker.note = self.notes[k]
        self.marker.move_to(self.points[k])
        size = 1 + 0.26 * np.sin(np.pi * (t - 0.32) / 0.68) if landing else 1
        self.marker[0].scale_to_fit_width(
            self.original_width * size * self.scales[k] / self.scales[0]
        )


class PullOff(HammerOn):
    """Release to a lower fret or the open string."""

    def _validate(self) -> None:
        if self.destination.fret >= self.source.fret:
            raise ValueError("A pull-off needs a lower destination fret")


class Bend(Animation):
    """Bend, hold and release a fretted note. Displacement is schematic.

    The default pushes treble strings toward the bass strings and vice versa.
    Set direction to 1 for the high-E side or -1 for the low-E side.
    A whole step travels 44% of the gap to the adjacent string.
    """

    def __init__(
        self,
        board: Fretboard,
        marker: FretMarker,
        semitones: int = 2,
        *,
        direction: int | None = None,
        **kwargs: Any,
    ) -> None:
        if type(semitones) is not int or semitones not in (1, 2, 3):
            raise ValueError("Choose a bend of one, two or three semitones")
        self.board = board
        self.marker = marker
        self.semitones = semitones
        self.peak_displacement = 0.22 * semitones
        self.string = board.strings[marker.note.string - 1]
        self.direction = (
            direction
            if direction is not None
            else (1 if marker.note.string >= 4 else -1)
        )
        if self.direction not in (-1, 1):
            raise ValueError("Direction must be 1 or -1")
        kwargs.setdefault("rate_func", linear)
        super().__init__(VGroup(self.string, marker), **kwargs)

    def begin(self) -> None:
        if self.marker.note.fret == 0:
            raise ValueError("Bends and vibrato require a fretted note")
        self.rest = self.string.points.copy()
        self.base = self.board.position(self.marker.note)
        self.step = self.board.string_step() * self.direction
        self.normal_label = self.marker[1]
        self.bent_label = self.board.pitch_label(
            pitch_name(self.marker.note.midi + self.semitones), self.marker.text_color
        ).scale(self.board._marker_scale(self.marker.note.fret))
        super().begin()

    def displacement(self, t: float) -> float:
        ramp = min(1.0, t / 0.4, (1 - t) / 0.4)
        return self.peak_displacement * ease_in_out_sine(ramp)

    def _pitch(self, t: float) -> float:
        return self.semitones * 100 * self.displacement(t) / self.peak_displacement

    def pitch_curve(self, *, resolution: int = 120) -> PitchCurve:
        """Follow the animation's rate function and displacement in the synth."""
        return PitchCurve.sample(
            lambda t: self._pitch(float(np.clip(self.get_sub_alpha(t, 0, 1), 0, 1))),
            resolution=resolution,
        )

    def _at_target_pitch(self, amount: float) -> bool:
        return amount >= 0.95 * self.peak_displacement

    def interpolate_mobject(self, alpha: float) -> None:
        t = float(np.clip(self.get_sub_alpha(alpha, 0, 1), 0, 1))
        amount = self.displacement(t)
        point = self.base + self.step * amount
        if abs(amount) < 1e-8:
            self.string.set_points(self.rest.copy())
        else:
            self.string.set_points_as_corners([self.rest[0], point, self.rest[-1]])
        self.marker.move_to(point)
        label = self.bent_label if self._at_target_pitch(amount) else self.normal_label
        if self.marker[1] is not label:
            self.marker.set_label(label)


class Vibrato(Bend):
    """Oscillate the string with a smooth attack and release."""

    def __init__(
        self,
        board: Fretboard,
        marker: FretMarker,
        *,
        cycles: int = 6,
        depth: float = 0.22,
        peak_cents: float = 25,
        **kwargs: Any,
    ) -> None:
        if type(cycles) is not int or cycles < 1 or not 0 < depth <= 0.6:
            raise ValueError("Use positive whole cycles and depth in (0, 0.6]")
        self.cycles = cycles
        self.depth = depth
        if not 0 <= peak_cents <= 12700:
            raise ValueError(
                "Use a nonnegative vibrato depth within the MIDI pitch span"
            )
        self.peak_cents = peak_cents
        super().__init__(board, marker, **kwargs)

    def _pitch(self, t: float) -> float:
        return self.peak_cents * self.displacement(t) / self.depth

    def _at_target_pitch(self, amount: float) -> bool:
        # Even wide vibrato keeps the original note name.
        return False

    def displacement(self, t: float) -> float:
        return (
            self.depth
            * np.sin(2 * np.pi * self.cycles * t)
            * smooth(min(1, t * 6, (1 - t) * 6))
        )
