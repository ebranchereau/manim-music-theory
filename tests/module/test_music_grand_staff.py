"""Piano notation, shared beat geometry and part-aware highlights."""

import numpy as np
import pytest

from manim import (
    BLUE,
    GOLD,
    RIGHT,
    UP,
    BassStaff,
    DrawScore,
    EraseScore,
    GrandStaff,
    GuitarNote,
    Key,
    MusicLink,
    MusicScene,
    MusicTimeline,
    PianoKeyboard,
    PracticeLoop,
    PracticeRound,
    ScrollScore,
    TrebleStaff,
    render_audio,
)


def duet():
    melody = MusicTimeline.from_notes(
        [62, 65, 69, 70, 69, 67, 65, 67, 64, 62],
        beats=[0.5, 0.5, 1, 0.5, 0.5, 1, 0.5, 0.5, 1, 2],
        bpm=60,
        tempo_changes=((3, 120),),
    )
    bass = MusicTimeline.from_notes([50, 43, 45, 50], beats=2)
    return MusicTimeline.from_voices(melody, bass)


def test_middle_c_and_f_clef_use_the_same_sounding_pitch():
    for staff, sign in [(TrebleStaff(), -1), (BassStaff(), 1)]:
        note = staff.note(60, 0)
        assert len(note) == 3
        assert note.music_note == 60
        assert note[-1].get_y() == pytest.approx(
            staff.position(0)[1] + sign * 3 * staff.spacing
        )
    bass = BassStaff()
    assert bass.note(50, 1)[-1].get_y() == pytest.approx(bass.lines[2].get_y())
    assert bass.note(53, 1)[-1].get_y() == pytest.approx(bass.lines[1].get_y())
    assert (bass.clef[1].get_y() + bass.clef[2].get_y()) / 2 == pytest.approx(
        bass.lines[1].get_y()
    )
    with pytest.raises(ValueError, match="treble or bass"):
        duet().to_score(clef="other")


@pytest.mark.parametrize(
    ("key", "steps"),
    [(Key("D", "minor"), [-2]), ("A", [2, -1, 3]), ("Eb", [-2, 1, -3])],
)
def test_bass_key_signature_and_ledger_lines(key, steps):
    score = MusicTimeline.from_notes([50, 53, 57, 60]).to_score(clef="bass", key=key)
    assert len(score.ledgers) == 1
    assert [head.music_note for head in score.heads] == [50, 53, 57, 60]
    for sign, step in zip(score.key_signature, steps, strict=True):
        offset = 0.4 if sign.text == "♭" else 0
        assert sign.get_y() == pytest.approx(score.spacing * (step / 2 + offset))


def test_grand_staff_keeps_grid_when_an_onset_belongs_to_one_hand():
    music = duet()
    score = music.to_grand_staff(
        key=Key("D", "minor"),
        staff_gap=5,
        voice_stems=("up", "down"),
        voice_colors=(GOLD, BLUE),
        upper_config={"stem_width": 4},
        lower_config={"clef_color": BLUE},
    )
    assert isinstance(score, GrandStaff)
    assert score.upper.lines[-1].get_y() - score.lower.lines[
        0
    ].get_y() == pytest.approx(5 * score.upper.spacing)
    assert len(score.brace) == 1
    assert len(score.joins) == 3
    assert score.upper.onsets == score.lower.onsets
    assert not len(score.upper.accidentals)
    assert [h.music_column for h in score.lower.heads] == [0, 3, 6, 9]
    assert all(s.get_end()[1] > s.get_start()[1] for s in score.upper.stems)
    assert all(s.get_end()[1] < s.get_start()[1] for s in score.lower.stems)
    for v, part in enumerate((score.upper, score.lower)):
        for head in part.heads:
            assert head.music_voice == v
            assert head.get_fill_color() == (GOLD, BLUE)[v]
            assert head.get_x() == pytest.approx(
                score.playhead(head.music_interval[0] * 2)[0]
            )
    bass = music.to_score(clef="bass", voice=1)
    assert len(bass.heads) == 4
    assert all(h.music_voice == 1 for h in bass.heads)


def test_scroll_and_rewind_grand_staff_after_rotation():
    music = duet()
    score = (
        music.to_grand_staff(window_beats=3, cursor_anchor=0.52)
        .scale(0.78)
        .rotate(0.17)
        .shift(RIGHT)
    )
    points = score.get_all_points().copy()
    basis = score.lines[0].get_unit_vector()
    for a, b in [(0, 8), (8, 0)]:
        scroll = ScrollScore(score, start=a, end=b)
        assert scroll.run_time == pytest.approx(music.duration)
        for t in np.linspace(0, 1, 15):
            scroll.interpolate(t)
            beat = music.beat_at(
                music.seconds_at(a) * (1 - t) + music.seconds_at(b) * t
            )
            assert score.lower._beat == score.upper._beat == pytest.approx(beat)
            delta = score.lower.playhead(2 * beat) - score.upper.playhead(2 * beat)
            assert delta @ basis == pytest.approx(0, abs=1e-8)
            for i, bar in enumerate(score.upper.barlines):
                np.testing.assert_allclose(
                    score.joins[i].get_start(), bar.get_start(), atol=1e-8
                )
                np.testing.assert_allclose(
                    score.joins[i].get_end(),
                    score.lower.barlines[i].get_end(),
                    atol=1e-8,
                )
                assert score.joins[i].get_stroke_opacity() == bar.get_stroke_opacity()
    np.testing.assert_allclose(score.get_all_points(), points, atol=1e-8)


def test_solo_preserves_tempo_and_silences_only_the_other_hand():
    music = duet()
    left = music.solo(1)
    assert left.duration == music.duration
    assert left.tempo_changes == music.tempo_changes
    assert len(left.events) == len(music.events)
    assert all(e.velocity == int(e.voice == 1) for e in left.events)
    expected = MusicTimeline.from_notes(
        [50, 43, 45, 50], beats=2, bpm=60, tempo_changes=((3, 120),)
    )
    np.testing.assert_array_equal(
        render_audio(left, instrument="piano"),
        render_audio(expected, instrument="piano"),
    )
    keys = PianoKeyboard("F2", "C5")
    score = music.to_grand_staff()
    follow = MusicLink(score, keys, voice_colors=(GOLD, BLUE)).follow(music)
    follow.interpolate(0.05)
    assert [m.get_fill_color() for m in follow.mobject] == [GOLD, GOLD, BLUE, BLUE]
    for voice in (0, 1):
        solo = MusicLink(score, keys, voice_colors=(GOLD, BLUE)).follow(
            music.solo(voice)
        )
        solo.interpolate(0.05)
        assert len(solo.mobject) == 2
        assert all(m.get_fill_color() == (GOLD, BLUE)[voice] for m in solo.mobject)


def test_same_note_in_both_hands_can_be_soloed():
    part = MusicTimeline.from_notes([60], beats=4)
    music = MusicTimeline.from_voices(part, part)
    score = music.to_grand_staff()
    follow = MusicLink(score).follow(music.solo(1))
    follow.interpolate(0.5)
    assert len(follow.mobject) == 1
    assert follow.mobject[0].music_voice == 1


@pytest.mark.parametrize(
    "opts",
    [
        {"window_beats": 3},
        {"bars_per_line": 1},
        {"show_brace": False, "join_barlines": False},
    ],
)
def test_grand_staff_practice_and_cleanup(dry_run, opts):
    music = duet()
    score = music.to_grand_staff(**opts).shift(UP)
    if "bars_per_line" in opts:
        assert len(score) == 2
        assert score[1].lower.heads[0].music_column == 6
        np.testing.assert_allclose(score.playhead(8), score[1].playhead(0))
    scene = MusicScene()
    scene.play(DrawScore(score), run_time=0.4)
    scene.practice(
        PracticeLoop(
            music.solo(0), rounds=(PracticeRound("Right", click=False),), count_in=0
        ),
        score=score,
        show_prompts=False,
        instrument=None,
        speed=2,
    )
    scene.play(EraseScore(score), run_time=0.4)
    assert not any(m.has_points() for m in scene.get_mobject_family_members())


def test_invalid_hand_options():
    with pytest.raises(ValueError, match="two parts"):
        MusicTimeline.from_notes([60] * 4).to_grand_staff()
    with pytest.raises(ValueError, match="shared grand staff"):
        duet().to_grand_staff(lower_config={"window_beats": 2})
    with pytest.raises(ValueError, match="Staff gap"):
        duet().to_grand_staff(staff_gap=0)
    with pytest.raises(ValueError, match="voice present"):
        duet().solo(3)
    with pytest.raises(ValueError, match="per voice"):
        MusicLink(voice_colors=(BLUE,)).follow(duet())


def test_no_stray_beam_after_its_notes_leave_the_window():
    score = duet().to_grand_staff(window_beats=3)
    for t in np.linspace(0, 5, 85):
        score.seek(t)
        first = score.upper.heads[:2]
        if all(head.music_visibility == 0 for head in first):
            assert score.upper.beams[0].music_visibility == 0


@pytest.mark.parametrize("key", [Key("D", "minor"), "Eb", "D", "F#"])
@pytest.mark.parametrize("window", [None, 4])
def test_clefs_clear_signature_and_align_meters(key, window):
    score = duet().to_grand_staff(key=key, window_beats=window)
    score.scale(0.82).shift(RIGHT)
    for row in (score.upper, score.lower):
        space = row.spacing
        assert row.clef.get_left()[0] - row.lines[0].get_start()[0] == pytest.approx(
            0.45 * space
        )
        assert row.key_signature.get_left()[0] - row.clef.get_right()[0] > 0.4 * space
        assert row.meter.get_left()[0] - row.key_signature.get_right()[0] > 0.4 * space
        for digit, line in zip(row.meter, (row.lines[1], row.lines[3]), strict=True):
            assert digit.get_y() == pytest.approx(line.get_y())
    np.testing.assert_allclose(score.upper.meter.get_x(), score.lower.meter.get_x())
    np.testing.assert_allclose(
        score.upper.key_signature.get_x(), score.lower.key_signature.get_x()
    )
    upper = score.upper
    assert upper.clef.get_top()[1] - upper.lines[0].get_y() < 1.15 * upper.spacing
    assert upper.lines[-1].get_y() - upper.clef.get_bottom()[1] < 1.15 * upper.spacing
    saved = upper.header.get_all_points().copy()
    score.seek(5).seek(0)
    np.testing.assert_allclose(upper.header.get_all_points(), saved)


def test_custom_clef_size_and_gaps_keep_the_tab_grid():
    music = MusicTimeline.from_notes([GuitarNote(3, 5)] * 8)
    base = music.to_score(key="F")
    custom = music.to_score(key="F", clef_scale=0.9, clef_gap=1, meter_gap=0.75)
    assert custom.clef.height == pytest.approx(base.clef.height * 0.9)
    assert (
        custom.key_signature.get_left()[0] - custom.clef.get_right()[0]
        >= custom.spacing
    )
    assert (
        custom.meter.get_left()[0] - custom.key_signature.get_right()[0]
        >= 0.75 * custom.spacing
    )
    score, tab = music.to_score_tab(
        key="F",
        window_beats=4,
        score_config={"clef_scale": 1.1, "clef_gap": 1, "meter_gap": 0.8},
    )
    for beat in (0, 3.5, 7.5):
        assert score.seek(beat).playhead(2 * beat)[0] == pytest.approx(
            tab.seek(beat).playhead(2 * beat)[0]
        )
    with pytest.raises(ValueError, match="gaps"):
        music.to_score(clef_gap=-1)
    with pytest.raises(ValueError, match="Clef scale"):
        music.to_score(clef_scale=0)


def test_one_leading_accidental_keeps_grand_staff_headers_aligned():
    music = MusicTimeline.from_voices(
        MusicTimeline.from_notes([61] * 8), MusicTimeline.from_notes([48] * 8)
    )
    score = music.to_grand_staff(key="F", bar_padding=1.6, window_beats=4)
    assert score.upper.meter.get_x() == pytest.approx(score.lower.meter.get_x())
    assert score.upper.meter.get_right()[0] < score.upper.accidentals.get_left()[0]
