"""Beat-accurate guitar engraving and a movable window for longer phrases."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import groupby
from math import isclose, isfinite
from typing import TYPE_CHECKING, Any, Literal

import numpy as np

from manim.animation.animation import Animation
from manim.constants import DOWN, RIGHT, UP
from manim.mobject.geometry.arc import Dot
from manim.mobject.geometry.line import Line
from manim.mobject.geometry.polygram import Rectangle
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup, VMobject
from manim.utils.color import ParsableManimColor
from manim.utils.rate_functions import linear

from .palette import BLUE
from .tab import TabSystem, _tab_header
from .theory import GuitarNote
from .zoom import _Layer

if TYPE_CHECKING:
    from .timing import MusicTimeline

# Twelve divisions per quarter represent sixteenths and eighth-note triplets.
_VALUES = (48, 36, 24, 18, 12, 9, 6, 3)
_DOTTED = (36, 18, 9)


@dataclass(frozen=True)
class _Column:
    start: int
    ticks: int
    notes: tuple[GuitarNote | int, ...]
    onset: int
    tied: bool


def _ticks(beats):
    value = round(beats * 12)
    if not isclose(value, beats * 12, abs_tol=1e-7, rel_tol=0):
        raise ValueError("Use contiguous sixteenths or complete eighth-note triplets")
    return value


def _columns(timeline, *, guitar_only=True):
    bar = _ticks(timeline.bar_beats)
    columns = []
    expected = 0
    for index, (start, events) in enumerate(
        groupby(timeline.events, key=lambda e: _ticks(e.start))
    ):
        group = tuple(events)
        duration = _ticks(group[0].beats)
        if (
            duration <= 0
            or start != expected
            or any(_ticks(e.beats) != duration for e in group)
        ):
            raise ValueError(
                "Use contiguous notes, explicit rests and equal lengths within chords"
            )
        if guitar_only and any(
            e.note is not None and not isinstance(e.note, GuitarNote) for e in group
        ):
            raise ValueError("Tab requires guitar positions")
        notes = tuple(e.note for e in group if e.note is not None)
        if len(group) > 1 and len(notes) != len(group):
            raise ValueError("Do not combine a rest with other events")
        if guitar_only and len({n.string for n in notes}) != len(notes):
            raise ValueError("A chord can use each string only once")
        if duration != 4 and duration % 3:
            raise ValueError("Use sixteenths or eighth-note triplets")
        expected = start + duration
        offset = start
        while offset < expected:
            remaining = min(expected - offset, bar - offset % bar)
            ticks = (
                4 if duration == 4 else next((d for d in _VALUES if d <= remaining), 0)
            )
            if not ticks or ticks > remaining:
                raise ValueError("Complete the triplet before crossing a bar")
            columns.append(
                _Column(offset, ticks, notes, index, bool(notes and offset > start))
            )
            offset += ticks
    if expected % bar:
        raise ValueError(
            f"Fill each {timeline.beats_per_bar}/{timeline.beat_unit} measure, including rests"
        )
    for i, c in enumerate(columns):
        if c.ticks == 4:
            first = i - (c.start % 12) // 4
            if (
                first < 0
                or first + 3 > len(columns)
                or columns[first].start % 12
                or any(x.ticks != 4 for x in columns[first : first + 3])
            ):
                raise ValueError("Group eighth-note triplets in threes on a beat")
    return columns


def _voice_grid(timeline, *, guitar_only):
    """Keep durations per voice and use their union only for horizontal spacing."""
    if not any(event.voice for event in timeline.events):
        parts = _columns(timeline, guitar_only=guitar_only)
        return (parts,), parts
    starts = sorted({_ticks(e.start) for e in timeline.events})
    onset = {start: i for i, start in enumerate(starts)}
    voices = []
    columns = {}
    busy = {}
    if guitar_only:
        for event in timeline.events:
            if isinstance(event.note, GuitarNote):
                string = event.note.string
                if busy.get(string, 0) > _ticks(event.start):
                    raise ValueError("Overlapping voices cannot share a guitar string")
                busy[string] = _ticks(event.end)
    for voice in range(2):
        events = tuple(e for e in timeline.events if e.voice == voice)
        if not events or _ticks(max(e.end for e in events)) != _ticks(timeline.beats):
            raise ValueError("Fill both voices to the same length with explicit rests")
        part = replace(timeline, events=events)
        offsets = sorted({_ticks(e.start) for e in events})
        line = []
        for c in _columns(part, guitar_only=guitar_only):
            cell = replace(c, onset=onset[offsets[c.onset]])
            line.append(cell)
            columns.setdefault(c.start, []).append(cell)
        voices.append(line)
    grid = []
    ticks = sorted(columns)
    for t, end in zip(ticks, [*ticks[1:], _ticks(timeline.beats)], strict=True):
        cells = columns[t]
        notes = tuple(n for c in cells for n in c.notes)
        grid.append(
            _Column(t, end - t, notes, onset.get(t, cells[0].onset), t not in onset)
        )
    return tuple(voices), grid


def _stroke(points, color, width):
    return VMobject(stroke_color=color, stroke_width=width).set_points_as_corners(
        [x * RIGHT + y * UP for x, y in points]
    )


def _rest(ticks, gap, ink, width):
    """Vector rests, independent of the scene's font."""
    if ticks >= 24:
        return Rectangle(
            width=1.28 * gap,
            height=0.49 * gap,
            fill_color=ink,
            fill_opacity=1,
            stroke_width=0,
        )
    if ticks >= 12:
        mark = _stroke(
            [(-0.27, 1.18), (0.27, 0.58), (-0.17, 0.06), (0.29, -0.46)], ink, width
        )
        curl = VMobject(stroke_color=ink, stroke_width=width)
        curl.start_new_path(0.29 * RIGHT + 0.46 * DOWN)
        curl.add_cubic_bezier_curve_to(
            -0.48 * RIGHT + 0.2 * DOWN,
            -0.55 * RIGHT + 0.67 * DOWN,
            0.08 * RIGHT + 1.05 * DOWN,
        )
        return VGroup(mark, curl).scale_to_fit_height(2.26 * gap)
    mark = VGroup(
        Line(
            0.38 * RIGHT + 0.74 * UP,
            0.18 * RIGHT + 0.86 * DOWN,
            color=ink,
            stroke_width=width,
        )
    )
    for j in range(2 if ticks == 3 else 1):
        p = 0.38 * RIGHT + 0.74 * UP + j * (0.61 * DOWN - 0.21 * RIGHT)
        mark.add(
            Line(p, p - 0.55 * RIGHT - 0.18 * UP, color=ink, stroke_width=width),
            Dot(p - 0.6 * RIGHT - 0.04 * UP, radius=0.18, color=ink),
        )
    return mark.scale_to_fit_height(1.74 * gap)


class _Window:
    """Shared local coordinates for scrolling five- and six-line systems."""

    _first_number = None

    def _setup_window(
        self,
        length,
        spacing,
        header_width,
        bar_padding,
        window_beats,
        cursor_anchor,
        edge_fade,
        ease_beats,
    ):
        self.window_beats = self._total_beats if window_beats is None else window_beats
        if (
            not isfinite(self.window_beats)
            or self.window_beats <= 0
            or not 0 < cursor_anchor < 1
        ):
            raise ValueError(
                "Use a positive window and a cursor anchor between zero and one"
            )
        if any(not isfinite(x) or x < 0 for x in (edge_fade, ease_beats)):
            raise ValueError("Use finite nonnegative fade and easing widths")
        self.cursor_anchor = cursor_anchor
        self.edge_fade = edge_fade
        self.ease_beats = ease_beats
        self.scrolling = self.window_beats < self._total_beats
        self._offset = 0
        self._header_width = header_width
        if length <= self._header_width + 2 * spacing:
            raise ValueError("Provide enough width for the header and notes")
        self._length = length
        full = self._header_width + (length - self._header_width) * max(
            1, self._total_beats / self.window_beats
        )
        # Keep equal beat distances when scrolling, even across a subdivision
        # change. Leave a small lead-in before the first downbeat.
        if self.scrolling:
            full += bar_padding * spacing
        self._full_length = full
        self._moving = []

    def _trim_lines(self):
        for line in self.lines:
            start = line.get_start()
            line.put_start_and_end_on(start, start + self._length * RIGHT)
        delta = (self._full_length - self._length) * RIGHT
        self.end_bar.shift(-delta)
        self.shift(delta / 2)

    def _layout(self, durations, bars, length, spacing, header_width):
        if not self.scrolling:
            return super()._layout(durations, bars, length, spacing, header_width)
        indent = self.bar_padding * spacing
        step = (self._length - header_width) / self.window_beats
        self._locations = [
            (header_width + indent + step * col.start / 12) / length
            for col in self.parts
        ]
        positions = [0]
        for i, col in enumerate(self.parts):
            if col.start and col.start % self._bar_ticks == 0:
                gap = min(indent, step * self.parts[i - 1].ticks / 24)
                positions.append(self._locations[i] * length - gap)
        self._bar_positions = positions
        return positions

    def _raw(self, eighth):
        return (
            np.interp(eighth, self.onsets, [*self._locations, 1.0]) * self._full_length
        )

    def _visible_fraction(self, x):
        return (
            np.clip(x - self._offset, self._header_width, self._length) / self._length
        )

    def _fraction(self, column):
        fraction = super()._fraction(column)
        if not self._moving:
            return fraction
        return self._visible_fraction(fraction * self._full_length)

    def playhead(self, eighth):
        if not self.scrolling:
            return super().playhead(eighth)
        first, last = self.lines[0], self.lines[-1]
        return (
            first.get_start() + last.get_start()
        ) / 2 + first.get_vector() * self._visible_fraction(self._raw(eighth))

    def seek(self, beat: float):
        """Place the window at a quarter-note beat. No audio or scene required."""
        if not isfinite(beat):
            raise ValueError("Beat must be finite")
        if not self.scrolling:
            return self
        self._beat = beat
        left, right = self._header_width, self._length
        anchor = left + self.cursor_anchor * (right - left)
        travel = self._full_length - right
        x = self._raw(beat * 2) - anchor
        # Round both corners of the stop/track/stop motion. Ease the window,
        # never the music clock or the cursor relative to its note.
        ramp = min(
            self.ease_beats * (right - left) / self.window_beats,
            travel / 2,
            max(0, anchor - self._raw(0)),
            right - anchor,
        )
        self._offset = np.clip(x, 0, travel)
        if abs(x) < ramp:
            self._offset = (x + ramp) ** 2 / (4 * ramp)
        elif abs(travel - x) < ramp:
            self._offset = travel - (travel - x + ramp) ** 2 / (4 * ramp)
        origin = self.lines[0].get_start()
        axis = self.lines[0].get_vector() / right
        down = (self.lines[-1].get_start() - origin) / (
            (len(self.lines) - 1) * self._gap
        )
        left = getattr(self, "_clip_start", left)
        fade = self.edge_fade * self._gap
        if self._first_number is not None:
            self._first_number.reveal(max(0, 1 - self._offset / max(fade, 1e-8)))
        for layer, paths, lo, hi, clip, rhythm in self._moving:
            a, b = lo - self._offset, hi - self._offset
            # Clip long beams/ties. Fade compact glyphs as a unit so half a
            # two-digit fret can never be mistaken for another fret.
            distance = min(b - left, right - a) if clip else min(a - left, right - b)
            # At either end of the phrase the window stops. Shorten the
            # fade there so a fully visible first or last glyph stays opaque.
            width = (
                fade
                if clip
                else min(fade, max(0, lo - left), max(0, self._full_length - hi))
            )
            alpha = min(1, max(0, distance / width)) if width else float(distance >= 0)
            if rhythm and not self._show_rhythm:
                alpha = 0
            alpha *= getattr(layer.mob, "_question_opacity", 1)
            layer.reveal(alpha)
            layer.mob.music_visibility = alpha
            for part, points in paths:
                x = np.clip(points[:, 0:1] - self._offset, left, right)
                part.set_points(origin + x * axis - points[:, 1:2] * down)
        return self


class RhythmTab(_Window, TabSystem):
    """One or two voices in a fixed meter, using the same beat clock as MusicScene.

    Pass window_beats to scroll. The header and six lines stay in place while
    the current beat reaches cursor_anchor, a fraction of the available width.
    Supply picking as one "down", "up" or None per onset, including rests.
    """

    def __init__(
        self,
        timeline: MusicTimeline,
        *,
        window_beats: float | None = None,
        cursor_anchor: float = 0.36,
        edge_fade: float = 0.45,
        ease_beats: float = 0.35,
        show_ties: bool = True,
        tie_color: ParsableManimColor | None = None,
        tie_height: float = 0.48,
        rest_color: ParsableManimColor | None = None,
        measure_color: ParsableManimColor | None = None,
        show_rhythm: bool = True,
        rhythm_voice: int = 0,
        voice_colors: Sequence[ParsableManimColor | None] | None = None,
        show_rests: bool = True,
        show_measure_numbers: bool = True,
        picking: Sequence[Literal["up", "down"] | None] | None = None,
        pick_color: ParsableManimColor = BLUE,
        pick_size: float = 0.84,
        pick_offset: float = 0.98,
        show_picking: bool = True,
        beam_beats: float | None = None,
        stem_width: float = 1.85,
        beam_height: float = 0.21,
        rhythm_color: ParsableManimColor | None = None,
        stem_length: float = 1.8,
        show_header: bool = True,
        header_spaces: float | None = None,
        bar_padding: float = 1.24,
        length: float = 13,
        spacing: float = 0.29,
        **kwargs: Any,
    ) -> None:
        self.timeline = timeline
        self.voice_parts, self.parts = _voice_grid(timeline, guitar_only=True)
        if type(rhythm_voice) is not int or not 0 <= rhythm_voice < len(
            self.voice_parts
        ):
            raise ValueError("Select an available rhythm_voice")
        self.rhythm_voice = rhythm_voice
        if voice_colors is None:
            voice_colors = (None,) * len(self.voice_parts)
        if len(voice_colors) != len(self.voice_parts):
            raise ValueError("Choose one tab color per voice")
        if beam_beats is None:
            beam_beats = (
                1.5
                if timeline.beat_unit == 8 and timeline.beats_per_bar % 3 == 0
                else 1
            )
        self._bar_ticks = _ticks(timeline.bar_beats)
        self._total_beats = _ticks(timeline.beats) / 12
        self.event_onsets = tuple(
            sorted({e.start * 2 for e in timeline.events} | {timeline.beats * 2})
        )
        if (
            beam_beats not in (0.5, 1, 1.5, 2, 4)
            or any(
                not isfinite(size) or size <= 0
                for size in (
                    beam_height,
                    stem_width,
                    stem_length,
                    pick_size,
                    tie_height,
                    spacing,
                    length,
                )
            )
            or any(
                not isfinite(value) or value < 0
                for value in (edge_fade, ease_beats, pick_offset)
            )
        ):
            raise ValueError(
                "Use 0.5, 1, 1.5, 2 or 4 beats per beam and positive mark sizes"
            )
        self._clusters = [VGroup() for _ in self.parts]
        self.beam_beats = beam_beats
        self.beam_height = beam_height
        self.stem_width = stem_width
        self.stem_length = stem_length
        self.rhythm_color = rhythm_color
        self._setup_window(
            length,
            spacing,
            _tab_header(show_header, header_spaces) * spacing,
            bar_padding,
            window_beats,
            cursor_anchor,
            edge_fade,
            ease_beats,
        )
        self._show_rhythm = show_rhythm
        super().__init__(
            [c.ticks / 6 for c in self.parts],
            length=self._full_length,
            spacing=spacing,
            show_header=show_header,
            header_spaces=header_spaces,
            bar_padding=bar_padding,
            **kwargs,
        )
        self.ties = VGroup()
        self.rests = VGroup()
        self.picking = VGroup()
        strokes = timeline.picking if picking is None else list(picking)
        if len(strokes) != len(self.event_onsets) - 1 or any(
            s not in (None, "down", "up") for s in strokes
        ):
            raise ValueError("Give one down, up or None per onset, including rests")
        self.directions = tuple(strokes)
        if measure_color is not None:
            self.measure_numbers.set_color(measure_color)
        if not show_measure_numbers:
            self.measure_numbers.set_opacity(0)
        if tie_color is None:
            tie_color = self.ink
        if rest_color is None:
            rest_color = self.ink
        frets = {
            (c.start, n): (v, c)
            for v, line in enumerate(self.voice_parts)
            for c in line
            for n in c.notes
        }
        last = {}
        selected = {c.start: c for c in self.voice_parts[rhythm_voice]}
        for i, col in enumerate(self.parts):
            center = self.position(i)
            for note in col.notes:
                glyph = self.add_fret(note, i)
                self._clusters[i].add(glyph, self.masks[-1])
                voice, cell = frets[col.start, note]
                if voice_colors[voice] is not None:
                    glyph.set_color(voice_colors[voice])
                glyph.music_voice = voice
                glyph.music_column = cell.onset
                glyph.music_interval = (cell.start / 12, (cell.start + cell.ticks) / 12)
                prev = last.get(note)
                last[note] = glyph
                if cell.tied and show_ties:
                    a = prev.get_right() + spacing * (0.12 * RIGHT + 0.27 * UP)
                    b = glyph.get_left() + spacing * (-0.12 * RIGHT + 0.27 * UP)
                    if b[0] <= a[0]:
                        raise ValueError("Increase tab width to fit tied fret numbers")
                    tie = VMobject(stroke_color=tie_color, stroke_width=stem_width)
                    tie.start_new_path(a)
                    tie.add_cubic_bezier_curve_to(
                        a + tie_height * spacing * UP, b + tie_height * spacing * UP, b
                    )
                    self.ties.add(tie)
            stroke = None if col.tied else strokes[col.onset]
            if not col.notes:
                if stroke is not None:
                    raise ValueError("A rest cannot have a pick direction")
                if show_rests and col.start in selected:
                    col = selected[col.start]
                    rest = _rest(
                        col.ticks, spacing, rest_color, 1.65 * stem_width
                    ).move_to(center)
                    if col.ticks >= 24:
                        rest.shift(0.25 * spacing * (UP if col.ticks == 48 else DOWN))
                    rest.set_stroke(self.background, width=4, background=True)
                    self.rests.add(rest)
                    self._clusters[i].add(rest)
                    if col.ticks in _DOTTED:
                        self.rests.add(
                            Dot(
                                rest.get_right() + 0.3 * spacing * RIGHT,
                                radius=0.12 * spacing,
                                color=rest_color,
                            )
                        )
                        self._clusters[i].add(self.rests[-1])
            elif show_picking and stroke and not col.tied:
                points = (
                    [(-0.45, -0.5), (-0.45, 0.5), (0.45, 0.5), (0.45, -0.5)]
                    if stroke == "down"
                    else [(-0.45, 0.5), (0, -0.5), (0.45, 0.5)]
                )
                mark = _stroke(points, pick_color, 1.45 * stem_width)
                self.picking.add(
                    mark.scale_to_fit_height(pick_size * spacing).move_to(
                        center + (2.5 + pick_offset) * spacing * UP
                    )
                )
                self._clusters[i].add(mark)
        self.add(self.ties, self.rests, self.picking)
        if self.scrolling:
            self._make_window()
        else:
            self._rhythm_paint = _Layer(self.rhythm)
        del self._clusters
        self.set_rhythm_visible(show_rhythm)

    @classmethod
    def from_notes(cls, notes, *, durations=None, **kwargs):
        """As in TabSystem, durations here are in eighth notes."""
        from .timing import MusicTimeline

        beats = 1 if durations is None else [d / 2 for d in durations]
        return cls(MusicTimeline.from_notes(notes, beats=beats), **kwargs)

    def _measure_grid(self, durations):
        self.onsets = tuple(c.start / 6 for c in self.parts) + (self._total_beats * 2,)
        return [
            v / 6 for v in range(0, _ticks(self.timeline.beats) + 1, self._bar_ticks)
        ]

    def _meter_mark(self, ink):
        n, d = self.timeline.beats_per_bar, self.timeline.beat_unit
        if (n, d) == (4, 4):
            return super()._meter_mark(ink)
        mark = VGroup(
            *(
                Text(str(k), color=ink, weight="BOLD").scale_to_fit_height(0.9)
                for k in (n, d)
            )
        )
        for digit in mark:
            if digit.width > 0.99:
                digit.stretch_to_fit_width(0.99)
        return mark

    def _rhythm(self, durations):
        parts = self.voice_parts[self.rhythm_voice]
        grid = {c.start: i for i, c in enumerate(self.parts)}
        indices = [grid[c.start] for c in parts]
        gap = self.spacing
        ink = self.ink if self.rhythm_color is None else self.rhythm_color
        self.stems = VGroup()
        self.beams = VGroup()
        self.dots = VGroup()
        self.triplets = VGroup()
        tips = []
        for i, c in enumerate(parts):
            start = self.position(indices[i]) + 3.14 * gap * DOWN
            tip = start + gap * self.stem_length * (0.51 if c.ticks >= 24 else 1) * DOWN
            tips.append(tip)
            if c.notes and c.ticks < 48:
                self.stems.add(
                    Line(start, tip, color=ink, stroke_width=self.stem_width)
                )
                self._clusters[indices[i]].add(self.stems[-1])
                if c.ticks in _DOTTED:
                    self.dots.add(
                        Dot(
                            start + gap * (0.33 * RIGHT + 0.38 * DOWN),
                            radius=0.115 * gap,
                            color=ink,
                        )
                    )
                    self._clusters[indices[i]].add(self.dots[-1])
            if c.ticks == 4 and c.start % 12 == 8:
                mid = (tips[i - 2] + tip) / 2 + gap * 0.68 * DOWN
                glyph = (
                    Text("3", color=ink).scale_to_fit_height(0.65 * gap).move_to(mid)
                )
                self.triplets.add(glyph)

        def eligible(k, level):
            return (
                0 <= k < len(tips)
                and parts[k].notes
                and parts[k].ticks <= (9 if level == 0 else 3)
            )

        def paired(a, b, level):
            return (
                eligible(a, level)
                and eligible(b, level)
                and parts[a].start // self._bar_ticks
                == parts[b].start // self._bar_ticks
                and parts[a].start % self._bar_ticks // (12 * self.beam_beats)
                == parts[b].start % self._bar_ticks // (12 * self.beam_beats)
                and (parts[a].ticks == 4) == (parts[b].ticks == 4)
            )

        for level in range(2):
            for i, tip in enumerate(tips):
                if not eligible(i, level) or paired(i - 1, i, level):
                    continue
                j = i
                while paired(j, j + 1, level):
                    j += 1
                a = tip + gap * (0.1 + 0.4 * level) * UP
                b = tips[j] + gap * (0.1 + 0.4 * level) * UP
                if i == j:
                    if level and paired(i - 1, i, 0):
                        b = a - 0.55 * gap * RIGHT
                    else:
                        b = a + 0.55 * gap * RIGHT
                        if not paired(i - 1, i, 0) and not paired(i, i + 1, 0):
                            flag = VMobject(
                                stroke_color=ink, stroke_width=self.stem_width * 1.6
                            )
                            flag.start_new_path(a)
                            flag.add_cubic_bezier_curve_to(
                                a + 0.6 * gap * UP,
                                b + 0.46 * gap * UP,
                                b + 1.12 * gap * UP,
                            )
                            self._clusters[indices[i]].add(flag)
                            self.beams.add(flag)
                            continue
                beam = Rectangle(
                    width=abs(b[0] - a[0]) + 0.016,
                    height=self.beam_height * gap,
                    fill_color=ink,
                    fill_opacity=1,
                    stroke_width=0,
                )
                self.beams.add(beam.move_to((a + b) / 2))
                if i == j:
                    self._clusters[indices[i]].add(beam)
        return VGroup(*self.stems, *self.beams, *self.dots, *self.triplets)

    def _make_window(self):
        # Record coordinates in the staff's local frame. Recompute from these
        # originals on every seek, including after a scale, rotation or rewind.
        origin = self.lines[0].get_start()
        self._gap = self.spacing
        self._first_number = _Layer(self.measure_numbers[0])
        bounds = {}
        for cluster in self._clusters:
            if len(cluster):
                edges = (cluster.get_left()[0], cluster.get_right()[0])
                for mark in cluster:
                    bounds[mark] = edges
        for group in (
            self.barlines[1:],
            self.measure_numbers[1:],
            self.rhythm,
            self.masks,
            self.numbers,
            self.rests,
            self.ties,
            self.picking,
        ):
            for mark in group:
                paths = [
                    (part, part.points - origin)
                    for part in mark.family_members_with_points()
                ]
                lo, hi = (
                    bounds[mark]
                    if mark in bounds
                    else (mark.get_left()[0], mark.get_right()[0])
                )
                self._moving.append(
                    (
                        _Layer(mark),
                        paths,
                        lo - origin[0],
                        hi - origin[0],
                        mark not in bounds
                        and (group is self.ties or group is self.rhythm),
                        group is self.rhythm,
                    )
                )
        self._trim_lines()

    def _question_symbols(self, numbers, symbol, scale):
        """Give each substitute the original digit's window bounds and local frame."""
        sources = {
            layer.mob: (paths, lo, hi) for layer, paths, lo, hi, _, _ in self._moving
        }
        if any(hasattr(n, "_question_opacity") for n in numbers):
            raise ValueError("Reuse the existing question for these fret numbers")
        symbols = VGroup()
        for number in numbers:
            paths, lo, hi = sources[number]
            # An offscreen digit may be clipped to zero width. Its uncut
            # coordinates were captured when the scrolling window was built.
            points = np.vstack([p for _, p in paths])
            low, high = points.min(axis=0), points.max(axis=0)
            width, height, _ = high - low
            mark = symbol.copy().scale_to_fit_height(height * scale)
            if mark.width > width:
                mark.scale_to_fit_width(width)
            mark.move_to((low + high) / 2).set_z_index(number.z_index)
            if number.is_fixed_in_frame:
                mark.fix_in_frame()
            number._question_opacity = 1
            mark._question_opacity = 0
            symbols.add(mark)
            local = [
                (part, part.points.copy()) for part in mark.family_members_with_points()
            ]
            self._moving.append((_Layer(mark), local, lo, hi, False, False))
        self.add(symbols)
        self.seek(self._beat)
        return symbols

    def set_rhythm_visible(self, visible):
        self._show_rhythm = visible
        if self.scrolling:
            return self.seek(getattr(self, "_beat", 0))
        self._rhythm_paint.reveal(float(visible))
        return self


class _Scroll(Animation):
    """Move a RhythmTab through a beat range, following the tempo map."""

    def __init__(
        self,
        tab,
        *,
        start: float = 0,
        end: float | None = None,
        timeline: MusicTimeline | None = None,
        **kwargs: Any,
    ) -> None:
        self.timeline = tab.timeline if timeline is None else timeline
        end = self.timeline.beats if end is None else end
        if not (
            0 <= start <= self.timeline.beats
            and 0 <= end <= self.timeline.beats
            and start != end
        ):
            raise ValueError("Choose distinct beats inside the timeline")
        self.start_time = self.timeline.seconds_at(start)
        self.span = self.timeline.seconds_at(end) - self.start_time
        kwargs.setdefault("run_time", abs(self.span))
        kwargs.setdefault("rate_func", linear)
        super().__init__(tab, **kwargs)

    def interpolate_mobject(self, alpha):
        t = self.get_sub_alpha(alpha, 0, 1)
        self.mobject.seek(self.timeline.beat_at(self.start_time + t * self.span))


class ScrollTab(_Scroll):
    """Move a RhythmTab through a beat range, following the tempo map."""
