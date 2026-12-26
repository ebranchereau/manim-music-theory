"""Pitch-addressable piano keys with a fixed-width horizontal viewport."""

from __future__ import annotations

import re
from functools import partial

import numpy as np

from manim.animation.animation import Animation
from manim.mobject.geometry.polygram import Rectangle
from manim.mobject.mobject import override_animate
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup
from manim.utils.rate_functions import smoothstep, there_and_back_with_pause

from .palette import BLUE, BOARD, PAPER, STAGE
from .theory import GuitarNote, _midi_class, _pitch_class, pitch_name

_WHITE = (0, 2, 4, 5, 7, 9, 11)


def _pitch(value):
    if isinstance(value, GuitarNote):
        value = value.midi
    if isinstance(value, str):
        m = re.fullmatch(r"([a-gA-G])([#♯b♭]?)(-?\d+)", value)
        if not m:
            raise ValueError("Give an octave such as C4, or use a MIDI pitch")
        letter, sign, octave = m.groups()
        value = (
            12 * (int(octave) + 1)
            + _pitch_class(letter)
            + {"": 0, "#": 1, "♯": 1, "b": -1, "♭": -1}[sign]
        )
    _midi_class(value)
    return value


def _bounds(start, end):
    a, b = _pitch(start), _pitch(end)
    if b < a or a % 12 not in _WHITE or b % 12 not in _WHITE:
        raise ValueError("Choose an ascending keyboard range with white end keys")
    return a, b


def _x(m):
    return (
        7 * (m // 12)
        + sum(c < m % 12 for c in _WHITE)
        + (0.5 if m % 12 in _WHITE else 0)
    )


class PianoKeyboard(VGroup):
    """Use key(60), key("C4") or key(GuitarNote(3,5)) for the same key.

    White keys default to key_aspect times their height, up to 9.8 units
    overall. Explicit length overrides automatic sizing. Zoom keeps the frame.
    """

    def __init__(
        self,
        start="C3",
        end="C6",
        *,
        length=None,
        key_aspect=0.26,
        key_height=2.1,
        black_width=0.61,
        black_height=0.61,
        white_color=PAPER,
        black_color=BOARD,
        line_color=STAGE,
        stroke_width=2,
        labels=None,
        label_color=BOARD,
        black_label_color=PAPER,
        label_size=0.34,
        flats=False,
        show_black_labels=True,
        press_color=BLUE,
        text_config=None,
        **kwargs,
    ):
        self.start, self.end = _bounds(start, end)
        if not np.isfinite(key_aspect) or key_aspect <= 0:
            raise ValueError("Key aspect must be positive and finite")
        if length is None:
            count = _x(self.end) - _x(self.start) + 1
            length = min(9.8, count * key_height * key_aspect)
        if (
            not np.isfinite([length, key_height, label_size]).all()
            or min(length, key_height, label_size) <= 0
            or not 0 < black_width < 1
            or not 0 < black_height < 1
        ):
            raise ValueError(
                "Choose positive dimensions and black-key fractions between zero and one"
            )
        if labels not in (None, "notes", "octaves", "C") and not isinstance(
            labels, dict
        ):
            raise ValueError("Use notes, octaves, C, a MIDI label dictionary or None")
        self.labels = VGroup()
        self.keys = VGroup()
        self.press_color = press_color
        self._width = black_width
        self._height = black_height
        self._label_size = label_size
        self._styles = (white_color, black_color, line_color, stroke_width)
        self._label_options = (
            labels,
            label_color,
            black_label_color,
            flats,
            show_black_labels,
            text_config or {},
        )
        self._frame = Rectangle(
            width=length, height=key_height, stroke_width=0, fill_opacity=0
        )
        super().__init__(self._frame, self.keys, self.labels, **kwargs)
        self.set_range(self.start, self.end)

    def _prepare(self, a, b):
        old = {k.music_note: k for k in self.keys}
        old_labels = {label.key_pitch: label for label in self.labels}
        white, black, line, width = self._styles
        mode, ink, dark_ink, flats, show_black, config = self._label_options
        keys = []
        labels = []
        for m in range(a, b + 1):
            dark = m % 12 not in _WHITE
            key = old.get(m)
            if key is None:
                key = Rectangle(
                    width=1,
                    height=1,
                    fill_color=black if dark else white,
                    fill_opacity=1,
                    stroke_color=line,
                    stroke_width=width,
                )
                key.music_note, key.music_column = m, None
                key.music_role = "key"
                key.set_z_index(self.z_index + 2 * dark)
            keys.append(key)
            if (
                mode is None
                or (mode == "C" and m % 12 != 0)
                or (dark and not show_black)
            ):
                continue
            label = old_labels.get(m)
            if label is None:
                value = pitch_name(m, flats=flats).replace("b", "♭").replace("#", "♯")
                if isinstance(mode, dict):
                    if m not in mode:
                        continue
                    value = str(mode[m])
                elif mode != "notes":
                    value += str(m // 12 - 1)
                label = Text(value, **{"color": dark_ink if dark else ink, **config})
                label.key_pitch = m
                label.set_z_index(self.z_index + 3)
            labels.append(label)
        self.keys.submobjects = keys
        self.labels.submobjects = labels

    def _place(self, left, right):
        self._visible_range = (left, right)
        frame = self._frame
        tr, tl, bl, _ = frame.get_vertices()
        axis = tr - tl
        down = bl - tl
        unit = np.linalg.norm(axis) / (right - left)
        anchors = {}
        for key in self.keys:
            m = key.music_note
            dark = m % 12 not in _WHITE
            w = self._width if dark else 1
            x = _x(m)
            a, b = np.clip(
                [
                    (x - w / 2 - left) / (right - left),
                    (x + w / 2 - left) / (right - left),
                ],
                0,
                1,
            )
            u, v = tl + a * axis, tl + b * axis
            height = down * (self._height if dark else 1)
            key.set_points_as_corners([u, v, v + height, u + height, u])
            key.set_opacity(float(b > a))
            if b > a:
                key.set_stroke(width=self._styles[3])
            anchors[m] = ((u + v) / 2 + height, (b - a) * (right - left) / w, w)
        for label in self.labels:
            pos, fraction, w = anchors[label.key_pitch]
            label.scale_to_fit_height(
                min(unit * self._label_size, 0.14 * np.linalg.norm(down))
            )
            if label.width > 0.85 * unit * w:
                label.scale_to_fit_width(0.85 * unit * w)
            label.move_to(pos - 0.14 * down)
            label.set_fill(opacity=smoothstep(np.clip((fraction - 0.5) * 2, 0, 1)))

    def set_range(self, start, end):
        """Change the visible white-key bounds while preserving the frame."""
        self.start, self.end = _bounds(start, end)
        self._prepare(self.start, self.end)
        self._place(_x(self.start) - 0.5, _x(self.end) + 0.5)
        return self

    @override_animate(set_range)
    def _animate_range(self, start, end, anim_args=None):
        return ZoomKeyboard(self, start, end, **(anim_args or {}))

    def key(self, pitch):
        m = _pitch(pitch)
        for key in self.keys:
            if key.music_note == m:
                return key
        raise ValueError("Key outside the visible keyboard")

    def press(self, *notes, color=None, sustain=1 / 3, **kwargs):
        """Animate a single key or chord with an attack, hold and release."""
        from .link import MusicLink

        if not 0 <= sustain < 1:
            raise ValueError("Sustain is a fraction of run_time in [0, 1)")
        kwargs.setdefault(
            "rate_func", partial(there_and_back_with_pause, pause_ratio=sustain)
        )
        pitches = [
            _pitch(n) if isinstance(n, str) and n[-1:].isdigit() else n for n in notes
        ]
        return MusicLink(
            self, color=self.press_color if color is None else color
        ).highlight(*pitches, **kwargs)


class ZoomKeyboard(Animation):
    def __init__(self, keyboard, start, end, **kwargs):
        self.target = _bounds(start, end)
        super().__init__(keyboard, **kwargs)

    def begin(self):
        k = self.mobject
        self.source = (k.start, k.end)
        k._prepare(min(k.start, self.target[0]), max(k.end, self.target[1]))
        super().begin()

    def interpolate_mobject(self, alpha):
        self.t = self.get_sub_alpha(alpha, 0, 1)
        left, right = [
            (1 - self.t) * _x(a) + self.t * _x(b)
            for a, b in zip(self.source, self.target, strict=True)
        ]
        self.mobject._place(left - 0.5, right + 0.5)

    def finish(self):
        super().finish()
        self.mobject.set_range(*(self.source if self.t < 0.5 else self.target))
