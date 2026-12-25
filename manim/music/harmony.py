"""Spelled scales, chords and keys, independent of any scene or instrument view."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import ClassVar

from .theory import (
    STANDARD_TUNING,
    GuitarNote,
    _midi_class,
    _pitch_class,
    _pitch_name,
    _tuning,
    pitch_name,
)

_SCALES = {
    "major": "1 2 3 4 5 6 7",
    "dorian": "1 2 b3 4 5 6 b7",
    "phrygian": "1 b2 b3 4 5 b6 b7",
    "lydian": "1 2 3 #4 5 6 7",
    "mixolydian": "1 2 3 4 5 6 b7",
    "minor": "1 2 b3 4 5 b6 b7",
    "locrian": "1 b2 b3 4 b5 b6 b7",
    "harmonic_minor": "1 2 b3 4 5 b6 7",
    "melodic_minor": "1 2 b3 4 5 6 7",
    "major_pentatonic": "1 2 3 5 6",
    "minor_pentatonic": "1 b3 4 5 b7",
    "blues": "1 b3 4 b5 5 b7",
    "chromatic": "1 b2 2 b3 3 4 #4 5 b6 6 b7 7",
}
_SCALES["ionian"] = _SCALES["major"]
_SCALES["natural_minor"] = _SCALES["aeolian"] = _SCALES["minor"]

_CHORDS = {
    "major": "1 3 5",
    "minor": "1 b3 5",
    "diminished": "1 b3 b5",
    "augmented": "1 3 #5",
    "sus2": "1 2 5",
    "sus4": "1 4 5",
    "power": "1 5",
    "major7": "1 3 5 7",
    "minor7": "1 b3 5 b7",
    "dominant7": "1 3 5 b7",
    "diminished7": "1 b3 b5 bb7",
    "half_diminished7": "1 b3 b5 b7",
    "major9": "1 3 5 7 9",
    "minor9": "1 b3 5 b7 9",
    "dominant9": "1 3 5 b7 9",
}
_LETTERS = "CDEFGAB"
_SYMBOLS = {
    "major": "",
    "minor": "m",
    "diminished": "dim",
    "augmented": "aug",
    "sus2": "sus2",
    "sus4": "sus4",
    "power": "5",
    "major7": "maj7",
    "minor7": "m7",
    "dominant7": "7",
    "half_diminished7": "m7b5",
    "diminished7": "dim7",
    "major9": "maj9",
    "minor9": "m9",
    "dominant9": "9",
}
_NATURALS = (0, 2, 4, 5, 7, 9, 11)
_SIMPLE = ("P1", "m2", "M2", "m3", "M3", "P4", "A4", "P5", "m6", "M6", "m7", "M7", "P8")
Box = int | tuple[int, ...] | list[int]


def _distance(degree: str) -> int:
    index = int(degree.lstrip("b#")) - 1
    return (
        12 * (index // 7) + _NATURALS[index % 7] + degree.count("#") - degree.count("b")
    )


def _spell(root: str, degree: str) -> str:
    steps = int(degree.lstrip("b#")) - 1
    index = _LETTERS.index(root[0]) + steps
    natural = 12 * (index // 7) + _NATURALS[index % 7]
    delta = (
        _NATURALS[_LETTERS.index(root[0])]
        + root.count("#")
        - root.count("b")
        + _distance(degree)
        - natural
    )
    return _LETTERS[index % 7] + "#" * delta + "b" * -delta


@dataclass(frozen=True)
class Interval:
    """An ascending interval, e.g. Interval("m3"), Interval("P5") or Interval(7)."""

    name: str | int

    def __post_init__(self) -> None:
        if type(self.name) is int and 0 <= self.name <= 12:
            object.__setattr__(self, "name", _SIMPLE[self.name])
        if self.name not in (*_SIMPLE, "d5", "A5", "d7", "A2"):
            raise ValueError("Use a simple interval such as m3, P5 or 0–12 semitones")

    @property
    def degree(self) -> str:
        quality, number = str(self.name)
        return {
            "P": "",
            "M": "",
            "m": "b",
            "A": "#",
            "d": "bb" if number == "7" else "b",
        }[quality] + number

    @property
    def semitones(self) -> int:
        return _distance(self.degree)

    def above(self, root: str) -> str:
        """Spell the upper note, distinguishing e.g. an augmented fourth from a diminished fifth."""
        return _spell(_pitch_name(root), self.degree)


def _transpose(root: str, amount: int | Interval) -> str:
    if isinstance(amount, Interval):
        return amount.above(root)
    if type(amount) is not int:
        raise ValueError("Transpose by an integer number of semitones or an Interval")
    if amount % 12 == 0:
        return root
    return pitch_name((_pitch_class(root) + amount) % 12, flats="b" in root)


class _Harmony:
    root: str
    kind: str
    inversion: int = 0
    formulas: ClassVar[dict[str, str]]

    def __post_init__(self) -> None:
        object.__setattr__(self, "root", _pitch_name(self.root))
        if self.kind not in self.formulas:
            raise ValueError(
                f"Unknown {type(self).__name__} type {self.kind!r}. Choose from {', '.join(self.formulas)}"
            )

    @property
    def degrees(self) -> tuple[str, ...]:
        """Scale degrees relative to the major scale, in sounding order."""
        degrees = self.formulas[self.kind].split()
        return tuple(degrees[self.inversion :] + degrees[: self.inversion])

    @property
    def notes(self) -> tuple[str, ...]:
        return tuple(_spell(self.root, d) for d in self.degrees)

    @property
    def pitch_classes(self) -> tuple[int, ...]:
        return tuple(map(_pitch_class, self.notes))

    def midi_notes(self, octave: int = 4) -> tuple[int, ...]:
        """Ascending MIDI notes. The octave belongs to the uninverted root (C4 = 60)."""
        if type(octave) is not int:
            raise ValueError("Octave must be an integer")
        root = (
            12 * (octave + 1)
            + _NATURALS[_LETTERS.index(self.root[0])]
            + self.root.count("#")
            - self.root.count("b")
        )
        pitches = [root + _distance(d) for d in self.formulas[self.kind].split()]
        for _ in range(self.inversion):
            bass = pitches.pop(0)
            while bass <= pitches[-1]:
                bass += 12
            pitches.append(bass)
        for pitch in pitches:
            _midi_class(pitch)
        return tuple(pitches)

    def guitar_notes(
        self, first_fret: int = 1, last_fret: int = 24, *, tuning=STANDARD_TUNING
    ) -> tuple[GuitarNote, ...]:
        """All matching positions in an inclusive fret range, low string first."""
        if (
            type(first_fret) is not int
            or type(last_fret) is not int
            or not 0 <= first_fret <= last_fret <= 63
        ):
            raise ValueError("Use an inclusive fret range from 0 to 63")
        tuning = _tuning(tuning)
        pitches = self.pitch_classes
        return tuple(
            GuitarNote(s, f, tuning)
            for s in range(6, 0, -1)
            for f in range(first_fret, last_fret + 1)
            if (tuning[s - 1] + f) % 12 in pitches
        )


def _boxes(box: Box) -> tuple[int, ...]:
    selected = tuple(box) if isinstance(box, (tuple, list)) else (box,)
    if not selected or any(type(b) is not int or not 1 <= b <= 5 for b in selected):
        raise ValueError("Choose pentatonic boxes 1 through 5")
    return tuple(sorted(set(selected)))


@dataclass(frozen=True)
class Scale(_Harmony):
    """A spelled scale. Select a pentatonic shape with box=1 or e.g. box=(1, 2)."""

    root: str
    kind: str = "major"
    box: Box | None = None
    formulas = _SCALES

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.box is not None:
            if not self.kind.endswith("_pentatonic"):
                raise ValueError("Boxes require a major or minor pentatonic scale")
            selected = _boxes(self.box)
            object.__setattr__(
                self, "box", selected[0] if len(selected) == 1 else selected
            )

    def transpose(self, amount: int | Interval) -> Scale:
        return replace(self, root=_transpose(self.root, amount))

    @classmethod
    def from_degrees(cls, root: str, degrees: Iterable[str], *, name="custom") -> Scale:
        """Create a local formula without modifying the global scale registry."""
        values = tuple(degrees)
        if (
            not values
            or values[0] != "1"
            or not all(re.fullmatch(r"(?:b+|#+)?[1-7]", d) for d in values)
        ):
            raise ValueError("Start with 1 and use degrees 1 through 7 with b or #")
        offsets = list(map(_distance, values))
        if sorted(set(offsets)) != offsets or offsets[-1] >= 12:
            raise ValueError("Use ascending, distinct pitches within one octave")
        return _CustomScale(root, name, formula=" ".join(values))

    def three_per_string(
        self, start: GuitarNote, *, strings: int = 6
    ) -> tuple[GuitarNote, ...]:
        """Ascend from a scale tone, moving to the next string after each triple."""
        if (
            type(strings) is not int
            or not 1 <= strings <= start.string
            or start.midi % 12 not in self.pitch_classes
        ):
            raise ValueError("Start on a scale tone and use available higher strings")
        notes = []
        tuning = start.tuning
        pitch = start.midi
        for i in range(3 * strings):
            while pitch % 12 not in self.pitch_classes:
                pitch += 1
            string = start.string - i // 3
            notes.append(GuitarNote(string, pitch - tuning[string - 1], tuning))
            pitch += 1
        return tuple(notes)

    def box_notes(
        self, box: Box | None = None, *, octave_shift: int = 0, tuning=STANDARD_TUNING
    ) -> tuple[GuitarNote, ...]:
        """Two notes per string per box. Box 1 starts on the sixth-string tonic.

        Each subsequent shape advances one scale step on every string.
        Adjacent shapes share a note per string. Shift a shape by whole octaves
        to select a different occurrence on the neck.
        """
        if not self.kind.endswith("_pentatonic"):
            raise ValueError("Boxes require a major or minor pentatonic scale")
        if type(octave_shift) is not int:
            raise ValueError("Octave shift must be an integer")
        selected = _boxes(
            box if box is not None else self.box if self.box is not None else 1
        )
        offsets = tuple(map(_distance, self.degrees))
        tuning = _tuning(tuning)
        bass = tuning[-1]
        tonic = bass + (_pitch_class(self.root) - bass) % 12
        # The major shape can extend one fret behind the tonic.
        if self.kind == "major_pentatonic" and tonic == bass:
            tonic += 12
        tonic += 12 * octave_shift
        notes = []
        for string in range(6, 0, -1):
            steps = {2 * (6 - string) + b - 1 + i for b in selected for i in (0, 1)}
            for step in sorted(steps):
                pitch = tonic + 12 * (step // 5) + offsets[step % 5]
                notes.append(GuitarNote(string, pitch - tuning[string - 1], tuning))
        return tuple(notes)

    def guitar_notes(
        self, first_fret: int = 1, last_fret: int = 24, *, tuning=STANDARD_TUNING
    ) -> tuple[GuitarNote, ...]:
        notes = super().guitar_notes(first_fret, last_fret, tuning=tuning)
        if self.box is None:
            return notes
        selected = set(self.box_notes(tuning=tuning))
        return tuple(n for n in notes if n in selected)


@dataclass(frozen=True)
class _CustomScale(Scale):
    formula: str = "1"

    @property
    def formulas(self):
        return {self.kind: self.formula}


@dataclass(frozen=True)
class Chord(_Harmony):
    """A chord in root position or a zero-based inversion."""

    root: str
    kind: str = "major"
    inversion: int = 0
    formulas = _CHORDS

    @classmethod
    def parse(cls, symbol: str | Chord) -> Chord:
        """Read a compact chord symbol such as Bb, F#m7 or G7."""
        if isinstance(symbol, cls):
            return symbol
        match = re.fullmatch(r"([a-gA-G][#♯b♭]?)(.*)", symbol)
        if match:
            root, suffix = match.groups()
            for kind, token in _SYMBOLS.items():
                if token == suffix.replace("♭", "b"):
                    return cls(root, kind)
        raise ValueError(f"Unknown chord symbol {symbol!r}")

    @property
    def symbol(self) -> str:
        bass = f"/{self.notes[0]}" if self.inversion else ""
        return self.root + _SYMBOLS[self.kind] + bass

    def __post_init__(self) -> None:
        super().__post_init__()
        if type(self.inversion) is not int or not 0 <= self.inversion < len(
            self.degrees
        ):
            raise ValueError("Inversion must be a zero-based chord-tone index")

    def transpose(self, amount: int | Interval) -> Chord:
        return replace(self, root=_transpose(self.root, amount))

    def invert(self, inversion: int = 1) -> Chord:
        return replace(self, inversion=inversion)

    def guitar_voicings(
        self,
        strings: Iterable[int] = (1, 2, 3),
        *,
        first_fret: int = 0,
        last_fret: int = 24,
        inversions: Iterable[int] | None = None,
        max_stretch: int | None = None,
        tuning=STANDARD_TUNING,
    ) -> tuple[tuple[GuitarNote, ...], ...]:
        """Find the chord's ascending voicings, one tone per selected string.

        Each shape runs from bass to treble. By default respect the chord's
        current inversion. Stretch counts only fingers on fretted notes.
        """
        strings = tuple(strings)
        if (
            len(strings) != len(self.notes)
            or any(type(s) is not int or not 1 <= s <= 6 for s in strings)
            or len(set(strings)) != len(strings)
        ):
            raise ValueError("Choose one distinct guitar string per chord tone")
        if max_stretch is not None and (
            type(max_stretch) is not int or max_stretch < 0
        ):
            raise ValueError("Maximum stretch must be a nonnegative integer")
        strings = sorted(strings, reverse=True)
        tuning = _tuning(tuning)
        candidates = self.guitar_notes(first_fret, last_fret, tuning=tuning)
        choices = (self.inversion,) if inversions is None else tuple(inversions)
        results = []
        for inversion in dict.fromkeys(choices):
            tones = self.invert(inversion).midi_notes(3)
            for bass in candidates:
                if bass.string != strings[0] or (bass.midi - tones[0]) % 12:
                    continue
                frets = [
                    bass.midi + pitch - tones[0] - tuning[s - 1]
                    for s, pitch in zip(strings, tones, strict=True)
                ]
                if min(frets) < first_fret or max(frets) > last_fret:
                    continue
                fingers = [f for f in frets if f]
                if (
                    max_stretch is not None
                    and fingers
                    and max(fingers) - min(fingers) > max_stretch
                ):
                    continue
                results.append(
                    tuple(
                        GuitarNote(s, f, tuning)
                        for s, f in zip(strings, frets, strict=True)
                    )
                )
        return tuple(sorted(results, key=lambda shape: shape[0].midi))


@dataclass(frozen=True)
class Key:
    """A major or natural minor key with its relative key and diatonic chords."""

    root: str
    mode: str = "major"

    def __post_init__(self) -> None:
        object.__setattr__(self, "root", _pitch_name(self.root))
        if self.mode not in ("major", "minor"):
            raise ValueError("Choose a major or minor key")

    @property
    def scale(self) -> Scale:
        return Scale(self.root, self.mode)

    @property
    def relative(self) -> Key:
        if self.mode == "major":
            return Key(self.scale.notes[5], "minor")
        return Key(self.scale.notes[2], "major")

    def chord(self, degree: int, *, seventh: bool = False) -> Chord:
        """Stack thirds on a one-based degree of this key."""
        if type(degree) is not int or not 1 <= degree <= 7:
            raise ValueError("Choose scale degree 1 through 7")
        index = (degree - 1 + (5 if self.mode == "minor" else 0)) % 7
        triads = ("major", "minor", "minor", "major", "major", "minor", "diminished")
        sevenths = (
            "major7",
            "minor7",
            "minor7",
            "major7",
            "dominant7",
            "minor7",
            "half_diminished7",
        )
        return Chord(
            self.scale.notes[degree - 1], (sevenths if seventh else triads)[index]
        )

    def transpose(self, amount: int | Interval) -> Key:
        return replace(self, root=_transpose(self.root, amount))
