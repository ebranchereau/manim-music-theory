"""Beat patterns, relative phase and a sample-driven guitar tuner."""

from __future__ import annotations

from itertools import groupby
from math import isfinite
from typing import Any

import numpy as np
from scipy.signal import correlate

from manim.animation.animation import Animation
from manim.constants import DOWN, RIGHT, TAU, UP
from manim.mobject.geometry.arc import Circle, Dot
from manim.mobject.geometry.line import Line
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup, VMobject
from manim.utils.rate_functions import linear

from .acoustics import _SampleView, _Trace, _window
from .palette import BLUE, BRASS, MUTED, SAGE, SLATE
from .theory import GuitarNote
from .timing import MusicTimeline, _positive
from .tuning import _cycles, _partial_pair, cents_between, pitch_frequency


class BeatEnvelope(_SampleView, _Trace):
    """Scrolling signal level. The right edge is the current playback time.

    The symmetric trace shows short-time RMS multiplied by sqrt(2), which
    estimates the peak amplitude of a sinusoid. Set mirror=False for one line.
    """

    def __init__(
        self,
        *,
        history: float = 2,
        window: float = 0.04,
        length: float = 8,
        amplitude: float = 0.9,
        resolution: int = 400,
        gain: float = 1,
        mirror: bool = True,
        color=BLUE,
        fill_opacity: float = 0.18,
        stroke_width: float = 3,
        show_axis: bool = True,
        axis_color=SLATE,
        axis_width: float = 1.5,
        grid_seconds: float | None = 0.5,
        grid_color=SLATE,
        grid_opacity: float = 0.45,
        show_dot: bool = True,
        dot_color=BRASS,
        dot_radius: float = 0.06,
        **kwargs: Any,
    ):
        self.history = _positive(history, "History")
        self.window = _positive(window, "Window")
        self.gain = _positive(gain, "Gain")
        self.mirror = mirror
        if not 0 <= fill_opacity <= 1 or not 0 <= grid_opacity <= 1:
            raise ValueError("Opacity must be between zero and one")
        super().__init__(
            length=length,
            amplitude=amplitude,
            resolution=resolution,
            color=color,
            stroke_width=stroke_width,
            axis_color=axis_color,
            axis_width=axis_width,
            show_axis=show_axis,
            **kwargs,
        )
        self.grid = VGroup()
        if grid_seconds is not None:
            _positive(grid_seconds, "Grid spacing")
            if history / grid_seconds > resolution:
                raise ValueError("Use a coarser time grid or more trace segments")
            for elapsed in np.arange(0, history, grid_seconds):
                p = self.axis.get_end() - self.axis.get_vector() * elapsed / history
                self.grid.add(
                    Line(
                        p + amplitude * UP,
                        p + amplitude * DOWN * int(mirror),
                        color=grid_color,
                        stroke_opacity=grid_opacity,
                        stroke_width=1.4,
                    )
                )
        self.area = VMobject(
            fill_color=color, fill_opacity=fill_opacity, stroke_width=0
        )
        self.lower = self.trace.copy() if mirror else VMobject()
        self.dot = Dot(
            self.axis.get_end(),
            color=dot_color,
            radius=_positive(dot_radius, "Dot radius"),
        )
        self.level = 0.0
        self.add_to_back(self.grid, self.area)
        self.add(self.lower)
        if show_dot:
            self.add(self.dot)

    def _frame(self, data, seconds, rate, gain=1):
        history = max(1, round(self.history * rate))
        n = max(1, round(self.window * rate))
        block = _window(data, round(seconds * rate), history + n)
        energy = np.r_[0, np.cumsum(block**2)]
        starts = np.rint(self.x * history).astype(int)
        values = np.sqrt(np.maximum(0, 2 * (energy[starts + n] - energy[starts]) / n))
        self.level = float(values[-1])
        values = np.clip(self.gain * values, 0, 1) * gain
        upper = self._points(values)
        lower = self._points(-values if self.mirror else np.zeros_like(values))
        self.trace.set_points_as_corners(upper)
        if self.mirror:
            self.lower.set_points_as_corners(lower)
        self.area.set_points_as_corners(np.vstack([upper, lower[::-1], upper[0]]))
        self.dot.move_to(upper[-1])


def _estimate_pitch(data, rate, target, search, gate, confidence, min_fundamental):
    """Normalized autocorrelation around the expected period, with fractional lag."""
    lo = target * 2 ** (-search / 1200)
    hi = target * 2 ** (search / 1200)
    if hi >= rate / 2 or len(data) < 3 * rate / lo:
        raise ValueError(
            "Use a higher sample rate or a window of at least three periods"
        )
    x = data - data.mean()
    rms = np.sqrt(np.mean(x * x))
    if rms <= gate:
        return None
    first = max(2, int(np.floor(rate / hi)))
    last = int(np.ceil(rate / lo))
    lags = np.arange(first - 1, last + 2)
    corr = correlate(x, x, mode="full", method="fft")[len(x) - 1 + lags]
    power = np.r_[0, np.cumsum(x * x)]
    norm = np.sqrt(np.maximum(0, power[-1 - lags] * (power[-1] - power[lags])))
    corr = np.divide(corr, norm, out=np.zeros_like(corr), where=norm > 0)
    i = int(np.argmax(corr[1:-1])) + 1
    a, b, c = corr[i - 1 : i + 2]
    if b < confidence or b <= max(a, c):
        return None
    lag = lags[i] + 0.5 * (a - c) / (a - 2 * b + c)
    # Refine the period using the fundamental alone. Stretched piano partials
    # bias autocorrelation, and a pure octave also correlates at this lag.
    taper = np.hanning(len(x))
    size = 1 << (4 * len(x) - 1).bit_length()
    spectrum = np.abs(np.fft.rfft(x * taper, size))
    peak = round(size / lag)
    if not 0 < peak < len(spectrum) - 1:
        return None
    if spectrum[peak] * np.sqrt(2) < min_fundamental * rms * taper.sum():
        return None
    a, b, c = np.log(np.maximum(spectrum[peak - 1 : peak + 2], 1e-20))
    if 2 * b <= a + c:
        return None
    hz = (peak + 0.5 * (a - c) / (a - 2 * b + c)) * rate / size
    return float(hz) if lo <= hz <= hi else None


class PitchMeter(_SampleView, VGroup):
    """Targeted monophonic tuner. The pointer hides during silence or ambiguous input."""

    def __init__(
        self,
        note: int | GuitarNote,
        *,
        reference_hz: float = 440,
        target_cents: float = 0,
        length: float = 7,
        span: float = 50,
        divisions: int = 10,
        tolerance: float = 3,
        window: float = 0.12,
        search: float = 150,
        gate: float = 0.005,
        confidence: float = 0.8,
        min_fundamental: float = 0.05,
        color=BRASS,
        in_tune_color=SAGE,
        axis_color=SLATE,
        label_color=MUTED,
        show_labels: bool = True,
        label_size: float = 0.21,
        stroke_width: float = 2,
        tick_height: float = 0.14,
        needle_size: float = 0.105,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.target_hz = pitch_frequency(
            note, reference_hz=reference_hz, cents=target_cents
        )
        self.span = _positive(span, "Cent span")
        self.window = _positive(window, "Measurement window")
        self.search = _positive(search, "Search range")
        if (
            not 0 <= tolerance < span <= search
            or not 0 <= confidence <= 1
            or not 0 <= min_fundamental <= 1
            or not isfinite(gate)
            or gate < 0
        ):
            raise ValueError("Use a valid tolerance, search range, gate and confidence")
        if type(divisions) is not int or divisions < 2 or divisions % 2:
            raise ValueError("Choose an even number of divisions")
        self.gate = gate
        self.confidence = confidence
        self.min_fundamental = min_fundamental
        self.tolerance = tolerance
        self.color_off = color
        self.color_on = in_tune_color
        self.frequency_hz = self.cents = None
        edge = RIGHT * _positive(length, "Length") / 2
        self.axis = Line(-edge, edge, color=axis_color, stroke_width=stroke_width)
        self.ticks = VGroup()
        self.labels = VGroup()
        for i in range(divisions + 1):
            t = 2 * i / divisions - 1
            point = t * edge
            major = i in (0, divisions // 2, divisions)
            height = _positive(tick_height, "Tick height") * (1.55 if major else 0.75)
            self.ticks.add(
                Line(
                    point + height * UP,
                    point + height * DOWN,
                    color=in_tune_color if t == 0 else axis_color,
                    stroke_width=stroke_width,
                )
            )
            if major and show_labels:
                label = "0" if t == 0 else f"{t * span:+g}"
                self.labels.add(
                    Text(label, color=label_color)
                    .scale_to_fit_height(_positive(label_size, "Label size"))
                    .next_to(point + height * DOWN, DOWN, buff=0.12)
                )
        self.pointer = Dot(
            radius=_positive(needle_size, "Needle size"), color=color
        ).set_opacity(0)
        self.add(self.axis, self.ticks, self.labels, self.pointer)

    def set_frequency(self, hz: float | None) -> PitchMeter:
        """Show a known frequency directly, or clear the reading with None."""
        self.cents = None if hz is None else cents_between(self.target_hz, hz)
        self.frequency_hz = hz
        if self.cents is None:
            self.pointer.set_opacity(0)
        else:
            x = np.clip(self.cents / self.span, -1, 1)
            self.pointer.move_to(
                self.axis.get_center() + self.axis.get_vector() * x / 2
            )
            self.pointer.set_color(
                self.color_on if abs(self.cents) <= self.tolerance else self.color_off
            ).set_opacity(1)
        return self

    def _frame(self, data, seconds, rate, gain=1):
        block = _window(data, round(seconds * rate), max(8, round(self.window * rate)))
        self.set_frequency(
            _estimate_pitch(
                block,
                rate,
                self.target_hz,
                self.search,
                self.gate,
                self.confidence,
                self.min_fundamental,
            )
        )
        if self.frequency_hz is not None:
            self.pointer.set_opacity(gain)


class PhaseDial(VGroup):
    """Relative phase of two simultaneous tones, in a frame following the first."""

    def __init__(
        self,
        *,
        radius: float = 1.2,
        partials: tuple[int, int] = (1, 1),
        reference_color=BLUE,
        moving_color=BRASS,
        ring_color=SLATE,
        reference_width: float = 4,
        moving_width: float = 3,
        ring_width: float = 2,
        dot_radius: float = 0.09,
        ticks: int = 12,
        show_ticks: bool = True,
        show_reference: bool = True,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        _positive(radius, "Radius")
        _positive(dot_radius, "Dot radius")
        if type(ticks) is not int or ticks < 1:
            raise ValueError("Use a positive tick count")
        self.partials = _partial_pair(partials)
        self.ring = Circle(radius=radius, color=ring_color, stroke_width=ring_width)
        self.ticks = VGroup()
        if show_ticks:
            for t in range(ticks):
                v = radius * (
                    UP * np.cos(TAU * t / ticks) + RIGHT * np.sin(TAU * t / ticks)
                )
                self.ticks.add(
                    Line(v, 0.91 * v, color=ring_color, stroke_width=ring_width)
                )
        self.reference = Line(
            [0, 0, 0], radius * UP, color=reference_color, stroke_width=reference_width
        )
        self.fixed = Dot(radius * UP, radius=dot_radius * 1.65, color=reference_color)
        self.arm = Line(
            [0, 0, 0], radius * UP, color=moving_color, stroke_width=moving_width
        )
        self.moving = Dot(radius * UP, radius=dot_radius, color=moving_color)
        self.add(self.ring, self.ticks)
        if show_reference:
            self.add(self.reference, self.fixed)
        self.add(self.arm, self.moving)
        self.cycles = 0.0

    def set_phase(self, cycles: float) -> PhaseDial:
        """Zero is aligned, half a turn is opposition."""
        if not isfinite(cycles):
            raise ValueError("Use a finite phase")
        self.cycles = cycles
        # The ring's cardinal anchors follow group rotation, scale and translation.
        center = self.ring.get_center()
        x = self.ring.get_start() - center
        y = self.ring.point_from_proportion(0.25) - center
        end = center + x * np.sin(TAU * cycles) + y * np.cos(TAU * cycles)
        self.arm.put_start_and_end_on(center, end)
        self.moving.move_to(end)
        return self

    def follow(
        self,
        timeline: MusicTimeline,
        *,
        speed: float = 1,
        reference_hz: float | tuple[float, float] = 440,
        **kwargs: Any,
    ) -> Animation:
        return _PhaseMotion(self, timeline, speed, reference_hz, **kwargs)


class _PhaseMotion(Animation):
    def __init__(self, dial, timeline, speed, reference_hz, **kwargs):
        self.duration = timeline.duration / _positive(speed, "Speed")
        tuning = (
            reference_hz
            if isinstance(reference_hz, tuple)
            else (reference_hz, reference_hz)
        )
        if len(tuning) != 2:
            raise ValueError("Supply a reference pitch or a pair in voice order")
        self.pairs = []
        for _, group in groupby(timeline.events, key=lambda e: e.start):
            notes = [
                event for event in group if event.note is not None and event.velocity
            ]
            if not notes:
                continue
            if (
                len(notes) != 2
                or notes[0].attack != notes[1].attack
                or notes[0].end != notes[1].end
            ):
                raise ValueError(
                    "A phase dial needs pairs with matching attacks and durations"
                )
            start = timeline.seconds_at(notes[0].attack) / speed
            stop = timeline.seconds_at(notes[0].end) / speed
            if self.pairs and self.pairs[-1][1] > start + 1e-8:
                raise ValueError("Phase pairs cannot overlap")
            voices = [
                (e.cents, k * pitch_frequency(e.note, reference_hz=tuning[e.voice]))
                for e, k in zip(notes, dial.partials, strict=True)
            ]
            self.pairs.append((start, stop, voices))
        kwargs.setdefault("run_time", self.duration)
        kwargs.setdefault("rate_func", linear)
        super().__init__(dial, **kwargs)

    def interpolate_mobject(self, alpha):
        now = self.duration * self.get_sub_alpha(alpha, 0, 1)
        turns = 0.0
        for start, end, voices in self.pairs:
            if now < start:
                break
            a, b = (
                _cycles(offset, hz, min(now, end) - start, end - start)
                for offset, hz in voices
            )
            turns = b - a
        self.mobject.set_phase(turns)
