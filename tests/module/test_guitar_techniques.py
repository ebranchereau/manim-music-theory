"""Test reusable fingerings, string geometry and pitch labels."""

import numpy as np
import pytest

from manim import RIGHT, Bend, Fretboard, GuitarNote, HammerOn, PullOff, Slide, Vibrato


def test_sequential_techniques_on_one_marker():
    neck = Fretboard(12, wood_opacity=0).scale(0.8).rotate(0.3).shift(RIGHT)
    marker = neck.marker(GuitarNote(4, 5)).set_z_index(3)
    slide = Slide(neck, marker, 7)
    hammer = HammerOn(neck, marker, 9)
    pull = PullOff(neck, marker, 7)
    slide.begin()
    slide.interpolate(0.5)
    assert marker.note == GuitarNote(4, 6)
    slide.finish()
    for motion, fret, name in [(hammer, 9, "B"), (pull, 7, "A")]:
        motion.begin()
        motion.finish()
        assert marker.note == GuitarNote(4, fret)
        assert marker[1].text == name
        assert marker[1].z_index == marker[0].z_index
        np.testing.assert_allclose(
            marker.get_center(), neck.position(marker.note), atol=1e-8
        )


@pytest.mark.parametrize("motion", [Bend, Vibrato])
def test_string_ends_stay_fixed_and_marker_returns(motion):
    neck = Fretboard(9).rotate(0.5)
    marker = neck.marker(GuitarNote(4, 7))
    string = neck.strings[3]
    rest = string.points.copy()
    center = marker.get_center()
    action = motion(neck, marker)
    action.begin()
    action.interpolate(0.5 if motion is Bend else 0.375)
    assert not np.allclose(center, marker.get_center())
    assert marker[1].text == ("B" if motion is Bend else "A")
    np.testing.assert_allclose(string.points[[0, -1]], rest[[0, -1]])
    action.finish()
    np.testing.assert_allclose(string.points, rest)
    np.testing.assert_allclose(marker.get_center(), center, atol=1e-8)
    assert marker[1].text == "A"


def test_whole_step_stays_clear_of_the_next_string():
    neck = Fretboard(9).scale(0.7).rotate(0.3)
    marker = neck.marker(GuitarNote(4, 7))
    center = marker.get_center()
    bend = Bend(neck, marker)
    bend.begin()
    for t, fraction, pitch in [(0.2, 0.22, "A"), (0.5, 0.44, "B"), (0.8, 0.22, "A")]:
        bend.interpolate(t)
        np.testing.assert_allclose(
            marker.get_center(), center + fraction * neck.string_step(), atol=1e-8
        )
        assert marker[1].text == pitch
    bend.finish()


def test_wide_vibrato_keeps_the_original_note_name():
    neck = Fretboard(9)
    marker = neck.marker(GuitarNote(4, 7))
    vibrato = Vibrato(neck, marker, cycles=1, depth=0.6)
    vibrato.begin()
    vibrato.interpolate(0.25)
    assert marker[1].text == "A"
    vibrato.finish()


def test_invalid_techniques():
    board = Fretboard()
    marker = board.marker(GuitarNote(3, 0))
    with pytest.raises(ValueError, match="fretted"):
        Bend(board, marker).begin()
    with pytest.raises(ValueError, match="outside"):
        Slide(board, marker, 7)
    with pytest.raises(ValueError, match="lower"):
        PullOff(board, marker, 3).begin()


def test_uniform_diagram_positions_and_numbers():
    board = Fretboard(15, length=12, uniform_frets=True, numbers_below=True)
    for fret, number in enumerate(board.numbers, start=1):
        point = board.position(GuitarNote(1, fret))
        assert point[0] == pytest.approx(board.wires[0].get_x() + (fret - 0.5) * 0.8)
        assert number.get_x() == pytest.approx(point[0])
        assert number.get_top()[1] < board.strings[-1].get_y()


def test_scale_degree_marker_preserves_sounding_pitch():
    board = Fretboard()
    marker = board.marker(GuitarNote(3, 5), label="1")
    assert marker[1].text == "1"
    assert marker.note.name == "C"


def test_gesture_pitch_follows_the_marker_rate_and_distance():
    board = Fretboard(10)
    dot = board.marker(GuitarNote(3, 5))
    slide = Slide(board, dot, 7, rate_func=lambda t: t * t)
    assert slide.pitch_curve().at(0.5) == pytest.approx(50)
    slide.begin()
    slide.finish()
    assert Slide(board, dot, 4).pitch_curve().at(1) == -300
    for motion, destination in [(HammerOn, 9), (PullOff, 5)]:
        marker = board.marker(dot.note)
        gesture = motion(board, marker, destination)
        curve = gesture.pitch_curve()
        gesture.begin()
        for t in (0.25, 0.4, 0.5, 0.75):
            gesture.interpolate(t)
            assert curve.at(t) == 100 * (marker.note.fret - dot.note.fret)
        gesture.finish()
    bend = Bend(board, dot, semitones=2, direction=-1)
    np.testing.assert_allclose(
        bend.pitch_curve().at([0, 0.2, 0.5, 0.8, 1]), [0, 100, 200, 100, 0], atol=1e-8
    )
    motion = Vibrato(board, dot, cycles=1, depth=0.1, peak_cents=32)
    assert motion.pitch_curve().at(0.25) == pytest.approx(32)
    assert motion.pitch_curve().at(0.75) == pytest.approx(-32)
