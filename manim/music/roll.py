"""A beat-addressable piano roll drawn in the keyboard's live pitch range."""

from __future__ import annotations

from math import ceil, floor, isfinite

import numpy as np

from manim.animation.animation import Animation
from manim.mobject.geometry.boolean_ops import Intersection
from manim.mobject.geometry.line import Line
from manim.mobject.geometry.polygram import Rectangle
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup, VMobject
from manim.utils.rate_functions import linear

from .palette import BLUE, BOARD, BRASS, MUTED, SLATE
from .piano import _WHITE, PianoKeyboard, _x
from .theory import pitch_name
from .timing import MusicTimeline, _positive


def _outline(width, height, radius):
    """Eight cubic segments. Keep corners round as the visible duration changes."""
    r = min(width / 2, height / 2, radius)
    outer = np.array([(0, 0), (width, 0), (width, height), (0, height)], dtype=float)
    dx = np.array([(1, 0), (0, 1), (-1, 0), (0, -1)])
    dy = np.array([(0, 1), (-1, 0), (0, -1), (1, 0)])
    a = outer + r * dy
    b = outer + r * dx
    end = np.roll(a, -1, axis=0)
    return np.stack(
        (a, a - 0.552285 * r * dy, b - 0.552285 * r * dx, b, b, b, end, end), axis=1
    ).reshape(-1, 2)


def _events(music):
    return tuple(e for e in music.events if e.midi is not None)


def _identity(events):
    return tuple((e.midi, e.voice, e.attack, e.end, e.finger) for e in events)


class PianoRoll(VGroup):
    """Upcoming notes descend to the top of an existing PianoKeyboard.

    Move and scale VGroup(roll, keyboard) together. The roll reads the live
    keyboard range on every seek, including between ZoomKeyboard keyframes.
    Time, window_beats, note_gap and fade_beats are in quarter notes.
    """

    def __init__(
        self,
        timeline: MusicTimeline,
        keyboard: PianoKeyboard,
        *,
        height=2.4,
        window_beats=4,
        voice_colors=(BRASS, BLUE),
        note_width=0.62,
        black_width=0.36,
        corner_radius=0.11,
        note_gap=0.045,
        fade_beats=0.18,
        opacity=0.78,
        active_opacity=1,
        labels=None,
        flats=False,
        label_size=0.36,
        label_color=BOARD,
        label_config=None,
        show_beats=True,
        show_lanes=True,
        show_strike=True,
        subdivisions=1,
        grid_color=SLATE,
        grid_opacity=0.32,
        grid_width=1.1,
        strike_color=MUTED,
        strike_width=2.4,
        **kwargs,
    ):
        self.timeline = timeline
        self.keyboard = keyboard
        self.window_beats = _positive(window_beats, "Window length")
        self.voice_colors = tuple(voice_colors)
        if len(self.voice_colors) != 2:
            raise ValueError("Provide upper and lower voice colors")
        if type(subdivisions) is not int or subdivisions < 1:
            raise ValueError("Subdivisions must be a positive integer")
        if labels not in (None, "fingers", "notes"):
            raise ValueError("Choose notes, fingers or None for roll labels")
        if any(
            not 0 <= value <= 1 for value in (opacity, active_opacity, grid_opacity)
        ):
            raise ValueError("Opacities must be between zero and one")
        if any(not 0 < value <= 1 for value in (note_width, black_width, label_size)):
            raise ValueError("Widths and label size must be fractions of a white key")
        if any(
            not isfinite(value) or value < 0
            for value in (corner_radius, note_gap, fade_beats)
        ):
            raise ValueError(
                "Corner radius, note gap and edge fade must be nonnegative"
            )
        self._widths = (note_width, black_width)
        self._radius = corner_radius
        self._gap = note_gap
        self._fade = fade_beats
        self._opacity = opacity
        self._active = active_opacity
        self._label_size = label_size
        self._grid_opacity = grid_opacity
        self._subdivisions = subdivisions
        self._step = timeline.pulse_beats / subdivisions
        self._notes = _events(timeline)
        self._identity = _identity(self._notes)
        tr, tl, bl, _ = keyboard._frame.get_vertices()
        up = (tl - bl) / np.linalg.norm(tl - bl)
        height = _positive(height, "Roll height")
        self.frame = Rectangle(width=1, height=1, stroke_width=0, fill_opacity=0)
        self.frame.set_points_as_corners(
            [tr + height * up, tl + height * up, tl, tr, tr + height * up]
        )
        self.strike = Line(
            tl,
            tr,
            color=strike_color,
            stroke_width=_positive(strike_width, "Strike width"),
        )
        if not show_strike:
            self.strike.set_stroke(opacity=0)

        def rule():
            return Line(
                tl,
                tr,
                stroke_width=_positive(grid_width, "Grid width"),
                color=grid_color,
            )

        self.grid = (
            VGroup(*(rule() for _ in range(ceil(window_beats / self._step) + 1)))
            if show_beats
            else VGroup()
        )
        self.lanes = VGroup()
        self._show_lanes = show_lanes
        self._grid_style = (grid_color, grid_width)
        self.bars = VGroup()
        self.labels = VGroup()
        self._glyphs = []
        cache = {}
        for event in self._notes:
            bar = VMobject(
                stroke_width=0,
                fill_color=self.voice_colors[event.voice],
                fill_opacity=opacity,
            )
            bar.event = event
            self.bars.add(bar)
            value = None
            if labels == "fingers" and event.finger is not None:
                value = str(event.finger or "T")
            elif labels == "notes":
                value = (
                    pitch_name(event.midi, flats=flats)
                    .replace("b", "♭")
                    .replace("#", "♯")
                )
            if value is None:
                self._glyphs.append(None)
            else:
                if value not in cache:
                    cache[value] = Text(
                        value, **{"color": label_color, **(label_config or {})}
                    ).center()
                label = cache[value].copy()
                self.labels.add(label)
                paths = [
                    (m, m.points[:, :2].copy())
                    for m in label.family_members_with_points()
                ]
                self._glyphs.append((label, paths, label.width, label.height))
        super().__init__(
            self.frame,
            self.lanes,
            self.grid,
            self.bars,
            self.labels,
            self.strike,
            **kwargs,
        )
        self.seek(0)

    def _take(self, timeline):
        notes = _events(timeline)
        if (
            self._identity != _identity(notes)
            or timeline.beats != self.timeline.beats
            or (timeline.beat_unit, timeline.beats_per_bar)
            != (self.timeline.beat_unit, self.timeline.beats_per_bar)
        ):
            raise ValueError(
                "The roll requires matching notes, fingers, meter and beat positions"
            )
        return notes

    def seek(self, beat: float, *, timeline: MusicTimeline | None = None):
        """Show a specific beat. Pass a solo or practice timeline to hide muted notes."""
        notes = self._notes if timeline is None else self._take(timeline)
        return self._place(beat, notes)

    def _place(self, beat, notes):
        if not isfinite(beat):
            raise ValueError("Choose a finite beat")
        self.beat = beat
        _, tl, bl, br = self.frame.get_vertices()
        across = br - bl
        rise = tl - bl
        x = across / np.linalg.norm(across)
        y = rise / np.linalg.norm(rise)
        left, right = self.keyboard._visible_range
        unit = np.linalg.norm(across) / (right - left)
        step = np.linalg.norm(rise) / self.window_beats
        if self._show_lanes:
            count = ceil(right) - floor(left)
            color, width = self._grid_style
            while len(self.lanes) < count:
                self.lanes.add(Line(bl, tl, color=color, stroke_width=width))
            for j, line in enumerate(self.lanes):
                lane = floor(left) + 1 + j
                if lane >= right:
                    line.set_stroke(opacity=0)
                    continue
                start = bl + (lane - left) * unit * x
                line.put_start_and_end_on(start, start + rise)
                line.set_stroke(
                    opacity=self._grid_opacity * (1 if lane % 7 == 0 else 0.45)
                )
        for j, line in enumerate(self.grid):
            index = ceil(beat / self._step) + j
            distance = index * self._step - beat
            start = bl + min(self.window_beats, distance) * step * y
            line.put_start_and_end_on(start, start + across)
            major = index % (self.timeline.beats_per_bar * self._subdivisions) == 0
            strength = 1 if major else 0.55 if index % self._subdivisions == 0 else 0.28
            line.set_stroke(
                opacity=self._grid_opacity
                * strength
                * self._edge(self.window_beats - distance)
            )
        for e, bar, glyph in zip(notes, self.bars, self._glyphs, strict=True):
            mid = _x(e.midi)
            w = self._widths[int(e.midi % 12 not in _WHITE)]
            a = max(left, mid - w / 2)
            b = min(right, mid + w / 2)
            onset = e.attack - beat
            start = max(0, onset)
            remaining = e.end - beat
            gap = min(self._gap, max(0, remaining - start) * 0.25)
            stop = min(self.window_beats, remaining - gap)
            if not e.velocity or b <= a or stop <= start:
                bar.set_fill(opacity=0)
                bar.set_points(np.tile(bl, (32, 1)))
                if glyph is not None:
                    glyph[0].set_fill(opacity=0)
                    for mob, points in glyph[1]:
                        mob.set_points(np.tile(bl, (len(points), 1)))
                continue
            width = (b - a) * unit
            height = (stop - start) * step
            corner = bl + (a - left) * unit * x + start * step * y
            path = _outline(width, height, self._radius * unit)
            bar.set_points(corner + path[:, 0:1] * x + path[:, 1:2] * y)
            alpha = self._edge(self.window_beats - start)
            bar.set_fill(
                opacity=alpha * (self._active if e.attack <= beat else self._opacity)
            )
            if glyph is not None:
                label, paths, lw, lh = glyph
                # Travel with the original leading edge, even after the visible
                # bar starts shrinking. A sustained note must not pin its label.
                duration = e.end - e.attack
                full_height = (duration - min(self._gap, duration * 0.25)) * step
                scale = min(
                    unit * self._label_size / lh,
                    0.82 * width / lw,
                    0.82 * full_height / lh,
                )
                h = scale * lh
                offset = onset * step + min(full_height / 2, 0.83 * h)
                top = step * self.window_beats
                visible = -h / 2 < offset < top + h / 2
                center = bl + ((a + b) / 2 - left) * unit * x + offset * y
                label.set_fill(opacity=alpha if visible else 0)
                for mob, points in paths:
                    if not visible:
                        mob.set_points(np.tile(bl, (len(points), 1)))
                        continue
                    mob.set_points(
                        center + scale * (points[:, 0:1] * x + points[:, 1:2] * y)
                    )
                    if offset < h / 2 or offset > top - h / 2:
                        # Clip just the crossing glyphs, including on transparent
                        # overlays where a black masking rectangle would show.
                        clipped = Intersection(mob, self.frame)
                        mob.set_points(
                            clipped.points
                            if clipped.has_points()
                            else np.tile(bl, (len(points), 1))
                        )
        return self

    def _edge(self, remaining):
        if remaining <= 0:
            return 0
        return min(1, remaining / self._fade) if self._fade else 1

    def follow(self, timeline=None, *, start=0, end=None, **kwargs):
        """Animate a beat interval in either direction at the written tempo."""
        return ScrollPianoRoll(self, timeline=timeline, start=start, end=end, **kwargs)


class ScrollPianoRoll(Animation):
    """A seekable piano-roll animation with the same tempo map as MusicScene."""

    def __init__(self, roll: PianoRoll, *, timeline=None, start=0, end=None, **kwargs):
        self.timeline = roll.timeline if timeline is None else timeline
        self._notes = roll._take(self.timeline)
        end = self.timeline.beats if end is None else end
        if not (
            isfinite(start)
            and isfinite(end)
            and start != end
            and max(start, end) <= self.timeline.beats
        ):
            raise ValueError("Choose distinct beats at or before the end of the phrase")
        self.begin_time = self.timeline.seconds_at(start)
        self.span = self.timeline.seconds_at(end) - self.begin_time
        kwargs.setdefault("run_time", abs(self.span))
        kwargs.setdefault("rate_func", linear)
        super().__init__(roll, **kwargs)

    def interpolate_mobject(self, alpha):
        t = self.get_sub_alpha(alpha, 0, 1)
        beat = self.timeline.beat_at(self.begin_time + t * self.span)
        self.mobject._place(beat, self._notes)
