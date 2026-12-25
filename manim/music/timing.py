"""Beat-based musical events. One beat is a quarter note."""

from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict, deque
from collections.abc import Iterable, Iterator, Sequence
from copy import copy
from dataclasses import dataclass, field, replace
from math import isfinite
from pathlib import Path
from typing import Any

from manim.animation.animation import Animation, Wait, prepare_animation
from manim.animation.composition import Succession
from manim.utils.rate_functions import smoothstep

from .tab import TabSystem
from .theory import GuitarNote, _midi_class


def _positive(value: float, name: str) -> float:
    if isinstance(value, bool) or not isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be positive and finite")
    return value


@dataclass(frozen=True)
class MusicEvent:
    """One guitar position, sounding MIDI note, or rest (None), in beats."""

    note: GuitarNote | int | None
    start: float
    beats: float = 1
    velocity: float = 1

    def __post_init__(self) -> None:
        if self.note is not None and not isinstance(self.note, GuitarNote):
            _midi_class(self.note)
        if not isfinite(self.start) or self.start < 0:
            raise ValueError("Start must be a nonnegative beat")
        _positive(self.beats, "Duration")
        if not 0 <= self.velocity <= 1:
            raise ValueError("Velocity must be between zero and one")

    @property
    def end(self) -> float:
        return self.start + self.beats

    @property
    def midi(self) -> int | None:
        return self.note.midi if isinstance(self.note, GuitarNote) else self.note


@dataclass(frozen=True)
class MusicTimeline:
    """Notes and tempo changes relative to the start of one performance.

    Events may overlap. Each tempo change is a (beat, BPM) pair. Use
    ``from_notes`` for a sequential exercise and ``from_midi`` for a file.
    """

    events: tuple[MusicEvent, ...]
    bpm: float = 90
    tempo_changes: tuple[tuple[float, float], ...] = ()
    beats_per_bar: int = 4
    _beats: tuple[float, ...] = field(init=False, repr=False)
    _times: tuple[float, ...] = field(init=False, repr=False)
    _rates: tuple[float, ...] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        events = tuple(sorted(self.events, key=lambda event: event.start))
        if not events:
            raise ValueError("A performance needs at least one note or rest")
        if type(self.beats_per_bar) is not int or self.beats_per_bar < 1:
            raise ValueError("Beats per bar must be a positive integer")
        object.__setattr__(self, "events", events)
        changes = tuple((beat, bpm) for beat, bpm in self.tempo_changes)
        object.__setattr__(self, "tempo_changes", changes)
        # Integrate the tempo map once. Both audio and animation use these anchors.
        beats = [0.0]
        times = [0.0]
        rates = [60 / _positive(self.bpm, "BPM")]
        for beat, bpm in changes:
            if not isfinite(beat) or beat <= beats[-1]:
                raise ValueError(
                    "Tempo changes must be strictly increasing after beat zero"
                )
            times.append(times[-1] + (beat - beats[-1]) * rates[-1])
            beats.append(beat)
            rates.append(60 / _positive(bpm, "BPM"))
        object.__setattr__(self, "_beats", tuple(beats))
        object.__setattr__(self, "_times", tuple(times))
        object.__setattr__(self, "_rates", tuple(rates))

    @classmethod
    def from_notes(
        cls,
        notes: Iterable[GuitarNote | int | None],
        *,
        beats: float | Sequence[float] = 1,
        **kwargs: Any,
    ) -> MusicTimeline:
        """Sequence notes with either one duration or a duration per note."""
        notes = tuple(notes)
        lengths = beats if isinstance(beats, Sequence) else [beats] * len(notes)
        if len(notes) != len(lengths):
            raise ValueError("Provide one duration per note")
        events = []
        start = 0.0
        for note, duration in zip(notes, lengths, strict=True):
            event = MusicEvent(note, start, duration)
            events.append(event)
            start = event.end
        return cls(tuple(events), **kwargs)

    @property
    def beats(self) -> float:
        return max(e.end for e in self.events)

    @property
    def duration(self) -> float:
        """Length in seconds at the written tempo."""
        return self.seconds_at(self.beats)

    def seconds_at(self, beat: float) -> float:
        """Convert beats to seconds. Negative beats use the initial tempo."""
        i = max(0, bisect_right(self._beats, beat) - 1)
        return self._times[i] + (beat - self._beats[i]) * self._rates[i]

    def beat_at(self, seconds: float) -> float:
        """Inverse of seconds_at, including positions between notes."""
        i = max(0, bisect_right(self._times, seconds) - 1)
        return self._beats[i] + (seconds - self._times[i]) / self._rates[i]

    def _active_notes(
        self, beat: float, attack: float = 1 / 15, release: float = 1 / 9
    ) -> Iterator[tuple[GuitarNote | int, float, float]]:
        """Yield sounding notes, onsets and animation intensities at this beat."""
        for event in self.events:
            if event.start > beat:
                break
            if event.note is not None and event.velocity and beat < event.end:
                level = smoothstep(
                    min(
                        1.0, (beat - event.start) / attack, (event.end - beat) / release
                    )
                )
                yield event.note, event.start, level

    def cue(
        self, animation: Animation, *, start: float, beats: float = 1
    ) -> Succession:
        """Fit a Manim animation to a beat interval within this performance."""
        end = start + _positive(beats, "Cue duration")
        if not 0 <= start < end <= self.beats:
            raise ValueError("Cue must fit inside the timeline")
        before = self.seconds_at(start)
        after = self.duration - self.seconds_at(end)
        action = copy(prepare_animation(animation))
        action.set_run_time(self.seconds_at(end) - before)
        parts = [action]
        if before > 0:
            parts.insert(0, Wait(before))
        if after > 0:
            parts.append(Wait(after))
        return Succession(*parts)

    def with_fingering(self, positions: Iterable[GuitarNote]) -> MusicTimeline:
        """Assign one position per sounding note, preserving rests, timing and velocity."""
        fingers = iter(positions)
        events = []
        for event in self.events:
            if event.midi is None:
                events.append(event)
                continue
            position = next(fingers, None)
            if not isinstance(position, GuitarNote) or position.midi != event.midi:
                raise ValueError(
                    f"Expected a guitar position for MIDI {event.midi} at beat {event.start}"
                )
            events.append(replace(event, note=position))
        if next(fingers, None) is not None:
            raise ValueError("Too many guitar positions")
        return replace(self, events=tuple(events))

    def to_tab(self, **kwargs: Any) -> TabSystem:
        """Engrave consecutive 4/4 guitar events, sharing columns for chords."""
        if self.beats_per_bar != 4:
            raise ValueError("TabSystem requires 4/4")
        columns: dict[float, list[GuitarNote]] = defaultdict(list)
        lengths = []
        expected = 0.0
        for event in self.events:
            if not isinstance(event.note, GuitarNote):
                raise ValueError("Tab needs explicit guitar positions for every note")
            group = columns[event.start]
            if (
                event.beats not in (0.5, 1, 2)
                or (event.end if group else event.start) != expected
            ):
                raise ValueError(
                    "Use contiguous eighths, quarters or halves of equal duration within each chord"
                )
            if not group:
                lengths.append(int(event.beats * 2))
                expected = event.end
            if any(note.string == event.note.string for note in group):
                raise ValueError("A chord can use each string only once")
            group.append(event.note)
        tab = TabSystem(lengths, **kwargs)
        for column, group in enumerate(columns.values()):
            for note in group:
                tab.add_fret(note, column)
        return tab

    @classmethod
    def from_midi(
        cls, path: str | Path, *, channel: int | None = None
    ) -> MusicTimeline:
        """Read pitched note onsets, releases, velocity and tempos in a type 0 or 1 file.

        Channels are zero-based. The default omits percussion channel 9.
        Fingerings, pedal, pitch bends and program changes are not inferred.
        """
        try:
            import mido
        except ImportError as exc:
            raise ImportError(
                "MIDI import requires the midi extra: uv sync --extra midi"
            ) from exc
        if channel is not None and (type(channel) is not int or not 0 <= channel <= 15):
            raise ValueError("MIDI channel must be 0 through 15")
        song = mido.MidiFile(path)
        if song.type == 2 or song.ticks_per_beat <= 0:
            raise ValueError("Use a type 0 or 1 MIDI file with ticks per beat")
        tick = 0
        tempos = {0.0: 120.0}
        active = defaultdict(deque)
        events = []
        for message in song.merged_track:
            tick += message.time
            beat = tick / song.ticks_per_beat
            if message.type == "set_tempo":
                tempos[beat] = 60_000_000 / _positive(message.tempo, "MIDI tempo")
            if message.type not in ("note_on", "note_off"):
                continue
            if (channel is None and message.channel == 9) or (
                channel is not None and message.channel != channel
            ):
                continue
            key = (message.channel, message.note)
            if message.type == "note_on" and message.velocity:
                active[key].append((tick, message.velocity))
            elif active[key]:
                onset, velocity = active[key].popleft()
                if tick > onset:
                    events.append(
                        MusicEvent(
                            message.note,
                            onset / song.ticks_per_beat,
                            (tick - onset) / song.ticks_per_beat,
                            velocity / 127,
                        )
                    )
        if any(active.values()):
            raise ValueError("MIDI contains notes with no matching release")
        return cls(
            tuple(events), bpm=tempos.pop(0), tempo_changes=tuple(tempos.items())
        )
