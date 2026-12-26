"""Chord symbols, harmonic rhythm and voice leading on a fixed string group."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from itertools import accumulate

import numpy as np

from manim.animation.animation import Animation
from manim.constants import DOWN, RIGHT, UP
from manim.mobject.geometry.line import Arrow, Line
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup, VMobject
from manim.utils.rate_functions import linear, smoothstep

from .guitar import Fretboard
from .harmony import Chord, Key
from .palette import BLUE, BRASS, CLAY, LAVENDER, MUTED, PAPER, SAGE, STAGE
from .theory import _pitch_class
from .timing import MusicEvent, MusicTimeline, _positive
from .zoom import _Layer


def _roman(chord, key):
    root = _pitch_class(chord.root)
    for i, degree in enumerate(("I", "II", "III", "IV", "V", "VI", "VII"), 1):
        if key.scale.pitch_classes[i - 1] != root:
            continue
        if key.chord(i, seventh=len(chord.notes) == 4).kind != chord.kind:
            break
        if "minor" in chord.kind or "diminished" in chord.kind:
            degree = degree.lower()
        return degree + {
            "major7": "maj7",
            "dominant7": "7",
            "minor7": "7",
            "diminished": "°",
            "half_diminished7": "ø7",
        }.get(chord.kind, "")
    return "–"


class ChordProgression(VGroup):
    """A row of chord names with optional analysis and a shared musical clock."""

    def __init__(
        self,
        chords: Iterable[str | Chord],
        *,
        key="C",
        roman_numerals=True,
        numerals=None,
        functions=None,
        tension=None,
        beats=2,
        bpm=90,
        tempo_changes=(),
        repeats=1,
        octave=3,
        arrows=True,
        show_beats=False,
        spacing=2.3,
        font_size=38,
        color=PAPER,
        analysis_color=BLUE,
        arrow_color=MUTED,
        text_config=None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        base = tuple(map(Chord.parse, chords))
        if not base or type(repeats) is not int or repeats < 1:
            raise ValueError("Supply chords and a positive repeat count")
        self.key = Key(key) if isinstance(key, str) else key
        durations = (
            (beats,) * len(base) if isinstance(beats, (float, int)) else tuple(beats)
        )
        data = [durations, numerals, functions, tension]
        if any(v is not None and len(v) != len(base) for v in data):
            raise ValueError("Supply one duration or annotation per chord")
        self.chords = base * repeats
        self.durations = tuple(_positive(d, "Beats") for d in durations) * repeats
        self.starts = tuple(accumulate(self.durations, initial=0))[:-1]
        self.symbols = VGroup()
        self.analysis = VGroup()
        self.arrows = VGroup()
        self.curve = VMobject(color=analysis_color)
        self.numerals = (
            tuple(
                numerals
                if numerals is not None
                else [_roman(c, self.key) for c in base]
            )
            * repeats
        )

        def label(value, size, paint):
            mob = Text(
                str(value), **{"font_size": size, "color": paint, **(text_config or {})}
            )
            if mob.width > 0.7 * spacing:
                mob.scale_to_fit_width(0.7 * spacing)
            return mob

        _positive(spacing, "Spacing")
        for i, c in enumerate(self.chords):
            center = i * spacing * RIGHT
            symbol = label(
                c.symbol.replace("b", "♭").replace("#", "♯"), font_size, color
            ).move_to(center)
            self.symbols.add(symbol)
            below = symbol
            if roman_numerals:
                below = label(
                    self.numerals[i], font_size * 0.74, analysis_color
                ).next_to(symbol, DOWN, buff=0.22)
                self.analysis.add(below)
            if functions is not None:
                self.analysis.add(
                    label(
                        functions[i % len(base)], font_size * 0.55, arrow_color
                    ).next_to(below, DOWN, buff=0.18)
                )
            if show_beats:
                self.analysis.add(
                    label(
                        f"{self.durations[i]:g} beats", font_size * 0.5, arrow_color
                    ).next_to(symbol, UP, buff=0.18)
                )
            if i and arrows:
                self.arrows.add(
                    Arrow(
                        self.symbols[-2].get_right(),
                        symbol.get_left(),
                        buff=0.12 * spacing,
                        stroke_width=2,
                        color=arrow_color,
                        tip_length=0.14,
                    )
                )
        if tension is not None:
            if len(self.chords) < 2 or any(not 0 <= n <= 1 for n in tension):
                raise ValueError(
                    "Use tension values between 0 and 1 for at least two chords"
                )
            self.curve.set_points_as_corners(
                [
                    i * spacing * RIGHT + (1.15 + tension[i % len(base)]) * UP
                    for i in range(len(self.chords))
                ]
            )
        self.add(self.symbols, self.analysis, self.arrows, self.curve).center()
        self.timeline = self._timeline(
            [c.midi_notes(octave) for c in self.chords], bpm, tempo_changes
        )

    def _timeline(self, voicings, bpm, changes):
        return MusicTimeline(
            tuple(
                MusicEvent(n, t, d)
                for notes, t, d in zip(
                    voicings, self.starts, self.durations, strict=True
                )
                for n in notes
            ),
            bpm=bpm,
            tempo_changes=changes,
        )

    def to_guitar_timeline(
        self,
        *,
        diagrams=None,
        directions=("down", "up"),
        spread=0.17,
        diagram_config=None,
    ):
        """Realize the progression on six strings. Repeat the stroke pattern per chord."""
        from .chords import ChordDiagram

        if diagrams is None:
            diagrams = [ChordDiagram(c, **(diagram_config or {})) for c in self.chords]
        diagrams = tuple(diagrams)
        if len(diagrams) != len(self.chords):
            raise ValueError("Supply one guitar diagram per chord, including repeats")
        strokes = (directions,) if isinstance(directions, str) else tuple(directions)
        if not strokes or any(s not in ("down", "up") for s in strokes):
            raise ValueError("Use a nonempty pattern of down and up strokes")
        events = []
        for chord, chart, start, duration in zip(
            self.chords, diagrams, self.starts, self.durations, strict=True
        ):
            if chart.chord.pitch_classes != chord.pitch_classes:
                raise ValueError("Each diagram must match its progression chord")
            step = duration / len(strokes)
            if spread >= step:
                raise ValueError("Spread must be shorter than a stroke")
            for i, direction in enumerate(strokes):
                part = chart.to_timeline(beats=step, direction=direction, spread=spread)
                events.extend(replace(e, start=start + i * step) for e in part.events)
        return replace(self.timeline, events=tuple(events))

    def diagrams(self, *, height=2.2, buff=0.32, **kwargs):
        """Return a separate row of chord charts aligned with the symbols."""
        from .chords import ChordDiagram

        charts = VGroup()
        for chord, symbol in zip(self.chords, self.symbols, strict=True):
            chart = ChordDiagram(chord, **{"show_title": False, **kwargs})
            chart.scale_to_fit_height(height).set_x(symbol.get_x())
            charts.add(chart)
        return charts.shift((self.get_bottom()[1] - buff - charts.get_top()[1]) * UP)

    def follow(self, *, color=BRASS, **kwargs):
        from .link import MusicLink

        link = MusicLink(color=color)
        for i, (symbol, chord) in enumerate(
            zip(self.symbols, self.chords, strict=True)
        ):
            link.bind(symbol, chord.root, column=i)
        return link.follow(self.timeline, **kwargs)


def _cost(a, b):
    return sum(abs(x.fret - y.fret) for x, y in zip(a, b, strict=True))


def _choose(options):
    # Dynamic programming minimizes total travel over the entire progression.
    paths = [(0, (shape,)) for shape in options[0]]
    for choices in options[1:]:
        paths = [
            min(
                (
                    (cost + _cost(path[-1], shape), path + (shape,))
                    for cost, path in paths
                ),
                key=lambda p: p[0],
            )
            for shape in choices
        ]
    return min(paths, key=lambda p: p[0])[1]


class VoiceLeading(Animation):
    """Move one marker per string ahead of each onset and play the chosen pitches.

    Use scene.perform(motion.timeline, motion) for synchronized audio. Distances
    and movement tuples are signed semitones, ordered from bass to treble.
    """

    def __init__(
        self,
        board: Fretboard,
        progression,
        *,
        strings=(1, 2, 3),
        inversions=None,
        first_fret=None,
        last_fret=None,
        max_stretch=None,
        minimize_movement=True,
        transition=0.33,
        colors=(BRASS, BLUE, SAGE, LAVENDER, CLAY, PAPER),
        text_color=STAGE,
        labels="notes",
        trails=True,
        trail_width=3,
        show_distances=False,
        distance_config=None,
        distance_offset=0.52,
        **kwargs,
    ):
        if not 0 < transition <= 1 or not colors or labels not in ("notes", "degrees"):
            raise ValueError(
                "Use transition in (0,1], a color palette and notes or degrees"
            )
        self.board = board
        self.progression = p = (
            progression
            if isinstance(progression, ChordProgression)
            else ChordProgression(progression)
        )
        first = board.first_fret if first_fret is None else first_fret
        last = board.last_fret if last_fret is None else last_fret
        if first < board.first_fret or last > board.last_fret:
            raise ValueError("Keep the voice leading range inside the visible frets")
        strings = tuple(strings)
        choices = (
            tuple(range(len(strings))) if inversions is None else tuple(inversions)
        )
        options = [
            c.guitar_voicings(
                strings,
                first_fret=first,
                last_fret=last,
                max_stretch=max_stretch,
                inversions=choices,
            )
            for c in p.chords
        ]
        if not all(options):
            raise ValueError("No complete voicing fits these strings and fret limits")
        self.voicings = (
            _choose(options) if minimize_movement else tuple(row[0] for row in options)
        )
        self.movements = tuple(
            tuple(y.fret - x.fret for x, y in zip(a, b, strict=True))
            for a, b in zip(self.voicings, self.voicings[1:], strict=False)
        )
        self.timeline = p._timeline(
            self.voicings, p.timeline.bpm, p.timeline.tempo_changes
        )
        self.transition = transition
        self.frames = []
        for shape, c in zip(self.voicings, p.chords, strict=True):
            names = dict(
                zip(
                    c.pitch_classes,
                    c.notes if labels == "notes" else c.degrees,
                    strict=True,
                )
            )
            self.frames.append(
                [
                    board.marker(
                        n,
                        label=names[n.midi % 12],
                        color=colors[j % len(colors)],
                        text_color=text_color,
                    )
                    for j, n in enumerate(shape)
                ]
            )
        self.markers = VGroup(*(m.copy() for m in self.frames[0])).set_z_index(
            board.z_index + 3
        )
        self.distance_offset = distance_offset
        self.trails = VGroup()
        self.distances = VGroup()
        for i, move in enumerate(self.movements):
            lines = VGroup()
            values = VGroup()
            for j, semitones in enumerate(move):
                if not semitones:
                    continue
                a, b = (board.position(self.voicings[k][j]) for k in (i, i + 1))
                paint = colors[j % len(colors)]
                if trails:
                    lines.add(Line(a, b, stroke_width=trail_width, color=paint))
                if show_distances:
                    values.add(
                        Text(
                            f"{semitones:+d}",
                            **{
                                "font_size": 19,
                                "color": paint,
                                **(distance_config or {}),
                            },
                        ).move_to((a + b) / 2 + distance_offset * board.string_step())
                    )
            self.trails.add(lines)
            self.distances.add(values)
        self.layers = [
            _Layer(VGroup(x, y))
            for x, y in zip(self.trails, self.distances, strict=True)
        ]
        for layer in self.layers:
            layer.reveal(0)
        kwargs.setdefault("run_time", self.timeline.duration)
        kwargs.setdefault("rate_func", linear)
        super().__init__(VGroup(self.trails, self.distances, self.markers), **kwargs)

    def interpolate_mobject(self, alpha):
        beat = self.timeline.beat_at(
            self.timeline.duration * self.get_sub_alpha(alpha, 0, 1)
        )
        p = self.progression
        i = max(
            0,
            min(
                len(self.frames) - 1, np.searchsorted(p.starts, beat, side="right") - 1
            ),
        )
        j = min(i + 1, len(self.frames) - 1)
        t = smoothstep(
            np.clip(
                1
                - (p.starts[i] + p.durations[i] - beat)
                / (p.durations[i] * self.transition),
                0,
                1,
            )
        )
        for k, layer in enumerate(self.layers):
            layer.reveal(float(4 * t * (1 - t)) if k == i else 0)
        board = self.board
        if i != j and 0 < t < 1:
            movers = [n for n, move in enumerate(self.movements[i]) if move]
            for k, voice in enumerate(movers):
                start, end = (
                    board._point(self.voicings[step][voice]) for step in (i, j)
                )
                if len(self.trails[i]):
                    self.trails[i][k].put_start_and_end_on(start, end)
                if len(self.distances[i]):
                    self.distances[i][k].move_to(
                        (start + end) / 2 + self.distance_offset * board.string_step()
                    )
        for marker, a, b in zip(
            self.markers, self.frames[i], self.frames[j], strict=True
        ):
            target = a if t < 0.5 else b
            marker.become(target)
            marker.note = target.note
            marker.move_to((1 - t) * board._point(a.note) + t * board._point(b.note))
            size = (
                0.92
                * np.linalg.norm(board.string_step())
                * board._marker_scale(target.note.fret)
            )
            marker.scale_to_fit_width(size)
            if not board._left < target.note.fret <= board._right:
                marker.set_opacity(0)
