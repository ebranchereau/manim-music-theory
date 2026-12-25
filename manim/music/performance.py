"""Use ordinary Manim plays and sounds to perform a musical timeline."""

from __future__ import annotations

from collections.abc import Iterable
from math import floor
from typing import Any

import numpy as np

from manim.animation.animation import Animation
from manim.constants import RIGHT
from manim.mobject.geometry.arc import Dot
from manim.mobject.types.vectorized_mobject import VGroup
from manim.scene.scene import Scene
from manim.utils.rate_functions import linear, smoothstep

from .audio import AudioTrack, Instrument, _audio_path, render_audio
from .chords import ChordDiagram
from .guitar import Fretboard
from .harmony import Chord, Scale
from .link import MusicLink
from .palette import BRASS, SLATE, STAGE
from .progression import ChordProgression, VoiceLeading
from .tab import TabSystem
from .theory import GuitarNote
from .timing import MusicEvent, MusicTimeline, _positive


class Metronome(VGroup):
    """One light per beat. Place this like any other VGroup before playback."""

    def __init__(self, beats_per_bar: int = 4, **kwargs: Any) -> None:
        if type(beats_per_bar) is not int or beats_per_bar < 1:
            raise ValueError("Beats per bar must be a positive integer")
        super().__init__(
            *(Dot(radius=0.075, color=SLATE) for _ in range(beats_per_bar)), **kwargs
        )
        self.arrange(RIGHT, buff=0.21)


class _FollowMusic(Animation):
    """Transient foreground layer driven by the same clock as the audio samples."""

    def __init__(
        self,
        timeline: MusicTimeline,
        board: Fretboard | None,
        tab: TabSystem | None,
        metronome: Metronome | None,
    ):
        self.timeline = timeline
        self.duration = timeline.duration
        self.board = board
        self.tab = tab
        layer = VGroup()
        self.cursor = None
        self.lights = VGroup()
        self.fingers = {}
        if tab is not None:
            if (
                tuple(
                    2 * beat
                    for beat in sorted(
                        {e.start for e in timeline.events} | {timeline.beats}
                    )
                )
                != tab.onsets
            ):
                raise ValueError("Tab onsets must match the music timeline")
            self.cursor = tab.get_cursor()
            layer.add(self.cursor)
        if metronome is not None:
            if len(metronome) != timeline.beats_per_bar:
                raise ValueError("Metronome must match the beats per bar")
            self.lights = metronome.copy().set_color(BRASS)
            layer.add(self.lights)
        if board is not None:
            displayed = {m.note: m for m in board.markers}
            for event in timeline.events:
                note = event.note
                if note is None or note in self.fingers:
                    continue
                if not isinstance(note, GuitarNote):
                    raise ValueError(
                        "Fretboard playback needs explicit GuitarNote positions"
                    )
                if note in displayed:
                    marker = displayed[note].copy()
                    marker[0].set_fill(BRASS)
                    marker[1].set_color(STAGE)
                else:
                    marker = board.marker(note)
                marker[0].set_stroke(BRASS, width=2)
                marker.set_z_index(board.z_index + 3)
                self.fingers[note] = marker
                layer.add(marker)
        super().__init__(layer, rate_func=linear, remover=True)

    def interpolate_mobject(self, alpha: float) -> None:
        seconds = alpha * self.duration
        beat = self.timeline.beat_at(seconds)
        if self.cursor is not None:
            self.cursor.move_to(self.tab.playhead(beat * 2))
            self.cursor.set_opacity(smoothstep(min(1.0, alpha * 50, (1 - alpha) * 50)))
        for i, light in enumerate(self.lights):
            active = floor(beat) % len(self.lights) == i
            light.set_opacity((1 - (beat % 1) ** 2) if active and alpha < 1 else 0)
        if not self.fingers:
            return
        levels = {}
        for note, _, level in self.timeline._active_notes(beat):
            levels[note] = max(levels.get(note, 0.0), level)
        for note, marker in self.fingers.items():
            level = levels.get(note, 0.0)
            if level and (
                note.fret == 0 or self.board._left < note.fret <= self.board._right
            ):
                # Query the live neck after any parallel zoom, even mid-phrase.
                spacing = np.linalg.norm(self.board.string_step())
                size = spacing * self.board._marker_scale(note.fret)
                marker.scale_to_fit_width(size * (0.92 + 0.13 * level))
                marker.move_to(self.board.position(note))
                marker.set_opacity(level)
            else:
                marker.set_opacity(0)


class MusicScene(Scene):
    """A Scene whose musical cues use quarter-note beats.

    The scene BPM applies to play_beats, wait_beats and raw notes. An explicit
    MusicTimeline carries its own tempo map. A speed override changes the
    synthesized music and animation together. Recordings retain their duration.
    """

    bpm: float = 90

    def _speed(self, speed: float | None) -> float:
        return _positive(self.animation_speed if speed is None else speed, "Speed")

    def play_beats(
        self, *animations: Any, beats: float = 1, speed: float | None = None
    ) -> None:
        """Fit an ordinary Manim play to the indicated number of beats."""
        self.play(
            *animations,
            run_time=60 * _positive(beats, "Beats") / _positive(self.bpm, "BPM"),
            speed=self._speed(speed),
        )

    def wait_beats(self, beats: float = 1, *, speed: float | None = None) -> None:
        self.wait(
            60
            * _positive(beats, "Beats")
            / (_positive(self.bpm, "BPM") * self._speed(speed))
        )

    def perform(
        self,
        music: MusicTimeline
        | Scale
        | Chord
        | ChordDiagram
        | ChordProgression
        | VoiceLeading
        | Iterable[GuitarNote | int | None],
        *animations: Any,
        board: Fretboard | None = None,
        tab: TabSystem | None = None,
        metronome: Metronome | None = None,
        link: MusicLink | None = None,
        click: bool = False,
        instrument: Instrument | str | None = Instrument.GUITAR,
        tracks: Iterable[AudioTrack] = (),
        speed: float | None = None,
    ) -> None:
        """Play a phrase with optional notation, markers, recordings and parallel animations.

        Add the diagrams and visual metronome to the scene first. Pass link
        to pulse marked pitches across diagrams, and tab for a moving cursor. A boxed scale
        uses its guitar positions, an unboxed scale plays one ascending pass,
        and a Chord sounds simultaneously. For rhythmic control pass a timeline.
        """
        if isinstance(music, (ChordProgression, VoiceLeading)):
            timeline = music.timeline
            animations = (
                *animations,
                music.follow() if isinstance(music, ChordProgression) else music,
            )
        elif isinstance(music, MusicTimeline):
            timeline = music
        elif isinstance(music, (Chord, ChordDiagram)):
            pitches = (
                music.sounding
                if isinstance(music, ChordDiagram)
                else music.midi_notes()
            )
            timeline = MusicTimeline(
                tuple(MusicEvent(n, 0) for n in pitches), bpm=self.bpm
            )
        else:
            if isinstance(music, Scale):
                music = (
                    music.box_notes() if music.box is not None else music.midi_notes()
                )
            timeline = MusicTimeline.from_notes(music, bpm=self.bpm)
        factor = self._speed(speed)
        duration = timeline.duration / factor
        actions = list(animations)
        if link is not None:
            actions.append(link.follow(timeline))
        if any(m is not None for m in (board, tab, metronome)):
            actions.append(_FollowMusic(timeline, board, tab, metronome))
        if instrument is not None or click:
            samples = render_audio(
                timeline, instrument=instrument, click=click, speed=factor
            )
            self.add_sound(str(_audio_path(samples)))
        for track in tracks:
            self.add_sound(
                str(track.path),
                time_offset=timeline.seconds_at(track.beat) / factor,
                gain=track.gain,
                gain_to_background=track.duck,
            )
        # One play per phrase avoids accumulating a frame of rounding per note.
        if actions:
            self.play(*actions, run_time=duration, speed=1)
        else:
            self.wait(duration)
