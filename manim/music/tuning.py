"""Pitch offsets, octave-repeating temperaments and continuous pitch automation."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from itertools import pairwise
from math import isfinite, log2

import numpy as np

from .theory import GuitarNote, _midi_class, _pitch_class, _pitch_name


def _hz(value):
    if isinstance(value, bool) or not isfinite(value) or value <= 0:
        raise ValueError("Frequency must be positive and finite")
    return value


def cents_between(reference_hz: float, frequency_hz: float) -> float:
    """Signed distance from a reference to a measured frequency."""
    return 1200 * log2(_hz(frequency_hz) / _hz(reference_hz))


def _partial_pair(partials):
    a, b = partials
    if any(type(n) is not int or n < 1 for n in (a, b)):
        raise ValueError("Partials are positive harmonic numbers")
    return a, b


def beat_frequency(
    first_hz: float, second_hz: float, *, partials: tuple[int, int] = (1, 1)
) -> float:
    """Difference in Hz, optionally between two different harmonics."""
    a, b = _partial_pair(partials)
    return abs(a * _hz(first_hz) - b * _hz(second_hz))


@dataclass(frozen=True)
class Temperament:
    """Twelve ascending ratios from the tonic, excluding the octave.

    The tonic keeps its equal-tempered frequency. Each pitch class receives
    the same correction in every octave, including below the tonic.
    """

    root: str = "C"
    ratios: tuple[float, ...] = tuple(2 ** (i / 12) for i in range(12))

    def __post_init__(self):
        object.__setattr__(self, "root", _pitch_name(self.root))
        ratios = tuple(float(x) for x in self.ratios)
        if (
            len(ratios) != 12
            or ratios[0] != 1
            or any(not 1 <= r < 2 for r in ratios)
            or any(b <= a for a, b in pairwise(ratios))
        ):
            raise ValueError("Use 12 ascending ratios from 1 up to but excluding 2")
        object.__setattr__(self, "ratios", ratios)

    @classmethod
    def just(cls, root: str = "C") -> Temperament:
        """One five-limit chromatic spelling with a 5:4 major third."""
        return cls(
            root,
            (
                1,
                16 / 15,
                9 / 8,
                6 / 5,
                5 / 4,
                4 / 3,
                45 / 32,
                3 / 2,
                8 / 5,
                5 / 3,
                9 / 5,
                15 / 8,
            ),
        )

    @classmethod
    def pythagorean(cls, root: str = "C") -> Temperament:
        """Stack pure fifths from five steps below to six above the root."""
        ratios = [1.0] * 12
        for step in range(-5, 7):
            ratio = (3 / 2) ** step
            ratios[(step * 7) % 12] = ratio / 2 ** np.floor(log2(ratio))
        return cls(root, tuple(ratios))

    def offset(self, note: str | int | GuitarNote) -> float:
        """Cents to add to an equal-tempered pitch."""
        pc = _pitch_class(note.midi if isinstance(note, GuitarNote) else note)
        step = (pc - _pitch_class(self.root)) % 12
        return cents_between(2 ** (step / 12), self.ratios[step])


def _cents(value):
    if isinstance(value, bool) or not isfinite(value) or abs(value) > 12700:
        raise ValueError("Use a finite cent offset within the MIDI pitch span")
    return value


def pitch_frequency(
    note: int | GuitarNote,
    *,
    reference_hz: float = 440,
    cents: float = 0,
    temperament: Temperament | None = None,
) -> float:
    """Sounding Hz with optional temperament and an additional cent offset."""
    midi = note.midi if isinstance(note, GuitarNote) else note
    _midi_class(midi)
    shift = _cents(cents) + (temperament.offset(midi) if temperament else 0)
    return _hz(reference_hz) * 2 ** ((midi - 69 + shift / 100) / 12)


@dataclass(frozen=True)
class PitchCurve:
    """Piecewise-linear cent offsets at fractions of a sounding note's duration."""

    points: tuple[tuple[float, float], ...]

    def __post_init__(self):
        points = tuple((x, _cents(c)) for x, c in self.points)
        if (
            len(points) < 2
            or points[0][0] != 0
            or points[-1][0] != 1
            or any(not a < b for (a, _), (b, _) in pairwise(points))
        ):
            raise ValueError("Pitch curve times must increase strictly from 0 to 1")
        object.__setattr__(self, "points", points)

    @classmethod
    def sample(
        cls, function: Callable[[float], float], *, resolution: int = 120
    ) -> PitchCurve:
        """Sample a gesture in cents at evenly spaced fractions including both ends."""
        if type(resolution) is not int or resolution < 1:
            raise ValueError("Use a positive number of pitch segments")
        return cls(
            tuple(
                (i / resolution, function(i / resolution))
                for i in range(resolution + 1)
            )
        )

    def at(self, fraction):
        """Cent offset at a scalar or array of progress values."""
        x, y = zip(*self.points, strict=True)
        return np.interp(fraction, x, y)

    def shifted(self, cents: float) -> PitchCurve:
        return PitchCurve(tuple((t, c + cents) for t, c in self.points))

    def cycles(self, frequency_hz: float, seconds, duration: float):
        """Integrate instantaneous frequency exactly, including across keyframes."""
        _hz(frequency_hz)
        if not isfinite(duration) or duration <= 0:
            raise ValueError("Duration must be positive and finite")
        # Integrate each exponential segment once, then look up the segment
        # containing each sample. Long vibratos need many more points than bends.
        times, cents = np.asarray(self.points, dtype=float).T
        times = times * duration
        spans = np.diff(times)
        starts = frequency_hz * np.exp2(cents[:-1] / 1200)
        slopes = np.log(2) * np.diff(cents) / (1200 * spans)

        def integral(rate, t):
            return np.divide(
                np.expm1(rate * t), rate, out=np.array(t, dtype=float), where=rate != 0
            )

        previous = np.r_[0, np.cumsum(starts * integral(slopes, spans))]
        t = np.clip(seconds, 0, duration)
        i = np.searchsorted(times[1:-1], t)
        return previous[i] + starts[i] * integral(slopes[i], t - times[i])


def _cycles(cents, hz, t, duration):
    if isinstance(cents, PitchCurve):
        return cents.cycles(hz, t, duration)
    return hz * 2 ** (cents / 1200) * t


def _max_ratio(cents):
    peak = max(c for _, c in cents.points) if isinstance(cents, PitchCurve) else cents
    return 2 ** (peak / 1200)
