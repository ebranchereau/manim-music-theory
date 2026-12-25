"""Duration-aware layouts, bar boundaries and note placement."""

import numpy as np
import pytest

from manim import BLACK, ORIGIN, RIGHT, UP, WHITE, GuitarNote, TabSystem


@pytest.mark.parametrize("durations", [[], [3, 1, 4], [4, 1], [4, 2, 4, 4, 2]])
def test_require_complete_measures(durations):
    with pytest.raises(ValueError):
        TabSystem(durations)


def test_playhead_tracks_the_engraved_onsets():
    tab = TabSystem([1, 2, 1, 4, 4, 4], first_measure=3, show_header=False)
    assert [number.text for number in tab.measure_numbers] == ["3", "4"]
    assert tab.letters not in tab.submobjects
    assert tab.position(3)[0] < tab.barlines[1].get_x() < tab.position(4)[0]
    tab.scale(0.7).rotate(0.5).shift(UP)
    for i, t in enumerate([0, 1, 3, 4, 8, 12]):
        np.testing.assert_allclose(tab.playhead(t), tab.position(i), atol=1e-8)
    np.testing.assert_allclose(
        tab.playhead(2), (tab.position(1) + tab.position(2)) / 2, atol=1e-8
    )
    np.testing.assert_allclose(tab.playhead(16), tab.end_bar.get_center(), atol=1e-8)


def test_chord_alignment_and_two_digit_masks_after_transform():
    a, b = TabSystem([1] * 8), TabSystem([1] * 8)
    notes = (GuitarNote(1, 12), GuitarNote(2, 8))
    top, bottom = (a.add_fret(n, 2) for n in notes)
    assert top.get_x() == pytest.approx(bottom.get_x())
    assert a.masks[0].width > a.masks[1].width
    for system in (a, b):
        system.scale(0.61, about_point=ORIGIN).rotate(0.34, about_point=ORIGIN).shift(
            RIGHT
        )
    for note in notes:
        b.add_fret(note, 2)
    for left, right in [(a.masks, b.masks), (a.numbers, b.numbers)]:
        np.testing.assert_allclose(
            left.get_all_points(), right.get_all_points(), atol=1e-7
        )


def test_beams_end_at_half_bar_and_stems_align():
    tab = TabSystem([1] * 8)
    assert len(tab.rhythm) == 10
    for i, stem in enumerate(tab.rhythm[:8]):
        assert stem.get_x() == pytest.approx(tab.position(i)[0])
    assert tab.rhythm[8].get_right()[0] < tab.rhythm[9].get_left()[0]


def test_dark_tab_defaults_and_custom_ink():
    for tab, ink, paper in (
        (TabSystem([4, 4]), WHITE, BLACK),
        (TabSystem([4, 4], ink=BLACK, rule=BLACK, paper=WHITE), BLACK, WHITE),
    ):
        number = tab.add_fret(GuitarNote(3, 5), 1)
        assert tab.lines[0].get_stroke_color() == ink
        assert tab.rhythm[0].get_stroke_color() == ink
        assert number.get_fill_color() == ink
        assert tab.masks[0].get_fill_color() == paper


def test_rhythm_visibility_keeps_geometry_and_timing():
    durations = [1, 2, 1, 2, 1, 1]  # Stems, isolated flags and a beamed pair.
    full = TabSystem(durations)
    simple = TabSystem(durations, show_rhythm=False)
    for tab in (full, simple):
        tab.add_fret(GuitarNote(3, 5), 0)
        tab.scale(0.8).rotate(0.2).shift(UP)
    assert simple.lines[0].get_stroke_opacity() == 1
    assert simple.numbers[0][0].get_fill_opacity() == 1
    for visible in (False, True, False):
        assert simple.set_rhythm_visible(visible) is simple
        for mark in simple.rhythm:
            if mark.stroke_width:
                assert mark.get_stroke_opacity() == int(visible)
            else:
                assert mark.get_fill_opacity() == int(visible)
        np.testing.assert_allclose(full.get_all_points(), simple.get_all_points())
        for t in (0, 0.5, 3, 6.25, 8):
            np.testing.assert_allclose(full.playhead(t), simple.playhead(t))


def test_cursor_covers_transformed_tab_and_sits_above_digits_and_masks():
    tab = TabSystem([2, 2, 2, 2])
    tab.add_fret(GuitarNote(6, 12), 1)
    tab.masks.set_z_index(3)
    tab.numbers.set_z_index(4)
    tab.scale(0.7).rotate(0.45).shift(UP)
    cursor = tab.get_cursor(2)
    assert cursor.z_index > max(mob.z_index for mob in tab.get_family())
    np.testing.assert_allclose(cursor.get_center(), tab.position(1), atol=1e-8)
    span = tab.lines[0].get_start() - tab.lines[-1].get_start()
    np.testing.assert_allclose(cursor.get_start() - cursor.get_end(), 1.2 * span)


@pytest.mark.parametrize("with_notes", [False, True])
def test_draw_follow_and_erase_tab(with_notes, dry_run):
    from manim import DrawTab, EraseTab, MoveTabCursor, Scene

    scene = Scene()
    tab = TabSystem([1, 1, 2, 4], show_rhythm=with_notes)
    if with_notes:
        tab.add_fret(GuitarNote(6, 5), 0)
        tab.add_fret(GuitarNote(2, 12), 2)
    scene.play(DrawTab(tab), speed=0.8)
    visible = scene.get_mobject_family_members()
    assert all(m in visible for m in [*tab.lines, *tab.numbers, *tab.masks])
    cursor = tab.get_cursor()
    move = MoveTabCursor(cursor, tab, 0, 8)
    move.begin()
    move.interpolate(0.25)
    np.testing.assert_allclose(cursor.get_center(), tab.playhead(2), atol=1e-8)
    move.finish()
    np.testing.assert_allclose(cursor.get_center(), tab.playhead(8), atol=1e-8)
    scene.play(EraseTab(tab))
    assert not set(tab.family_members_with_points()).intersection(
        scene.get_mobject_family_members()
    )
