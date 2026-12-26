"""Drum parts and diagrams that share the timing of a pitched lesson."""

from __future__ import annotations

from dataclasses import replace
from math import ceil, isfinite

import numpy as np

from manim.animation.animation import Animation
from manim.constants import DOWN, LEFT, RIGHT, UP
from manim.mobject.geometry.arc import Circle, Dot, Ellipse
from manim.mobject.geometry.line import Line
from manim.mobject.geometry.polygram import Rectangle
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup
from manim.utils.color import ManimColor, interpolate_color
from manim.utils.rate_functions import linear

from .audio import DrumKit, InstrumentTrack
from .palette import BLUE, BOARD, BRASS, MUTED, PAPER, SAGE, SLATE
from .pulse import RhythmPattern
from .timing import MusicEvent, MusicTimeline, _positive

_PITCH = {"kick": 36, "snare": 38, "hat": 42}
_NAMES = {"kick": "Kick", "snare": "Snare", "hat": "Hi-hat"}
_COLORS = {"kick": BLUE, "snare": SAGE, "hat": BRASS}


class DrumGroove:
    """One repeating bar. Each named part has its own step resolution."""

    def __init__(
        self,
        patterns=None,
        *,
        beats_per_bar=4,
        beat_unit=4,
        velocity=0.72,
        accent=1,
        levels=None,
        swing=0.5,
        subdivision=0.5,
    ):
        if patterns is None:
            patterns = {"hat": "XxXxXxXx", "snare": "..X...X.", "kick": "X...X..."}
        if not patterns or not set(patterns) <= _PITCH.keys():
            raise ValueError("Choose drum parts from kick, snare and hat")
        self.parts = tuple(patterns)
        self.patterns = {
            name: p if isinstance(p, RhythmPattern) else RhythmPattern(p)
            for name, p in patterns.items()
        }
        self.beats_per_bar, self.beat_unit = beats_per_bar, beat_unit
        self.swing, self.subdivision = swing, subdivision
        self.levels = dict.fromkeys(self.parts, 1.0)
        self.levels.update(levels or {})
        if self.levels.keys() != self.patterns.keys() or not all(
            0 <= v <= 1 for v in self.levels.values()
        ):
            raise ValueError("Give each included drum a level from zero to one")
        self.hits = {}
        for name, pattern in self.patterns.items():
            line = pattern.to_timeline(
                _PITCH[name],
                velocity=velocity,
                accent=accent,
                beats_per_bar=beats_per_bar,
                beat_unit=beat_unit,
            ).swing(swing, subdivision=subdivision)
            self.bar_beats = line.bar_beats
            self.hits[name] = tuple(
                (e.start, e.velocity * self.levels[name])
                for e in line.events
                if e.note is not None
            )

    def select(self, only=None):
        """Check a selection once, preserving the original row order."""
        if only is None:
            return self.parts
        selected = {only} if isinstance(only, str) else set(only)
        if not selected <= self.patterns.keys():
            raise ValueError("Choose parts present in this groove")
        return tuple(name for name in self.parts if name in selected)

    def _check_meter(self, music):
        if (music.beats_per_bar, music.beat_unit) != (
            self.beats_per_bar,
            self.beat_unit,
        ):
            raise ValueError("Use the same meter for the groove and the lead")

    def _events(self, length, only):
        # Let the sound decay to the next attack on that drum, independently
        # of the other lanes. A final rest keeps silent beats on the clock.
        parts = self.select(only)
        events = []
        for bar in range(ceil(length / self.bar_beats)):
            base = bar * self.bar_beats
            for name in parts:
                hits = self.hits[name]
                for i, (start, level) in enumerate(hits):
                    if base + start >= length:
                        continue
                    stop = hits[i + 1][0] if i + 1 < len(hits) else self.bar_beats
                    events.append(
                        MusicEvent(
                            _PITCH[name],
                            base + start,
                            min(base + stop, length) - (base + start),
                            level,
                        )
                    )
        end = max((e.end for e in events), default=0)
        if end < length:
            events.append(MusicEvent(None, end, length - end))
        return tuple(events)

    def to_timeline(self, *, bpm=90, bars=1, tempo_changes=(), only=None):
        """Make a standalone percussion timeline for instrument=DrumKit()."""
        if type(bars) is not int or bars < 1:
            raise ValueError("Bars must be a positive integer")
        return MusicTimeline(
            self._events(self.bar_beats * bars, only),
            bpm=bpm,
            tempo_changes=tuple(tempo_changes),
            beats_per_bar=self.beats_per_bar,
            beat_unit=self.beat_unit,
        )

    def track(self, music, *, only=None, kit=None, volume=0.72):
        """Fit the backing track to the lead, including any partial last bar."""
        self._check_meter(music)
        drums = replace(music, events=self._events(music.beats, only))
        return InstrumentTrack(drums, DrumKit() if kit is None else kit, volume=volume)

    def to_grid(self, **kwargs):
        """Create a drum grid that follows the same swing and meter."""
        return DrumGrid(self, **kwargs)


class _DrumView(VGroup):
    def follow(self, music, *, only=None, **kwargs):
        return FollowDrums(self, music, only=only, **kwargs)

    def seek(self, beat, *, only=None):
        """Preview a beat, including subsequent bars. None clears the display."""
        if beat is not None and not isfinite(beat):
            raise ValueError("Choose a finite beat")
        self.beat = beat
        phase = None if beat is None else beat % self.groove.bar_beats
        self._place(phase, self.groove.select(only))
        return self

    def _strength(self, phase, start, level):
        if phase is None:
            return 0
        age = phase - start
        return (
            level * (1 - max(age, 0) / self.decay) ** 2
            if -1e-9 <= age < self.decay
            else 0
        )


class DrumGrid(_DrumView):
    """A repeating beat ruler with a row of symbols for each instrument."""

    def __init__(
        self,
        groove,
        *,
        length=8,
        row_gap=0.74,
        radius=0.112,
        steps=None,
        colors=None,
        names=None,
        show_names=True,
        show_counts=True,
        counts=None,
        font_size=26,
        text_config=None,
        label_gap=0.38,
        line_color=SLATE,
        line_width=1.6,
        symbol_width=3.5,
        snare_fill=BOARD,
        count_color=MUTED,
        show_cursor=True,
        cursor_color=PAPER,
        cursor_width=2.5,
        decay=0.36,
        ring_scale=1.85,
        ring_width=3,
        **kwargs,
    ):
        self.groove = groove
        self.decay = _positive(decay, "Flash decay")
        self.show_cursor = show_cursor
        length = _positive(length, "Grid length")
        row_gap = _positive(row_gap, "Row gap")
        radius = _positive(radius, "Radius")
        steps = (
            max(len(p.steps) for p in groove.patterns.values())
            if steps is None
            else steps
        )
        if type(steps) is not int or steps < 1:
            raise ValueError("Steps must be a positive integer")
        if counts is None:
            if steps == 2 * groove.beats_per_bar:
                counts = [i // 2 + 1 if i % 2 == 0 else "&" for i in range(steps)]
            else:
                counts = range(1, steps + 1)
        if len(counts) != steps:
            raise ValueError("Supply one count per grid step")
        colors = {**_COLORS, **(colors or {})}
        names = {**_NAMES, **(names or {})}

        def label(value, color):
            return Text(
                str(value),
                **{"font_size": font_size, "color": color, **(text_config or {})},
            )

        self.rows, self.guides, self.labels = VGroup(), VGroup(), VGroup()
        self.symbols, self.rings = VGroup(), VGroup()
        bottom = (len(groove.parts) - 1) * row_gap * DOWN
        ruler = (
            RhythmPattern("x" * steps)
            .to_timeline(
                beats_per_bar=groove.beats_per_bar,
                beat_unit=groove.beat_unit,
            )
            .swing(groove.swing, subdivision=groove.subdivision)
        )
        for i, (value, step) in enumerate(zip(counts, ruler.events, strict=True)):
            x = RIGHT * length * step.start / groove.bar_beats
            line = Line(
                x + 0.32 * row_gap * UP,
                x + bottom + 0.32 * row_gap * DOWN,
                color=line_color,
                stroke_width=line_width,
            )
            strong = (i * groove.beats_per_bar) % steps == 0
            self.guides.add(line.set_stroke(opacity=0.85 if strong else 0.4))
            if show_counts and value is not None:
                self.labels.add(label(value, count_color).next_to(line, UP, buff=0.13))
        self._flashes = []
        for i, name in enumerate(groove.parts):
            left = DOWN * i * row_gap
            self.rows.add(
                Line(
                    left,
                    left + length * RIGHT,
                    color=line_color,
                    stroke_width=line_width,
                )
            )
            if show_names:
                self.labels.add(
                    label(names[name], colors[name]).next_to(left, LEFT, buff=label_gap)
                )
            for start, level in groove.hits[name]:
                point = left + RIGHT * length * (start / groove.bar_beats)
                r = radius * (0.68 + 0.32 * level)
                color = colors[name]
                if name == "hat":
                    mark = VGroup(
                        *(
                            Line(
                                point - r * d,
                                point + r * d,
                                color=color,
                                stroke_width=symbol_width,
                            )
                            for d in (RIGHT + UP, RIGHT + DOWN)
                        )
                    )
                elif name == "snare":
                    mark = Circle(
                        radius=r,
                        color=color,
                        stroke_width=symbol_width,
                        fill_color=snare_fill,
                        fill_opacity=1,
                    ).move_to(point)
                else:
                    mark = Dot(point, radius=r, color=color)
                ring = Circle(
                    radius=radius * ring_scale, color=color, stroke_width=ring_width
                ).move_to(point)
                self.symbols.add(mark)
                self.rings.add(ring)
                self._flashes.append((name, start, level, ring))
        self.cursor = Line(
            UP * 0.32 * row_gap,
            bottom + DOWN * 0.32 * row_gap,
            color=cursor_color,
            stroke_width=cursor_width,
        )
        super().__init__(
            self.rows,
            self.guides,
            self.labels,
            self.cursor,
            self.symbols,
            self.rings,
            **kwargs,
        )
        self.center().seek(None)

    def _place(self, phase, parts):
        offset = 0 if phase is None else phase / self.groove.bar_beats
        self.cursor.set_points_as_corners(
            self.guides[0].get_start_and_end() + offset * self.rows[0].get_vector()
        )
        self.cursor.set_stroke(opacity=float(self.show_cursor and phase is not None))
        for name, start, level, ring in self._flashes:
            ring.set_stroke(
                opacity=self._strength(phase, start, level) if name in parts else 0
            )


class FollowDrums(Animation):
    """Play one repeated drum diagram against the lead's absolute tempo map."""

    def __init__(self, view, music, *, only=None, **kwargs):
        view.groove._check_meter(music)
        self.music = music
        self.parts = view.groove.select(only)
        kwargs.setdefault("rate_func", linear)
        kwargs.setdefault("run_time", music.duration)
        super().__init__(view, **kwargs)

    def interpolate_mobject(self, alpha):
        t = self.get_sub_alpha(alpha, 0, 1)
        beat = self.music.beat_at(t * self.music.duration) if 0 <= t < 1 else None
        self.mobject.seek(beat, only=self.parts)


def _icon(name, color, hardware, width):
    """Return a shell, its playing surface and the hardware in drawing order."""
    shell, fittings = VGroup(), VGroup()

    def line(x1, y1, x2, y2, ink=hardware):
        fittings.add(Line([x1, y1, 0], [x2, y2, 0], color=ink, stroke_width=width))

    def oval(w, h, y, ink=color):
        return Ellipse(
            width=w,
            height=h,
            color=ink,
            stroke_width=width,
            fill_color=BOARD,
            fill_opacity=1,
        ).shift(y * UP)

    if name == "kick":
        shell.add(oval(1.84, 1.84, 0))
        surface = oval(1.57, 1.57, 0)
        for t in np.arange(10) * np.pi / 5:
            direction = np.cos(t) * UP + np.sin(t) * RIGHT
            fittings.add(Dot(0.85 * direction, radius=0.034, color=hardware))
        for s in (-1, 1):
            line(s * 0.78, -0.46, s * 0.99, -0.93)
            line(s * 0.90, -0.93, s * 1.08, -0.93)
        line(0, -0.90, 0, -0.14)
        fittings.add(Dot(radius=0.108, color=hardware))
        fittings.add(
            Rectangle(
                width=0.42,
                height=0.13,
                color=hardware,
                stroke_width=width,
                fill_color=BOARD,
                fill_opacity=1,
            ).shift(0.89 * DOWN)
        )
    elif name == "snare":
        shell.add(oval(2, 0.5, -0.34))
        shell.add(
            Rectangle(
                width=2, height=0.73, stroke_width=0, fill_color=BOARD, fill_opacity=1
            ).shift(0.025 * UP)
        )
        surface = oval(2, 0.5, 0.39)
        for x in (-1, -0.78, -0.32, 0.32, 0.78, 1):
            y = -0.25 * np.sqrt(1 - x * x)
            line(x, 0.39 + y, x, -0.34 + y, color if abs(x) == 1 else hardware)
            if abs(x) < 1:
                for offset in (0.25, -0.20):
                    line(x - 0.045, y + offset, x + 0.045, y + offset)
        line(-0.15, -0.59, -0.31, -0.82)
        line(0.15, -0.59, 0.31, -0.82)
    else:
        for s in (-1, 1):
            line(0, -0.48, s * 0.54, -0.93)
        line(0, -0.93, 0, 0.26)
        line(-0.10, -0.39, 0.10, -0.39)
        shell.add(oval(2.14, 0.29, 0.27))
        surface = oval(2.14, 0.31, 0.56)
        fittings.add(oval(0.55, 0.16, 0.63))
        line(0, 0.65, 0, 0.94)
        line(-0.09, 0.84, 0.09, 0.84)
    return VGroup(shell, surface, fittings), surface


class DrumIcons(_DrumView):
    """Vector percussion drawings. The struck head lights up on each attack."""

    def __init__(
        self,
        groove,
        *,
        order=None,
        colors=None,
        hardware=MUTED,
        width=2.4,
        gap=0.95,
        decay=0.36,
        strength=0.86,
        **kwargs,
    ):
        self.groove = groove
        self.decay = _positive(decay, "Flash decay")
        if not 0 <= strength <= 1 or not isfinite(gap) or gap < 0:
            raise ValueError("Use a strength from 0 to 1 and a nonnegative gap")
        self.strength = strength
        self.order = (
            tuple(name for name in _PITCH if name in groove.parts)
            if order is None
            else tuple(order)
        )
        if (
            not self.order
            or len(set(self.order)) != len(self.order)
            or not set(self.order) <= set(groove.parts)
        ):
            raise ValueError("Choose distinct drum names from this groove")
        self.colors = {
            **_COLORS,
            **{k: ManimColor(v) for k, v in (colors or {}).items()},
        }
        self.heads = {}
        icons = []
        for i, name in enumerate(self.order):
            icon, head = _icon(
                name, self.colors[name], hardware, _positive(width, "Line width")
            )
            self.heads[name] = head
            icons.append(icon.shift(i * (2.14 + gap) * RIGHT))
        super().__init__(*icons, **kwargs)
        self.center().seek(None)

    def _place(self, phase, parts):
        for name, head in self.heads.items():
            level = (
                max(
                    (self._strength(phase, t, v) for t, v in self.groove.hits[name]),
                    default=0,
                )
                if name in parts
                else 0
            )
            head.set_fill(
                interpolate_color(BOARD, self.colors[name], level * self.strength)
            )
