"""Fretted chord shapes. Public fret and finger tuples run from low E to high E."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import numpy as np

from manim.animation.composition import AnimationGroup, Succession
from manim.animation.creation import Create
from manim.animation.fading import FadeIn, FadeOut
from manim.animation.transform import ReplacementTransform
from manim.constants import DOWN, LEFT, RIGHT, UP
from manim.mobject.geometry.arc import Circle, Dot
from manim.mobject.geometry.line import Line
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup

from .annotations import _visible
from .guitar import Fretboard
from .harmony import Chord
from .palette import BLUE, BRASS, CLAY, LAVENDER, MUTED, PAPER, SAGE, STAGE, WIRE
from .theory import STANDARD_TUNING, GuitarNote, _midi_class, _pitch_class, pitch_name

# X is muted. Default left-hand fingers use 1 for the index.
_OPEN = {
    "C": ("x32010", "032010"),
    "A": ("x02220", "001230"),
    "G": ("320003", "320004"),
    "E": ("022100", "023100"),
    "D": ("xx0232", "000132"),
    "Am": ("x02210", "002310"),
    "Em": ("022000", "023000"),
    "Dm": ("xx0231", "000231"),
    "C7": ("x32310", "032410"),
    "G7": ("320001", "320001"),
    "D7": ("xx0212", "000213"),
    "A7": ("x02020", "002030"),
    "E7": ("020100", "020100"),
    "Am7": ("x02010", "002010"),
    "Em7": ("020000", "020000"),
    "Dm7": ("xx0211", "000211"),
    "Cmaj7": ("x32000", "032000"),
    "Dmaj7": ("xx0222", "000111"),
    "Amaj7": ("x02120", "002130"),
}


def _shape(chord, shape=None, octave=0):
    if shape is None:
        candidates = [s for s in _OPEN if Chord.parse(s).kind == chord.kind]
        if not candidates:
            raise ValueError("Supply explicit positions for this chord quality")
        shape = min(
            candidates,
            key=lambda s: (_pitch_class(chord.root) - _pitch_class(s[0])) % 12,
        )
    if shape not in _OPEN or Chord.parse(shape).kind != chord.kind:
        raise ValueError("Choose a compatible open shape or supply positions")
    offset = (_pitch_class(chord.root) - _pitch_class(shape[0])) % 12 + 12 * octave
    pattern, fingers = _OPEN[shape]
    positions = tuple(None if f == "x" else int(f) + offset for f in pattern)
    barres = ()
    if offset:
        open_strings = [6 - i for i, f in enumerate(pattern) if f == "0"]
        if len(open_strings) > 1:
            barres = ((offset, max(open_strings), min(open_strings)),)
        fingers = {
            "E": "134211",
            "Em": "134111",
            "A": "013331",
            "Am": "013421",
            "C": "043121",
            "D": "001243",
            "G": "431112",
        }.get(shape)
    return positions, fingers, barres


def _text(value, height, color, options):
    label = Text(str(value).replace("#", "♯"), **{"color": color, **options})
    return label.scale_to_fit_height(height)


class ChordDiagram(VGroup):
    """Vertical six-string chord chart. Positions are relative to the capo.

    The title is the sounding chord. With custom tuning provide explicit frets
    and six open MIDI pitches from low to high. Barres are (fret,string,string).
    """

    def __init__(
        self,
        chord: Chord | str,
        *,
        positions=None,
        fingers=None,
        shape=None,
        barres=None,
        tuning=STANDARD_TUNING[::-1],
        capo=0,
        left_handed=False,
        first_fret=None,
        frets=4,
        spacing=0.46,
        fret_height=0.56,
        labels="fingers",
        show_open=True,
        show_muted=True,
        show_title=True,
        show_fret=True,
        title=None,
        show_capo=True,
        show_strings=False,
        color=BLUE,
        root_color=BRASS,
        grid_color=WIRE,
        text_color=PAPER,
        ink=STAGE,
        finger_colors=None,
        dot_radius=0.36,
        stroke_width=2,
        nut_width=6,
        barre_width=13,
        text_config=None,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.chord = Chord.parse(chord)
        self.capo = capo
        tuning = tuple(tuning)
        if len(tuning) != 6 or type(capo) is not int or not 0 <= capo <= 24:
            raise ValueError("Use six MIDI pitches and a capo between 0 and 24")
        for midi in tuning:
            _midi_class(midi)
        if positions is None:
            if tuning != STANDARD_TUNING[::-1] or self.chord.inversion:
                raise ValueError(
                    "Supply positions for alternate tunings or a specific inversion"
                )
            positions, default_fingers, default_barres = _shape(
                self.chord.transpose(-capo), shape
            )
            if fingers is None:
                fingers = default_fingers
            if barres is None:
                barres = default_barres
        self.positions = tuple(
            None if f in ("x", "X", None) else int(f) if isinstance(f, str) else f
            for f in positions
        )
        if len(self.positions) != 6 or any(
            f is not None and (type(f) is not int or f < 0) for f in self.positions
        ):
            raise ValueError(
                "Provide six nonnegative frets, using None or x for muted strings"
            )
        if labels not in ("fingers", "notes", "degrees", None):
            raise ValueError("Choose fingers, notes, degrees or None")
        if fingers is not None and len(fingers) != 6:
            raise ValueError("Provide one finger per string")
        fretted = [f for f in self.positions if f]
        if first_fret is None:
            first_fret = 1 if max(fretted, default=0) <= frets else min(fretted)
        if (
            type(frets) is not int
            or type(first_fret) is not int
            or min(first_fret, frets, spacing, fret_height, dot_radius) <= 0
            or any(not first_fret <= f < first_fret + frets for f in fretted)
        ):
            raise ValueError("The diagram window must contain all fretted positions")
        self.first_fret = first_fret
        options = text_config or {}
        finger_colors = {str(k): v for k, v in (finger_colors or {}).items()}
        size = spacing * dot_radius

        def x(string):
            return spacing * (string - 3.5) * (1 if left_handed else -1) * RIGHT

        def y(fret):
            return (fret - first_fret + 0.5) * fret_height * DOWN

        self.grid = VGroup(
            *(
                Line(
                    x(s),
                    x(s) + frets * fret_height * DOWN,
                    color=grid_color,
                    stroke_width=stroke_width,
                )
                for s in range(1, 7)
            )
        )
        for i in range(frets + 1):
            nut = i == 0 and first_fret == 1
            self.grid.add(
                Line(
                    x(1),
                    x(6),
                    color=text_color if nut else grid_color,
                    stroke_width=nut_width if nut else stroke_width,
                ).shift(i * fret_height * DOWN)
            )
        self.barres = VGroup()
        for f, s, t in barres or ():
            if not (
                first_fret <= f < first_fret + frets
                and 1 <= s <= 6
                and 1 <= t <= 6
                and s != t
            ):
                raise ValueError("Barre outside diagram")
            self.barres.add(
                Line(x(s) + y(f), x(t) + y(f), color=color, stroke_width=barre_width)
            )
        self.dots = VGroup()
        self.annotations = VGroup()
        self.tuning = tuning[::-1]
        self.fingering = tuple(fingers) if fingers is not None else (None,) * 6
        self.sounding = []
        self.by_string = {}
        pitch_labels = dict(
            zip(self.chord.pitch_classes, self.chord.notes, strict=True)
        )
        degrees = dict(zip(self.chord.pitch_classes, self.chord.degrees, strict=True))
        for i, f in enumerate(self.positions):
            s = 6 - i
            group = VGroup()
            self.by_string[s] = group
            self.dots.add(group)
            above = x(s) + 0.58 * spacing * UP
            if show_strings:
                self.annotations.add(
                    _text(
                        pitch_name(tuning[i]), spacing * 0.39, MUTED, options
                    ).move_to(x(s) + (frets * fret_height + 0.55 * spacing) * DOWN)
                )
            if f is None:
                if show_muted:
                    group.add(
                        _text("×", spacing * 0.37, text_color, options).move_to(above)
                    )
                continue
            midi = tuning[i] + capo + f
            pc = _midi_class(midi)
            note = GuitarNote(s, capo + f) if tuning == STANDARD_TUNING[::-1] else midi
            self.sounding.append(note)
            finger = fingers[i] if fingers is not None else None
            paint = (finger_colors or {}).get(
                str(finger),
                root_color if pc == _pitch_class(self.chord.root) else color,
            )
            if f == 0:
                if show_open:
                    dot = Circle(
                        radius=size * 0.6, color=paint, stroke_width=stroke_width
                    ).move_to(above)
                    dot.music_note, dot.music_column = note, None
                    group.add(dot)
                continue
            dot = Dot(x(s) + y(f), radius=size, color=paint)
            dot.music_note, dot.music_column = note, None
            group.add(dot)
            value = {
                "notes": pitch_labels.get(pc, pitch_name(midi)).replace("b", "♭"),
                "degrees": degrees.get(pc, "?").replace("b", "♭"),
                "fingers": finger,
                None: None,
            }[labels]
            if value not in (None, 0, "0", ""):
                badge = _text(value, size * 1.07, ink, options)
                if badge.width > 1.55 * size:
                    badge.scale_to_fit_width(1.55 * size)
                group.add(badge.move_to(dot).set_z_index(dot.z_index + 1))
        if not self.sounding:
            raise ValueError("At least one string must sound")
        self.sounding = tuple(self.sounding)
        if show_title:
            heading = self.chord.symbol.replace("b", "♭") if title is None else title
            self.annotations.add(
                _text(heading, spacing * 0.81, text_color, options).move_to(
                    1.85 * spacing * UP
                )
            )
        if show_fret and first_fret > 1:
            self.annotations.add(
                _text(first_fret, 0.46 * spacing, text_color, options).move_to(
                    3.24 * spacing * LEFT + y(first_fret)
                )
            )
        if capo and show_capo:
            self.annotations.add(
                _text(f"capo {capo}", spacing * 0.43, text_color, options).next_to(
                    VGroup(self.grid, self.annotations), DOWN, buff=0.3 * spacing
                )
            )
        self.add(self.grid, self.barres, self.dots, self.annotations)
        self.center()

    def to_timeline(self, *, beats=1, direction=None, spread=0.15, **kwargs):
        """Play the diagram with its capo, frets, tuning and assigned fingers."""
        from .timing import MusicEvent, MusicTimeline

        events = []
        for i, fret in enumerate(self.positions):
            if fret is None:
                continue
            finger = str(self.fingering[i])
            number = (
                int(finger)
                if finger in ("1", "2", "3", "4")
                else 0
                if finger == "T"
                else None
            )
            note = GuitarNote(6 - i, fret + self.capo, self.tuning)
            events.append(MusicEvent(note, 0, beats, finger=number))
        phrase = MusicTimeline(events, **kwargs)
        return phrase if direction is None else phrase.strum(direction, spread=spread)

    def to_fretboard(self, board: Fretboard, *, marker_config=None, **kwargs):
        """Animate a vertical chord onto a pre-positioned horizontal board.

        Use animation.target_mobject to access the resulting markers.
        """
        markers = self.fret_markers(board, **(marker_config or {}))
        return ReplacementTransform(self, markers, **kwargs)

    def fret_markers(self, board: Fretboard, **kwargs):
        """Project the fingering onto a guitar neck with the same tuning."""
        return VGroup(
            *(board.marker(e.note, **kwargs) for e in self.to_timeline().events)
        )


class DrawChord(Create):
    """Trace the grid and reveal the fingering in scene order."""

    def __init__(self, diagram, **kwargs):
        kwargs.setdefault("lag_ratio", 0.2)
        super().__init__(diagram, **kwargs)


class ChangeChord(AnimationGroup):
    """Morph string by string. Align the grids so shared positions stay fixed."""

    def __init__(self, source, target, *, align_grid=True, **kwargs):
        if align_grid:
            target.shift(source.grid.get_center() - target.grid.get_center())
        self.source, self.target = source, target
        super().__init__(
            ReplacementTransform(source.grid, target.grid),
            ReplacementTransform(source.dots, target.dots),
            Succession(
                FadeOut(source.annotations, source.barres),
                FadeIn(target.annotations, target.barres),
                run_time=1,
            ),
            **kwargs,
        )

    def clean_up_from_scene(self, scene):
        super().clean_up_from_scene(scene)
        scene.remove(self.source)
        scene.add(self.target)


class CAGED(VGroup):
    """Movable major shapes with shared positions drawn once on a live board."""

    def __init__(
        self,
        board: Fretboard,
        root: str = "C",
        *,
        shapes: Iterable[str] = "CAGED",
        octave_shift=0,
        labels="notes",
        show_roots=True,
        show_outlines=True,
        show_markers=True,
        colors=(BLUE, SAGE, LAVENDER, CLAY, MUTED),
        root_color=BRASS,
        text_color=STAGE,
        outline_config=None,
        follow=True,
        **kwargs,
    ):
        super().__init__(**kwargs)
        names = tuple(dict.fromkeys(shapes))
        if (
            not names
            or not colors
            or any(s not in "CAGED" or len(s) != 1 for s in names)
        ):
            raise ValueError("Choose C, A, G, E or D shapes and at least one color")
        if (
            type(octave_shift) is not int
            or octave_shift < 0
            or labels not in ("degrees", "notes", None)
        ):
            raise ValueError(
                "Use a nonnegative octave shift and notes, degrees or None"
            )
        chord = Chord(root)
        texts = dict(
            zip(
                chord.pitch_classes,
                chord.notes if labels == "notes" else chord.degrees,
                strict=True,
            )
        )
        self.positions = {}
        self.outlines = VGroup()
        self.markers = VGroup()
        seen = set()
        for i, name in enumerate(names):
            positions, _, _ = _shape(chord, name, octave_shift)
            notes = tuple(
                GuitarNote(6 - j, f) for j, f in enumerate(positions) if f is not None
            )
            self.positions[name] = notes
            paint = colors[i % len(colors)]
            if show_outlines:
                self.outlines.add(
                    board.outline(
                        notes,
                        **{"color": paint, "follow": follow, **(outline_config or {})},
                    )
                )
            if show_markers:
                for note in notes:
                    if note in seen:
                        continue
                    seen.add(note)
                    color = (
                        root_color
                        if show_roots and note.midi % 12 == _pitch_class(root)
                        else paint
                    )
                    value = texts[note.midi % 12] if labels else " "
                    marker = board._make_marker(
                        note, value if labels else note.name, color, text_color
                    )
                    if labels is None:
                        marker[1].set_opacity(0)
                    self.markers.add(marker)
        self.add(self.outlines, self.markers)

        def update_positions(group):
            for m in group:
                visible = _visible(board, m.note)
                if visible:
                    m.move_to(board._point(m.note))
                    size = (
                        0.92
                        * np.linalg.norm(board.string_step())
                        * board._marker_scale(m.note.fret)
                    )
                    m.scale_to_fit_width(size)
                m[0].set_fill(opacity=float(visible))
                m[1].set_fill(opacity=float(visible and labels is not None))

        update_positions(self.markers)
        if follow:
            self.markers.add_updater(update_positions)
