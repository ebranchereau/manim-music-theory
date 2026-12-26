"""Beat-aligned treble and bass notation for guitar and concert-pitch timelines."""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import replace
from itertools import groupby

import numpy as np

from manim.animation.composition import AnimationGroup, LaggedStart, Succession
from manim.animation.fading import FadeIn, FadeOut
from manim.animation.transitions import TraceLines
from manim.constants import BOLD, DOWN, LEFT, RIGHT, UP
from manim.mobject.geometry.arc import Dot, Ellipse
from manim.mobject.geometry.line import Line
from manim.mobject.geometry.polygram import Polygon
from manim.mobject.svg.brace import Brace
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup, VMobject

from .harmony import Key
from .notation import _CLEF_WIDTH, TrebleStaff, _staff_pitch
from .palette import MUTED, PAPER
from .rhythm import _DOTTED, _rest, _Scroll, _ticks, _voice_grid, _Window
from .tab import TabSystem, _Measured
from .theory import GuitarNote
from .timing import MusicTimeline, _positive
from .zoom import _Layer


def _signature(key):
    if key is None:
        return {}
    if isinstance(key, str):
        key = Key(key)
    if not isinstance(key, Key):
        raise TypeError("Pass a Key or a major tonic such as 'Eb'")
    signs = {n[0]: n[1:] for n in key.scale.notes if len(n) > 1}
    if signs and set(signs.values()) not in ({"#"}, {"b"}):
        raise ValueError("Choose a key with up to seven sharps or flats")
    return signs


_CLEF_INSET = 0.45
_CLEF_GAP = 0.62
_METER_GAP = 0.48


def _header_spaces(
    *,
    key=None,
    show_clef=True,
    show_meter=True,
    show_key=True,
    key_spacing=1.02,
    clef_scale=1,
    clef_gap=_CLEF_GAP,
    meter_gap=_METER_GAP,
    **kwargs,
):
    count = len(_signature(key)) if show_key else 0
    clef_spaces = _CLEF_INSET + _CLEF_WIDTH * clef_scale + clef_gap if show_clef else 0
    meter_spaces = (1.85 + (meter_gap if count else 0)) if show_meter else 0
    return clef_spaces + count * key_spacing + meter_spaces


def _written(note, octaves, flats, spellings, clef):
    guitar = isinstance(note, GuitarNote)
    midi = note.midi if guitar else note
    shift = int(guitar) if octaves is None else octaves
    name, step = _staff_pitch(midi + 12 * shift, flats, spellings.get(midi), clef)
    return step, name, note


def _groups(parts, bar, beam):
    """Beam only adjacent short notes within a beat group or a complete triplet."""

    def key(i):
        c = parts[i]
        if not c.notes or c.ticks >= 12:
            return ("single", i)
        if c.ticks == 4:
            return ("triplet", c.start // 12)
        return (c.start // bar, c.start % bar // beam)

    for _, indices in groupby(range(len(parts)), key):
        yield list(indices)


class RhythmStaff(_Window, _Measured, TrebleStaff):
    """One or two rhythmic voices with chords, rests and optional alignment to a tab.

    Guitar positions are written one octave higher than they sound. Integer
    MIDI notes use concert pitch. Override both with written_octaves.
    """

    def __init__(
        self,
        timeline: MusicTimeline,
        *,
        tab: TabSystem | None = None,
        clef="treble",
        clef_scale=1,
        clef_gap=_CLEF_GAP,
        meter_gap=_METER_GAP,
        voice=None,
        length=None,
        spacing=None,
        bar_padding=2.25,
        written_octaves=None,
        key: Key | str | None = None,
        show_key=True,
        key_spacing=1.02,
        key_color=None,
        flats=None,
        window_beats=None,
        cursor_anchor=None,
        edge_fade=None,
        ease_beats=None,
        voice_colors=None,
        voice_stems=None,
        rest_offset=1.65,
        voice_separation=1.28,
        spellings=None,
        show_clef=True,
        show_meter=True,
        show_ties=True,
        show_rests=True,
        show_fingers=False,
        finger_size=0.88,
        finger_gap=0.36,
        finger_side="auto",
        finger_color=None,
        finger_config=None,
        show_barlines=True,
        beam_beats=None,
        stem_direction="auto",
        stem_length=3.25,
        stem_width=2.3,
        beam_height=0.44,
        tie_height=0.53,
        ink=PAPER,
        line_color=MUTED,
        line_width=1.5,
        clef_color=None,
        note_color=None,
        accidental_color=None,
        **kwargs,
    ):
        if spacing is None:
            spacing = 0.25 if tab is None else tab.spacing * 0.9
        self.bar_padding = (
            _positive(bar_padding, "Bar padding") if tab is None else tab.bar_padding
        )
        self.timeline = timeline
        self.voice_parts, self.parts = _voice_grid(timeline, guitar_only=False)
        self.voice = voice
        if voice is not None:
            if type(voice) is not int or not 0 <= voice < len(self.voice_parts):
                raise ValueError("Select an available voice for this staff")
            # Engrave one part but keep the combined beat grid and attack indices.
            self.voice_parts = (self.voice_parts[voice],)
        self.key = Key(key) if isinstance(key, str) else key
        signs = _signature(self.key)
        if flats is None:
            flats = "b" in signs.values()
        if self.key:
            scale = self.key.scale
            names = dict(zip(scale.pitch_classes, scale.notes, strict=True))
            spellings = {
                **{
                    e.midi: names[e.midi % 12]
                    for e in timeline.events
                    if e.midi is not None and e.midi % 12 in names
                },
                **(spellings or {}),
            }
        self._bar_ticks = _ticks(timeline.bar_beats)
        self._total_beats = _ticks(timeline.beats) / 12
        self.onsets = tuple(c.start / 6 for c in self.parts) + (
            _ticks(timeline.beats) / 6,
        )
        self.event_onsets = tuple(
            sorted({e.start * 2 for e in timeline.events} | {timeline.beats * 2})
        )
        bar = _ticks(timeline.bar_beats)
        bars = [n / 6 for n in range(0, _ticks(timeline.beats) + 1, bar)]
        if written_octaves is not None and type(written_octaves) is not int:
            raise ValueError("Use an integer written octave shift")
        if stem_direction not in ("auto", "up", "down"):
            raise ValueError("Choose auto, up or down for stem_direction")
        if beam_beats is None:
            beam_beats = (
                1.5
                if timeline.beat_unit == 8 and timeline.beats_per_bar % 3 == 0
                else 1
            )
        beam = _ticks(_positive(beam_beats, "Beam grouping"))
        if beam < 1:
            raise ValueError("Beam grouping must span at least one tick")
        for size in (
            spacing,
            stem_length,
            stem_width,
            beam_height,
            tie_height,
            line_width,
            key_spacing,
            rest_offset,
            voice_separation,
        ):
            _positive(size, "Engraving dimension")
        if any(not np.isfinite(x) or x < 0 for x in (clef_gap, meter_gap)):
            raise ValueError("Clef and meter gaps must be nonnegative and finite")
        _positive(clef_scale, "Clef scale")
        header = (
            _header_spaces(
                key=self.key,
                show_key=show_key,
                show_clef=show_clef,
                show_meter=show_meter,
                key_spacing=key_spacing,
                clef_scale=clef_scale,
                clef_gap=clef_gap,
                meter_gap=meter_gap,
            )
            * spacing
        )
        header_width = header
        if tab is not None:
            if (
                tab.onsets != self.onsets
                or len(tab.barlines) != len(bars) - 1
                or getattr(tab, "event_onsets", tab.onsets) != self.event_onsets
            ):
                raise ValueError("Score and tab must have matching rhythm and bars")
            if length is None:
                length = tab.lines[0].get_length()
            elif not np.isclose(length, tab.lines[0].get_length()):
                raise ValueError("Set the shared length on the tab before aligning")
            if any(x is not None for x in (window_beats, cursor_anchor, ease_beats)):
                raise ValueError("Set the shared window and easing on the tab")
            if getattr(tab, "scrolling", False):
                ratio = length / tab._length
                header_width = tab._header_width * ratio
                window_beats, cursor_anchor, ease_beats = (
                    tab.window_beats,
                    tab.cursor_anchor,
                    tab.ease_beats,
                )
                if edge_fade is None:
                    edge_fade = tab.edge_fade * tab._gap * ratio / spacing
        if length is None:
            length = 12
        self._setup_window(
            _positive(length, "Length"),
            spacing,
            header_width,
            self.bar_padding,
            window_beats,
            0.36 if cursor_anchor is None else cursor_anchor,
            0.45 if edge_fade is None else edge_fade,
            0.35 if ease_beats is None else ease_beats,
        )
        if tab is not None:
            self._locations = list(tab._locations)
            if self.scrolling:
                self._full_length = tab._full_length * ratio
                bar_positions = [x * ratio for x in tab._bar_positions]
            else:
                start = tab.lines[0].get_start()
                axis = tab.lines[0].get_unit_vector()
                bar_positions = [
                    np.dot(mark.get_center() - start, axis) for mark in tab.barlines
                ]
        else:
            bar_positions = self._layout(
                [c.ticks for c in self.parts], bars, self._full_length, spacing, header
            )
        length = self._full_length
        super().__init__(
            len(self.parts),
            length=length,
            spacing=spacing,
            line_color=line_color,
            clef_color=ink if clef_color is None else clef_color,
            clef=clef,
            clef_scale=clef_scale,
            **kwargs,
        )
        self.lines.set_stroke(width=line_width)
        self.end_bar.set_stroke(ink, width=stem_width)
        origin = self.lines[2].get_start()
        self.header = VGroup()
        self.remove(self.clef)
        key_start = 0
        if show_clef:
            self.clef.shift(
                (origin[0] + _CLEF_INSET * spacing - self.clef.get_left()[0]) * RIGHT
            )
            self.header.add(self.clef)
            key_start = _CLEF_INSET + _CLEF_WIDTH * clef_scale + clef_gap
        self.key_signature = VGroup()
        if show_key and signs:
            sharp = "#" in signs.values()
            levels = (4, 1, 5, 2, -1, 3, 0) if sharp else (0, 3, -1, 2, -2, 1, -3)
            for i, step in enumerate(levels[: len(signs)]):
                glyph = Text(
                    "♯" if sharp else "♭", color=ink if key_color is None else key_color
                )
                x = key_start + (i + 0.5) * key_spacing
                y = step / 2 - (clef == "bass") + (0 if sharp else 0.4)
                self.key_signature.add(
                    glyph.scale_to_fit_height(2.35 * spacing).move_to(
                        origin + spacing * (x * RIGHT + y * UP)
                    )
                )
            self.header.add(self.key_signature)
        self.meter = VGroup()
        if show_meter:
            self.meter = VGroup(
                *(
                    Text(str(n), weight=BOLD, color=ink).scale_to_fit_height(
                        1.7 * spacing
                    )
                    for n in (timeline.beats_per_bar, timeline.beat_unit)
                )
            )
            for digit, side in zip(self.meter, (UP, DOWN), strict=True):
                if digit.width > 1.55 * spacing:
                    digit.stretch_to_fit_width(1.55 * spacing)
                digit.move_to(
                    origin + (header - 0.925 * spacing) * RIGHT + spacing * side
                )
            self.header.add(self.meter)
        self.barlines = VGroup()
        if show_barlines:
            for x in bar_positions:
                mid = origin + x * RIGHT
                self.barlines.add(
                    Line(
                        mid + 2 * spacing * DOWN,
                        mid + 2 * spacing * UP,
                        color=ink,
                        stroke_width=stem_width,
                    )
                )
        else:
            self.end_bar.set_stroke(opacity=0)
        self.add(self.header, self.barlines)
        self.fingerings = VGroup()
        self.heads = VGroup()
        self.stems = VGroup()
        self.beams = VGroup()
        self._beam_columns = {}
        self.flags = VGroup()
        self.ties = VGroup()
        self.dots = VGroup()
        self.ledgers = VGroup()
        self.rests = VGroup()
        self.accidentals = VGroup()
        self.triplets = VGroup()
        self.symbols = VGroup(*(VGroup() for _ in self.parts))
        self.add(self.symbols)
        self._ink = ink
        self._stem_width = stem_width
        self._beam_height = beam_height * spacing
        self._stem_length = stem_length * spacing
        count = len(self.voice_parts)
        self.voices = VGroup(*(VGroup() for _ in self.voice_parts))
        if voice_colors is None:
            voice_colors = (None,) * count
        if voice_stems is None:
            voice_stems = (
                ("up", "down")
                if count == 2 and stem_direction == "auto"
                else (stem_direction,) * count
            )
        if (
            len(voice_colors) != count
            or len(voice_stems) != count
            or any(x not in ("auto", "up", "down") for x in voice_stems)
        ):
            raise ValueError("Choose one color and stem direction per voice")
        grid = {c.start: i for i, c in enumerate(self.parts)}
        pitches = []
        events = {}
        for v, line in enumerate(self.voice_parts):
            pitches.append([])
            for i, c in enumerate(line):
                chord = sorted(
                    (
                        _written(n, written_octaves, flats, spellings or {}, clef)
                        for n in c.notes
                    ),
                    key=lambda p: p[0],
                )
                pitches[v].append(chord)
                events.setdefault(c.start, []).extend(
                    (step, name, v, i, c.tied) for step, name, _ in chord
                )
        # Both voices share accidentals, including naturals, in reading order.
        memory = {}
        accidentals = [{} for _ in self.voice_parts]
        displaced = set()
        for start in sorted(events):
            if start % bar == 0:
                memory.clear()
            marks = []
            tones = sorted(events[start])
            for step, name, v, i, tied in tones:
                if v and any(
                    other == 0 and abs(other_step - step) < 2
                    for other_step, _, other, _, _ in tones
                ):
                    displaced.add(start)
                if tied:
                    continue
                if memory.get(step, signs.get(name[0], "")) != name[1:]:
                    accidentals[v][i, step] = sum(step - other < 5 for other in marks)
                    marks.append(step)
                memory[step] = name[1:]
        if finger_side not in ("auto", "above", "below"):
            raise ValueError("Choose auto, above or below for finger_side")
        _positive(finger_size, "Finger size")
        if not np.isfinite(finger_gap) or finger_gap < 0:
            raise ValueError("Choose a nonnegative finger gap")
        fingers = (
            {
                (e.voice, _ticks(e.start), e.note): e.finger
                for e in timeline.events
                if e.finger is not None
            }
            if show_fingers
            else {}
        )
        for v, line in enumerate(self.voice_parts):
            self._voice = v
            self._indices = [grid[c.start] for c in line]
            color = voice_colors[v]
            self._ink = ink if color is None else color
            self._engrave_voice(
                line,
                pitches[v],
                accidentals[v],
                displaced if v else set(),
                bar=bar,
                beam=beam,
                stem_direction=voice_stems[v],
                stem_width=stem_width,
                spacing=spacing,
                ink=self._ink,
                note_color=note_color if color is None else color,
                accidental_color=accidental_color,
                show_ties=show_ties,
                tie_height=tie_height,
                show_rests=show_rests,
                rest_offset=(1 - 2 * v) * rest_offset if count == 2 else 0,
                voice_separation=voice_separation,
            )
            if fingers:
                part = v if self.voice is None else self.voice
                below = part == 1 if count > 1 or voice is not None else clef == "bass"
                if finger_side != "auto":
                    below = finger_side == "below"
                self._add_fingers(
                    line,
                    part,
                    fingers,
                    below,
                    finger_size,
                    finger_gap,
                    self._ink if finger_color is None else finger_color,
                    finger_config or {},
                )
        del self._voice, self._indices
        self._ink = ink
        # A tab can reserve less room than a leading accidental needs. Keep
        # the beat grid fixed and compact just the header when necessary.
        self._clip_start = self._header_width
        if len(self.symbols[0]):
            room = self.symbols[0].get_left()[0] - origin[0]
            if room < 0:
                raise ValueError("Increase bar_padding for the first accidental")
            self._clip_start = min(self._clip_start, max(0, room - 0.18 * spacing))
        self._fit_header()
        if self.scrolling:
            self._make_window()
            self.seek(getattr(tab, "_beat", 0))
        if tab is not None:
            # Manim scales groups about their bounding box. Headers and measure
            # numbers can offset that box from the true center of the strings.
            axis = tab.lines[0].get_unit_vector()
            self.rotate(tab.lines[0].get_angle(), about_point=self.lines[2].get_start())
            delta = tab.playhead(0) - self.playhead(0)
            self.shift(np.dot(delta, axis) * axis)

    def _fit_header(self):
        if not len(self.header):
            return
        left = self.header.get_left()
        available = self.lines[0].get_start()[0] + self._clip_start - left[0]
        # Width includes Bezier handles, which can extend beyond the ink.
        width = self.header.get_right()[0] - left[0]
        if available < 0.65 * width:
            raise ValueError("Increase bar_padding or reserve more header_spaces")
        if available < width:
            self.header.stretch(available / width, 0, about_point=left)

    def _make_window(self):
        origin = self.lines[0].get_start()
        self._gap = self.spacing
        spans = set(self.ties) | set(self.beams)
        clusters = [
            VGroup(*(m for m in group if m not in spans)) for group in self.symbols
        ]
        for group, compact in zip(
            (*self.symbols, self.barlines[1:]), (*clusters, None), strict=True
        ):
            for mark in group:
                clip = mark in spans
                bounds = mark if clip or compact is None else compact
                lo, hi = bounds.get_left()[0], bounds.get_right()[0]
                if mark in self._beam_columns:
                    # Fade with the outer stems so no detached beam remains.
                    a, b = self._beam_columns[mark]
                    lo, hi = clusters[a].get_right()[0], clusters[b].get_left()[0]
                paths = [
                    (part, part.points - origin)
                    for part in mark.family_members_with_points()
                ]
                self._moving.append(
                    (
                        _Layer(mark),
                        paths,
                        lo - origin[0],
                        hi - origin[0],
                        clip,
                        False,
                    )
                )
        self._trim_lines()

    def _engrave_voice(
        self,
        parts,
        pitches,
        accidentals,
        displaced,
        *,
        bar,
        beam,
        stem_direction,
        stem_width,
        spacing,
        ink,
        note_color,
        accidental_color,
        show_ties,
        tie_height,
        show_rests,
        rest_offset,
        voice_separation,
    ):
        previous = {}
        for group in _groups(parts, bar, beam):
            steps = [p[0] for i in group for p in pitches[i]]
            direction = (
                1
                if (
                    stem_direction == "up"
                    or (
                        stem_direction == "auto"
                        and steps
                        and max(steps) + min(steps) < 0
                    )
                )
                else -1
            )
            stems = []
            for i in group:
                c = parts[i]
                if not c.notes:
                    if show_rests:
                        self._add_rest(i, c, rest_offset)
                    continue
                centers = {}
                middle = self.position(self._indices[i])
                if c.start in displaced:
                    middle = middle + voice_separation * spacing * RIGHT
                seen = set()
                for step, name, note in pitches[i]:
                    if step in seen:
                        raise ValueError(
                            "Chord tones must occupy distinct staff positions"
                        )
                    seen.add(step)
                    center = middle + step * spacing / 2 * UP
                    if step - 1 in centers and centers[step - 1][0] == middle[0]:
                        center = center + 1.17 * spacing * RIGHT
                    centers[step] = center
                    head = Ellipse(
                        width=1.32 * spacing,
                        height=0.92 * spacing,
                        fill_opacity=1,
                        fill_color=ink if note_color is None else note_color,
                        stroke_width=0,
                    )
                    if c.ticks >= 24:
                        hole = Ellipse(
                            width=1.07 * spacing, height=0.44 * spacing
                        ).reverse_points()
                        head.append_vectorized_mobject(hole)
                    head.rotate(0.34).move_to(center)
                    head.music_note = note
                    head.music_column = c.onset
                    head.music_interval = (c.start / 12, (c.start + c.ticks) / 12)
                    self._add(i, self.heads, head)
                    alter = name[1:]
                    if (i, step) in accidentals:
                        sign = alter.replace("b", "♭").replace("#", "♯") or "♮"
                        symbol = Text(
                            sign,
                            color=ink if accidental_color is None else accidental_color,
                        )
                        symbol.scale_to_fit_height(2.35 * spacing)
                        offset = spacing * (
                            1.42
                            + accidentals[i, step]
                            + (voice_separation if c.start in displaced else 0)
                        )
                        self._add(
                            i,
                            self.accidentals,
                            symbol.move_to(
                                middle
                                + step * spacing / 2 * UP
                                - offset * RIGHT
                                + (0.4 * spacing * UP if "b" in alter else 0)
                            ),
                        )
                    if c.tied and show_ties:
                        a = previous[step] + spacing * 0.52 * RIGHT
                        b = center + spacing * 0.52 * LEFT
                        side = -direction * UP
                        tie = VMobject(stroke_width=stem_width * 0.8, stroke_color=ink)
                        tie.start_new_path(a + 0.38 * spacing * side)
                        tie.add_cubic_bezier_curve_to(
                            a + (0.38 + tie_height) * spacing * side,
                            b + (0.38 + tie_height) * spacing * side,
                            b + 0.38 * spacing * side,
                        )
                        self._add(i, self.ties, tie)
                    if c.ticks in _DOTTED:
                        self._dot(
                            i, center + (0.5 * spacing * UP if step % 2 == 0 else 0)
                        )
                previous = centers
                for sign in (-1, 1):
                    for level in range(6, max(sign * s for s in centers) + 1, 2):
                        pos = middle + sign * level * spacing / 2 * UP
                        self._add(
                            i,
                            self.ledgers,
                            Line(
                                pos - spacing * RIGHT,
                                pos + spacing * RIGHT,
                                color=ink,
                                stroke_width=1.9,
                            ),
                            back=True,
                        )
                if c.ticks < 48:
                    anchor = centers[min(centers) if direction > 0 else max(centers)]
                    start = anchor + direction * 0.60 * spacing * RIGHT
                    top = max(direction * point[1] for point in centers.values())
                    stems.append((i, start, top))
            if stems:
                self._stems(stems, direction, parts)
        for i, c in enumerate(parts):
            if c.ticks == 4 and c.start % 12 == 8:
                cluster = VGroup(
                    *(self.symbols[j] for j in self._indices[i - 2 : i + 1])
                )
                mark = Text("3", color=ink).scale_to_fit_height(0.85 * spacing)
                self._add(
                    i,
                    self.triplets,
                    mark.next_to(
                        cluster, DOWN if self._voice else UP, buff=0.24 * spacing
                    ),
                )

    def _add(self, i, category, mark, *, back=False):
        mark.music_voice = self._voice if self.voice is None else self.voice
        self.voices[self._voice].add(mark)
        i = self._indices[i]
        category.add(mark)
        if back:
            self.symbols[i].add_to_back(mark)
        else:
            self.symbols[i].add(mark)

    def _add_fingers(self, line, part, fingers, below, size, gap, color, config):
        # A fixed baseline per part avoids collisions with beams and stems.
        side = DOWN if below else UP
        extent = VGroup(self.voices[self._voice], self.lines).get_edge_center(side)
        for i, cell in enumerate(line):
            if cell.tied:
                continue
            notes = sorted(
                cell.notes,
                key=lambda n: n.midi if isinstance(n, GuitarNote) else n,
                reverse=True,
            )
            stack = VGroup()
            for note in notes:
                finger = fingers.get((part, cell.start, note))
                if finger is None:
                    continue
                label = Text(str(finger or "T"), **{"color": color, **config})
                stack.add(label.scale_to_fit_height(size * self.spacing))
            if len(stack):
                point = self.position(self._indices[i]) * RIGHT + extent * UP
                stack.arrange(DOWN, buff=0.14 * self.spacing).next_to(
                    point, side, buff=gap * self.spacing
                )
                self._add(i, self.fingerings, stack)

    def _dot(self, i, center):
        self._add(
            i,
            self.dots,
            Dot(
                center + self.spacing * RIGHT,
                radius=0.13 * self.spacing,
                color=self._ink,
            ),
        )

    def _add_rest(self, i, c, rest_offset):
        gap = self.spacing
        center = self.position(self._indices[i]) + rest_offset * self.spacing * UP
        rest = _rest(c.ticks, gap, self._ink, 1.35 * self._stem_width)
        offset = 0.75 if c.ticks == 48 else 0.25 if c.ticks >= 24 else 0
        self._add(i, self.rests, rest.move_to(center + gap * offset * UP))
        if c.ticks in _DOTTED:
            self._dot(i, center + 0.5 * gap * UP)

    def _stems(self, stems, direction, parts):
        gap = self.spacing
        side = direction * UP
        tips = []
        # Cap the beam slope, then lift the whole beam to clear every head.
        slope = np.clip(stems[-1][2] - stems[0][2], -0.8 * gap, 0.8 * gap)
        span = stems[-1][1][0] - stems[0][1][0]
        offsets = [
            slope * (p[0] - stems[0][1][0]) / span if span else 0 for _, p, _ in stems
        ]
        base = (
            max(top - dy for (_, _, top), dy in zip(stems, offsets, strict=True))
            + self._stem_length
        )
        for (i, p, _), dy in zip(stems, offsets, strict=True):
            tip = p[0] * RIGHT + (base + dy) * side
            tips.append(tip)
            self._add(
                i,
                self.stems,
                Line(p, tip, color=self._ink, stroke_width=self._stem_width),
            )
        if parts[stems[0][0]].ticks >= 12:
            return
        if len(stems) == 1:
            i = stems[0][0]
            for j in range(2 if parts[i].ticks == 3 else 1):
                at = tips[0] - j * 0.77 * gap * side
                flag = VMobject(fill_opacity=1, fill_color=self._ink, stroke_width=0)
                flag.start_new_path(at)
                flag.add_cubic_bezier_curve_to(
                    at + gap * (0.35 * RIGHT - 1.05 * side),
                    at + gap * (1.65 * RIGHT - 0.97 * side),
                    at + gap * (0.95 * RIGHT - 2.45 * side),
                )
                flag.add_cubic_bezier_curve_to(
                    at + gap * (1.27 * RIGHT - 1.24 * side),
                    at + gap * (0.48 * RIGHT - 1.29 * side),
                    at - 0.61 * gap * side,
                )
                self._add(i, self.flags, flag.close_path())
            return

        def beam(i, a, b, first):
            d = self._beam_height * side
            self._add(
                i,
                self.beams,
                Polygon(
                    a,
                    b,
                    b - d,
                    a - d,
                    fill_opacity=1,
                    fill_color=self._ink,
                    stroke_width=0,
                ),
            )

            self._beam_columns[self.beams[-1]] = (
                self._indices[first],
                self._indices[i],
            )

        beam(stems[-1][0], tips[0], tips[-1], stems[0][0])
        for k, (i, _, _) in enumerate(stems):
            if parts[i].ticks != 3:
                continue
            shift = gap * 0.78 * side
            if k + 1 < len(stems) and parts[i + 1].ticks == 3:
                beam(i + 1, tips[k] - shift, tips[k + 1] - shift, i)
            elif k == 0 or parts[i - 1].ticks != 3:
                other = tips[k + 1] if k == 0 else tips[k - 1]
                beam(i, tips[k] - shift, 0.65 * tips[k] + 0.35 * other - shift, i)


class GrandStaff(_Measured, VGroup):
    """Two synchronized parts joined by a brace, with one continuous cursor.

    Pass a MusicTimeline.from_voices(right, left) timeline. Common RhythmStaff
    arguments apply to both parts. Put hand-specific engraving choices in
    upper_config or lower_config, leaving the beat grid shared.
    """

    def __init__(
        self,
        timeline: MusicTimeline,
        *,
        staff_gap=4.5,
        show_brace=True,
        brace_config=None,
        join_barlines=True,
        join_color=None,
        join_width=None,
        voice_colors=None,
        voice_stems=None,
        upper_config=None,
        lower_config=None,
        **kwargs,
    ):
        if {event.voice for event in timeline.events} != {0, 1}:
            raise ValueError(
                "Create two parts using MusicTimeline.from_voices(right, left)"
            )
        if voice_colors is None:
            voice_colors = (None, None)
        if len(voice_colors) != 2:
            raise ValueError("Choose two voice colors, upper then lower")
        if voice_stems is not None and len(voice_stems) != 2:
            raise ValueError("Choose two stem directions, upper then lower")
        if "voice" in kwargs or "tab" in kwargs:
            raise ValueError(
                "Use a separate RhythmStaff for a single voice or aligned guitar tab"
            )
        parts = []
        for v, (clef, options) in enumerate(
            (("treble", upper_config), ("bass", lower_config))
        ):
            options = options or {}
            shared = {
                "length",
                "spacing",
                "window_beats",
                "ease_beats",
                "cursor_anchor",
                "bar_padding",
                "show_clef",
                "show_meter",
                "show_key",
                "key_spacing",
                "clef_scale",
                "clef_gap",
                "meter_gap",
                "show_barlines",
                "key",
                "tab",
                "voice",
                "edge_fade",
            }
            if shared.intersection(options):
                raise ValueError(
                    "Set the key, layout and scrolling options on the shared grand staff"
                )
            style = {
                "written_octaves": 0,
                "clef": clef,
                **kwargs,
                "voice_colors": (voice_colors[v],),
                "voice_stems": (voice_stems[v],) if voice_stems is not None else None,
                **options,
            }
            parts.append(RhythmStaff(timeline, voice=v, **style))
        # A leading accidental in either part must reserve the same space
        # on both rows, including when barlines scroll toward the headers.
        shared_edge = min(part._clip_start for part in parts)
        for part in parts:
            if part._clip_start > shared_edge:
                part._clip_start = shared_edge
                part._fit_header()
        self.upper, self.lower = parts
        self.timeline = timeline
        self.onsets = self.upper.onsets
        self.event_onsets = self.upper.event_onsets
        self.scrolling = self.upper.scrolling
        self.window_beats = self.upper.window_beats
        # Distance between the inner staff lines in staff spaces. Anchoring
        # to lines keeps the frame stable for different ledger lines and rests.
        gap = _positive(staff_gap, "Staff gap") * self.upper.spacing
        offset = (gap / 2 + 2 * self.upper.spacing) * UP
        self.upper.shift(offset)
        self.lower.shift(-offset)
        self.lines = VGroup(*self.upper.lines, *self.lower.lines)
        self.heads = VGroup(*self.upper.heads, *self.lower.heads)
        self.fingerings = VGroup(*self.upper.fingerings, *self.lower.fingerings)
        self.voices = VGroup(self.upper.voices[0], self.lower.voices[0])
        self.joins = VGroup()
        color = kwargs.get("ink", PAPER) if join_color is None else join_color
        width = (
            kwargs.get("stem_width", 2.3)
            if join_width is None
            else _positive(join_width, "Join width")
        )
        self.brace = VGroup()
        if show_brace:
            config = {
                "buff": 0.38 * self.upper.spacing,
                "color": color,
                **(brace_config or {}),
            }
            self.brace.add(Brace(self.lines, LEFT, **config))
        if join_barlines and len(self.upper.barlines):
            # Build at full height even when the measure starts offscreen.
            for _ in range(len(self.upper.barlines) + 1):
                self.joins.add(
                    Line(gap / 2 * UP, gap / 2 * DOWN, color=color, stroke_width=width)
                )
        self.frame = VGroup(self.brace, self.joins)
        super().__init__(self.frame, self.upper, self.lower)
        self.seek(0)

    def playhead(self, eighth):
        """Center the cursor between the two staves after any group transform."""
        return (self.upper.playhead(eighth) + self.lower.playhead(eighth)) / 2

    def seek(self, beat):
        """Move both parts and the connecting barlines to a quarter-note beat."""
        self.upper.seek(beat)
        self.lower.seek(beat)
        if len(self.joins):
            for join, a, b in zip(
                self.joins,
                (*self.upper.barlines, self.upper.end_bar),
                (*self.lower.barlines, self.lower.end_bar),
                strict=True,
            ):
                # Inner ends differ in direction for the final bar.
                end = a is self.upper.end_bar
                top = a.get_end() if end else a.get_start()
                bottom = b.get_start() if end else b.get_end()
                join.put_start_and_end_on(top, bottom)
                join.set_stroke(opacity=a.get_stroke_opacity())
        return self


class ScoreRows(VGroup):
    """Fixed systems sharing a continuous playhead and the original music clock."""

    scrolling = False

    def __init__(self, timeline, rows, offsets):
        super().__init__(*rows)
        self.timeline = timeline
        self.row_starts = tuple(offsets)
        self.event_onsets = tuple(
            sorted({e.start * 2 for e in timeline.events} | {timeline.beats * 2})
        )
        self.onsets = tuple(
            t + 2 * beat
            for row, beat in zip(rows, offsets, strict=True)
            for t in row.onsets[:-1]
        ) + (timeline.beats * 2,)
        self.lines = VGroup(*(line for row in rows for line in row.lines))
        if isinstance(rows[0], TabSystem):
            self.numbers = VGroup(*(n for row in rows for n in row.numbers))
            self.directions = tuple(stroke for row in rows for stroke in row.directions)
        else:
            self.heads = VGroup(*(n for row in rows for n in row.heads))
            self.fingerings = VGroup(*(n for row in rows for n in row.fingerings))

    def _row_at(self, eighth):
        i = max(0, bisect_right(self.row_starts, eighth / 2) - 1)
        return self[i], eighth - 2 * self.row_starts[i]

    def playhead(self, eighth):
        row, t = self._row_at(eighth)
        return row.playhead(t)

    def get_cursor(self, eighth=0, **kwargs):
        row, t = self._row_at(eighth)
        return row.get_cursor(t, **kwargs).set_z_index(
            max(m.z_index for m in self.get_family()) + 1
        )


def _wrap(timeline, bars_per_line, line_gap, staff, tab=None, gap=0.3, *, grand=False):
    """Break only where no voice sustains, preserving ties and attack indices."""
    if type(bars_per_line) is not int or bars_per_line < 1:
        raise ValueError("Choose a positive integer for bars_per_line")
    if not np.isfinite(line_gap) or line_gap < 0:
        raise ValueError("Choose a nonnegative line gap")
    if staff.get("tab") is not None or any(
        opts.get("window_beats") is not None for opts in (staff, tab or {})
    ):
        raise ValueError(
            "Use fixed rows with to_score or to_score_tab, without a scrolling window"
        )
    bar = _ticks(timeline.bar_beats)
    total = _ticks(timeline.beats)
    if total % bar:
        raise ValueError("Fill complete measures before wrapping")
    blocked = set()
    for event in timeline.events:
        next_bar = (_ticks(event.start) // bar + 1) * bar
        blocked.update(range(next_bar, _ticks(event.end), bar))
    breaks = [t for t in range(bar, total + 1, bar) if t not in blocked]
    starts = [_ticks(e.start) for e in timeline.events]
    start = 0
    offsets = []
    scores = []
    tabs = []
    bottom = None
    column = 0
    while start < total:
        target = start + bars_per_line * bar
        # A long tie can force the row to contain more than the target count.
        stop = breaks[
            max(bisect_right(breaks, start), bisect_right(breaks, target) - 1)
        ]
        beat = start / 12
        events = tuple(
            replace(e, start=(_ticks(e.start) - start) / 12)
            for e in timeline.events[
                bisect_right(starts, start - 1) : bisect_right(starts, stop - 1)
            ]
        )
        changes = tuple(
            (t - beat, bpm) for t, bpm in timeline.tempo_changes if beat < t < stop / 12
        )
        rate = timeline.bpm
        for t, bpm in timeline.tempo_changes:
            if t <= beat:
                rate = bpm
        line = replace(timeline, events=events, bpm=rate, tempo_changes=changes)
        if tab is None:
            score = line.to_grand_staff(**staff) if grand else line.to_score(**staff)
            marks = score.heads
            group = VGroup(score)
        else:
            opts = {
                **tab,
                "extended": True,
                "first_measure": tab.get("first_measure", 1) + start // bar,
            }
            if opts.get("picking") is not None:
                if len(opts["picking"]) != len(timeline.picking):
                    raise ValueError("Supply one picking direction per onset")
                opts["picking"] = opts["picking"][column : column + len(line.picking)]
            score, digits = line.to_score_tab(
                score_config=staff, tab_config=opts, gap=gap
            )
            tabs.append(digits)
            marks = (*score.heads, *digits.numbers)
            group = VGroup(score, digits)
        for mark in marks:
            mark.music_column += column
            mark.music_interval = tuple(t + beat for t in mark.music_interval)
        if bottom is not None:
            group.shift((bottom - line_gap - group.get_top()[1]) * UP)
        bottom = group.get_bottom()[1]
        scores.append(score)
        offsets.append(beat)
        column += len(line.picking)
        start = stop
    result = ScoreRows(timeline, scores, offsets)
    if tab is not None:
        return result, ScoreRows(timeline, tabs, offsets)
    return result


class ScrollScore(_Scroll):
    """Move a RhythmStaff between quarter-note beats, including in reverse."""

    def __init__(self, score: RhythmStaff | GrandStaff, **kwargs):
        super().__init__(score, **kwargs)


class DrawScore(Succession):
    """Trace the five lines, then introduce the score in reading order."""

    def __init__(
        self, score: RhythmStaff | GrandStaff | ScoreRows, *, lag_ratio=0.13, **kwargs
    ):
        if isinstance(score, GrandStaff):
            super().__init__(
                AnimationGroup(
                    DrawScore(score.upper, lag_ratio=lag_ratio),
                    DrawScore(score.lower, lag_ratio=lag_ratio),
                    FadeIn(score.frame, run_time=0.75),
                ),
                **kwargs,
            )
            return
        if isinstance(score, ScoreRows):
            super().__init__(
                *(DrawScore(row, lag_ratio=lag_ratio) for row in score), **kwargs
            )
            return
        super().__init__(
            TraceLines(score.lines, lag_ratio=0.08, run_time=0.65),
            LaggedStart(
                FadeIn(score.header, score.end_bar, score.barlines),
                *(FadeIn(mark, shift=0.08 * UP) for mark in score.symbols if len(mark)),
                lag_ratio=lag_ratio,
                run_time=1.25,
            ),
            **kwargs,
        )


class EraseScore(Succession):
    """Remove notes and barlines before retracting the staff."""

    def __init__(
        self, score: RhythmStaff | GrandStaff | ScoreRows, *, shift=0.12 * UP, **kwargs
    ):
        if isinstance(score, GrandStaff):
            super().__init__(
                AnimationGroup(
                    EraseScore(score.upper, shift=shift),
                    EraseScore(score.lower, shift=shift),
                    FadeOut(score.frame, run_time=0.55),
                ),
                **kwargs,
            )
            return
        if isinstance(score, ScoreRows):
            super().__init__(
                *(EraseScore(row, shift=shift) for row in reversed(score)), **kwargs
            )
            return
        super().__init__(
            FadeOut(
                score.symbols,
                score.header,
                score.barlines,
                score.end_bar,
                shift=shift,
                run_time=0.55,
            ),
            TraceLines(score.lines, erase=True, run_time=0.65),
            **kwargs,
        )
