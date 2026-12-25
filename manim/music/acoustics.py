"""Fixed-end string modes and sample-driven audio displays for Manim scenes."""

from __future__ import annotations

from collections.abc import Sequence
from functools import reduce
from math import gcd, isfinite
from typing import Any

import numpy as np

from manim.animation.animation import Animation
from manim.constants import DOWN, LEFT, RIGHT, TAU, UP
from manim.mobject.geometry.arc import Dot
from manim.mobject.geometry.line import Line
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup, VMobject
from manim.scene.audio_mixer import SAMPLE_RATE
from manim.utils.rate_functions import linear

from .audio import HarmonicTone
from .palette import BLUE, BRASS, MUTED, PAPER, SLATE
from .timing import MusicTimeline, _positive
from .tuning import _cycles
from .zoom import _Layer


class _Trace(VGroup):
    """Graph positions in a local coordinate frame that follows scene transforms."""

    def __init__(
        self,
        *,
        length,
        amplitude,
        resolution,
        color,
        stroke_width,
        axis_color,
        axis_width,
        show_axis,
        **kwargs,
    ):
        super().__init__(**kwargs)
        _positive(length, "Length")
        _positive(amplitude, "Amplitude")
        if type(resolution) is not int or resolution < 8:
            raise ValueError("Use at least eight trace segments")
        self.x = np.linspace(0, 1, resolution + 1)
        self.axis = Line(
            LEFT * length / 2,
            RIGHT * length / 2,
            color=axis_color,
            stroke_width=axis_width,
            stroke_opacity=float(show_axis),
        )
        self._scale = 0.5
        self.normal = Line(
            DOWN * amplitude, UP * amplitude, stroke_width=0, stroke_opacity=0
        )
        self.trace = VMobject(stroke_color=color, stroke_width=stroke_width)
        self.add(self.normal, self.axis, self.trace)
        self._plot(np.zeros_like(self.x))

    def _points(self, y):
        return (
            self.axis.get_start()
            + self.x[:, None] * self.axis.get_vector()
            + y[:, None] * self.normal.get_vector() * self._scale
        )

    def _plot(self, values):
        self.trace.set_points_as_corners(self._points(values))
        return self


class VibratingString(_Trace):
    """A fixed-end string. Motion is slowed down independently of audio playback."""

    def __init__(
        self,
        tone: HarmonicTone | None = None,
        *,
        length: float = 8,
        amplitude: float = 0.55,
        slowdown: float = 100,
        resolution: int = 192,
        color=BLUE,
        stroke_width: float = 4,
        axis_color=SLATE,
        axis_width: float = 1.5,
        show_axis: bool = True,
        show_nodes: bool = True,
        show_ends: bool = True,
        node_color=BRASS,
        end_color=PAPER,
        node_radius: float = 0.063,
        guide_opacity: float = 0,
        **kwargs: Any,
    ):
        self.tone = HarmonicTone() if tone is None else tone
        self.slowdown = _positive(slowdown, "Slowdown")
        modes = [k for k, w in enumerate(self.tone.weights, 1) if w]
        if resolution < 4 * max(modes):
            raise ValueError("Use at least four segments per harmonic")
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
        self._shapes = {
            k: np.sin(np.pi * k * self.x)
            * self.tone.weights[k - 1]
            / sum(map(abs, self.tone.weights))
            for k in modes
        }
        for shape in self._shapes.values():
            shape[[0, -1]] = 0
        # A mixture has fixed internal nodes only where all partials vanish.
        count = reduce(gcd, modes)
        self.nodes = VGroup()
        self.ends = VGroup()
        _positive(node_radius, "Node radius")
        if show_nodes:
            for i in range(1, count):
                self.nodes.add(
                    Dot(
                        self.axis.point_from_proportion(i / count),
                        radius=node_radius,
                        color=node_color,
                    )
                )
        if show_ends:
            for point in (self.axis.get_start(), self.axis.get_end()):
                self.ends.add(Dot(point, radius=node_radius, color=end_color))
        self.guides = VGroup()
        if not 0 <= guide_opacity <= 1:
            raise ValueError("Guide opacity must be between zero and one")
        if guide_opacity:
            bounds = sum(abs(shape) for shape in self._shapes.values())
            for sign in (-1, 1):
                guide = VMobject(
                    stroke_color=color,
                    stroke_width=stroke_width * 0.52,
                    stroke_opacity=guide_opacity,
                )
                self.guides.add(
                    guide.set_points_as_corners(self._points(sign * bounds))
                )
        self.add_to_back(self.guides)
        self.add(self.nodes, self.ends)

    def set_phase(self, cycles: float, *, strength: float = 1) -> VibratingString:
        """Set a still pose in cycles of the fundamental."""
        if not isfinite(cycles) or not isfinite(strength):
            raise ValueError("Use finite phase and strength")
        return self._plot(
            sum(
                shape * (strength * np.sin(TAU * k * cycles))
                for k, shape in self._shapes.items()
            )
        )

    def follow(
        self, timeline: MusicTimeline, *, speed: float = 1, **kwargs: Any
    ) -> Animation:
        """Animate one voice. Use separate strings for simultaneous notes."""
        return _StringMotion(self, timeline, speed=speed, **kwargs)


class _StringMotion(Animation):
    def __init__(self, string, timeline, *, speed, **kwargs):
        self.duration = timeline.duration / _positive(speed, "Speed")
        self.notes = []
        for event in timeline.events:
            if event.midi is None or not event.velocity:
                continue
            start = timeline.seconds_at(event.attack) / speed
            stop = timeline.seconds_at(event.end) / speed
            if self.notes and start < self.notes[-1][1] - 1e-8:
                raise ValueError("Use a separate vibrating string per voice")
            self.notes.append(
                (
                    start,
                    stop,
                    event.velocity,
                    event.cents,
                    tuple(string.tone.partials(event.note, cents=event.cents)),
                )
            )
        kwargs.setdefault("run_time", self.duration)
        kwargs.setdefault("rate_func", linear)
        super().__init__(string, **kwargs)

    def interpolate_mobject(self, alpha):
        now = self.get_sub_alpha(alpha, 0, 1) * self.duration
        string = self.mobject
        y = np.zeros_like(string.x)
        for start, end, velocity, cents, partials in self.notes:
            if start <= now < end:
                t = now - start
                level = velocity * string.tone.envelope(t, end - start)
                for k, hz, _ in partials:
                    y += (
                        string._shapes[k]
                        * level
                        * np.sin(
                            TAU * _cycles(cents, hz, t, end - start) / string.slowdown
                        )
                    )
                break
        string._plot(y)


def _pcm(samples):
    data = np.asarray(samples)
    if (
        data.ndim != 1
        or not len(data)
        or data.dtype.kind not in "fi"
        or not np.isfinite(data).all()
    ):
        raise ValueError("Use finite mono floating point or signed PCM samples")
    if data.dtype.kind == "i":
        return data.astype(float) / float(-np.iinfo(data.dtype).min)
    return data


class _SampleView:
    def follow(
        self, samples, *, sample_rate: int = SAMPLE_RATE, **kwargs: Any
    ) -> Animation:
        """Play a mono array alongside a sound, following its sample time."""
        return _SampleMotion(self, samples, sample_rate, **kwargs)

    def seek(self, samples, seconds: float, *, sample_rate: int = SAMPLE_RATE):
        """Display a frame without a scene. Time is in seconds."""
        if not isfinite(seconds):
            raise ValueError("Time must be finite")
        self._frame(_pcm(samples), seconds, _positive(sample_rate, "Sample rate"))
        return self


class _SampleMotion(Animation):
    def __init__(
        self, display, samples, sample_rate, *, fade_out: float = 0.06, **kwargs
    ):
        if not isfinite(fade_out) or fade_out < 0:
            raise ValueError("Fade time must be finite and nonnegative")
        self.fade_out = fade_out
        self.samples = _pcm(samples)
        self.sample_rate = _positive(sample_rate, "Sample rate")
        self.duration = len(self.samples) / self.sample_rate
        kwargs.setdefault("run_time", self.duration)
        kwargs.setdefault("rate_func", linear)
        super().__init__(display, **kwargs)

    def interpolate_mobject(self, alpha):
        seconds = self.get_sub_alpha(alpha, 0, 1) * self.duration
        gain = (
            min(1, max(0, (self.duration - seconds) / self.fade_out))
            if self.fade_out
            else 1
        )
        self.mobject._frame(self.samples, seconds, self.sample_rate, gain)


def _window(data, end, n):
    """End-aligned PCM window with zero padding, including before beat zero."""
    result = np.zeros(n)
    a, b = max(0, end - n), min(len(data), end)
    if b > a:
        result[a - end + n : b - end + n] = data[a:b]
    return result


class AudioWaveform(_SampleView, _Trace):
    """An oscilloscope with optional rising-zero-crossing alignment."""

    def __init__(
        self,
        *,
        length: float = 6,
        amplitude: float = 0.65,
        window: float = 0.025,
        gain: float = 1,
        trigger: bool = True,
        resolution: int = 384,
        color=BLUE,
        stroke_width: float = 3,
        axis_color=SLATE,
        axis_width: float = 1.4,
        show_axis: bool = True,
        **kwargs: Any,
    ):
        self.window = _positive(window, "Window")
        self.gain = _positive(gain, "Gain")
        self.trigger = trigger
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

    def _frame(self, data, seconds, rate, gain=1):
        n = max(2, round(rate * self.window))
        extra = n if self.trigger else 0
        block = _window(data, round(seconds * rate), n + extra)
        start = extra
        if extra:
            crosses = np.flatnonzero((block[:extra] <= 0) & (block[1 : extra + 1] > 0))
            if len(crosses):
                start = crosses[-1] + 1
        values = np.interp(self.x * (n - 1), np.arange(n), block[start : start + n])
        self._plot(gain * np.clip(self.gain * values, -1, 1))


class FrequencySpectrum(_SampleView, _Trace):
    """A linear-frequency FFT plot. Labels and guides are specified in Hz."""

    def __init__(
        self,
        *,
        length: float = 6,
        amplitude: float = 1.25,
        min_hz: float = 0,
        max_hz: float = 1200,
        window: float = 0.12,
        gain: float = 1,
        decibels: bool = False,
        floor_db: float = -54,
        ticks: Sequence[float] = (),
        label_size: float = 0.2,
        show_labels: bool = True,
        show_guides: bool = True,
        label_color=MUTED,
        guide_color=SLATE,
        color=BRASS,
        fill_opacity: float = 0.2,
        resolution: int = 384,
        stroke_width: float = 3,
        axis_color=SLATE,
        axis_width: float = 1.4,
        show_axis: bool = True,
        **kwargs: Any,
    ):
        self.max_hz = _positive(max_hz, "Maximum frequency")
        if not 0 <= min_hz < max_hz:
            raise ValueError("Use an increasing nonnegative frequency range")
        self.min_hz = min_hz
        self.window = _positive(window, "Window")
        self.gain = _positive(gain, "Gain")
        if not isfinite(floor_db) or floor_db >= 0 or not 0 <= fill_opacity <= 1:
            raise ValueError("Choose a negative dB floor and opacity in [0,1]")
        self.floor_db = floor_db
        self.decibels = decibels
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
        # Keep the invisible height reference within the one-sided plot.
        self.normal.scale(0.5).shift(amplitude * 0.5 * UP)
        self._scale = 1
        self.area = VMobject(
            fill_color=color, fill_opacity=fill_opacity, stroke_width=0
        )
        self.guides = VGroup()
        self.labels = VGroup()
        for hz in ticks:
            if not min_hz <= hz <= max_hz:
                raise ValueError("Spectrum tick is outside the visible range")
            p = self.axis.point_from_proportion((hz - min_hz) / (max_hz - min_hz))
            if show_guides:
                self.guides.add(
                    Line(
                        p,
                        p + amplitude * UP,
                        color=guide_color,
                        stroke_width=1.2,
                        stroke_opacity=0.65,
                    )
                )
            if show_labels:
                self.labels.add(
                    Text(f"{hz:g}", color=label_color)
                    .scale_to_fit_height(label_size)
                    .next_to(p, DOWN, buff=0.12)
                )
        self.add_to_back(self.guides, self.area)
        self.add(self.labels)
        self.peak_hz = None

    def _frame(self, data, seconds, rate, gain=1):
        if self.max_hz > rate / 2:
            raise ValueError("Maximum frequency exceeds Nyquist")
        n = max(8, round(self.window * rate))
        taper = np.hanning(n)
        signal = _window(data, round(seconds * rate), n) * taper
        fft_size = 1 << (4 * n - 1).bit_length()
        magnitude = np.abs(np.fft.rfft(signal, fft_size)) * 2 / taper.sum()
        magnitude[0] *= 0.5
        freq = np.fft.rfftfreq(fft_size, 1 / rate)
        limit = np.searchsorted(freq, self.max_hz, side="right")
        start = np.searchsorted(freq, self.min_hz)
        if start >= limit:
            raise ValueError(
                "Increase the spectrum window to resolve this frequency range"
            )
        peak = int(start + np.argmax(magnitude[start:limit]))
        self.peak_hz = float(freq[peak]) if magnitude[peak] > 1e-9 else None
        values = (
            np.interp(
                self.min_hz + self.x * (self.max_hz - self.min_hz), freq, magnitude
            )
            * self.gain
        )
        if self.decibels:
            values = 1 + 20 * np.log10(np.maximum(values, 1e-12)) / abs(self.floor_db)
        values = gain * np.clip(values, 0, 1)
        self._plot(values)
        self.area.set_points_as_corners(
            np.vstack(
                [
                    self.axis.get_start(),
                    self._points(values),
                    self.axis.get_end(),
                    self.axis.get_start(),
                ]
            )
        )


class ScanWaveforms(Animation):
    """Sweep across equal fractions of one or more sampled waveform windows."""

    def __init__(
        self,
        *waves: AudioWaveform,
        radius: float = 0.075,
        color=PAPER,
        fade_fraction: float = 0.07,
        start: float = 0,
        end: float = 1,
        dot_config: dict | None = None,
        **kwargs: Any,
    ):
        if (
            not waves
            or not 0 <= start <= 1
            or not 0 <= end <= 1
            or not 0 <= fade_fraction <= 0.5
        ):
            raise ValueError(
                "Provide waveforms, endpoints in [0,1] and a fade of at most half the scan"
            )
        self.waves = waves
        self.start, self.end = start, end
        self.fade_fraction = fade_fraction
        dots = VGroup(
            *(
                Dot(
                    **{
                        "color": color,
                        "radius": _positive(radius, "Dot radius"),
                        **(dot_config or {}),
                    }
                )
                for _ in waves
            )
        )
        kwargs.setdefault("remover", True)
        kwargs.setdefault("rate_func", linear)
        self.layers = [_Layer(dot) for dot in dots]
        for layer in self.layers:
            layer.reveal(0)
        super().__init__(dots, **kwargs)

    def interpolate_mobject(self, alpha):
        t = float(np.clip(self.get_sub_alpha(alpha, 0, 1), 0, 1))
        x = self.start + (self.end - self.start) * t
        opacity = (
            min(t / self.fade_fraction, (1 - t) / self.fade_fraction, 1)
            if self.fade_fraction
            else 1
        )
        for layer, wave in zip(self.layers, self.waves, strict=True):
            # Each sampled segment has equal duration but a different arc length.
            n = wave.trace.get_num_curves()
            if n:
                index = min(int(n * x), n - 1)
                point = wave.trace.get_nth_curve_function(index)(n * x - index)
                layer.mob.move_to(point)
                layer.reveal(opacity)
            else:
                layer.reveal(0)
