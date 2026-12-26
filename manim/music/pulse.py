"""Circular and linear rhythm diagrams on the MusicTimeline clock."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise
from math import isfinite, lcm

import numpy as np

from manim.animation.animation import Animation
from manim.constants import DOWN, PI, RIGHT, TAU, UP
from manim.mobject.geometry.arc import Circle, Dot
from manim.mobject.geometry.line import Line
from manim.mobject.geometry.polygram import Polygon
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup, VMobject
from manim.utils.rate_functions import linear

from .palette import BLUE, BOARD, BRASS, MUTED, PAPER, SLATE
from .theory import GuitarNote
from .timing import MusicEvent, MusicTimeline, _positive


@dataclass(frozen=True)
class RhythmPattern:
    """One bar of equally spaced steps. X accents a hit, x plays it and . rests."""

    steps: str

    def __post_init__(self):
        if (
            not isinstance(self.steps, str)
            or not self.steps
            or set(self.steps) - set("Xx.")
        ):
            raise ValueError("Use a nonempty pattern of X, x and .")

    @classmethod
    def from_groups(cls, *lengths: int) -> RhythmPattern:
        """Start a hit at each group boundary and accent the first."""
        if not lengths or any(type(n) is not int or n < 1 for n in lengths):
            raise ValueError("Supply positive integer group lengths")
        return cls(
            "".join(("x" if i else "X") + "." * (n - 1) for i, n in enumerate(lengths))
        )

    @classmethod
    def euclidean(cls, hits: int, steps: int, *, rotation: int = 0) -> RhythmPattern:
        """Distribute hits as evenly as possible, then rotate the pattern."""
        if (
            type(steps) is not int
            or steps < 1
            or type(hits) is not int
            or not 0 <= hits <= steps
        ):
            raise ValueError(
                "Use an integer hit count between zero and the number of steps"
            )
        result = ["." for _ in range(steps)]
        for i in range(hits):
            result[(i * steps + hits - 1) // hits] = "x" if i else "X"
        return cls("".join(result)).rotate(rotation)

    def rotate(self, steps: int) -> RhythmPattern:
        """Return a cyclic shift. Positive steps delay the pattern."""
        if type(steps) is not int:
            raise ValueError("Rotate by a whole number of steps")
        offset = steps % len(self.steps)
        return type(self)(self.steps[-offset:] + self.steps[:-offset])

    def to_timeline(
        self,
        note: int | GuitarNote = 60,
        *,
        bars: int = 1,
        velocity: float = 0.72,
        accent: float = 1,
        gate: float = 1,
        bpm: float = 90,
        beats_per_bar: int = 4,
        beat_unit: int = 4,
        tempo_changes=(),
    ) -> MusicTimeline:
        """Repeat a pattern, filling the unused fraction of each step with a rest."""
        if type(bars) is not int or bars < 1:
            raise ValueError("Bars must be a positive integer")
        if not 0 <= velocity <= 1 or not 0 <= accent <= 1 or not 0 < gate <= 1:
            raise ValueError("Use levels from 0 to 1 and a gate above 0 up to 1")
        if note is None:
            raise ValueError("Supply a pitch or guitar position")
        if (
            type(beats_per_bar) is not int
            or beats_per_bar < 1
            or type(beat_unit) is not int
            or beat_unit not in (2, 4, 8, 16)
        ):
            raise ValueError("Choose a positive meter with denominator 2, 4, 8 or 16")
        span = beats_per_bar * 4 / beat_unit
        count = len(self.steps)
        events = []
        for i, symbol in enumerate(self.steps * bars):
            start = span * i / count
            end = span * (i + 1) / count
            if symbol != ".":
                stop = end if gate == 1 else start + (end - start) * gate
                events.append(
                    MusicEvent(
                        note, start, stop - start, accent if symbol == "X" else velocity
                    )
                )
                start = stop
            if end > start:
                events.append(MusicEvent(None, start, end - start))
        return MusicTimeline(
            tuple(events),
            bpm=bpm,
            beats_per_bar=beats_per_bar,
            beat_unit=beat_unit,
            tempo_changes=tuple(tempo_changes),
        )


def _attacks(timeline):
    # A chord makes one pulse. Strummed notes retain their separate attacks.
    levels = {}
    for event in timeline.events:
        if event.note is not None:
            key = event.voice, event.attack
            levels[key] = max(levels.get(key, 0), event.velocity)
    return dict(sorted(levels.items()))


def _steps(timeline, attacks):
    # Avoid a dense grid for human timing. Only guides snap, never attacks.
    count = 1
    duration = timeline.beats
    for _, beat in attacks:
        phase = beat / duration
        fraction = Fraction(phase).limit_denominator(48)
        count = lcm(count, fraction.denominator)
        if abs(phase - float(fraction)) > 1e-8 or count > 48:
            return timeline.beats_per_bar
    return count if count > 1 else timeline.beats_per_bar


class _RhythmView(VGroup):
    def __init__(
        self,
        timeline: MusicTimeline,
        *,
        steps=None,
        labels=True,
        voice_colors=(BRASS, BLUE),
        dot_radius=0.105,
        number_hits=False,
        number_color=BOARD,
        number_size=1.1,
        number_config=None,
        line_color=SLATE,
        line_width=2,
        show_ticks=True,
        tick_width=1.6,
        label_color=MUTED,
        font_size=26,
        text_config=None,
        show_cursor=True,
        cursor_color=PAPER,
        cursor_width=2.6,
        flash_color=PAPER,
        flash_scale=1.85,
        flash_width=3,
        decay=0.4,
        **kwargs,
    ):
        self.timeline = timeline
        self.span_beats = timeline.beats
        self._levels = _attacks(timeline)
        self.voices = sorted({e.voice for e in timeline.events})
        self.steps = _steps(timeline, self._levels) if steps is None else steps
        if type(self.steps) is not int or self.steps <= 0:
            raise ValueError("Steps must be a positive integer")
        if len(voice_colors) != 2:
            raise ValueError("Give colors for voices 0 and 1")
        self.voice_colors = tuple(voice_colors)
        self.decay = _positive(decay, "Pulse decay")
        self.show_cursor = show_cursor
        self.lanes = VGroup()
        self.ticks = VGroup()
        self.labels = VGroup()
        self.connections = VGroup()
        self.dots = VGroup()
        self.flashes = VGroup()
        self.numbers = VGroup()
        self._draw_lanes(line_color, _positive(line_width, "Line width"))
        if labels is True:
            labels = range(1, self.steps + 1)
        elif labels is False or labels is None:
            labels = ()
        elif len(labels) != self.steps:
            raise ValueError("Supply one label per step")
        for i in range(self.steps):
            phase = i / self.steps
            start, end, pos = self._guide(phase)
            if show_ticks:
                self.ticks.add(
                    Line(start, end, color=line_color, stroke_width=tick_width)
                )
            if labels and labels[i] is not None:
                label = Text(
                    str(labels[i]),
                    **{
                        "font_size": font_size,
                        "color": label_color,
                        **(text_config or {}),
                    },
                )
                self.labels.add(label.move_to(pos))
        radius = _positive(dot_radius, "Dot radius")
        flash_radius = radius * _positive(flash_scale, "Flash scale")
        counters = [0, 0]
        for voice, attack in self._levels:
            color = self.voice_colors[voice]
            center = self._point(self.voices.index(voice), attack / self.span_beats)
            dot = Dot(center, radius=radius, color=color)
            dot.music_voice, dot.attack = voice, attack
            self.dots.add(dot)
            if number_hits:
                counters[voice] += 1
                digit = Text(
                    str(counters[voice]),
                    **{"color": number_color, **(number_config or {})},
                )
                digit.scale_to_fit_height(
                    _positive(number_size, "Hit number size") * radius
                )
                if digit.width > 1.55 * radius:
                    digit.scale_to_fit_width(1.55 * radius)
                self.numbers.add(digit.move_to(center))
            halo = Circle(
                radius=flash_radius, color=color, stroke_width=flash_width
            ).move_to(center)
            self.flashes.add(
                VGroup(halo, Dot(center, radius=radius, color=flash_color))
            )
        self._connect()
        self.cursor = Line(
            *self._ends(0), stroke_width=cursor_width, color=cursor_color
        )
        super().__init__(
            self.lanes,
            self.ticks,
            self.connections,
            self.labels,
            self.cursor,
            self.dots,
            self.flashes,
            self.numbers,
            **kwargs,
        )
        self.seek(None)

    def _connect(self):
        pass

    def _take(self, timeline):
        if timeline is self.timeline:
            return self._levels
        levels = _attacks(timeline)
        if levels.keys() != self._levels.keys() or not np.isclose(
            timeline.beats, self.timeline.beats
        ):
            raise ValueError(
                "Rhythm diagrams require matching attacks, voices and length"
            )
        return levels

    def seek(self, beat, *, timeline=None):
        """Preview a quarter-note beat. None restores the unlit diagram."""
        levels = self._levels if timeline is None else self._take(timeline)
        return self._place(beat, levels)

    def _place(self, beat, levels):
        if beat is not None and not isfinite(beat):
            raise ValueError("Beat must be finite")
        self.beat = beat
        active = beat is not None and 0 <= beat < self.span_beats
        phase = beat / self.span_beats if active else 0
        self.cursor.set_points_as_corners(self._ends(phase))
        self.cursor.set_stroke(opacity=float(active and self.show_cursor))
        for (voice, attack), flash in zip(self._levels, self.flashes, strict=True):
            age = beat - attack if active else -1
            level = (
                levels[voice, attack] * (1 - max(0, age) / self.decay) ** 2
                if -1e-10 <= age < self.decay
                else 0
            )
            flash[0].set_stroke(opacity=level)
            flash[1].set_fill(opacity=level)
        return self

    def follow(self, timeline=None, *, start=0, end=None, **kwargs):
        """Play or rewind a beat interval, following the selected tempo map."""
        return FollowRhythm(self, timeline=timeline, start=start, end=end, **kwargs)


class RhythmWheel(_RhythmView):
    """One revolution per phrase, with the upper part on the outside."""

    def __init__(
        self,
        timeline,
        *,
        radius=2,
        inner_ratio=0.64,
        rotation=0,
        clockwise=True,
        label_radius=1.2,
        tick_length=0.065,
        connect=True,
        polygon_opacity=0.08,
        connection_width=2.5,
        **kwargs,
    ):
        self._radius = _positive(radius, "Radius")
        if not 0 < inner_ratio < 1 or not 0 <= polygon_opacity <= 1:
            raise ValueError(
                "Use an inner ratio between 0 and 1 and a valid fill opacity"
            )
        self._ratio = inner_ratio
        self._angle = PI / 2 + rotation
        self._direction = -1 if clockwise else 1
        self._label_radius = _positive(label_radius, "Label radius")
        self._tick = _positive(tick_length, "Tick length")
        self._connect_dots = connect
        self._opacity = polygon_opacity
        self._connection_width = connection_width
        super().__init__(timeline, **kwargs)

    def _draw_lanes(self, color, width):
        for i in range(len(self.voices)):
            self.lanes.add(
                Circle(
                    radius=self._radius * self._ratio**i,
                    color=color,
                    stroke_width=width,
                )
            )

    def _point(self, i, phase):
        # The circle's local axes follow shifts, rotation and scaling.
        lane = self.lanes[i]
        origin = lane.get_center()
        x = lane.get_start() - origin
        y = lane.point_from_proportion(0.25) - origin
        angle = self._angle + self._direction * TAU * phase
        return origin + np.cos(angle) * x + np.sin(angle) * y

    def _guide(self, phase):
        ray = self._point(0, phase)
        return ray * (1 - self._tick), ray * (1 + self._tick), ray * self._label_radius

    def _ends(self, phase):
        center = self.lanes[0].get_center()
        return center, self._point(0, phase)

    def _connect(self):
        if not self._connect_dots:
            return
        for voice in self.voices:
            points = [dot.get_center() for dot in self.dots if dot.music_voice == voice]
            style = {
                "color": self.voice_colors[voice],
                "stroke_width": self._connection_width,
            }
            if len(points) == 2:
                self.connections.add(Line(*points, **style))
            elif len(points) > 2:
                self.connections.add(
                    Polygon(*points, fill_opacity=self._opacity, **style)
                )


class RhythmGrid(_RhythmView):
    """Time runs left to right. Positive bounce_height draws parabolic hops."""

    def __init__(
        self,
        timeline,
        *,
        length=6,
        row_gap=0.85,
        tick_length=0.14,
        label_gap=0.46,
        cursor_padding=0.24,
        bounce_height=0,
        ball_radius=0.08,
        ball_color=None,
        show_arcs=True,
        arc_width=2,
        arc_opacity=0.55,
        **kwargs,
    ):
        self._length = _positive(length, "Grid length")
        self._gap = _positive(row_gap, "Row spacing")
        self._tick = _positive(tick_length, "Tick length")
        self._label_gap = _positive(label_gap, "Label gap")
        self._pad = _positive(cursor_padding, "Cursor padding")
        if (
            not isfinite(bounce_height)
            or bounce_height < 0
            or not 0 <= arc_opacity <= 1
        ):
            raise ValueError(
                "Use a nonnegative bounce height and an opacity between 0 and 1"
            )
        self.arcs = VGroup()
        self.balls = VGroup()
        self._hops = []
        super().__init__(timeline, **kwargs)
        if not bounce_height:
            return
        for i, voice in enumerate(self.voices):
            beats = [t for v, t in self._levels if v == voice]
            if not beats:
                continue
            # Only complete an extra hop when the next cycle begins on a hit.
            if beats[0] == 0:
                beats.append(self.span_beats)
            color = self.voice_colors[voice]
            ball = Dot(
                self._point(i, 0),
                radius=_positive(ball_radius, "Ball radius"),
                color=color if ball_color is None else ball_color,
            ).set_fill(opacity=0)
            ball.lane_index = i
            self.balls.add(ball)
            for start, end in pairwise(beats):
                a, b = (self._point(i, t / self.span_beats) for t in (start, end))
                # The cubic's horizontal component is linear in time. Its
                # vertical component is 4 h t (1 - t) for constant acceleration.
                peak = 4 / 3 * bounce_height * UP
                arc = VMobject(
                    stroke_color=color,
                    stroke_width=arc_width,
                    stroke_opacity=arc_opacity if show_arcs else 0,
                )
                arc.set_points(
                    np.array([a, a + (b - a) / 3 + peak, b - (b - a) / 3 + peak, b])
                )
                self.arcs.add(arc)
                self._hops.append((voice, start, end, arc, ball))
        self.add_to_back(self.arcs)
        # A landing must never cover the printed count.
        self.add(self.balls, self.numbers)

    def _place(self, beat, levels):
        super()._place(beat, levels)
        for ball in self.balls:
            ball.move_to(self.lanes[ball.lane_index].get_start()).set_fill(opacity=0)
        if beat is None:
            return self
        for voice, start, end, arc, ball in self._hops:
            if start <= beat < end and levels[voice, start]:
                t = (beat - start) / (end - start)
                ball.move_to(arc.point_from_proportion(t)).set_fill(opacity=1)
        return self

    def _draw_lanes(self, color, width):
        for i in range(len(self.voices)):
            self.lanes.add(
                Line(
                    -RIGHT * self._length / 2,
                    RIGHT * self._length / 2,
                    color=color,
                    stroke_width=width,
                ).shift(i * self._gap * DOWN)
            )

    def _point(self, i, phase):
        return self.lanes[i].point_from_proportion(phase)

    def _guide(self, phase):
        top = self._point(0, phase)
        bottom = self._point(-1, phase)
        return (
            top + self._tick * UP,
            bottom + self._tick * DOWN,
            top + self._label_gap * UP,
        )

    def _ends(self, phase):
        top = self._point(0, phase)
        bottom = self._point(-1, phase)
        axis = self.lanes[0].get_vector() / self._length
        up = np.array([-axis[1], axis[0], 0])
        return top + self._pad * up, bottom - self._pad * up


class FollowRhythm(Animation):
    """Seek a rhythm view in either direction without accumulating frame error."""

    def __init__(self, view, *, timeline=None, start=0, end=None, **kwargs):
        self.timeline = view.timeline if timeline is None else timeline
        self._levels = view._take(self.timeline)
        end = self.timeline.beats if end is None else end
        if start == end or not (
            0 <= start <= self.timeline.beats and 0 <= end <= self.timeline.beats
        ):
            raise ValueError("Select distinct beats inside the phrase")
        self._end_beat = end
        self._start = self.timeline.seconds_at(start)
        self._span = self.timeline.seconds_at(end) - self._start
        kwargs.setdefault("run_time", abs(self._span))
        kwargs.setdefault("rate_func", linear)
        super().__init__(view, **kwargs)

    def interpolate_mobject(self, alpha):
        t = self.get_sub_alpha(alpha, 0, 1)
        beat = (
            self._end_beat
            if t == 1
            else self.timeline.beat_at(self._start + self._span * t)
        )
        self.mobject._place(beat, self._levels)
