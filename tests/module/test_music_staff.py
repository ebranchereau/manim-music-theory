"""A common beat grid for standard notation, instrument playback and guitar tab."""

import numpy as np
import pytest

from manim import (
    BLUE,
    DOWN,
    RIGHT,
    UP,
    WHITE,
    DrawScore,
    DrawTab,
    EraseScore,
    EraseTab,
    Fretboard,
    GuitarNote,
    Key,
    MusicEvent,
    MusicLink,
    MusicScene,
    MusicTimeline,
    PianoKeyboard,
    PracticeLoop,
    PracticeRound,
    RhythmStaff,
    ScrollScore,
    ScrollTab,
    TrebleStaff,
    VGroup,
)
from manim.music.performance import _FollowMusic


def test_standard_notation_and_tab_align_after_transform():
    notes = [GuitarNote(3, 5), GuitarNote(3, 7), GuitarNote(2, 5), GuitarNote(2, 8)]
    music = MusicTimeline.from_notes(
        notes * 2, beats=[0.5, 0.5, 1, 2] * 2, bpm=60, tempo_changes=((3, 120),)
    )
    tab = music.to_tab(length=10, bar_padding=2).scale(0.82)
    score = music.to_score(tab=tab)
    assert isinstance(score, TrebleStaff)
    tab.shift(3 * DOWN)
    pair = VGroup(tab, score).scale(0.85).rotate(0.15).shift(RIGHT)
    assert len(pair) == 2
    assert len(score.barlines) == 2
    assert len(score.beams) == 2
    axis = score.lines[0].get_unit_vector()
    for beat in np.linspace(0, 8, 49):
        delta = score.playhead(2 * beat) - tab.playhead(2 * beat)
        assert np.dot(delta, axis) == pytest.approx(0, abs=1e-8)
    for head, number in zip(score.heads, tab.numbers, strict=True):
        assert np.dot(head.get_center() - number.get_center(), axis) == pytest.approx(
            0, abs=0.01
        )
    cursor = _FollowMusic(music, None, score, None)
    cursor.begin()
    cursor.interpolate(music.seconds_at(5) / music.duration)
    np.testing.assert_allclose(
        cursor.cursor.get_center(), score.playhead(10), atol=1e-8
    )
    assert cursor.cursor.z_index > score.heads[0].z_index
    cursor.finish()


def test_guitar_octave_changes_engraving_only():
    note = GuitarNote(3, 5)
    music = MusicTimeline.from_notes([note], beats=4)
    score = music.to_score()
    concert = music.to_score(written_octaves=0)
    assert len(score.stems) == 0
    assert len(score.ledgers) == 0
    assert len(concert.ledgers) == 1
    assert score.heads[0].music_note == note
    assert score.heads[0].get_y() - concert.heads[0].get_y() == pytest.approx(
        3.5 * score.spacing
    )
    assert len(score.heads[0].get_subpaths()) == 2
    assert len(MusicLink(score).selection(60)) == 1


def test_ties_keep_one_attack_and_highlight_only_current_chord():
    music = MusicTimeline(
        tuple(
            MusicEvent(m, t, d)
            for t, d in [(0, 3), (3, 2), (5, 3)]
            for m in (60, 64, 67)
        )
    )
    score = music.to_score()
    assert len(score.stems) == 4
    assert len(score.ties) == 3
    assert len(score.heads) == 12
    assert len(score.dots) == 6
    assert len(music.to_score(show_ties=False).ties) == 0
    follow = MusicLink(score).follow(music)
    for beat, column in [(3.5, 1), (4.25, 2), (5.75, 3)]:
        follow.interpolate(beat / 8)
        assert len(follow.mobject) == 3
        assert follow.mobject[0].get_x() == pytest.approx(score.position(column)[0])


def test_accidentals_and_naturals_reset_at_each_bar():
    phrase = MusicTimeline.from_notes([61, 61, 60, 61, 61, 60, 60, 60])
    score = phrase.to_score()
    assert [a.text for a in score.accidentals] == ["♯", "♮", "♯", "♯", "♮"]
    assert [a.text for a in phrase.to_score(flats=True).accidentals] == ["♭", "♭"]
    spelled = phrase.to_score(spellings={61: "Db"})
    assert spelled.heads[0].get_y() > score.heads[0].get_y()
    with pytest.raises(ValueError, match="Spelling"):
        phrase.to_score(spellings={61: "D"})


def test_rest_beams_dots_flags_triplets_and_meter():
    phrase = MusicTimeline.from_notes(
        [60, 62, 64, 65, 67, 69, 71, None, 72, 74],
        beats=[1 / 3] * 3 + [0.25] * 4 + [0.5, 0.5, 1],
    )
    score = RhythmStaff(phrase, stem_direction="up")
    assert len(score.triplets) == 1
    assert len(score.rests) == 1
    assert len(score.flags) == 1
    assert len(score.beams) == 5
    assert all(stem.get_end()[1] > stem.get_start()[1] for stem in score.stems)
    six = MusicTimeline.from_notes([60] * 6, beats=0.5, beats_per_bar=6, beat_unit=8)
    assert len(six.to_score().beams) == 2
    bare = phrase.to_score(
        show_rests=False, show_clef=False, show_meter=False, show_barlines=False
    )
    assert not len(bare.barlines)
    assert not len(bare.rests)
    assert not len(bare.header)


def test_perform_practice_and_cleanup(dry_run):
    music = MusicTimeline.from_notes(
        [GuitarNote(3, 5), GuitarNote(3, 7), None, GuitarNote(2, 5)], bpm=120
    )
    scene = MusicScene()
    tab = music.to_tab(show_rhythm=False)
    score = music.to_score(tab=tab).shift(UP)
    keys = PianoKeyboard("C4", "A4")
    board = Fretboard(8)
    scene.add(board, keys)
    scene.play(DrawScore(score), DrawTab(tab))
    pts = score.get_all_points().copy()
    loop = PracticeLoop(
        music, rounds=(PracticeRound("Listen", hidden_beats=(0,)),), count_in=0
    )
    scene.practice(
        loop,
        score=score,
        tab=tab,
        board=board,
        link=MusicLink(keys),
        instrument=None,
        show_prompts=False,
    )
    scene.perform(
        music,
        score=score,
        show_score_cursor=False,
        link=MusicLink(keys, score),
        instrument=None,
    )
    np.testing.assert_allclose(score.get_all_points(), pts, atol=1e-8)
    scene.play(EraseScore(score), EraseTab(tab))
    remaining = {m for m in scene.get_mobject_family_members() if m.has_points()}
    assert remaining == set(VGroup(board, keys).family_members_with_points())


def test_incompatible_scores_are_rejected():
    music = MusicTimeline.from_notes([GuitarNote(1, 5)] * 4)
    with pytest.raises(ValueError, match="shared window"):
        music.to_score(tab=music.to_tab(window_beats=2), window_beats=3)
    with pytest.raises(ValueError, match="matching"):
        music.to_score(
            tab=MusicTimeline.from_notes([GuitarNote(1, 5)] * 2, beats=2).to_tab()
        )
    with pytest.raises(ValueError, match="Fill"):
        MusicTimeline.from_notes([60]).to_score()
    with pytest.raises(ValueError, match="guitar positions"):
        MusicTimeline.from_notes([60] * 4).to_tab(extended=True)


@pytest.mark.parametrize(
    ("key", "symbol", "steps"),
    [
        ("D", "♯", [4, 1]),
        (Key("G", "minor"), "♭", [0, 3]),
        ("Cb", "♭", [0, 3, -1, 2, -2, 1, -3]),
        ("C#", "♯", [4, 1, 5, 2, -1, 3, 0]),
    ],
)
def test_signature_position_and_diatonic_spelling(key, symbol, steps):
    scale = (Key(key) if isinstance(key, str) else key).scale
    notes = scale.midi_notes()
    score = MusicTimeline.from_notes([*notes, notes[0] + 12]).to_score(key=key)
    assert not len(score.accidentals)
    assert [s.text for s in score.key_signature] == [symbol] * len(steps)
    for mark, step in zip(score.key_signature, steps, strict=True):
        assert (mark.get_y() - score.lines[2].get_y()) / score.spacing == pytest.approx(
            step / 2 + (0.4 if symbol == "♭" else 0)
        )
    np.testing.assert_allclose(
        np.diff([h.get_y() for h in score.heads]), score.spacing / 2, atol=1e-8
    )


def test_key_naturals_carry_between_voices_and_reset_on_bar():
    upper = MusicTimeline.from_notes([65, None, 66, 65, 66, 66, 65, 66])
    lower = MusicTimeline.from_notes([50, 65, 50, 50, 50, 50, 50, 50])
    music = MusicTimeline.from_voices(upper, lower)
    score = music.to_score(key="G")
    assert [a.text for a in score.accidentals] == ["♮", "♯", "♮", "♮", "♯"]
    assert not len(music.to_score(key="G", show_key=False).key_signature)
    with pytest.raises(ValueError, match="seven"):
        music.to_score(key="D#")


def _duo():
    melody = MusicTimeline.from_notes(
        [GuitarNote(1, 2), GuitarNote(2, 3)] * 8,
        beats=0.5,
        bpm=60,
        tempo_changes=((3, 120),),
    )
    bass = MusicTimeline.from_notes(
        [GuitarNote(5, 0), GuitarNote(4, 0), None], beats=[3, 3, 2]
    )
    return MusicTimeline.from_voices(melody, bass)


def test_polyphonic_alignment_independent_rhythm_ties_and_highlights():
    music = _duo()
    score, tab = music.to_score_tab(
        key="D",
        score_config={"voice_colors": (WHITE, BLUE)},
        tab_config={
            "voice_colors": (WHITE, BLUE),
            "rhythm_voice": 1,
            "show_rhythm": True,
            "length": 18,
        },
    )
    assert len(score.voices) == 2
    assert len(score.stems) == 19
    assert len(score.ties) == len(tab.ties) == 1
    assert len(tab.stems) == 3
    assert len(score.rests) == 1
    assert all(
        (s.get_end()[1] > s.get_start()[1]) == (s.music_voice == 0) for s in score.stems
    )
    for view, marks in [(score, score.heads), (tab, tab.numbers)]:
        bass = [mark for mark in marks if mark.music_voice == 1]
        assert [m.music_column for m in bass] == [0, 6, 6]
        assert [m.music_interval for m in bass] == [(0, 3), (3, 4), (4, 6)]
        assert all(m.get_fill_color() == BLUE for m in bass)
        follow = MusicLink(view).follow(music)
        for t in (0.25, 2.25, 3.75, 4.25, 6.25):
            follow.interpolate(music.seconds_at(t) / music.duration)
            assert len(follow.mobject) == (2 if t < 6 else 1)
    assert score.get_bottom()[1] - tab.get_top()[1] == pytest.approx(0.3)


def test_scroll_through_tempo_change_and_back_after_transform():
    music = _duo()
    score, tab = music.to_score_tab(
        key=Key("B", "minor"),
        window_beats=3,
        tab_config={"ease_beats": 0.25, "cursor_anchor": 0.48, "edge_fade": 0.3},
    )
    pair = VGroup(score, tab).scale(0.73).rotate(0.29).shift(UP)
    basis = score.lines[0].get_unit_vector()
    start = pair.get_all_points().copy()
    header = score.header.get_all_points().copy()
    for a, b in [(0, 8), (8, 0)]:
        animations = [
            ScrollScore(score, start=a, end=b),
            ScrollTab(tab, start=a, end=b),
        ]
        for alpha in np.linspace(0, 1, 25):
            for animation in animations:
                animation.interpolate(alpha)
            t = music.beat_at(
                music.seconds_at(a) * (1 - alpha) + music.seconds_at(b) * alpha
            )
            assert score._beat == pytest.approx(t)
            assert (
                score.playhead(t * 2) - tab.playhead(t * 2)
            ) @ basis == pytest.approx(0, abs=1e-8)
            np.testing.assert_allclose(header, score.header.get_all_points())
            if 1.99 < t < 5.5:
                assert score.heads[0].music_visibility == 0
    np.testing.assert_allclose(pair.get_all_points(), start, atol=1e-8)


def test_standalone_scroll_and_prepositioned_tab():
    music = _duo()
    tab = music.to_tab(window_beats=3, header_spaces=7).scale(0.8).rotate(0.31).seek(5)
    score = music.to_score(tab=tab, key="D")
    for beat in [0, 2, 5, 7, 8]:
        for obj in [score, tab]:
            obj.seek(beat)
        assert (score.playhead(beat * 2) - tab.playhead(beat * 2)) @ tab.lines[
            0
        ].get_unit_vector() == pytest.approx(0, abs=1e-8)
    solo = MusicTimeline.from_notes([60, 62, 64, 65] * 3).to_score(window_beats=4)
    solo.seek(6)
    assert solo.heads[0].music_visibility == 0
    assert solo.heads[6].music_visibility == 1
    np.testing.assert_allclose(solo.heads[6].get_x(), solo.playhead(12)[0], atol=1e-8)
    with pytest.raises(ValueError, match="finite"):
        solo.seek(np.inf)


def test_two_voice_playback_and_cleanup(dry_run):
    music = _duo()
    score, tab = music.to_score_tab(key="D", window_beats=4)
    scene = MusicScene()
    scene.play(DrawScore(score), DrawTab(tab))
    scene.perform(music, score=score, tab=tab, instrument=None, speed=2)
    assert score._beat == tab._beat == pytest.approx(8)
    assert score.heads[0].music_visibility == 0
    scene.play(EraseScore(score), EraseTab(tab))
    assert not any(m.has_points() for m in scene.get_mobject_family_members())


def test_invalid_voice_assignments():
    part = MusicTimeline.from_notes([GuitarNote(1, 2)] * 4)
    with pytest.raises(ValueError, match="same length"):
        MusicTimeline.from_voices(part, MusicTimeline.from_notes([60]))
    with pytest.raises(ValueError, match="meter"):
        MusicTimeline.from_voices(
            part, MusicTimeline.from_notes([60] * 4, beats_per_bar=2)
        )
    with pytest.raises(ValueError, match="share a guitar string"):
        MusicTimeline.from_voices(part, part).to_tab()
    with pytest.raises(ValueError, match="voice"):
        MusicEvent(60, 0, voice=2)
    with pytest.raises(ValueError, match="per voice"):
        _duo().to_score(voice_stems=("up",))


def test_wrapped_rows_use_global_onsets_and_continuous_playback(dry_run):
    music = MusicTimeline.from_notes(
        [GuitarNote(1, 2), GuitarNote(2, 3)] * 6,
        tempo_changes=((4, 72), (6, 84)),
        bpm=120,
    )
    score, tab = music.to_score_tab(
        key="D",
        bars_per_line=1,
        line_gap=0.5,
        tab_config={"first_measure": 9, "picking": ["up", "down"] * 6},
    )
    assert len(score) == len(tab) == 3
    assert [row.timeline.bpm for row in score] == [120, 72, 84]
    assert [row.measure_numbers[0].text for row in tab] == ["9", "10", "11"]
    assert tab[0].get_bottom()[1] - score[1].get_top()[1] == pytest.approx(0.5)
    assert score[1].heads[0].music_interval == (4, 5)
    assert tab[2].numbers[0].music_column == 8
    for view in (score, tab):
        np.testing.assert_allclose(view.playhead(8), view[1].playhead(0))
        follow = MusicLink(view).follow(music)
        follow.interpolate(music.seconds_at(8.5) / music.duration)
        assert len(follow.mobject) == 1
        assert follow.mobject[0].get_x() == pytest.approx(view.playhead(16)[0])
    scene = MusicScene()
    scene.play(DrawScore(score), DrawTab(tab), run_time=1)
    scene.perform(music, score=score, tab=tab, instrument=None, speed=3)
    scene.play(EraseScore(score), EraseTab(tab), run_time=1)
    assert not any(m.has_points() for m in scene.get_mobject_family_members())


def test_wrapping_keeps_both_halves_of_a_tie_together():
    music = MusicTimeline.from_notes([60, 64, 67, 69], beats=[3, 2, 3, 4])
    score = music.to_score(bars_per_line=1)
    assert score.row_starts == (0, 8)
    assert len(score[0].ties) == 1
    assert score[1].heads[0].music_column == 3
    with pytest.raises(ValueError, match="fixed rows"):
        music.to_score(bars_per_line=1, window_beats=3)


def test_triplets_against_quarters_share_the_same_downbeats():
    upper = MusicTimeline.from_notes([72] * 24, beats=1 / 3)
    lower = MusicTimeline.from_notes([60] * 8)
    music = MusicTimeline.from_voices(upper, lower)
    score = music.to_score()
    assert len(music.picking) == 24
    assert [h.music_column for h in score.heads if h.music_voice] == list(
        range(0, 24, 3)
    )
    assert len(score.triplets) == 8


def test_initial_accidental_remains_visible_with_a_narrow_tab_header():
    music = MusicTimeline.from_notes([GuitarNote(2, 7)] * 8)
    tab = music.to_tab(window_beats=4)
    score = music.to_score(tab=tab)
    assert score.header.get_right()[0] < score.accidentals[0].get_left()[0]
    for beat in [0, 5, 8, 0]:
        score.seek(beat)
        tab.seek(beat)
        assert score.playhead(2 * beat)[0] == pytest.approx(tab.playhead(2 * beat)[0])
    assert score.accidentals[0].music_visibility == score.heads[0].music_visibility == 1
