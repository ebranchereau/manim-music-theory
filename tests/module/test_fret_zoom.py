"""The view moves horizontally without stretching the surrounding scene."""

import numpy as np
import pytest

from manim import (
    RIGHT,
    UP,
    Bend,
    ChangeFretPattern,
    Fretboard,
    GuitarNote,
    Scale,
    Slide,
    StagedZoomFretboard,
    ZoomFretboard,
    linear,
    there_and_back,
)


def play(anim):
    anim.begin()
    anim.finish()


@pytest.mark.parametrize("zoom_type", [ZoomFretboard, StagedZoomFretboard])
def test_frets_end_at_outer_strings_during_zoom(zoom_type):
    board = Fretboard(first_fret=4, frets=6, spacing=0.56).scale(0.8).shift(UP)
    high_e, low_e = board.strings[0], board.strings[-1]

    def check_endpoints():
        for wire in board.wires:
            assert wire.get_start()[1] == pytest.approx(low_e.get_y())
            assert wire.get_end()[1] == pytest.approx(high_e.get_y())

    check_endpoints()
    zoom = zoom_type(board, 1, 18)
    zoom.begin()
    for t in (0.25, 0.6, 0.85):
        zoom.interpolate(t)
        check_endpoints()
    zoom.finish()
    check_endpoints()


@pytest.mark.parametrize("uniform", [True, False])
def test_zoom_preserves_frame_and_reprojects_every_layer(uniform):
    board = (
        Fretboard(
            first_fret=4,
            frets=6,
            uniform_frets=uniform,
            numbers_below=True,
            wood_opacity=0,
        )
        .scale(0.77)
        .rotate(0.34)
        .shift(RIGHT + UP)
    )
    scale = Scale("A", "minor_pentatonic", box=(1, 2, 3, 4, 5))
    board.set_pattern(scale)
    fixed = [
        g.get_all_points().copy() for g in (board.wood, board.labels, board.strings)
    ]
    original = board.get_all_points().copy()
    held = next(m for m in board.markers if m.note == GuitarNote(6, 5))
    anim = board.animate(rate_func=linear, run_time=3).set_fret_range(1, 18).build()
    assert isinstance(anim, ZoomFretboard)
    assert anim.run_time == 3
    anim.begin()
    for t in (0, 0.25, 0.5, 0.75, 0.9, 0.25, 1):
        anim.interpolate(t)
        for group, points in zip(
            (board.wood, board.labels, board.strings), fixed, strict=True
        ):
            np.testing.assert_array_equal(group.get_all_points(), points)
        np.testing.assert_allclose(
            held.get_center(), board.position(held.note), atol=1e-8
        )
        assert held[0].height == pytest.approx(held[0].width)
    anim.finish()
    assert held in board.markers
    assert (board.first_fret, board.last_fret) == (1, 18)
    assert [n.text for n in board.numbers] == list(map(str, range(1, 19)))
    assert len(board.wires) == 19
    assert len(board.inlays) == 8
    assert board.wires[0].stroke_width > board.wires[1].stroke_width
    assert len(board.markers) == 36
    assert board.wood.fill_opacity == 0
    for m in board.markers:
        np.testing.assert_allclose(m.get_center(), board.position(m.note), atol=1e-8)
        assert m[0].width == pytest.approx(board.marker(m.note)[0].width)
    board.set_fret_range(4, 9)
    np.testing.assert_allclose(board.get_all_points(), original, atol=1e-8)


def test_panning_hidden_markers_and_techniques():
    board = Fretboard(first_fret=4, frets=6, length=9)
    marker = board.marker(GuitarNote(4, 5)).set_opacity(0.73)
    board.add(marker)
    board.set_fret_range(13, 18)
    assert marker[0].fill_opacity == 0
    board.set_fret_range(3, 8)
    assert marker[0].fill_opacity == pytest.approx(0.73)
    play(Slide(board, marker, 7))
    play(Bend(board, marker))
    board.set_fret_range(1, 16)
    np.testing.assert_allclose(
        marker.get_center(), board.position(GuitarNote(4, 7)), atol=1e-8
    )


def test_independent_markers_and_reversible_views():
    board = Fretboard(8, uniform_frets=True)
    marker = board.marker(GuitarNote(5, 5))
    original = board.get_all_points().copy()
    zoom = ZoomFretboard(board, 1, 16, markers=marker, rate_func=there_and_back)
    zoom.begin()
    zoom.interpolate(0.5)
    np.testing.assert_allclose(marker.get_center(), board.position(marker.note))
    zoom.finish()
    np.testing.assert_allclose(board.get_all_points(), original, atol=1e-8)
    assert board.last_fret == 8


def test_pattern_changes_keep_common_notes():
    scale = Scale("A", "minor_pentatonic")
    board = Fretboard(12).set_pattern(scale, box=1)
    shared = next(m for m in board.markers if m.note == GuitarNote(6, 8))
    anim = board.animate.set_pattern(scale, box=2).build()
    assert isinstance(anim, ChangeFretPattern)
    anim.begin()
    anim.interpolate(0.5)
    assert shared in board.markers
    assert shared[0].fill_opacity == 1
    anim.finish()
    assert [m.note for m in board.markers] == list(scale.box_notes(2))
    play(ChangeFretPattern(board, None))
    assert len(board.markers) == 0


@pytest.mark.parametrize(("first", "last"), [(0, 1), (4, 2), (4, 5.1), (True, 2)])
def test_invalid_window(first, last):
    with pytest.raises(ValueError, match="range"):
        ZoomFretboard(Fretboard(), first, last)


def test_dense_neck_digits_and_techniques_fit_their_cells():
    board = Fretboard(6, first_fret=16)
    marker = board.marker(GuitarNote(2, 17))
    play(ZoomFretboard(board, 1, 24, markers=marker))
    for fret, number in enumerate(board.numbers, 1):
        left, right = board.wires[fret - 1], board.wires[fret]
        assert (
            left.get_x() < number.get_left()[0] < number.get_right()[0] < right.get_x()
        )
    play(Slide(board, marker, 21))
    expected = board.marker(GuitarNote(2, 21))
    for actual, ref in zip(marker, expected, strict=True):
        assert actual.width == pytest.approx(ref.width)
    bend = Bend(board, marker)
    bend.begin()
    bend.interpolate(0.5)
    assert marker[1].width < marker[0].width
    bend.finish()


def test_staged_zoom_resizes_then_opens_one_cell_per_side():
    board = Fretboard(first_fret=5, frets=4, uniform_frets=True, length=10)
    board.set_pattern(Scale("A", "minor_pentatonic"))
    zoom = StagedZoomFretboard(board, 2, 11, zoom_fraction=0.25)
    zoom.begin()
    string = board.strings[0]
    marker = next(m for m in board.markers if m.note == GuitarNote(6, 5))

    def visible():
        return [int(n.text) for n in board.numbers if n[0].fill_opacity > 0]

    for t in (0, 0.125, 0.25):
        zoom.interpolate(t)
        assert visible() == [5, 6, 7, 8]
        assert board.wood.width == pytest.approx(string.get_length())
    anchor = marker.get_center()
    for step in range(4):
        zoom.interpolate(0.25 + step * 0.25)
        assert string.get_length() == pytest.approx(4 + 2 * step)
        assert visible() == list(range(5 - step, 9 + step))
        np.testing.assert_allclose(marker.get_center(), anchor, atol=1e-8)
    zoom.finish()
    assert (board.first_fret, board.last_fret) == (2, 11)


@pytest.mark.parametrize("uniform", [True, False])
def test_staged_zoom_reverses_asymmetric_neck_without_drift(uniform):
    board = Fretboard(first_fret=4, frets=6, uniform_frets=uniform, wood_opacity=0.3)
    board.set_pattern(Scale("C", "minor_pentatonic"))
    board.scale(0.85).rotate(0.31).shift(UP)
    original = board.get_all_points().copy()
    string = board.strings[0]
    gap = board.string_step()
    offset = board.labels[0].get_center() - string.get_start()
    out = StagedZoomFretboard(board, 1, 16)
    back = StagedZoomFretboard(board, 4, 9)
    out.begin()
    frames = []
    times = np.linspace(0, 1, 27)
    for t in times:
        out.interpolate(t)
        np.testing.assert_allclose(board.string_step(), gap, atol=1e-8)
        np.testing.assert_allclose(
            board.labels[0].get_center() - string.get_start(), offset, atol=1e-8
        )
        assert board.wood.fill_opacity == pytest.approx(0.3)
        frames.append(string.points.copy())
    out.finish()
    back.begin()
    for t, frame in zip(times, reversed(frames), strict=True):
        back.interpolate(t)
        np.testing.assert_allclose(string.points, frame, atol=1e-8)
    back.finish()
    np.testing.assert_allclose(board.get_all_points(), original, atol=1e-8)


def test_staged_zoom_keeps_open_and_new_markers_inside_the_cut():
    board = Fretboard(first_fret=6, frets=4, length=7, uniform_frets=True)
    board.set_pattern(Scale("A", "minor_pentatonic"))
    finger = board.marker(GuitarNote(6, 0))
    zoom = StagedZoomFretboard(board, 1, 9, markers=finger)
    zoom.begin()
    end = board.strings[0].get_end()
    for t in (0.4, 0.49, 0.5, 0.75, 0.45, 1):
        zoom.interpolate(t)
        np.testing.assert_allclose(
            finger.get_center(), board.labels[5].get_center(), atol=1e-8
        )
        np.testing.assert_allclose(board.strings[0].get_end(), end, atol=1e-8)
        for marker in board.markers:
            if marker[0].fill_opacity > 0:
                assert marker.get_left()[0] >= board.strings[0].get_start()[0]
                assert marker[0].width == pytest.approx(marker[0].height)
    zoom.finish()


def test_staged_zoom_validates_before_modifying_the_neck():
    board = Fretboard(first_fret=4, frets=6)
    original = board.get_all_points().copy()
    with pytest.raises(ValueError, match="pan"):
        StagedZoomFretboard(board, 6, 11).begin()
    for fraction in (0, 1, -1):
        with pytest.raises(ValueError, match="zoom_fraction"):
            StagedZoomFretboard(board, 1, 12, zoom_fraction=fraction)
    np.testing.assert_array_equal(board.get_all_points(), original)
