"""Offline feedback for isolated, single-note practice recordings."""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import pairwise
from math import gcd, isfinite
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

from manim._config import config
from manim.animation.animation import Animation
from manim.constants import LEFT, RIGHT, UP
from manim.mobject.geometry.arc import Dot
from manim.mobject.geometry.line import Line
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup
from manim.scene.audio_mixer import SAMPLE_RATE, _decode
from manim.utils.rate_functions import linear, smoothstep
from manim.utils.sounds import get_full_sound_file_path

from .acoustics import _pcm
from .listening import _estimate_pitch
from .palette import BLUE, BRASS, CLAY, MUTED, PAPER, SAGE, SLATE
from .practice import PracticePass
from .theory import pitch_name
from .timing import MusicEvent, MusicTimeline, _positive
from .tuning import PitchCurve, cents_between, pitch_frequency
from .zoom import _Layer


def _recording(source, sample_rate, offset, duration):
    if isinstance(source, (str, Path)):
        path = get_full_sound_file_path(source, Path(config.assets_dir))
        data = _decode(path).astype(float).mean(axis=0) / 32768
    else:
        data = _pcm(source)
        if type(sample_rate) is not int or sample_rate < 1:
            raise ValueError("Provide a positive integer sample rate")
        if sample_rate != SAMPLE_RATE:
            factor = gcd(sample_rate, SAMPLE_RATE)
            data = resample_poly(data, SAMPLE_RATE // factor, sample_rate // factor)
    if not isfinite(offset) or offset < 0:
        raise ValueError("Recording offset must be nonnegative and finite")
    start = round(offset * SAMPLE_RATE)
    if start >= len(data):
        raise ValueError("Offset is outside the recording")
    length = round(duration * SAMPLE_RATE)
    if length < 1:
        raise ValueError("Performance is shorter than one sample")
    clip = data[start : start + length]
    return np.pad(clip, (0, length - len(clip)))


def _attacks(data, starts, radius, hop, gate, rise):
    # Compare energy at each possible pick with the preceding quietest block.
    # Split at midpoints so adjacent targets never claim the same attack.
    n = min(len(data), max(1, round(hop * SAMPLE_RATE)))
    blocks = np.pad(data, (0, -len(data) % n)).reshape(-1, n)
    rms = np.sqrt(np.mean(blocks**2, axis=1))
    preceding = np.pad(rms, (3, 0))
    floor = np.minimum.reduce([preceding[i : i + len(rms)] for i in range(3)])
    growth = rms - floor
    times = np.arange(len(rms)) * n / SAMPLE_RATE
    boundaries = (starts[:-1] + starts[1:]) / 2
    for start, left, right in zip(
        starts, np.r_[0, boundaries], np.r_[boundaries, np.inf], strict=True
    ):
        lo, hi = np.searchsorted(
            times, [max(left, start - radius), min(right, start + radius)]
        )
        if hi <= lo:
            yield None
            continue
        i = lo + int(np.argmax(growth[lo:hi]))
        if rms[i] <= gate or growth[i] < max(gate, rise * rms[i]):
            yield None
            continue
        level = floor[i] + 0.25 * growth[i]
        while i > lo and rms[i - 1] >= level:
            i -= 1
        yield float(times[i])


@dataclass(frozen=True)
class NoteResult:
    """One expected note. Positive errors mean sharp or late."""

    event: MusicEvent
    expected: float
    onset: float | None
    cents: float | None
    in_tune: bool
    on_time: bool

    @property
    def timing_ms(self) -> float | None:
        return None if self.onset is None else (self.onset - self.expected) * 1000

    @property
    def passed(self) -> bool:
        return self.in_tune and self.on_time


@dataclass(frozen=True, eq=False)
class PracticeTake:
    """Analyze the recording once and reuse the exact same samples for replay."""

    music: MusicTimeline
    results: tuple[NoteResult, ...]
    samples: np.ndarray = field(repr=False)
    speed: float

    @property
    def duration(self):
        return self.music.duration / self.speed

    @property
    def accuracy(self):
        """Fraction of expected notes that meet both tolerances."""
        return sum(r.passed for r in self.results) / len(self.results)

    @classmethod
    def from_pass(
        cls, step: PracticePass, source, *, whole_loop=False, offset=0, **kwargs
    ):
        """Review one pass, optionally within a continuous recording of a loop."""
        if step.count_in:
            raise ValueError("Choose a phrase instead of the count-in")
        return cls.from_audio(
            step.music,
            source,
            speed=step.speed,
            offset=offset + (step.start if whole_loop else 0),
            **kwargs,
        )

    @classmethod
    def from_audio(
        cls,
        music: MusicTimeline,
        source,
        *,
        sample_rate: int = SAMPLE_RATE,
        offset: float = 0,
        speed: float = 1,
        reference_hz: float = 440,
        temperament=None,
        pitch_tolerance: float = 15,
        timing_tolerance_ms: float = 65,
        onset_radius: float = 0.2,
        hop: float = 0.005,
        rise: float = 0.35,
        window: float = 0.10,
        settle: float = 0.035,
        measurements: int = 3,
        search: float = 350,
        gate: float = 0.005,
        confidence: float = 0.75,
        min_fundamental: float = 0.05,
    ) -> PracticeTake:
        """Compare a file or mono samples with the target at a known start offset.

        All time arguments except timing_tolerance_ms are in seconds. A missing
        attack or uncertain pitch is reported as None, never as zero error.
        """
        for value, name in (
            (speed, "Speed"),
            (window, "Window"),
            (onset_radius, "Onset radius"),
            (hop, "Hop"),
            (search, "Pitch search"),
            (reference_hz, "Reference"),
        ):
            _positive(value, name)
        if (
            not all(
                isfinite(x) and x >= 0
                for x in (pitch_tolerance, timing_tolerance_ms, gate, settle)
            )
            or not pitch_tolerance <= search <= 1200
            or hop > onset_radius
            or not all(0 <= x <= 1 for x in (rise, confidence, min_fundamental))
            or type(measurements) is not int
            or measurements < 1
        ):
            raise ValueError("Invalid pitch, attack or timing parameters")
        notes = [e for e in music.events if e.note is not None and e.velocity]
        if not notes or any(a.end > b.attack + 1e-9 for a, b in pairwise(notes)):
            raise ValueError("Provide a single line of non-overlapping notes")
        data = _recording(source, sample_rate, offset, music.duration / speed)
        starts = np.array([music.seconds_at(e.attack) / speed for e in notes])
        attacks = list(_attacks(data, starts, onset_radius, hop, gate, rise))
        results = []
        for i, (event, start, onset) in enumerate(
            zip(notes, starts, attacks, strict=True)
        ):
            errors = []
            if onset is not None:
                end = music.seconds_at(event.end) / speed
                stop = (
                    end
                    if i + 1 == len(notes)
                    else min(
                        end,
                        attacks[i + 1] if attacks[i + 1] is not None else starts[i + 1],
                    )
                )
                begin = onset + settle
                length = min(window, stop - begin)
                if length > 0:
                    for time in np.linspace(begin, stop - length, measurements):
                        t = np.clip((time + length / 2 - start) / (end - start), 0, 1)
                        cents = (
                            event.cents.at(t)
                            if isinstance(event.cents, PitchCurve)
                            else event.cents
                        )
                        target = pitch_frequency(
                            event.note,
                            reference_hz=reference_hz,
                            cents=cents,
                            temperament=temperament,
                        )
                        chunk = data[
                            round(time * SAMPLE_RATE) : round(
                                (time + length) * SAMPLE_RATE
                            )
                        ]
                        if len(chunk) < 3 * SAMPLE_RATE / target * 2 ** (search / 1200):
                            continue
                        hz = _estimate_pitch(
                            chunk,
                            SAMPLE_RATE,
                            target,
                            search,
                            gate,
                            confidence,
                            min_fundamental,
                        )
                        if hz is not None:
                            errors.append(cents_between(target, hz))
            error = float(np.median(errors)) if errors else None
            results.append(
                NoteResult(
                    event,
                    float(start),
                    onset,
                    error,
                    error is not None and abs(error) <= pitch_tolerance,
                    onset is not None
                    and abs(onset - start) * 1000 <= timing_tolerance_ms + 1e-7,
                )
            )
        samples = np.clip(np.rint(data * 32768), -32768, 32767).astype(np.int16)
        return cls(music, tuple(results), samples, speed)


class TakePlot(VGroup):
    """One column per expected note. Dots show pitch and the bottom row shows timing."""

    def __init__(
        self,
        take: PracticeTake,
        *,
        length=10.4,
        height=2.2,
        span=60,
        labels=("Sharp", "In tune", "Flat", "Timing"),
        names=None,
        show_timing=True,
        show_values=True,
        font_size=26,
        text_config=None,
        good=SAGE,
        sharp=BRASS,
        flat=BLUE,
        off_time=CLAY,
        ink=PAPER,
        muted=MUTED,
        grid=SLATE,
        line_width=2,
        dot_radius=0.095,
        unknown="?",
        missing="Missed",
        on_time="On time",
        pitch_format=None,
        timing_format=None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.take = take
        self.axes = VGroup()
        self.marks = VGroup()
        _positive(span, "Cent range")
        _positive(dot_radius, "Dot size")
        half = _positive(height, "Height") / 2
        step = _positive(length, "Length") / len(take.results)
        left = LEFT * length / 2

        def text(value, color, size=1, width=None):
            label = Text(
                value,
                **{
                    "font_size": font_size * size,
                    "color": color,
                    **(text_config or {}),
                },
            )
            if width and label.width > width:
                label.scale_to_fit_width(width)
            return label

        top = half + (1.03 if show_values else 0.54)
        bottom = -half - 0.54
        for y, caption in zip((half, 0, -half, bottom), labels, strict=True):
            if y == bottom and not show_timing:
                continue
            if y != bottom:
                self.axes.add(
                    Line(
                        left + y * UP,
                        -left + y * UP,
                        stroke_width=line_width,
                        color=grid,
                        stroke_opacity=1 if y == 0 else 0.44,
                    )
                )
            self.axes.add(
                text(caption, muted, 0.9).next_to(left + y * UP, LEFT, buff=0.32)
            )
        if names is None:
            names = [pitch_name(r.event.midi).replace("#", "♯") for r in take.results]
        for i, (r, name) in enumerate(zip(take.results, names, strict=True)):
            x = left + (i + 0.5) * step * RIGHT
            self.axes.add(text(name, ink, 1.15, step * 0.86).move_to(x + top * UP))
            marks = VGroup()
            if r.cents is None:
                marks.add(text(unknown, muted).move_to(x + (half + 0.48) * UP))
            else:
                y = half * np.clip(r.cents / span, -1, 1)
                color = good if r.in_tune else sharp if y > 0 else flat
                if abs(y) > dot_radius:
                    marks.add(Line(x, x + y * UP, color=color, stroke_width=line_width))
                point = Dot(x + y * UP, radius=dot_radius, color=color)
                marks.add(point)
                if show_values:
                    value = (
                        pitch_format(r)
                        if pitch_format
                        else f"{round(r.cents):+d} cents"
                        if round(r.cents)
                        else "0 cents"
                    )
                    label_y = half + 0.48
                    marks.add(
                        text(value, color, 0.92, step * 0.86).move_to(x + label_y * UP)
                    )
            if show_timing:
                if timing_format:
                    value = timing_format(r)
                elif r.onset is None:
                    value = missing
                elif r.on_time:
                    value = on_time
                else:
                    value = f"{abs(round(r.timing_ms))} ms {'late' if r.timing_ms > 0 else 'early'}"
                marks.add(
                    text(
                        value, good if r.on_time else off_time, 0.88, step * 0.9
                    ).move_to(x + bottom * UP)
                )
            self.marks.add(marks)
        self.add(self.axes, self.marks)
        self.center()

    def follow(self, *, fade: float = 0.16, **kwargs):
        """Reveal each result as the take plays. Add axes first."""
        return _RevealTake(self, fade=fade, **kwargs)


class _RevealTake(Animation):
    def __init__(self, plot, *, fade, **kwargs):
        self.fade = _positive(fade, "Reveal time")
        self.take = plot.take
        kwargs.setdefault("run_time", self.take.duration)
        kwargs.setdefault("rate_func", linear)
        super().__init__(plot.marks, **kwargs)

    def begin(self):
        self.layers = [_Layer(mark) for mark in self.mobject]
        super().begin()

    def interpolate_mobject(self, alpha):
        now = self.get_sub_alpha(alpha, 0, 1) * self.take.duration
        for result, layer in zip(self.take.results, self.layers, strict=True):
            end = self.take.music.seconds_at(result.event.end) / self.take.speed
            onset = result.onset if result.onset is not None else result.expected
            start = min(max(result.expected, onset), end)
            start = min(start + 0.1, (result.expected + end) / 2)
            layer.reveal(
                smoothstep(np.clip((now - start) / min(self.fade, end - start), 0, 1))
            )
