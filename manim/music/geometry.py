"""Pitch-class geometry shared by harmonic diagrams and comparisons."""

from __future__ import annotations

import numpy as np

from manim.animation.transform import Transform
from manim.constants import DOWN, PI, RIGHT, TAU
from manim.mobject.geometry.arc import Circle, Dot
from manim.mobject.geometry.line import Line
from manim.mobject.geometry.polygram import Polygon
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup

from .harmony import Chord, Scale
from .palette import BLUE, BOARD, BRASS, MUTED, PAPER, SAGE, WIRE
from .theory import _pitch_class, pitch_name


def _tag(mob, note):
    mob.music_note, mob.music_column = note, None
    return mob


def _name(s):
    return s.replace("b", "♭").replace("#", "♯")


class ChromaticCircle(VGroup):
    """Twelve equal semitone steps. Construct polygons after positioning the circle."""

    def __init__(
        self,
        radius=2.4,
        *,
        start="C",
        clockwise=True,
        rotation=0,
        flats=False,
        labels=True,
        label_radius=1.19,
        show_ticks=True,
        dot_radius=0.077,
        line_color=WIRE,
        stroke_width=2,
        color=BLUE,
        label_color=PAPER,
        font_size=26,
        text_config=None,
        **kwargs,
    ):
        if min(radius, dot_radius, label_radius) <= 0:
            raise ValueError("Radii must be positive")
        self.rim = Circle(radius=radius, color=line_color, stroke_width=stroke_width)
        self.dots = VGroup()
        self.labels = VGroup()
        self.step = (-1 if clockwise else 1) * TAU / 12
        self.ticks = VGroup()
        for i in range(12):
            angle = PI / 2 + rotation + self.step * (i - _pitch_class(start))
            ray = np.array([np.cos(angle), np.sin(angle), 0])
            name = pitch_name(i, flats=flats)
            if show_ticks:
                self.ticks.add(
                    Line(
                        0.92 * radius * ray,
                        radius * ray,
                        color=line_color,
                        stroke_width=stroke_width,
                    )
                )
            self.dots.add(_tag(Dot(radius * ray, radius=dot_radius, color=color), name))
            if labels:
                value = labels[i] if isinstance(labels, (list, tuple)) else _name(name)
                label = Text(
                    str(value),
                    **{
                        "font_size": font_size,
                        "color": label_color,
                        **(text_config or {}),
                    },
                )
                self.labels.add(_tag(label.move_to(label_radius * radius * ray), name))
        super().__init__(self.rim, self.ticks, self.dots, self.labels, **kwargs)

    def point(self, note):
        return self.dots[_pitch_class(note)].get_center()

    def polygon(
        self, pattern, *, color=BRASS, fill_opacity=0.14, stroke_width=3, **kwargs
    ):
        notes = pattern.notes if isinstance(pattern, (Chord, Scale)) else pattern
        order = tuple(dict.fromkeys(_pitch_class(n) for n in notes))
        if len(order) < 3:
            raise ValueError("A polygon needs three distinct pitches")
        return Polygon(
            *(self.point(n) for n in order),
            color=color,
            fill_opacity=fill_opacity,
            stroke_width=stroke_width,
            **kwargs,
        )

    def helix(
        self,
        *,
        start=60,
        octaves=2,
        rise=2.2,
        color=BLUE,
        stroke_width=3,
        dot_radius=0.07,
        pattern=None,
        accent=BRASS,
    ):
        """Build a chromatic pitch helix above and below the rim's plane.

        In a ThreeDScene use ReplacementTransform(circle, circle.helix()).
        Looking down the Z axis restores the semitone positions.
        """
        from manim.mobject.graphing.functions import ParametricFunction

        from .theory import _midi_class

        if type(octaves) is not int or octaves < 1 or rise <= 0:
            raise ValueError("Use a positive octave count and rise")
        _midi_class(start)
        count = 12 * octaves
        _midi_class(start + count)
        center = self.rim.get_center()
        x, y, _ = self.point(start) - center

        def position(i):
            c, s = np.cos(self.step * i), np.sin(self.step * i)
            return center + np.array(
                [x * c - y * s, x * s + y * c, rise * (i - count / 2) / 12]
            )

        path = ParametricFunction(
            position, t_range=[0, count, 0.1], color=color, stroke_width=stroke_width
        )
        dots = VGroup()
        for i in range(count + 1):
            paint = (
                accent
                if pattern is not None and (start + i) % 12 in pattern.pitch_classes
                else color
            )
            dots.add(_tag(Dot(position(i), radius=dot_radius, color=paint), start + i))
        return VGroup(path, dots)


class Tonnetz(VGroup):
    """Triangular lattice of fifths (right) and major thirds (up and right)."""

    def __init__(
        self,
        rows=7,
        columns=11,
        *,
        center="C",
        spacing=1,
        flats=False,
        labels=True,
        dot_radius=0.18,
        line_color=WIRE,
        stroke_width=1.5,
        dot_color=BOARD,
        label_color=PAPER,
        font_size=20,
        text_config=None,
        color=BRASS,
        fill_opacity=0.32,
        triangle_config=None,
        **kwargs,
    ):
        if (
            any(type(n) is not int or n < 2 for n in (rows, columns))
            or min(spacing, dot_radius) <= 0
        ):
            raise ValueError("Use at least two rows and columns and positive sizes")
        self.nodes = {}
        self.pitches = {}
        self.lines = VGroup()
        self.labels = VGroup()
        self.dots = VGroup()
        self.triangle_config = {
            "color": color,
            "fill_opacity": fill_opacity,
            "stroke_width": 3,
            **(triangle_config or {}),
        }
        for j in range(-(rows // 2), rows - rows // 2):
            for k in range(-(columns // 2), columns - columns // 2):
                i = k - j // 2
                pc = (_pitch_class(center) + 7 * i + 4 * j) % 12
                pos = spacing * np.array([i + 0.5 * j, j * np.sqrt(3) / 2, 0])
                dot = Dot(pos, radius=dot_radius, color=dot_color)
                self.nodes[i, j], self.pitches[i, j] = dot, pc
                self.dots.add(dot)
                if labels:
                    name = pitch_name(pc, flats=flats)
                    t = Text(
                        _name(name),
                        **{
                            "color": label_color,
                            "font_size": font_size,
                            **(text_config or {}),
                        },
                    )
                    if t.width > 1.8 * dot_radius:
                        t.scale_to_fit_width(1.8 * dot_radius)
                    self.labels.add(_tag(t.move_to(dot), name))
                else:
                    _tag(dot, pitch_name(pc))
                for neighbor in ((i - 1, j), (i, j - 1), (i + 1, j - 1)):
                    if neighbor in self.nodes:
                        self.lines.add(
                            Line(
                                self.nodes[neighbor].get_center(),
                                pos,
                                color=line_color,
                                stroke_width=stroke_width,
                            )
                        )
        super().__init__(self.lines, self.dots, self.labels, **kwargs)
        self.dots.set_z_index(self.z_index + 2)
        self.labels.set_z_index(self.z_index + 3)

    def triangle(self, chord, *, near=None, **kwargs):
        c = Chord.parse(chord)
        if c.kind not in ("major", "minor"):
            raise ValueError("A Tonnetz face requires a major or minor triad")
        reference = self.get_center() if near is None else near
        choices = []
        for (i, j), pc in self.pitches.items():
            if pc != _pitch_class(c.root):
                continue
            third = (i, j + 1) if c.kind == "major" else (i + 1, j - 1)
            face = ((i, j), third, (i + 1, j))
            if all(p in self.nodes for p in face):
                verts = np.array([self.nodes[p].get_center() for p in face])
                choices.append(verts)
        if not choices:
            raise ValueError("Enlarge the lattice to include this chord")
        vertices = min(
            choices, key=lambda v: np.linalg.norm(v.mean(axis=0) - reference)
        )
        return Polygon(*vertices, **{**self.triangle_config, **kwargs}).set_z_index(
            self.z_index + 1
        )

    def transition_to(self, face, chord, *, triangle_config=None, **kwargs):
        """Keep shared vertices still when moving between adjacent faces."""
        from itertools import permutations

        source = face.get_vertices()
        target = self.triangle(
            chord, near=source.mean(axis=0), **(triangle_config or {})
        )
        vertices = min(
            permutations(target.get_vertices()),
            key=lambda v: np.linalg.norm(source - v, axis=1).sum(),
        )
        target.set_points_as_corners([*vertices, vertices[0]])
        return Transform(face, target, **kwargs)


class MusicComparison(VGroup):
    """Align two scales or chords by absolute pitch, or relative to their roots."""

    @classmethod
    def sequences(
        cls,
        first,
        second,
        *,
        titles=("A", "B"),
        match="pitch",
        show_octaves=True,
        **kwargs,
    ):
        """Compare two fingerings, tunings or melodies column by column."""
        from .theory import GuitarNote, _midi_class

        rows = []
        for sequence in (first, second):
            notes = tuple(sequence)
            if not notes:
                raise ValueError("Supply two nonempty sequences")
            for n in notes:
                _midi_class(n.midi if isinstance(n, GuitarNote) else n)
            rows.append(notes)
        if match not in ("position", "pitch", "pitch_class"):
            raise ValueError("Choose position, pitch or pitch_class")
        return cls(
            *rows,
            titles=titles,
            align="column",
            match=match,
            show_octaves=show_octaves,
            **kwargs,
        )

    def __init__(
        self,
        first,
        second,
        *,
        align="pitch",
        highlight="differences",
        labels="notes",
        titles=None,
        spacing=0.79,
        row_gap=1.15,
        colors=(BLUE, SAGE),
        neutral=MUTED,
        title_color=PAPER,
        connect=True,
        font_size=32,
        text_config=None,
        match="pitch",
        show_octaves=True,
        **kwargs,
    ):
        if (
            align not in ("pitch", "interval", "column")
            or highlight not in ("common", "differences", "all")
            or labels not in ("notes", "degrees")
        ):
            raise ValueError("Invalid comparison alignment, highlight or labels")
        if min(spacing, row_gap) <= 0 or len(colors) != 2:
            raise ValueError("Supply two colors and positive spacing")

        def offsets(p):
            root = _pitch_class(first.root if align == "pitch" else p.root)
            return tuple((pc - root) % 12 for pc in p.pitch_classes)

        if align == "column":
            from .link import MusicLink, _midi

            matcher = MusicLink(match=match)
            a, b = tuple(range(len(first))), tuple(range(len(second)))
            self.common = frozenset(
                i
                for i in range(min(len(a), len(b)))
                if matcher._matches(first[i], second[i])
            )
        else:
            a, b = offsets(first), offsets(second)
            self.common = frozenset(a) & frozenset(b)
        self.differences = frozenset(a + b) - self.common
        slots = sorted(set(a + b))
        self.rows = VGroup()
        self.titles = VGroup()
        self.connectors = VGroup()
        opts = text_config or {}
        for i, (p, values) in enumerate(((first, a), (second, b))):
            row = VGroup()
            name = (
                titles[i]
                if titles
                else (
                    "AB"[i]
                    if align == "column"
                    else f"{_name(p.root)} {p.kind.replace('_', ' ')}"
                )
            )
            title = Text(
                name, **{"font_size": font_size * 0.83, "color": title_color, **opts}
            )
            self.titles.add(
                title.move_to(i * row_gap * DOWN).shift(
                    (title.width / 2 + 0.8) * -RIGHT
                )
            )
            for j, n in enumerate(values):
                level = n in self.common
                active = highlight == "all" or (level == (highlight == "common"))
                if align == "column":
                    note = p[j]
                    midi = _midi(note)
                    label = pitch_name(midi) + (
                        str(midi // 12 - 1) if show_octaves else ""
                    )
                else:
                    note = p.notes[j]
                    label = (p.notes if labels == "notes" else p.degrees)[j]
                t = Text(
                    _name(label),
                    **{
                        "font_size": font_size,
                        "color": colors[i] if active else neutral,
                        **opts,
                    },
                )
                pos = spacing * slots.index(n) * RIGHT + i * row_gap * DOWN
                row.add(_tag(t.move_to(pos), note))
                if align == "column":
                    t.music_column = j
                if connect and i == 0 and level:
                    self.connectors.add(
                        Line(
                            pos + 0.26 * row_gap * DOWN,
                            pos + 0.74 * row_gap * DOWN,
                            color=neutral,
                            stroke_width=1.5,
                            stroke_opacity=0.48,
                        )
                    )
            self.rows.add(row)
        super().__init__(self.connectors, self.titles, self.rows, **kwargs)
        self.center()
