"""Engraved rhythm, scrolling, and the shared playback clock."""

import numpy as np
import pytest

from manim import (
    BLUE,
    RIGHT,
    DrawTab,
    EraseTab,
    GuitarNote,
    MusicEvent,
    MusicLink,
    MusicScene,
    MusicTimeline,
    RhythmTab,
    ScrollTab,
    TabSystem,
)
from manim.music.performance import _FollowMusic

A = GuitarNote(6, 5)
E = GuitarNote(5, 7)


def test_simple_tab_is_unchanged_and_picking_is_opt_in():
    music = MusicTimeline.from_notes([A, E, A, E])
    assert type(music.to_tab()) is TabSystem
    tab = music.to_tab(
        picking=["up", "down", None, None], pick_color=BLUE, pick_size=1.2
    )
    assert isinstance(tab, RhythmTab)
    assert len(tab.picking) == 2
    assert tab.picking[1].height == pytest.approx(1.2 * tab.spacing)
    assert tab.picking[1].get_stroke_color() == BLUE
    assert RhythmTab.from_notes([A, E], durations=[3, 5]).onsets == (0, 3, 7, 8)


def test_mixed_durations_draw_marks_and_rests_without_note_masks():
    music = MusicTimeline.from_notes(
        [A, E, A, E, A, None, None], beats=[0.75, 0.25, 1 / 3, 1 / 3, 1 / 3, 0.5, 1.5]
    )
    tab = music.to_tab(show_rhythm=False)
    assert len(tab.rests) == 3  # Two rests and a dot
    assert len(tab.numbers) == len(tab.masks) == 5
    assert len(tab.dots) == len(tab.triplets) == 1
    assert len(tab.beams) == 3
    assert tab.stems[0].get_stroke_opacity() == 0
    before = tab.playhead(3).copy()
    tab.set_rhythm_visible(True)
    assert tab.stems[0].get_stroke_opacity() == 1
    np.testing.assert_allclose(tab.playhead(3), before)
    assert not len(music.to_tab(show_rests=False).rests)


def test_triplet_roundoff_at_measure_boundary():
    music = MusicTimeline.from_notes([E] * 24, beats=1 / 3)
    tab = music.to_tab(window_beats=4)
    assert len(tab.triplets) == 8
    assert tab.onsets[-1] == 16
    assert len(tab.barlines) == 2
    _FollowMusic(music, None, tab, None)


def test_held_chord_ties_keep_one_attack_and_one_highlight_per_tone():
    music = MusicTimeline(
        (
            MusicEvent(None, 0, 3),
            MusicEvent(A, 3, 2),
            MusicEvent(E, 3, 2),
            MusicEvent(None, 5, 3),
        )
    )
    tab = music.to_tab(picking=[None, "down", None])
    assert len(tab.ties) == 2
    assert len(tab.picking) == 1
    assert len(tab.numbers) == 4
    assert tab.event_onsets == (0, 6, 10, 16)
    assert tab.onsets == (0, 6, 8, 10, 16)
    assert not len(music.to_tab(show_ties=False).ties)
    cursor = _FollowMusic(music, None, tab, None, cursor_config={"stroke_width": 5})
    assert cursor.cursor.get_stroke_width() == 5
    follow = MusicLink(tab).follow(music)
    for beat, i in [(3.5, 0), (4, 2), (4.5, 2)]:
        follow.interpolate(beat / 8)
        assert len(follow.mobject) == 2
        np.testing.assert_allclose(
            follow.mobject[0].get_center(), tab.numbers[i].get_center()
        )
        assert cursor.cursor.z_index > follow.mobject[0].z_index
    follow.interpolate(5.5 / 8)
    assert not len(follow.mobject)


def test_transformed_window_rewinds_without_drift_or_ghost_highlights():
    music = MusicTimeline.from_notes([A] * 12)
    tab = (
        music.to_tab(window_beats=4, cursor_anchor=0.5)
        .scale(0.62)
        .shift(RIGHT)
        .rotate(0.15)
    )
    left = tab.lines[0].get_start().copy()
    saved = tab.numbers[0].get_center().copy()
    # Rotating an asymmetric glyph shifts the center of its axis-aligned bounds.
    glyph_offset = saved - tab.playhead(0)
    anchor = tab.lines[0].get_vector() * 0.5 + tab.lines[-1].get_vector() * 0.5
    center = tab.lines.get_center() + anchor * (0.5 * tab._header_width / tab._length)
    for beat in [5, 7, 4, 8]:
        tab.seek(beat)
        np.testing.assert_allclose(
            tab.playhead(beat * 2), tab.position(beat), atol=1e-8
        )
        np.testing.assert_allclose(tab.playhead(beat * 2), center, atol=1e-8)
        np.testing.assert_allclose(tab.lines[0].get_start(), left)
        np.testing.assert_allclose(
            tab.numbers[beat].get_center(),
            tab.playhead(beat * 2) + glyph_offset,
        )
        np.testing.assert_allclose(
            tab.masks[beat].get_center(),
            tab.playhead(beat * 2) + (tab.lines[-1].get_start() - left) / 2,
        )
        assert tab.numbers[0].music_visibility == 0
        assert tab.numbers[beat].music_visibility == 1
        assert len(MusicLink(tab).selection(A)) == 3
    tab.seek(0)
    np.testing.assert_allclose(tab.numbers[0].get_center(), saved)
    assert tab.numbers[0].music_visibility == 1
    assert tab.numbers[-1].music_visibility == 0


def test_window_has_uniform_beat_distances_and_preserves_groups():
    beats = [1.5, 0.5, 1, 1] + [0.25] * 16 + [1] * 4
    music = MusicTimeline.from_notes([A] * len(beats), beats=beats)
    tab = music.to_tab(
        window_beats=4, show_header=False, length=12, picking=["down"] * len(beats)
    )
    assert tab.playhead(4)[0] - tab.playhead(2)[0] == pytest.approx(3)
    tab.seek(5)
    assert tab.playhead(12)[0] - tab.playhead(10)[0] == pytest.approx(3)
    for beat in np.linspace(1, 2, 20):
        tab.seek(beat)
        levels = [
            group[0].music_visibility
            for group in (tab.dots, tab.stems, tab.masks, tab.picking, tab.numbers)
        ]
        assert len(set(levels)) == 1
    tab.set_rhythm_visible(False).seek(9)
    assert tab.stems[-1].music_visibility == 0
    tab.set_rhythm_visible(True)
    assert tab.stems[-1].music_visibility == 1


def test_scroll_subrange_and_tempo_change():
    phrase = MusicTimeline.from_notes([A] * 12, bpm=60, tempo_changes=((4, 120),))
    tab = phrase.to_tab(window_beats=3)
    scroll = ScrollTab(tab, start=2, end=8)
    assert scroll.run_time == pytest.approx(4)
    scroll.interpolate(0.5)
    assert tab.numbers[4].get_x() == pytest.approx(tab.playhead(8)[0])
    assert tab.numbers[4].music_visibility == 1
    reverse = ScrollTab(tab, start=8, end=2)
    reverse.interpolate(0.25)
    assert tab.numbers[6].music_visibility == 1
    assert tab.numbers[6].get_x() == pytest.approx(tab.playhead(12)[0])
    assert _FollowMusic(phrase, None, tab, None, show_cursor=False).cursor is None


@pytest.mark.parametrize("positions", [[None, None], [A, E]])
def test_perform_scrolls_even_with_cursor_hidden(dry_run, positions):
    scene = MusicScene()
    phrase = MusicTimeline.from_notes(positions, beats=4, bpm=120)
    tab = phrase.to_tab(window_beats=4)
    scene.play(DrawTab(tab), run_time=0.3)
    scene.perform(phrase, tab=tab, instrument=None, show_cursor=False, speed=2)
    assert scene.time == pytest.approx(2.3, abs=0.05)
    assert tab._beat == pytest.approx(8)
    scene.play(EraseTab(tab), run_time=0.3)


@pytest.mark.parametrize(
    "options",
    [
        {"window_beats": 0},
        {"cursor_anchor": 1.1},
        {"ease_beats": -1},
        {"edge_fade": -1},
        {"stem_width": np.nan},
        {"beam_beats": 3},
        {"picking": ["up"]},
        {"picking": [None, None, "down", None]},
    ],
)
def test_bad_rhythm_options(options):
    with pytest.raises(ValueError):
        MusicTimeline.from_notes([A, E, None, A]).to_tab(**options)


@pytest.mark.parametrize(
    "durations", [[1 / 3, 0.5, 1 / 3, 1 / 3, 0.5, 2], [0.25, 0.25], [0.125] * 32]
)
def test_incomplete_or_unsupported_rhythms(durations):
    with pytest.raises(ValueError):
        MusicTimeline.from_notes([A] * len(durations), beats=durations).to_tab()


def test_custom_engraving_survives_rewind():
    phrase = MusicTimeline.from_notes([None, A, None], beats=[3, 2, 3])
    tab = phrase.to_tab(
        window_beats=5,
        picking=[None, "up", None],
        show_picking=False,
        tie_color=BLUE,
        rest_color=BLUE,
        measure_color=BLUE,
        tie_height=0.8,
    )
    tab.seek(8).seek(3)
    assert not len(tab.picking)
    assert tab.ties[0].get_stroke_color() == BLUE
    assert tab.measure_numbers[1].get_color() == BLUE
    assert tab.rests[0].get_fill_color() == BLUE
