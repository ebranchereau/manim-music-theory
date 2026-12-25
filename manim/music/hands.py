"""Vector guitar hand diagrams animated on the same clock as the tab."""

from __future__ import annotations

from bisect import bisect_right
from itertools import groupby
from math import pi, sin
from typing import Any

import numpy as np
from svgelements import Path

from manim.animation.animation import Animation
from manim.constants import DOWN, LEFT, RIGHT
from manim.mobject.geometry.arc import Dot
from manim.mobject.geometry.line import Line
from manim.mobject.svg.svg_mobject import VMobjectFromSVGPath
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup
from manim.utils.color import ManimColor, interpolate_color
from manim.utils.rate_functions import linear, smoothstep

from .palette import BLUE, BOARD, BRASS, MUTED, PAPER, SLATE, STAGE
from .theory import GuitarNote
from .timing import MusicTimeline, _positive
from .zoom import _Layer


def _outline(path, ink, width, fill=None):
    return VMobjectFromSVGPath(
        Path(path),
        stroke_color=ink,
        stroke_width=width,
        fill_color=fill,
        fill_opacity=int(fill is not None),
    ).stretch(-1, 1, about_point=np.zeros(3))


class FingeringHand(VGroup):
    """Palm diagram. Thumb is 0, index through little finger are 1 through 4."""

    def __init__(
        self,
        *,
        height: float = 3,
        mirror: bool = False,
        labels=("T", "1", "2", "3", "4"),
        show_labels: bool = True,
        ink=BLUE,
        fill=BOARD,
        pad_color=SLATE,
        active_color=BRASS,
        label_color=PAPER,
        active_label_color=STAGE,
        stroke_width: float = 2.2,
        pad_radius: float = 0.15,
        attack: float = 0.065,
        release: float = 0.13,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.attack = _positive(attack, "Attack")
        self.release = _positive(release, "Release")
        self.colors = tuple(
            ManimColor(c)
            for c in (pad_color, active_color, label_color, active_label_color)
        )
        if len(labels) != 5:
            raise ValueError("Supply five finger labels, starting with the thumb")
        palm = _outline(
            "M 83 293 Q 86 269 58 236 L 9 166 C -4 146 14 130 30 142 "
            "Q 43 150 61 176 Q 68 180 65 158 L 51 51 C 48 25 80 20 85 46 "
            "L 100 130 Q 102 135 104 129 L 103 20 C 103 -5 138 -6 139 20 "
            "L 143 126 Q 145 132 147 126 L 155 38 C 157 12 190 16 189 42 "
            "L 185 142 Q 187 149 190 141 L 206 90 C 215 66 242 75 237 100 "
            "L 217 201 Q 213 226 198 248 Q 184 266 187 293 Z",
            ink,
            stroke_width,
            fill,
        )
        creases = _outline(
            "M 67 179 Q 106 199 105 238 M 98 157 Q 140 151 178 180 "
            "M 118 186 Q 148 187 167 205 M 98 267 Q 137 274 176 266",
            ink,
            stroke_width * 0.66,
        )
        self.shape = VGroup(palm, creases)
        if mirror:
            self.shape.stretch(-1, 0, about_point=np.zeros(3))
        self.pads = VGroup()
        self.labels = VGroup()
        r = 100 * _positive(pad_radius, "Pad radius")
        for (x, y), label in zip(
            [(22, 158), (69, 49), (121, 21), (172, 41), (220, 96)], labels, strict=True
        ):
            point = x * (LEFT if mirror else RIGHT) + y * DOWN
            self.pads.add(Dot(point, radius=r, color=pad_color))
            if show_labels:
                glyph = Text(str(label), color=label_color).scale_to_fit_height(
                    1.13 * r
                )
                self.labels.add(glyph.move_to(point))
        self.add(self.shape, self.pads, self.labels)
        self.scale_to_fit_height(_positive(height, "Height")).center()

    def set_fingers(self, *fingers: int) -> FingeringHand:
        """Set a still pose. Call with no arguments to release."""
        if any(type(f) is not int or not 0 <= f <= 4 for f in fingers):
            raise ValueError("Choose fingers 0 through 4")
        return self._levels(dict.fromkeys(fingers, 1.0))

    def _levels(self, levels):
        base, active, text, dark = self.colors
        for i, pad in enumerate(self.pads):
            level = levels.get(i, 0)
            pad.set_fill(interpolate_color(base, active, level))
            if len(self.labels):
                self.labels[i].set_color(interpolate_color(text, dark, level))
        return self

    def follow(self, timeline: MusicTimeline, **kwargs: Any) -> Animation:
        return _Fingers(self, timeline, **kwargs)


class _Fingers(Animation):
    def __init__(self, hand, timeline, **kwargs):
        self.timeline = timeline
        kwargs.setdefault("run_time", timeline.duration)
        kwargs.setdefault("rate_func", linear)
        super().__init__(hand, **kwargs)

    def interpolate_mobject(self, alpha):
        hand = self.mobject
        beat = self.timeline.beat_at(
            self.get_sub_alpha(alpha, 0, 1) * self.timeline.duration
        )
        levels = {}
        for e in self.timeline.events:
            if e.start > beat:
                break
            if e.finger is not None and e.attack <= beat < e.end and e.velocity:
                strength = smoothstep(
                    min(
                        1,
                        (beat - e.attack) / hand.attack,
                        (e.end - beat) / hand.release,
                    )
                )
                levels[e.finger] = max(strength, levels.get(e.finger, 0))
        hand._levels(levels)


class PickingHand(VGroup):
    """Picking hand over six strings in the player's view, bass string first."""

    def __init__(
        self,
        *,
        spacing: float = 0.37,
        length: float = 2.3,
        hand_scale: float = 1,
        strings: bool = True,
        show_labels: bool = True,
        show_hand: bool = True,
        strums_only: bool = True,
        fade_beats: float = 0.22,
        labels=("6", "5", "4", "3", "2", "1"),
        mirror: bool = False,
        treble_on_top: bool = False,
        ink=BLUE,
        fill=BOARD,
        pick_color=BRASS,
        string_color=MUTED,
        stroke_width: float = 2.2,
        travel: float = 0.23,
        lift: float = 0.72,
        overshoot: float = 0.38,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.strums_only = strums_only
        if not np.isfinite(fade_beats) or fade_beats < 0:
            raise ValueError("Fade beats must be finite and nonnegative")
        self.fade_beats = fade_beats
        self.travel = _positive(travel, "Travel")
        self.lift = lift
        self.overshoot = overshoot
        if (
            not np.isfinite([lift, overshoot]).all()
            or min(lift, overshoot) < 0
            or len(labels) != 6
        ):
            raise ValueError("Use six labels and nonnegative lift and overshoot")
        self.mirror = mirror
        self.treble_on_top = treble_on_top
        span = _positive(length, "Length") * RIGHT
        gap = _positive(spacing, "Spacing") * DOWN
        self.strings = VGroup()
        self.labels = VGroup()
        for i, label in enumerate(labels):
            start = gap * (5 - i if treble_on_top else i)
            line = Line(
                start, start + span, color=string_color, stroke_width=3 - 0.36 * i
            )
            self.strings.add(line.set_stroke(opacity=0.74 if strings else 0))
            if show_labels:
                glyph = Text(str(label), color=string_color).scale_to_fit_height(
                    spacing * 0.56
                )
                self.labels.add(glyph.move_to(start + spacing * 0.75 * LEFT))
        self.pick = _outline(
            "M 0 0 Q -6 -37 18 -52 Q 41 -58 51 -28 Q 47 -7 0 0 Z",
            pick_color,
            1,
            pick_color,
        )
        self.grip = VGroup(self.pick)
        if show_hand:
            self.grip.add(
                _outline(
                    "M 113 -75 Q 97 -74 82 -88 Q 61 -103 30 -78 L 5 -51 "
                    "C -8 -31 8 -13 26 -23 L 36 -29 C 18 -9 36 4 51 -2 "
                    "C 47 12 68 14 76 8 Q 83 15 98 6 L 135 -21 Z",
                    ink,
                    stroke_width,
                    fill,
                ),
                _outline(
                    "M 74 -78 Q 57 -68 22 -58 C -5 -50 2 -22 27 -26 "
                    "L 65 -36 Q 79 -38 88 -51",
                    ink,
                    stroke_width,
                    fill,
                ),
                _outline(
                    "M 14 -52 Q 30 -60 36 -40 Q 17 -31 14 -43 Z "
                    "M 51 -2 L 70 -19 M 76 8 L 93 -10",
                    ink,
                    stroke_width * 0.7,
                ),
            )
        self.grip.scale(
            _positive(hand_scale, "Hand scale") * spacing / 95, about_point=np.zeros(3)
        )
        if mirror:
            self.grip.stretch(-1, 0, about_point=np.zeros(3))
        # The first point of the pick is the string contact point.
        self.grip.shift(span * 0.5 + gap * 2.5)
        self.add(self.strings, self.labels, self.grip).center()
        self._visibility = _Layer(self)

    def _place(self, string, lift=0):
        line = self.strings[0]
        step = self.strings[1].get_center() - line.get_center()
        axis = line.get_vector() / line.get_length()
        target = line.get_center() + (6 - string) * step
        target += axis * lift * np.linalg.norm(step) * (-1 if self.mirror else 1)
        self.grip.shift(target - self.pick.get_start())
        return self

    def at_string(self, string: int) -> PickingHand:
        if type(string) is not int or not 1 <= string <= 6:
            raise ValueError("Choose string 1 through 6")
        return self._place(string)

    def follow(self, timeline: MusicTimeline, **kwargs: Any) -> Animation:
        return _Pick(self, timeline, **kwargs)


class _Pick(Animation):
    def __init__(self, hand, timeline, *, directions=None, **kwargs):
        self.timeline = timeline
        self.moves = []
        self.sections = []
        if directions is None:
            directions = timeline.picking
        if len(directions) != len(timeline.picking) or any(
            d not in ("down", "up", None) for d in directions
        ):
            raise ValueError("Give a direction or None for each onset")
        groups = groupby(timeline.events, key=lambda e: e.start)
        for (start, events), fallback in zip(groups, directions, strict=True):
            notes = [e for e in events if e.note is not None and e.velocity]
            if not notes or (hand.strums_only and len(notes) < 2):
                continue
            if any(not isinstance(e.note, GuitarNote) for e in notes):
                raise ValueError("Picking needs guitar positions")
            end = min(e.end for e in notes)
            if self.sections and start <= self.sections[-1][1] + 1e-8:
                self.sections[-1] = (
                    self.sections[-1][0],
                    max(end, self.sections[-1][1]),
                )
            else:
                self.sections.append((start, end))
            direction = next((e.stroke for e in notes if e.stroke), fallback or "down")
            strings = sorted(
                (e.note.string for e in notes), reverse=direction == "down"
            )
            delta = -1 if direction == "down" else 1
            self.moves.append(
                (start, strings[0], strings[-1], delta, max(e.delay for e in notes))
            )
        self.times = [move[0] for move in self.moves] + [timeline.beats]
        if any(
            move[4] >= self.times[i + 1] - move[0] for i, move in enumerate(self.moves)
        ):
            raise ValueError("A pick sweep must finish before the next attack")
        kwargs.setdefault("run_time", timeline.duration)
        kwargs.setdefault("rate_func", linear)
        super().__init__(hand, **kwargs)

    def interpolate_mobject(self, alpha):
        hand = self.mobject
        beat = self.timeline.beat_at(
            self.get_sub_alpha(alpha, 0, 1) * self.timeline.duration
        )
        if hand.strums_only:
            opacity = 0
            for a, b in self.sections:
                if a <= beat < b or beat == b == self.timeline.beats:
                    fade = min(hand.fade_beats, (b - a) / 2)
                    opacity = 1
                    if fade and b < self.timeline.beats:
                        opacity = smoothstep(min(1, (b - beat) / fade))
                    break
                if a > beat:
                    if hand.fade_beats:
                        opacity = smoothstep(max(0, 1 - (a - beat) / hand.fade_beats))
                    break
            hand._visibility.reveal(opacity)
            if not opacity:
                return
        else:
            hand._visibility.reveal(1)
        if not self.moves:
            return
        i = max(0, bisect_right(self.times[:-1], beat) - 1)
        start, first, last, delta, spread = self.moves[i]
        elapsed = max(0, beat - start)
        interval = self.times[i + 1] - start
        sweep = spread or min(interval * 0.43, hand.travel)
        extra = delta * hand.overshoot
        if elapsed < sweep:
            t = elapsed / sweep
            hand._place(
                first + (last - first) * t
                if spread
                else first + (last - first + extra) * smoothstep(t)
            )
            return
        follow = min(hand.travel * 0.4, (interval - sweep) * 0.35) if spread else 0
        if elapsed < sweep + follow:
            hand._place(last + extra * smoothstep((elapsed - sweep) / follow))
            return
        end = last + extra
        if i + 1 == len(self.moves):
            hand._place(end)
            return
        # The return stroke travels clear of the strings and settles on the next attack.
        t = max(
            0,
            1
            - (interval - elapsed) / min(interval - sweep - follow, hand.travel * 1.6),
        )
        hand._place(
            end + (self.moves[i + 1][1] - end) * smoothstep(t),
            hand.lift * sin(pi * t) ** 2,
        )
