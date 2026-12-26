"""Non-destructive, pitch-aware highlights shared by Manim diagrams."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from copy import copy
from typing import Any

from manim.animation.animation import Animation
from manim.mobject.types.vectorized_mobject import VGroup, VMobject
from manim.utils.color import ParsableManimColor
from manim.utils.rate_functions import linear, there_and_back_with_pause

from .circle import CircleOfFifths
from .guitar import FretMarker
from .harmony import Chord, Scale
from .palette import BRASS
from .theory import GuitarNote, _pitch_class
from .timing import MusicTimeline, _positive
from .zoom import _Layer

Pitch = GuitarNote | int | str


def _midi(note: Pitch) -> int | str:
    return note.midi if isinstance(note, GuitarNote) else note


class MusicLink:
    """Connect existing diagrams without reparenting or recoloring their contents.

    Pass boards with markers, circles, engraved tabs, and/or groups of staff
    notes. Use bind for arbitrary extra glyphs. A named pitch (including a
    circle sector) matches all octaves. Numeric pitches are sounding MIDI.
    Supply voice_colors in voice order to distinguish parts during playback.
    """

    def __init__(
        self,
        *views: VMobject,
        match: str = "position",
        color: ParsableManimColor = BRASS,
        voice_colors: Sequence[ParsableManimColor] | None = None,
        opacity: float = 1,
        ring_color: ParsableManimColor | None = None,
        sector_color: ParsableManimColor | None = None,
        ring_width: float = 3,
        ring_scale: float = 1.16,
        sector_opacity: float = 0.65,
        follow_columns: bool = True,
        attack: float = 1 / 15,
        release: float = 1 / 9,
    ) -> None:
        if match not in ("position", "pitch", "pitch_class"):
            raise ValueError("Choose position, pitch or pitch_class")
        if not all(isinstance(view, VMobject) for view in views):
            raise TypeError("Pass Manim vector objects or groups")
        if not (0 <= opacity <= 1 and 0 <= sector_opacity <= 1):
            raise ValueError("Opacity must lie between 0 and 1")
        self._use_voice_ring = ring_color is None
        self._use_voice_sector = sector_color is None
        self.ring_color = color if ring_color is None else ring_color
        self.sector_color = color if sector_color is None else sector_color
        self.views = views
        self.match = match
        self.color = color
        self.voice_colors = tuple(voice_colors) if voice_colors is not None else None
        self.opacity = opacity
        self.ring_width = _positive(ring_width, "Ring width")
        self.ring_scale = _positive(ring_scale, "Ring scale")
        self.sector_opacity = sector_opacity
        self.follow_columns = follow_columns
        self.attack = _positive(attack, "Attack")
        self.release = _positive(release, "Release")
        self._extra = {}

    def bind(
        self, glyph: VMobject, note: Pitch, *, column: int | None = None
    ) -> MusicLink:
        """Register a custom label or vector object with an optional onset column."""
        if not isinstance(glyph, VMobject):
            raise TypeError("Bind a Manim vector object")
        if column is not None and (type(column) is not int or column < 0):
            raise ValueError("Column must be a nonnegative integer")
        _pitch_class(_midi(note))
        self._extra[glyph] = (note, column)
        return self

    def _targets(self) -> Iterator[tuple[VMobject, Pitch, int | None, str]]:
        # Read the live family because zoom and pattern changes replace markers.
        seen = set()
        for view in self.views:
            for obj in view.get_family():
                if obj in seen or obj in self._extra:
                    continue
                seen.add(obj)
                if isinstance(obj, CircleOfFifths):
                    for key, sector in zip(obj.keys, obj.sectors, strict=True):
                        yield sector, key, None, "sector"
                elif isinstance(obj, FretMarker):
                    yield obj[0], obj.note, None, "ring"
                elif hasattr(obj, "music_note"):
                    yield (
                        obj,
                        obj.music_note,
                        obj.music_column,
                        getattr(obj, "music_role", "glyph"),
                    )
        for glyph, (note, column) in self._extra.items():
            yield glyph, note, column, "glyph"

    def _matches(self, note: Pitch, target: Pitch) -> bool:
        if (
            self.match == "position"
            and isinstance(note, GuitarNote)
            and isinstance(target, GuitarNote)
        ):
            return note == target
        a, b = _midi(note), _midi(target)
        if self.match == "pitch_class" or isinstance(a, str) or isinstance(b, str):
            return _pitch_class(a) == _pitch_class(b)
        return a == b

    def _paint(self, source, kind):
        copy = source.copy().clear_updaters()
        if kind == "ring":
            copy.set_fill(opacity=0).set_stroke(
                self.ring_color, width=self.ring_width, opacity=1
            )
        elif kind == "key" or hasattr(source, "music_interval"):
            copy.set_fill(self.color, opacity=1)
        elif kind == "sector":
            copy.set_fill(self.sector_color, opacity=self.sector_opacity)
        else:
            copy.set_color(self.color)
        # Keep the original cursor and circle labels above this overlay.
        return _Layer(copy.set_z_index(source.z_index + 0.5))

    def _draw(self, active, cache, layer, beat=None, voice=None):
        visible = []
        for source, target, column, kind in self._targets():
            if voice is not None and getattr(source, "music_voice", voice) != voice:
                continue
            level = max(
                (
                    value
                    for (note, i), value in active.items()
                    if (
                        not self.follow_columns
                        or column is None
                        or i is None
                        or column == i
                    )
                    and self._matches(note, target)
                ),
                default=0,
            )
            if kind == "ring":
                level *= source.get_fill_opacity()
            level *= getattr(source, "music_visibility", 1)
            if (
                self.follow_columns
                and beat is not None
                and hasattr(source, "music_interval")
            ):
                start, end = source.music_interval
                if not start <= beat < end:
                    continue
            if level <= 0:
                continue
            if source not in cache:
                cache[source] = self._paint(source, kind)
            paint = cache[source]
            paint.mob.match_points(source)
            if kind == "ring":
                paint.mob.scale(self.ring_scale)
            paint.reveal(level * self.opacity)
            visible.append(paint.mob)
        layer.submobjects = visible

    def selection(self, *notes: Pitch | Scale | Chord) -> VGroup:
        """Return a still overlay suitable for FadeIn, Transform and FadeOut."""
        group = VGroup()
        self._draw(self._selection(notes), {}, group)
        return group

    @staticmethod
    def _selection(notes):
        active = {}
        for item in notes:
            for note in item.notes if isinstance(item, (Scale, Chord)) else (item,):
                _pitch_class(_midi(note))
                active[note, None] = 1.0
        return active

    def highlight(self, *notes: Pitch | Scale | Chord, **kwargs: Any) -> Animation:
        """Pulse a note, chord or scale. Accepts ordinary Animation arguments."""
        kwargs.setdefault("rate_func", there_and_back_with_pause)
        return _Highlight(self, self._selection(notes), **kwargs)

    def show_chord(self, chord: str | Chord, **kwargs: Any) -> Animation:
        """Pulse a chord by symbol or Chord object in every linked view."""
        return self.highlight(Chord.parse(chord), **kwargs)

    def transpose(self, pattern: Scale | Chord, amount, **kwargs: Any) -> Animation:
        """Crossfade a pattern to its transposition without changing the diagrams."""
        if not isinstance(pattern, (Chord, Scale)):
            raise TypeError("Pass a Scale or Chord to transpose")
        return _Transpose(self, pattern, pattern.transpose(amount), **kwargs)

    def follow(self, timeline: MusicTimeline, **kwargs: Any) -> Animation:
        """Animate simultaneous notes and rests using the timeline's tempo map."""
        kwargs.setdefault("rate_func", linear)
        kwargs.setdefault("run_time", timeline.duration)
        return _Highlight(self, timeline, **kwargs)


class _Highlight(Animation):
    def __init__(self, link, music, **kwargs):
        self.link = link
        self.music = music
        self.cache = {}
        self.parts = []
        if isinstance(music, MusicTimeline):
            voices = sorted({e.voice for e in music.events})
            if len(voices) > 1 or link.voice_colors is not None:
                colors = (
                    (link.color,) * len(voices)
                    if link.voice_colors is None
                    else link.voice_colors
                )
                if len(colors) != len(voices):
                    raise ValueError("Give one highlight color per voice")
                for voice, color in zip(voices, colors, strict=True):
                    style = copy(link)
                    style.color = color
                    if style._use_voice_ring:
                        style.ring_color = color
                    if style._use_voice_sector:
                        style.sector_color = color
                    self.parts.append((voice, style, music.solo(voice), {}))
            else:
                self.parts.append((None, link, music, self.cache))
            self.columns = {
                t: i
                for i, t in enumerate(sorted({event.start for event in music.events}))
            }
        kwargs.setdefault("remover", True)
        super().__init__(VGroup(), **kwargs)

    def interpolate_mobject(self, alpha):
        t = min(1.0, max(0.0, self.get_sub_alpha(alpha, 0, 1)))
        if not isinstance(self.music, MusicTimeline):
            self.link._draw(dict.fromkeys(self.music, t), self.cache, self.mobject)
            return
        beat = self.music.beat_at(t * self.music.duration)
        visible = []
        for voice, link, music, cache in self.parts:
            active = {}
            for note, onset, level in music._active_notes(
                beat, link.attack, link.release
            ):
                key = note, self.columns[onset]
                active[key] = max(level, active.get(key, 0))
            link._draw(active, cache, self.mobject, beat, voice)
            visible.extend(self.mobject.submobjects)
        self.mobject.submobjects = visible


class _Transpose(Animation):
    def __init__(self, link, source, target, **kwargs):
        self.link = link
        self.source = link._selection((source,))
        self.target = link._selection((target,))
        self.cache = {}
        kwargs.setdefault("remover", True)
        super().__init__(VGroup(), **kwargs)

    def interpolate_mobject(self, alpha):
        # Fade in and out at the ends. Keep common pitches illuminated.
        t = min(1.0, max(0.0, self.get_sub_alpha(alpha, 0, 1)))
        strength = min(1.0, t * 6, (1 - t) * 6)
        blend = min(1.0, max(0.0, (t - 0.3) / 0.4))
        active = {
            key: strength
            * ((1 - blend) * self.source.get(key, 0) + blend * self.target.get(key, 0))
            for key in self.source.keys() | self.target.keys()
        }
        self.link._draw(active, self.cache, self.mobject)
