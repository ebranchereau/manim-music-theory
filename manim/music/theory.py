"""Pitch helpers shared by the fretboard, circle and staff."""

from __future__ import annotations

from dataclasses import dataclass

_SHARPS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
_FLATS = ("C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B")

# Sounding MIDI pitches, from string 1 (high E) through string 6 (low E).
STANDARD_TUNING = (64, 59, 55, 50, 45, 40)


DROP_D = (64, 59, 55, 50, 45, 38)
DADGAD = (62, 57, 55, 50, 45, 38)


def _tuning(values):
    tuning = tuple(values)
    if len(tuning) != 6 or any(type(p) is not int or not 0 <= p <= 127 for p in tuning):
        raise ValueError("Supply six open MIDI pitches, string 1 through string 6")
    return tuning


def _midi_class(midi: int) -> int:
    if type(midi) is not int or not 0 <= midi <= 127:
        raise ValueError("MIDI pitch must be an integer from 0 to 127")
    return midi % 12


def _pitch_name(key: str) -> str:
    if isinstance(key, str):
        name = key.capitalize().replace("♯", "#").replace("♭", "b")
        if (
            name
            and name[0] in "CDEFGAB"
            and (set(name[1:]) <= {"#"} or set(name[1:]) <= {"b"})
        ):
            return name
    raise ValueError(f"Unknown pitch name {key!r}")


def _pitch_class(key: str | int) -> int:
    if not isinstance(key, str):
        return _midi_class(key)
    name = _pitch_name(key)
    return (_SHARPS.index(name[0]) + name.count("#") - name.count("b")) % 12


def pitch_name(midi: int, *, flats: bool = False) -> str:
    """Return a pitch class such as 'F#' or 'Gb', without the octave."""
    return (_FLATS if flats else _SHARPS)[_midi_class(midi)]


@dataclass(frozen=True)
class GuitarNote:
    """One position. String 1 is the treble string and fret 0 is open."""

    string: int
    fret: int
    tuning: tuple[int, ...] = STANDARD_TUNING

    def __post_init__(self) -> None:
        object.__setattr__(self, "tuning", _tuning(self.tuning))
        if type(self.string) is not int or not 1 <= self.string <= 6:
            raise ValueError("String must be an integer from 1 to 6")
        if type(self.fret) is not int or self.fret < 0 or self.midi > 127:
            raise ValueError("Fret must be a nonnegative integer within MIDI range")

    @property
    def midi(self) -> int:
        """Sounding MIDI pitch, with middle C at 60."""
        return self.tuning[self.string - 1] + self.fret

    @property
    def name(self) -> str:
        """Pitch class, spelled with sharps."""
        return pitch_name(self.midi)
