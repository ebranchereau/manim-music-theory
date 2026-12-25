"""Recorded narration, animated subtitles and framing for music lessons."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise
from math import ceil, isfinite
from pathlib import Path
from textwrap import fill
from typing import Any

import numpy as np
import srt

from manim._config import config
from manim.animation.animation import Animation
from manim.constants import DOWN, RIGHT, UP
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup
from manim.scene.audio_mixer import SAMPLE_RATE, _decode, _probe_duration
from manim.utils.rate_functions import linear, smoothstep
from manim.utils.sounds import get_full_sound_file_path

from .audio import Voiceover
from .palette import PAPER, STAGE
from .theory import GuitarNote
from .timing import MusicEvent, MusicTimeline, _positive, _timed_cue
from .zoom import _Layer


def _voice_path(voice):
    if voice.beat != 0:
        raise ValueError(
            "Narration starts at beat zero. Use tracks for offset recordings."
        )
    return get_full_sound_file_path(voice.path, Path(config.assets_dir))


def _speech_spans(samples, count, threshold_db, pause, padding, window):
    """Split at the longest pauses between audible blocks, in chronological order."""
    for value, name in ((pause, "Pause"), (window, "Window")):
        _positive(value, name)
    if (
        not isfinite(threshold_db)
        or threshold_db >= 0
        or not isfinite(padding)
        or padding < 0
    ):
        raise ValueError("Use a negative relative threshold and nonnegative padding")
    size = max(1, round(window * SAMPLE_RATE))
    frames = samples.shape[1]
    if not frames:
        raise ValueError("Empty narration")
    # Sum energy in blocks without copying a long stereo take into a float array.
    whole = frames // size * size
    blocks = samples[:, :whole].reshape(samples.shape[0], whole // size, size)
    power = np.einsum("ijk,ijk->j", blocks, blocks, dtype=float) / (
        size * samples.shape[0]
    )
    if whole < frames:
        power = np.r_[power, np.mean(np.square(samples[:, whole:], dtype=float))]
    voiced = np.flatnonzero(power > power.max() * 10 ** (threshold_db / 10))
    if not len(voiced):
        raise ValueError("Recording contains no audible phrases")
    gaps = (np.diff(voiced) - 1) * size / SAMPLE_RATE
    choices = np.flatnonzero(gaps >= pause)
    if len(choices) < count - 1:
        raise ValueError(
            "Too few pauses for the caption lines. Reduce pause or supply timed captions."
        )
    cuts = sorted(choices, key=lambda i: -gaps[i])[: count - 1]
    spans = [
        (
            group[0] * size / SAMPLE_RATE,
            min(frames, (group[-1] + 1) * size) / SAMPLE_RATE,
        )
        for group in np.split(voiced, np.sort(np.asarray(cuts, dtype=int)) + 1)
    ]
    for i, (start, end) in enumerate(spans):
        left = (spans[i - 1][1] + start) / 2 if i else 0
        right = (end + spans[i + 1][0]) / 2 if i + 1 < count else frames / SAMPLE_RATE
        yield float(max(left, start - padding)), float(min(right, end + padding))


@dataclass(frozen=True)
class CaptionCue:
    """One caption in seconds relative to the beginning of a narration."""

    start: float
    end: float
    text: str

    def __post_init__(self):
        if not 0 <= self.start < self.end or not isfinite(self.end):
            raise ValueError("Caption times must be finite and increasing")
        if not self.text.strip():
            raise ValueError("Caption text cannot be empty")


@dataclass(frozen=True)
class Narration:
    """A local clock for captions and scene cues, with an optional recorded voice."""

    captions: tuple[CaptionCue, ...]
    duration: float | None = None
    voice: Voiceover | None = None

    def __post_init__(self):
        cues = tuple(self.captions)
        if not cues or any(a.end > b.start for a, b in pairwise(cues)):
            raise ValueError("Provide ordered, non-overlapping captions")
        end = cues[-1].end
        if self.voice is not None:
            path = _voice_path(self.voice)
            length = _probe_duration(path)
            if length is None:
                length = _decode(path).shape[1] / SAMPLE_RATE
            end = max(end, length)
        duration = (
            end if self.duration is None else _positive(self.duration, "Duration")
        )
        if duration + 1e-6 < end:
            raise ValueError("Duration would cut off the narration or captions")
        object.__setattr__(self, "duration", float(duration))
        object.__setattr__(self, "captions", cues)

    @classmethod
    def from_beats(
        cls,
        music: MusicTimeline,
        lines: Iterable[tuple[float, float, str]],
        *,
        speed: float = 1,
    ) -> Narration:
        """Map (start beat, end beat, text) through the entire tempo map."""
        scale = _positive(speed, "Speed")
        cues = tuple(
            CaptionCue(music.seconds_at(a) / scale, music.seconds_at(b) / scale, text)
            for a, b, text in lines
        )
        return cls(cues, music.duration / scale)

    @classmethod
    def from_srt(
        cls,
        path: str | Path,
        *,
        voice: Voiceover | None = None,
        duration: float | None = None,
    ) -> Narration:
        """Read a timed UTF-8 subtitle file, preserving line breaks."""
        items = srt.parse(Path(path).read_text(encoding="utf-8-sig"))
        return cls(
            tuple(
                CaptionCue(
                    row.start.total_seconds(), row.end.total_seconds(), row.content
                )
                for row in items
            ),
            duration,
            voice,
        )

    @classmethod
    def from_voiceover(
        cls,
        voice: Voiceover,
        lines: Iterable[str],
        *,
        threshold_db: float = -32,
        pause: float = 0.32,
        padding: float = 0.12,
        window: float = 0.01,
    ) -> Narration:
        """Place supplied lines at detected pauses in an isolated voice recording."""
        if isinstance(lines, str):
            lines = [lines]
        lines = tuple(lines)
        if not lines:
            raise ValueError("Supply at least one caption line")
        path = _voice_path(voice)
        samples = _decode(path)
        spans = _speech_spans(samples, len(lines), threshold_db, pause, padding, window)
        cues = tuple(
            CaptionCue(a, b, line) for (a, b), line in zip(spans, lines, strict=True)
        )
        return cls(
            cues,
            voice=voice,
            duration=max(samples.shape[1] / SAMPLE_RATE, _probe_duration(path) or 0),
        )

    def to_timeline(
        self,
        notes: Iterable[GuitarNote | int | tuple[GuitarNote | int, ...] | None],
        *,
        bpm: float = 60,
        gate: float = 1,
        velocity: float = 1,
    ) -> MusicTimeline:
        """Sound one note or simultaneous group per caption, preserving intervening rests."""
        scale = _positive(bpm, "BPM") / 60
        notes = tuple(notes)
        if len(notes) != len(self.captions) or not 0 < gate <= 1:
            raise ValueError("Provide one entry per caption and a gate in (0, 1]")
        events = []
        last = 0
        for line, item in zip(self.captions, notes, strict=True):
            if item is None:
                continue
            group = item if isinstance(item, tuple) else (item,)
            if not group or None in group:
                raise ValueError("A simultaneous group needs sounding notes")
            start = line.start * scale
            length = (line.end - line.start) * gate * scale
            if start > last + 1e-9:
                events.append(MusicEvent(None, last, start - last))
            events.extend(
                MusicEvent(n, start, length, velocity=velocity) for n in group
            )
            last = start + length
        if last < self.duration * scale - 1e-9:
            events.append(MusicEvent(None, last, self.duration * scale - last))
        return MusicTimeline(tuple(events), bpm=bpm)

    def cue(
        self, animation, index: int, *, offset: float = 0, duration: float | None = None
    ):
        """Fit an animation to caption index, optionally overriding its start or length in seconds."""
        cue = self.captions[index]
        start = cue.start + offset
        end = cue.end if duration is None else start + duration
        return _timed_cue(animation, start, end, self.duration)


class AnimatedSubtitles(Animation):
    """A fixed-in-frame subtitle layer with reversible, time-based fades."""

    def __init__(
        self,
        narration: Narration,
        *,
        position=None,
        max_width: float | None = None,
        max_height: float = 1.0,
        font_size: float = 31,
        color=PAPER,
        text_config: dict | None = None,
        wrap: bool = True,
        fade_in: float = 0.18,
        fade_out: float = 0.18,
        rise: float = 0.08,
        outline_color=STAGE,
        outline_width: float = 3,
        fixed: bool = True,
        z_index: int = 200,
        **kwargs: Any,
    ):
        self.narration = narration
        self.starts = tuple(cue.start for cue in narration.captions)
        if any(
            not isfinite(x) or x < 0 for x in (fade_in, fade_out, outline_width)
        ) or not isfinite(rise):
            raise ValueError(
                "Use finite subtitle motion and nonnegative fades and outline"
            )
        self.fade_in, self.fade_out, self.rise = fade_in, fade_out, rise
        self.position = np.array(
            position
            if position is not None
            else DOWN * (config.frame_height / 2 - 0.8),
            dtype=float,
        )
        width = _positive(
            config.frame_width * 0.9 if max_width is None else max_width,
            "Caption width",
        )
        _positive(max_height, "Caption height")
        style = {
            "font_size": _positive(font_size, "Font size"),
            "color": color,
            **(text_config or {}),
        }
        group = VGroup()
        self.layers = []
        for cue in narration.captions:
            line = Text(cue.text, **style)
            if wrap and line.width > width and "\n" not in cue.text:
                rows = ceil(line.width / width)
                wrapped = fill(
                    cue.text,
                    width=ceil(len(cue.text) / rows) + 2,
                    break_long_words=False,
                    break_on_hyphens=False,
                )
                line = Text(wrapped, **style)
            if not line.width or not line.height:
                raise ValueError("Caption contains no visible glyphs")
            line.scale(min(1, width / line.width, max_height / line.height)).move_to(
                self.position
            )
            line.set_stroke(outline_color, width=outline_width, background=True)
            group.add(line)
            self.layers.append(_Layer(line))
            self.layers[-1].reveal(0)
        if fixed:
            group.fix_in_frame()
        self.active = None
        kwargs.setdefault("run_time", narration.duration)
        kwargs.setdefault("rate_func", linear)
        kwargs.setdefault("remover", True)
        super().__init__(group.set_z_index(z_index), **kwargs)

    def interpolate_mobject(self, alpha):
        now = self.get_sub_alpha(alpha, 0, 1) * self.narration.duration
        index = bisect_right(self.starts, now) - 1
        if index < 0 or now >= self.narration.captions[index].end:
            index = None
        if self.active is not None and self.active != index:
            self.layers[self.active].reveal(0)
        self.active = index
        if index is None:
            return
        cue = self.narration.captions[index]
        half = (cue.end - cue.start) / 2
        entering = (
            smoothstep(min(1, (now - cue.start) / min(half, self.fade_in)))
            if self.fade_in
            else 1
        )
        leaving = (
            smoothstep(min(1, (cue.end - now) / min(half, self.fade_out)))
            if self.fade_out
            else 1
        )
        layer = self.layers[index]
        layer.mob.move_to(self.position + self.rise * (entering - leaving) * UP)
        layer.reveal(entering * leaving)


def lesson_config(
    *,
    portrait: bool = False,
    transparent: bool = False,
    short_edge: int = 1080,
    fps: float = 60,
    frame_size: float = 8,
) -> dict:
    """Manim tempconfig settings for a 16:9 or 9:16 lesson or alpha overlay."""
    if type(short_edge) is not int or short_edge < 2 or short_edge % 2:
        raise ValueError("Choose an even pixel count for the short edge")
    long_edge = 2 * round(short_edge * 8 / 9)
    w, h = (short_edge, long_edge) if portrait else (long_edge, short_edge)
    unit = _positive(frame_size, "Frame size") / short_edge
    return {
        "pixel_width": w,
        "pixel_height": h,
        "frame_width": w * unit,
        "frame_height": h * unit,
        "frame_rate": _positive(fps, "Frame rate"),
        "format": "mov" if transparent else "mp4",
        "transparent": transparent,
    }


class LessonLayout:
    """Reserve independent title, diagram and caption areas inside the scene frame."""

    def __init__(
        self,
        *,
        width=None,
        height=None,
        margin: float = 0.5,
        top: float = 0.35,
        bottom: float = 0.35,
        header_height: float = 1.1,
        subtitle_height: float = 1.05,
        gap: float = 0.24,
    ):
        w = _positive(config.frame_width if width is None else width, "Frame width")
        h = _positive(config.frame_height if height is None else height, "Frame height")
        if any(
            not isfinite(x) or x < 0
            for x in (margin, top, bottom, header_height, subtitle_height, gap)
        ):
            raise ValueError("Margins, heights and gaps must be nonnegative")
        self.portrait = h > w
        self.width = _positive(w - 2 * margin, "Usable width")
        self.header_height = header_height
        self.subtitle_height = subtitle_height
        self.header_center = (h / 2 - top - header_height / 2) * UP
        self.subtitle_center = (h / 2 - bottom - subtitle_height / 2) * DOWN
        y1 = h / 2 - top - header_height - (gap if header_height else 0)
        y0 = -h / 2 + bottom + subtitle_height + (gap if subtitle_height else 0)
        self.center = (y1 + y0) / 2 * UP
        self.height = _positive(y1 - y0, "Diagram area height")

    @staticmethod
    def _fit(view, width, height, center, enlarge):
        if not view.width or not view.height or min(width, height) <= 0:
            raise ValueError("Provide a visible object and a positive layout region")
        factor = min(width / view.width, height / view.height)
        return view.scale(factor if enlarge else min(1, factor)).move_to(center)

    def header(
        self,
        title,
        *,
        host=None,
        buff: float = 0.28,
        font_size: float = 42,
        color=PAPER,
        text_config: dict | None = None,
    ):
        """Return a title and optional character, ready for independent entrances."""
        if isinstance(title, str):
            title = Text(
                title, **{"font_size": font_size, "color": color, **(text_config or {})}
            )
        group = (
            VGroup(title)
            if host is None
            else VGroup(host, title).arrange(RIGHT, buff=buff)
        )
        return self._fit(
            group, self.width, self.header_height, self.header_center, False
        )

    def arrange(
        self,
        *views,
        stack: bool | None = None,
        weights=None,
        buff: float = 0.52,
        enlarge: bool = True,
    ):
        """Place diagrams in weighted slots. Stack by default in portrait frames."""
        stack = self.portrait if stack is None else stack
        weights = tuple(weights) if weights is not None else (1,) * len(views)
        if not views or len(weights) != len(views) or not isfinite(buff) or buff < 0:
            raise ValueError("Choose one weight per view and a nonnegative gap")
        total = sum(_positive(x, "View weight") for x in weights)
        axis = DOWN if stack else RIGHT
        span = self.height if stack else self.width
        room = _positive(span - buff * (len(views) - 1), "Diagram space")
        offset = -span / 2
        for view, weight in zip(views, weights, strict=True):
            size = room * weight / total
            center = self.center + axis * (offset + size / 2)
            self._fit(
                view,
                self.width if stack else size,
                size if stack else self.height,
                center,
                enlarge,
            )
            offset += size + buff
        return VGroup(*views)

    def subtitles(self, **kwargs):
        """Options for AnimatedSubtitles or MusicScene.narrate(subtitle_config=...)."""
        return {
            "position": self.subtitle_center,
            "max_width": self.width,
            "max_height": self.subtitle_height,
            **kwargs,
        }
