"""Musical and geometric contracts of the teaching diagrams."""

import numpy as np
import pytest

from manim import DOWN, LEFT, RIGHT, UP
from manim.music import (
    CircleOfFifths,
    Fretboard,
    GuitarNote,
    Tablature,
    TrebleStaff,
    pitch_name,
)


def test_sounding_pitches_in_standard_tuning():
    assert [GuitarNote(s, 0).midi for s in range(1, 7)] == [64, 59, 55, 50, 45, 40]
    assert GuitarNote(6, 12).midi == 52
    assert GuitarNote(2, 1).name == "C"
    assert pitch_name(66) == "F#"
    assert pitch_name(66, flats=True) == "Gb"


@pytest.mark.parametrize(
    ("string", "fret"), [(0, 0), (7, 0), (2, -1), (2, 1.5), (1, 64)]
)
def test_invalid_guitar_note(string, fret):
    with pytest.raises(ValueError):
        GuitarNote(string, fret)


def test_circle_runs_clockwise_by_fifths():
    wheel = CircleOfFifths().scale(0.7).shift(LEFT)
    for i, key in enumerate(wheel.keys):
        assert wheel.sector(60 + (7 * i) % 12) is wheel.sector(key)
        vector = wheel.label(key).get_center() - wheel.get_center()
        angle = np.pi * i / 6
        expected = np.sin(angle) * RIGHT + np.cos(angle) * UP
        np.testing.assert_allclose(vector / np.linalg.norm(vector), expected, atol=1e-8)
    assert wheel.sector("Gb") is wheel.sector("F#")
    assert wheel.label("c♯") is wheel.label("D♭")
    with pytest.raises(ValueError, match="Unknown pitch"):
        wheel.label("H")


def test_fretboard_tracks_strings_and_fret_spacing_after_resize():
    board = Fretboard(frets=12, length=10).scale(0.8).shift(RIGHT + UP)
    low_e = GuitarNote(6, 0)
    np.testing.assert_allclose(board.position(low_e), board.labels[5].get_center())
    first = GuitarNote(1, 1)
    # A neck ending at fret 12 displays half the scale length.
    expected = board.strings[0].get_start() + 8 * (1 - 2 ** (-1 / 12)) * RIGHT
    np.testing.assert_allclose(board.marker(first).get_center(), expected)
    assert board.position(first)[1] > board.position(low_e)[1]
    with pytest.raises(ValueError, match="outside"):
        board.position(GuitarNote(6, 13))


def test_tab_and_written_guitar_notes_align():
    staff = TrebleStaff().scale(1.3).shift(LEFT + UP)
    tab = Tablature().scale(1.3).shift(LEFT + DOWN)
    guitar = GuitarNote(5, 3)
    number = tab.note(guitar, 1)
    assert number.text == "3"
    assert number.get_y() == pytest.approx(tab.lines[4].get_y())
    ledger, stem, head = staff.note(guitar.midi + 12, 1)
    assert number.get_x() == pytest.approx(head.get_x())
    assert stem.get_end()[1] > head.get_y()
    np.testing.assert_allclose(ledger.get_center(), head.get_center())
    assert head.get_y() == pytest.approx(staff.lines[-1].get_y() - staff.spacing)


def test_staff_handles_ledger_lines_and_accidental_spelling():
    staff = TrebleStaff()
    ledger, stem, head = staff.note(81, 0)  # A5
    assert stem.get_end()[1] < head.get_y()
    assert ledger.get_y() == pytest.approx(staff.lines[0].get_y() + staff.spacing)
    sharp = staff.note(66, 0)
    flat = staff.note(66, 0, flats=True)
    assert (sharp[-1].text, flat[-1].text) == ("♯", "♭")
    assert flat[-2].get_y() - sharp[-2].get_y() == pytest.approx(staff.spacing / 2)


@pytest.mark.parametrize(
    ("midi", "name"), [(70, "Bb"), (66, "F#"), (62, "Ebb"), (67, "F##")]
)
def test_accidental_clearance_is_independent_of_sign_width(midi, name):
    staff = TrebleStaff().scale(1.4)
    head, sign = staff.note(midi, 0, spelling=name)[-2:]
    # Include Bézier handles in the bounds, just as VMobject.width does.
    clearance = head.get_all_points()[:, 0].min() - sign.get_all_points()[:, 0].max()
    assert clearance == pytest.approx(0.25 * staff.spacing)


def test_notation_rejects_invalid_columns_and_pitches():
    staff = TrebleStaff(columns=2)
    for column in (-1, 2):
        with pytest.raises(ValueError, match="Column"):
            staff.note(60, column)
    for pitch in (-1, 128):
        with pytest.raises(ValueError, match="MIDI"):
            staff.note(pitch, 0)


def test_music_exports_are_available_from_manim():
    import manim.music

    names = {}
    exec("from manim import *", names)
    for name in manim.music.__all__:
        assert names[name] is getattr(manim.music, name)
    assert names["Blink"] is not names["ClefBlink"]


def test_make_notes_after_rotating_and_scaling_diagrams():
    from manim import ORIGIN

    c = GuitarNote(5, 3)
    for diagram, make in [
        (Fretboard(), lambda d: d.marker(c)),
        (Tablature(), lambda d: d.note(c, 2)),
        (TrebleStaff(), lambda d: d.note(c, 2)),
    ]:
        expected = make(diagram)
        for obj in [diagram, expected]:
            obj.scale(0.75, about_point=ORIGIN).rotate(0.8, about_point=ORIGIN).shift(
                UP
            )
        np.testing.assert_allclose(
            make(diagram).get_all_points(), expected.get_all_points(), atol=1e-7
        )


def test_staff_transposes_guitar_positions_once():
    staff = TrebleStaff()
    np.testing.assert_allclose(
        staff.note(GuitarNote(5, 3), 0).get_all_points(),
        staff.note(60, 0).get_all_points(),
    )


def test_fretboard_window_uses_absolute_fret_numbers():
    board = Fretboard(first_fret=4, frets=6, uniform_frets=True)
    assert [n.text for n in board.numbers] == list("456789")
    assert len(board.inlays) == 3
    assert board.wires[0].stroke_width == board.wires[1].stroke_width
    for fret in (4, 5, 9):
        note = GuitarNote(6, fret)
        assert board.position(note)[0] == pytest.approx(board.numbers[fret - 4].get_x())
    for fret in (3, 10):
        with pytest.raises(ValueError, match="outside"):
            board.position(GuitarNote(1, fret))
    with pytest.raises(ValueError, match="First fret"):
        Fretboard(first_fret=0)


def test_music_uses_the_scene_text_default():
    from manim import DEFAULT_FONT, TabSystem

    fretboard = Fretboard()
    tab = TabSystem([4, 4])
    note = GuitarNote(6, 5)
    for label in (
        fretboard.numbers[0],
        fretboard.labels[0],
        fretboard.marker(note)[1],
        CircleOfFifths().label("A"),
        tab.letters[0],
        tab.measure_numbers[0],
        tab.add_fret(note, 0),
    ):
        assert label.font == DEFAULT_FONT
