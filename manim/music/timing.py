"""Beat-based musical events. One beat is a quarter note."""

from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict, deque
from collections.abc import Callable, Iterable, Iterator, Sequence
from copy import copy
from dataclasses import dataclass, field, replace
from itertools import groupby
from math import ceil, isfinite
from pathlib import Path
from typing import TYPE_CHECKING, Any

from manim.animation.animation import Animation, Wait, prepare_animation
from manim.animation.composition import Succession
from manim.utils.rate_functions import smoothstep

from .tab import TabSystem
from .theory import GuitarNote, _midi_class
from .tuning import PitchCurve, Temperament, _cents

if TYPE_CHECKING:
    from .piano import PianoKeyboard
    from .pulse import RhythmGrid, RhythmWheel
    from .roll import PianoRoll
    from .staff import GrandStaff, RhythmStaff, ScoreRows


def _positive(value: float, name: str) -> float:
    if isinstance(value, bool) or not isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be positive and finite")
    return value


def _timed_cue(animation, before: float, end: float, duration: float) -> Succession:
    """Pad an independent animation to the length of a performance in seconds."""
    if not 0 <= before < end <= duration:
        raise ValueError("Cue must fit inside the performance")
    after = duration - end
    action = copy(prepare_animation(animation))
    action.set_run_time(end - before)
    parts = [action]
    if before > 0:
        parts.insert(0, Wait(before))
    if after > 0:
        parts.append(Wait(after))
    return Succession(*parts)


@dataclass(frozen=True)
class MusicEvent:
    """One guitar position, sounding MIDI note, or rest (None), in beats."""

    note: GuitarNote | int | None
    start: float
    beats: float = 1
    velocity: float = 1
    finger: int | None = None
    stroke: str | None = None
    delay: float = 0
    cents: float | PitchCurve = 0
    voice: int = 0

    @property
    def attack(self) -> float:
        """Sounding onset. The engraved column stays at start."""
        return self.start + self.delay

    def __post_init__(self) -> None:
        if type(self.voice) is not int or self.voice not in (0, 1):
            raise ValueError("Choose voice 0 (upper) or 1 (lower)")
        if self.note is not None and not isinstance(self.note, GuitarNote):
            _midi_class(self.note)
        if not isinstance(self.cents, PitchCurve):
            _cents(self.cents)
        if self.note is None and self.cents:
            raise ValueError("A rest cannot have a pitch offset")
        if not isfinite(self.start) or self.start < 0:
            raise ValueError("Start must be a nonnegative beat")
        _positive(self.beats, "Duration")
        if not 0 <= self.delay < self.beats:
            raise ValueError("Attack delay must fit inside the note")
        if self.finger is not None and (
            type(self.finger) is not int
            or not 0 <= self.finger <= 5
            or (self.finger == 5 and isinstance(self.note, GuitarNote))
        ):
            raise ValueError(
                "Use fingers 1 through 5 on piano or 0 through 4 on guitar"
            )
        if self.stroke not in (None, "down", "up"):
            raise ValueError("Choose down, up or None")
        if self.note is None and (self.stroke or self.finger is not None or self.delay):
            raise ValueError("A rest cannot have fingering or a stroke")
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
    beat_unit: int = 4
    _beats: tuple[float, ...] = field(init=False, repr=False)
    _times: tuple[float, ...] = field(init=False, repr=False)
    _rates: tuple[float, ...] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        events = tuple(sorted(self.events, key=lambda event: event.start))
        if not events:
            raise ValueError("A performance needs at least one note or rest")
        if type(self.beats_per_bar) is not int or self.beats_per_bar < 1:
            raise ValueError("Beats per bar must be a positive integer")
        if type(self.beat_unit) is not int or self.beat_unit not in (2, 4, 8, 16):
            raise ValueError("Use a meter denominator of 2, 4, 8 or 16")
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
        fingers: Sequence[int | None] | None = None,
        cents: float | PitchCurve | Sequence[float | PitchCurve] = 0,
        **kwargs: Any,
    ) -> MusicTimeline:
        """Sequence notes with either one duration or a duration per note."""
        notes = tuple(notes)
        lengths = beats if isinstance(beats, Sequence) else [beats] * len(notes)
        if len(notes) != len(lengths):
            raise ValueError("Provide one duration per note")
        events = []
        start = 0.0
        if fingers is None:
            fingers = [None] * len(notes)
        if len(fingers) != len(notes):
            raise ValueError("Provide one fingering per note")
        offsets = (
            cents
            if isinstance(cents, Sequence)
            else [cents if n is not None else 0 for n in notes]
        )
        if len(offsets) != len(notes):
            raise ValueError("Provide one pitch offset per event")
        for note, duration, finger, offset in zip(
            notes, lengths, fingers, offsets, strict=True
        ):
            event = MusicEvent(note, start, duration, finger=finger, cents=offset)
            events.append(event)
            start = event.end
        return cls(tuple(events), **kwargs)

    @classmethod
    def polyrhythm(
        cls,
        upper: int = 3,
        lower: int = 2,
        *,
        notes: Sequence[int | GuitarNote] = (67, 48),
        velocities: Sequence[float] = (0.85, 0.9),
        gate: float = 1,
        beats_per_bar: int = 3,
        beat_unit: int = 4,
        bpm: float = 60,
        tempo_changes: Iterable[tuple[float, float]] = (),
    ) -> MusicTimeline:
        """Divide one measure into two independent, evenly spaced pulse trains.

        Gate is the sounding fraction of each interval. Short notes leave
        explicit rests so each hand still spans the entire measure.
        """
        if any(type(n) is not int or n < 1 for n in (upper, lower, beats_per_bar)):
            raise ValueError("Pulse counts and beats per bar must be positive integers")
        if type(beat_unit) is not int or beat_unit not in (2, 4, 8, 16):
            raise ValueError("Use a meter denominator of 2, 4, 8 or 16")
        if len(notes) != 2 or None in notes or len(velocities) != 2:
            raise ValueError("Give each voice a note and velocity")
        if not 0 < gate <= 1:
            raise ValueError("Gate must be positive and at most one")
        bar = beats_per_bar * 4 / beat_unit
        events = []
        for voice, count in enumerate((upper, lower)):
            for i in range(count):
                start = bar * i / count
                end = bar * (i + 1) / count
                length = (end - start) * gate
                events.append(
                    MusicEvent(
                        notes[voice], start, length, velocities[voice], voice=voice
                    )
                )
                if gate < 1:
                    events.append(
                        MusicEvent(
                            None, start + length, end - (start + length), voice=voice
                        )
                    )
        return cls(
            tuple(events),
            bpm=bpm,
            beats_per_bar=beats_per_bar,
            beat_unit=beat_unit,
            tempo_changes=tuple(tempo_changes),
        )

    @classmethod
    def from_voices(cls, upper: MusicTimeline, lower: MusicTimeline) -> MusicTimeline:
        """Combine two single-voice parts using the upper part's tempo map."""
        if (upper.beats_per_bar, upper.beat_unit) != (
            lower.beats_per_bar,
            lower.beat_unit,
        ):
            raise ValueError("Both voices must have the same meter")
        if abs(upper.beats - lower.beats) > 1e-8:
            raise ValueError("Both voices must have the same length, including rests")
        events = []
        for voice, part in enumerate((upper, lower)):
            if len({event.voice for event in part.events}) != 1:
                raise ValueError("Pass one voice per part")
            # Equal triplet and quarter-note boundaries must share one onset.
            events.extend(
                replace(e, voice=voice, start=round(e.start, 12)) for e in part.events
            )
        return replace(upper, events=tuple(events))

    def split_hands(
        self,
        split_at: str | int = "C4",
        *,
        assign: Callable[[MusicEvent], int] | None = None,
        fill_rests: bool = True,
        pad_to_bar: bool = False,
    ) -> MusicTimeline:
        """Assign sounding events by pitch or by an explicit hand selection rule.

        Notes at the split and above go to voice 0. Voice 1 plays below it.
        A custom rule receives the event and returns 0 or 1. Gaps are measured
        separately for each hand. Sounding durations and attacks are unchanged.
        """
        from .piano import _pitch

        boundary = _pitch(split_at)
        if pad_to_bar and not fill_rests:
            raise ValueError("Enable fill_rests to pad the final bar")
        end = self.beats
        if pad_to_bar:
            end = ceil(end / self.bar_beats - 1e-10) * self.bar_beats
        parts = [[], []]
        for event in self.events:
            if event.midi is None:
                continue
            voice = int(event.midi < boundary) if assign is None else assign(event)
            if type(voice) is not int or voice not in (0, 1):
                raise ValueError("Hand assignment must return voice 0 or 1")
            parts[voice].append(replace(event, voice=voice))
        events = []
        for voice, line in enumerate(parts):
            cursor = 0
            for event in line:
                if fill_rests and event.start > cursor + 1e-9:
                    events.append(
                        MusicEvent(None, cursor, event.start - cursor, voice=voice)
                    )
                events.append(event)
                cursor = max(cursor, event.end)
            if fill_rests and end > cursor + 1e-9:
                events.append(MusicEvent(None, cursor, end - cursor, voice=voice))
        if not events:
            raise ValueError("The timeline contains no notes to assign")
        return replace(self, events=tuple(events))

    def swing(self, ratio: float = 2 / 3, *, subdivision: float = 0.5) -> MusicTimeline:
        """Change the first subdivision's share of each complete pair in beats.

        Keep the tempo map and phrase duration. Map attacks, releases and delayed
        strums together so adjacent notes still meet at the same time.
        """
        if not 0 < ratio < 1:
            raise ValueError("Swing ratio must be between zero and one")
        pair = 2 * _positive(subdivision, "Subdivision")
        if ratio == 0.5:
            return self
        length = self.beats

        def warp(beat):
            index, within = divmod(beat, pair)
            if (index + 1) * pair > length + 1e-10 or beat == length:
                return beat
            if within <= subdivision:
                return index * pair + 2 * ratio * within
            return (index + 1) * pair - 2 * (1 - ratio) * (pair - within)

        events = []
        for event in self.events:
            start = warp(event.start)
            events.append(
                replace(
                    event,
                    start=start,
                    beats=warp(event.end) - start,
                    delay=warp(event.attack) - start,
                )
            )
        return replace(self, events=tuple(events))

    def solo(self, voice: int) -> MusicTimeline:
        """Mute other parts without changing timing, notation or the beat grid."""
        if type(voice) is not int or not any(e.voice == voice for e in self.events):
            raise ValueError("Choose a voice present in this timeline")
        return replace(
            self,
            events=tuple(
                e if e.voice == voice else replace(e, velocity=0) for e in self.events
            ),
        )

    def retune(self, temperament: Temperament) -> MusicTimeline:
        """Return a new performance, preserving timing, locations and bends."""
        events = []
        for event in self.events:
            if event.note is None:
                events.append(event)
                continue
            shift = temperament.offset(event.note)
            cents = event.cents
            offset = (
                cents.shifted(shift) if isinstance(cents, PitchCurve) else cents + shift
            )
            events.append(replace(event, cents=offset))
        return replace(self, events=tuple(events))

    @property
    def pulse_beats(self) -> float:
        """Length of one metronome pulse in quarter notes."""
        return 4 / self.beat_unit

    @property
    def bar_beats(self) -> float:
        return self.beats_per_bar * self.pulse_beats

    @property
    def tuning(self) -> tuple[int, ...]:
        """Common tuning of all guitar positions in the phrase."""
        tunings = {e.note.tuning for e in self.events if isinstance(e.note, GuitarNote)}
        if len(tunings) != 1:
            raise ValueError("Choose a phrase with one guitar tuning")
        return tunings.pop()

    @property
    def picking(self) -> tuple[str | None, ...]:
        """One direction per onset, including rests."""
        return tuple(
            next((e.stroke for e in group if e.stroke), None)
            for _, group in groupby(self.events, key=lambda e: e.start)
        )

    def strum(
        self, directions: str | Sequence[str | None] = "down", *, spread: float = 0.15
    ) -> MusicTimeline:
        """Delay each string's attack across a chord, preserving the written rhythm.

        Use a single direction or one entry per onset. None leaves a simultaneous
        attack. Spread is the time between the outer notes in quarter beats.
        """
        if not isfinite(spread) or spread < 0:
            raise ValueError("Spread must be nonnegative and finite")
        groups = [tuple(g) for _, g in groupby(self.events, key=lambda e: e.start)]
        if isinstance(directions, str):
            directions = [directions if g[0].note is not None else None for g in groups]
        if len(groups) != len(directions):
            raise ValueError("Give one direction per onset, including rests")
        events = []
        for group, stroke in zip(groups, directions, strict=True):
            if stroke is None:
                events.extend(replace(e, stroke=None, delay=0) for e in group)
                continue
            if any(not isinstance(e.note, GuitarNote) for e in group):
                raise ValueError("Use guitar positions for strums and None for rests")
            strings = [e.note.string for e in group]
            if len(set(strings)) != len(strings):
                raise ValueError("A strum uses each string only once")
            low, high = max(strings), min(strings)
            for e in group:
                distance = (
                    low - e.note.string if stroke == "down" else e.note.string - high
                )
                events.append(
                    replace(
                        e, stroke=stroke, delay=spread * distance / max(1, low - high)
                    )
                )
        return replace(self, events=tuple(events))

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
            if (
                event.note is not None
                and event.velocity
                and event.attack <= beat < event.end
            ):
                level = smoothstep(
                    min(
                        1.0,
                        (beat - event.attack) / attack,
                        (event.end - beat) / release,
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
        return _timed_cue(
            animation, self.seconds_at(start), self.seconds_at(end), self.duration
        )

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

    def to_rhythm_wheel(self, **kwargs: Any) -> RhythmWheel:
        """Distribute this phrase's attacks around one revolution."""
        from .pulse import RhythmWheel

        return RhythmWheel(self, **kwargs)

    def to_rhythm_grid(self, **kwargs: Any) -> RhythmGrid:
        """Place attacks on parallel count lines, one for each voice."""
        from .pulse import RhythmGrid

        return RhythmGrid(self, **kwargs)

    def to_piano_roll(self, keyboard: PianoKeyboard, **kwargs: Any) -> PianoRoll:
        """Show the upcoming notes above an existing keyboard."""
        from .roll import PianoRoll

        return PianoRoll(self, keyboard, **kwargs)

    def to_score(
        self, *, bars_per_line=None, line_gap=0.65, **kwargs: Any
    ) -> RhythmStaff | ScoreRows:
        """Engrave treble or bass notation. Use bars_per_line to wrap at bar lines."""
        from .staff import RhythmStaff, _wrap

        if bars_per_line is not None:
            return _wrap(self, bars_per_line, line_gap, kwargs)
        return RhythmStaff(self, **kwargs)

    def to_grand_staff(
        self, *, bars_per_line=None, line_gap=0.65, **kwargs: Any
    ) -> GrandStaff | ScoreRows:
        """Write voices 0 and 1 on aligned upper and lower staves."""
        from .staff import GrandStaff, _wrap

        if bars_per_line is not None:
            return _wrap(self, bars_per_line, line_gap, kwargs, grand=True)
        return GrandStaff(self, **kwargs)

    def to_score_tab(
        self,
        *,
        key=None,
        window_beats=None,
        gap=0.3,
        bars_per_line=None,
        line_gap=0.65,
        score_config=None,
        tab_config=None,
    ) -> tuple[RhythmStaff, TabSystem] | tuple[ScoreRows, ScoreRows]:
        """Stack a treble staff above aligned tab, reserving room for the signature."""
        from manim.constants import UP

        from .staff import _header_spaces, _wrap

        if not isfinite(gap) or gap < 0:
            raise ValueError("Choose a finite nonnegative gap")
        staff = {"key": key, **(score_config or {})}
        tab_options = {
            "show_rhythm": False,
            "bar_padding": 2.25,
            "window_beats": window_beats,
            **(tab_config or {}),
        }
        if bars_per_line is not None:
            return _wrap(self, bars_per_line, line_gap, staff, tab_options, gap)
        spacing = _positive(tab_options.get("spacing", 0.29), "Tab spacing")
        gap_size = staff.get("spacing") or 0.9 * spacing
        header = _header_spaces(**staff) * gap_size / spacing
        tab_options.setdefault(
            "header_spaces",
            max(header, 4.1 if tab_options.get("show_header", True) else 0),
        )
        tab = self.to_tab(**tab_options)
        score = self.to_score(tab=tab, **staff)
        score.shift((tab.get_top()[1] + gap - score.get_bottom()[1]) * UP)
        return score, tab

    def to_tab(
        self,
        *,
        extended: bool = False,
        window_beats: float | None = None,
        **kwargs: Any,
    ) -> TabSystem:
        """Engrave guitar voices, grouping simultaneous notes in each part as chords.

        Existing eighth, quarter and half-note phrases keep their original
        spacing. Set extended=True for more rhythm options or window_beats
        to move a long phrase through a fixed-width window.
        """
        from .rhythm import RhythmTab

        rhythm_options = {
            "rhythm_voice",
            "voice_colors",
            "cursor_anchor",
            "edge_fade",
            "ease_beats",
            "show_ties",
            "tie_color",
            "tie_height",
            "rest_color",
            "measure_color",
            "show_picking",
            "pick_offset",
            "show_rests",
            "show_measure_numbers",
            "picking",
            "pick_color",
            "pick_size",
            "beam_beats",
            "stem_width",
            "beam_height",
            "rhythm_color",
            "stem_length",
        }
        if any(e.stroke for e in self.events):
            kwargs.setdefault("picking", self.picking)
        if (
            extended
            or any(e.voice for e in self.events)
            or (self.beats_per_bar, self.beat_unit) != (4, 4)
            or window_beats is not None
            or rhythm_options.intersection(kwargs)
            or any(
                e.note is None
                or e.beats not in (0.5, 1, 2)
                or (e.start % 4) + e.beats > 4
                for e in self.events
            )
        ):
            return RhythmTab(self, window_beats=window_beats, **kwargs)
        return self._simple_tab(**kwargs)

    def _simple_tab(self, **kwargs: Any) -> TabSystem:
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
    def from_musicxml(
        cls,
        path: str | Path,
        *,
        part: int | str = 0,
        staff: int = 1,
        voice: int | str = 1,
        bpm: float | None = None,
        tuning: Sequence[int] | None = None,
        transpose: int | None = None,
        spread: float | None = None,
    ) -> MusicTimeline:
        """Read partwise MusicXML or MXL. Part index starts at 0, staff and voice at 1."""
        from .scores import read_musicxml

        return read_musicxml(
            path,
            part=part,
            voice=voice,
            staff=staff,
            bpm=bpm,
            tuning=tuning,
            transpose=transpose,
            spread=spread,
        )

    @classmethod
    def from_piano_musicxml(
        cls,
        path: str | Path,
        *,
        part: int | str = 0,
        staves: tuple[int, int] = (1, 2),
        voices: tuple[int | str | None, int | str | None] = (None, None),
        bpm: float | None = None,
        transpose: int | None = None,
    ) -> MusicTimeline:
        """Combine two staves from a partwise score, selecting one voice per staff."""
        from .scores import read_musicxml

        if (
            len(staves) != 2
            or len(voices) != 2
            or any(type(s) is not int or s < 1 for s in staves)
            or staves[0] == staves[1]
        ):
            raise ValueError("Choose two distinct staves and one voice per staff")
        lines = [
            read_musicxml(
                path, part=part, staff=staff, voice=voice, bpm=bpm, transpose=transpose
            )
            for staff, voice in zip(staves, voices, strict=True)
        ]
        return cls.from_voices(*lines)

    @classmethod
    def from_guitar_pro(
        cls,
        path: str | Path,
        *,
        track: int = 0,
        voice: int = 0,
        bpm: float | None = None,
        tuning: Sequence[int] | None = None,
        spread: float | None = None,
    ) -> MusicTimeline:
        """Read one zero-based track and voice from a GP3, GP4 or GP5 file."""
        from .scores import read_guitar_pro

        return read_guitar_pro(
            path, track=track, voice=voice, bpm=bpm, tuning=tuning, spread=spread
        )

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
