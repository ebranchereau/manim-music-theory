"""One musical definition should agree across the score, neck, wheel and tab."""

import numpy as np
import pytest

from manim import (
    Chord,
    CircleOfFifths,
    Fretboard,
    Interval,
    Key,
    Scale,
    TabSystem,
    TrebleStaff,
)


def test_diatonic_spelling_and_transposition():
    assert Scale("d♭").notes == ("Db", "Eb", "F", "Gb", "Ab", "Bb", "C")
    assert Scale("F#").notes[-1] == "E#"
    assert Scale("G", "dorian").notes == ("G", "A", "Bb", "C", "D", "E", "F")
    assert Scale("A", "harmonic_minor").notes[-1] == "G#"
    assert Scale("C", "melodic_minor").degrees == ("1", "2", "b3", "4", "5", "6", "7")
    assert Scale("A", "minor_pentatonic", box=2).transpose(3) == Scale(
        "C", "minor_pentatonic", box=2
    )
    assert Interval(7) == Interval("P5")
    assert Interval("A4").semitones == Interval("d5").semitones == 6
    assert Interval("A4").above("C") == "F#"
    assert Interval("d5").above("C") == "Gb"
    assert Key("C").transpose(Interval("m3")) == Key("Eb")
    assert Chord("D", "minor7").transpose(-2).notes == ("C", "Eb", "G", "Bb")


def test_diatonic_chords_inversions_and_relative_keys():
    key = Key("Eb")
    assert key.relative == Key("C", "minor")
    assert key.relative.relative == key
    assert key.chord(5, seventh=True) == Chord("Bb", "dominant7")
    assert key.relative.chord(2, seventh=True).notes == ("D", "F", "Ab", "C")
    assert key.relative.chord(5).notes == ("G", "Bb", "D")
    inversion = Chord("C", "major7").invert(2)
    assert inversion.notes == ("G", "B", "C", "E")
    assert inversion.midi_notes() == (67, 71, 72, 76)
    assert Chord("B", "diminished7").notes == ("B", "D", "F", "Ab")
    for kind in Chord.formulas:
        chord = Chord("F#", kind)
        for i in range(len(chord.notes)):
            voicing = chord.invert(i)
            pitches = voicing.midi_notes()
            assert tuple(n % 12 for n in pitches) == voicing.pitch_classes
            assert sorted(set(pitches)) == list(pitches)


@pytest.mark.parametrize("kind", ["minor_pentatonic", "major_pentatonic"])
def test_boxes_are_two_notes_per_string_in_every_key(kind):
    for root in Scale("C", "chromatic").notes:
        scale = Scale(root, kind)
        previous = set()
        for box in range(1, 6):
            positions = scale.box_notes(box)
            assert [n.string for n in positions] == [6, 6, 5, 5, 4, 4, 3, 3, 2, 2, 1, 1]
            assert [n.midi % 12 for n in positions] == [
                scale.pitch_classes[(box - 1 + i) % 5] for i in range(12)
            ]
            if previous:
                assert len(previous.intersection(positions)) == 6
            previous = set(positions)
        combined = scale.box_notes([1, 2, 3, 4, 5])
        assert len(set(combined)) == len(combined) == 36


def test_pentatonic_lesson_and_measured_tab_use_the_same_notes():
    scale = Scale("A", "minor_pentatonic", box=1)
    notes = scale.box_notes()
    assert [n.fret for n in notes] == [5, 8, 5, 7, 5, 7, 5, 7, 5, 8, 5, 8]
    assert notes == scale.guitar_notes()
    assert [n.fret for n in scale.box_notes(5, octave_shift=-1)] == [
        3,
        5,
        3,
        5,
        2,
        5,
        2,
        5,
        3,
        5,
        3,
        5,
    ]
    tab = TabSystem.from_notes(notes, show_rhythm=False)
    assert tab.onsets[-1] == 24
    for note, number in zip(notes, tab.numbers, strict=True):
        assert number.text == str(note.fret)
        assert number.get_y() == pytest.approx(tab.lines[note.string - 1].get_y())
    with pytest.raises(ValueError, match="duration"):
        TabSystem.from_notes(notes, durations=[2] * 4)


def test_pitch_class_spelling_on_score_and_circle():
    key = Key("C#")
    wheel = CircleOfFifths()
    assert wheel.sector(key) is wheel.sector("Db")
    assert wheel.label(key).z_index > wheel.sector(key).z_index
    assert list(wheel.sectors_for(key.scale)) == [
        wheel.sector(p) for p in key.scale.pitch_classes
    ]
    staff = TrebleStaff(columns=7)
    marks = staff.notes_for(key.scale)
    assert [m[-1].text for m in marks] == ["♯"] * 7
    heights = [m[-2].get_y() for m in marks]
    np.testing.assert_allclose(np.diff(heights), staff.spacing / 2)
    flats = staff.notes_for(Scale("Cb"))
    assert [m[-1].text for m in flats] == ["♭"] * 7
    np.testing.assert_allclose(heights, [m[-2].get_y() for m in flats])
    with pytest.raises(ValueError, match="Spelling"):
        staff.note(60, 0, spelling="F")


def test_chord_map_and_open_string_pattern():
    board = Fretboard(4).set_pattern(Scale("E", "minor_pentatonic"), box=1)
    assert [m.note for m in board.markers] == list(board.pattern.box_notes())
    chord = Chord("Bb", "major7", 1)
    board.set_pattern(chord, labels="degrees")
    assert all(
        m[1].text == chord.degrees[chord.pitch_classes.index(m.note.midi % 12)]
        for m in board.markers
    )
    board.set_pattern(None)
    assert len(board.markers) == 0


@pytest.mark.parametrize("box", [0, -1, 6, True, 1.2, [], [1, 6]])
def test_bad_boxes(box):
    with pytest.raises(ValueError, match="boxes"):
        Scale("A", "minor_pentatonic", box=box)


def test_invalid_harmony():
    for create in (
        lambda: Scale("A", "major", box=2),
        lambda: Scale("B", "missing"),
        lambda: Chord("G", "minor", 3),
        lambda: Interval(13),
        lambda: Key("C").chord(8),
        lambda: Key("H"),
        lambda: Scale("C").midi_notes(10),
    ):
        with pytest.raises(ValueError):
            create()
