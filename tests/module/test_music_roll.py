"""Piano parts, fingering and the live keyboard viewport."""

import numpy as np
import pytest

from manim import (
    BLUE,
    GOLD,
    RIGHT,
    UP,
    DrawScore,
    EraseScore,
    GuitarNote,
    MusicEvent,
    MusicScene,
    MusicTimeline,
    PianoKeyboard,
    PianoRoll,
    PracticeLoop,
    PracticeRound,
    ScrollPianoRoll,
    VGroup,
    ZoomKeyboard,
    render_audio,
)


def duet():
    upper = MusicTimeline.from_notes(
        [60, 62, 64, 67] * 2,
        fingers=[1, 2, 3, 5] * 2,
        bpm=60,
        tempo_changes=((3, 120),),
    )
    lower = MusicTimeline.from_notes([48, 47, 45, 43], beats=2, fingers=[1, 2, 3, 5])
    return MusicTimeline.from_voices(upper, lower)


def test_hand_split_preserves_attacks_and_fills_each_bar():
    source = MusicTimeline(
        (
            MusicEvent(48, 0, 2, velocity=0.8),
            MusicEvent(60, 0, 1, delay=0.1),
            MusicEvent(61, 1, 2),
            MusicEvent(65, 1, 2),
        ),
        bpm=75,
        tempo_changes=((2, 98),),
    )
    music = source.split_hands("C4", pad_to_bar=True)
    assert music.beats == 4
    assert music.tempo_changes == source.tempo_changes
    assert [(e.midi, e.attack, e.end) for e in music.events if not e.voice] == [
        (60, 0.1, 1),
        (61, 1, 3),
        (65, 1, 3),
        (None, 3, 4),
    ]
    assert [(e.midi, e.start, e.end) for e in music.events if e.voice] == [
        (48, 0, 2),
        (None, 2, 4),
    ]
    assert len(music.to_grand_staff().heads) == 4
    reassign = source.split_hands(assign=lambda e: int(e.midi == 60), fill_rests=False)
    assert [e.midi for e in reassign.events if e.voice] == [60]
    assert len(reassign.events) == 4
    assert source.events[0].voice == 0
    with pytest.raises(ValueError, match="assignment"):
        source.split_hands(assign=lambda e: 4)


def test_split_all_notes_in_one_hand():
    source = MusicTimeline.from_notes([60, 62, 64, 65])
    music = source.split_hands()
    assert len(music.to_grand_staff().lower.rests) == 1
    np.testing.assert_array_equal(
        render_audio(music, instrument="piano"),
        render_audio(source, instrument="piano"),
    )


def test_fingers_survive_scroll_ties_and_wrapping():
    line = MusicTimeline.from_notes([60, 67, 62], beats=[3, 2, 3], fingers=[1, 5, 2])
    score = line.to_score(show_fingers=True, window_beats=3, finger_color=GOLD)
    assert [stack[0].text for stack in score.fingerings] == ["1", "5", "2"]
    assert len(score.ties) == 1
    assert score.fingerings[0].music_visibility == 1
    score.seek(5)
    assert score.fingerings[0].music_visibility == 0
    assert score.fingerings[-1].music_visibility == 1
    assert score.fingerings[-1][0].get_fill_color() == GOLD
    score.seek(8)
    assert (
        score.fingerings[-1].music_visibility == score.heads[-1].music_visibility == 0
    )
    assert len(line.to_score().fingerings) == 0
    rows = duet().to_grand_staff(show_fingers=True, bars_per_line=1)
    assert len(rows.fingerings) == 12
    for row in rows:
        assert row.upper.fingerings.get_bottom()[1] > row.upper.stems.get_top()[1]
        assert row.lower.fingerings.get_top()[1] < row.lower.stems.get_bottom()[1]
    chord = MusicTimeline(
        tuple(MusicEvent(p, 0, 4, finger=f) for p, f in [(60, 1), (64, 3), (67, 5)])
    )
    assert [m.text for m in chord.to_score(show_fingers=True).fingerings[0]] == [
        "5",
        "3",
        "1",
    ]
    with pytest.raises(ValueError, match="guitar"):
        MusicEvent(GuitarNote(1, 2), 0, finger=5)


def test_musicxml_piano_staves_and_fifth_finger(tmp_path):
    pytest.importorskip("defusedxml")
    path = tmp_path / "two.musicxml"
    path.write_text("""<score-partwise><part id="P1"><measure number="1">
    <attributes><divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type></time></attributes>
    <direction><sound tempo="68"/></direction>
    <note><pitch><step>G</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice>
    <staff>1</staff><notations><technical><fingering>5</fingering></technical></notations></note>
    <backup><duration>4</duration></backup>
    <note><pitch><step>C</step><octave>3</octave></pitch><duration>4</duration><voice>5</voice>
    <staff>2</staff><notations><technical><fingering>1</fingering></technical></notations></note>
    </measure></part></score-partwise>""")
    music = MusicTimeline.from_piano_musicxml(path)
    assert music.bpm == 68
    assert [(e.voice, e.midi, e.finger) for e in music.events] == [
        (0, 67, 5),
        (1, 48, 1),
    ]
    assert len(music.to_grand_staff(show_fingers=True).fingerings) == 2
    assert (
        MusicTimeline.from_piano_musicxml(path, voices=(1, 5), transpose=1)
        .events[0]
        .midi
        == 68
    )
    with pytest.raises(ValueError, match="staff 3"):
        MusicTimeline.from_piano_musicxml(path, staves=(1, 3))


def test_roll_attacks_clipping_and_seek_without_drift():
    music = MusicTimeline(
        (MusicEvent(61, 0, 1, delay=0.25), MusicEvent(62, 1, 1), MusicEvent(64, 2, 3))
    )
    keys = PianoKeyboard("C4", "C5")
    roll = music.to_piano_roll(
        keys, window_beats=2, height=2, note_gap=0, labels="notes", flats=True
    )
    strike = keys.get_top()[1]
    assert roll.labels[0].text == "D♭"
    assert roll.bars[0].get_bottom()[1] == pytest.approx(strike + 0.25)
    assert roll.bars[0].get_x() == pytest.approx(keys.key(61).get_x())
    assert roll.bars[2].get_fill_opacity() == 0
    initial = roll.get_all_points().copy()
    roll.seek(0.25)
    assert roll.bars[0].get_bottom()[1] == pytest.approx(strike)
    assert roll.bars[0].height == pytest.approx(0.75)
    roll.seek(2)
    assert roll.bars[2].height == pytest.approx(2)
    assert roll.bars[0].get_fill_opacity() == 0
    roll.seek(5).seek(-2)
    assert all(m.get_fill_opacity() == 0 for m in roll.bars)
    roll.seek(0)
    np.testing.assert_allclose(roll.get_all_points(), initial, atol=1e-8)


@pytest.mark.parametrize("mode", ["fingers", "notes"])
def test_roll_label_passes_behind_keys_while_note_is_held(mode):
    music = MusicTimeline.from_notes([60], beats=4, fingers=[3])
    keys = PianoKeyboard("C4", "C5")
    roll = music.to_piano_roll(keys, labels=mode, height=2, window_beats=2)
    label = roll.labels[0]
    strike = keys.get_top()[1]
    initial = label.get_all_points().copy()
    center = label.get_y() - strike
    h = label.height
    roll.seek(center / 4)
    assert label.get_y() == pytest.approx(strike + 0.75 * center)
    roll.seek(center)
    assert label.get_bottom()[1] == pytest.approx(strike, abs=1e-6)
    assert label.height == pytest.approx(h / 2, abs=1e-5)
    roll.seek(center + h)
    assert label[0].get_fill_opacity() == 0
    assert roll.bars[0].get_fill_opacity() == 1
    roll.seek(0)
    np.testing.assert_allclose(label.get_all_points(), initial)


def test_roll_clock_solo_and_hidden_beats():
    music = duet()
    keys = PianoKeyboard("C2", "C5")
    roll = PianoRoll(music, keys, labels="fingers", voice_colors=(GOLD, BLUE))
    forward = roll.follow(music.solo(1))
    assert forward.run_time == music.duration
    forward.interpolate(0.25)
    assert roll.beat == pytest.approx(music.beat_at(music.duration / 4))
    assert roll.bars[1].get_fill_color() == BLUE
    assert any(bar.get_fill_opacity() > 0 for bar in roll.bars)
    assert all(bar.get_fill_opacity() == 0 for bar in roll.bars if bar.event.voice == 0)
    hidden = PracticeRound("Listen", hidden_beats=(0,)).guide(music)
    roll.seek(0, timeline=hidden)
    assert roll.bars[0].get_fill_opacity() == roll.bars[1].get_fill_opacity() == 0
    assert roll.labels[0][0].get_fill_opacity() == 0
    back = ScrollPianoRoll(roll, start=6, end=1)
    back.interpolate(1)
    assert roll.beat == pytest.approx(1)
    assert back.run_time == pytest.approx(music.seconds_at(6) - music.seconds_at(1))


def test_live_roll_follows_keyboard_zoom_and_rotation():
    keys = PianoKeyboard("C2", "C6")
    roll = duet().to_piano_roll(keys, labels="fingers", window_beats=3)
    VGroup(keys, roll).scale(0.8).rotate(0.3).shift(RIGHT + UP)
    zoom = ZoomKeyboard(keys, "C4", "C5")
    zoom.begin()
    for alpha in np.linspace(0, 1, 9):
        zoom.interpolate(alpha)
        roll.seek(0)
        tr, tl, *_ = keys.key(60).get_vertices()
        axis = (tr - tl) / np.linalg.norm(tr - tl)
        assert np.dot(roll.bars[0].get_center() - (tr + tl) / 2, axis) == pytest.approx(
            0, abs=1e-7
        )
    zoom.finish()
    roll.seek(0)
    assert roll.bars[1].get_fill_opacity() == 0
    assert roll.bars[0].get_fill_opacity() == 1


def test_practice_roll_and_zoom_cleanup(dry_run):
    music = duet()
    scene = MusicScene()
    keys = PianoKeyboard("C2", "C5")
    roll = music.to_piano_roll(keys, labels="fingers")
    score = music.to_grand_staff(window_beats=4, show_fingers=True)
    scene.add(keys, roll)
    scene.play(DrawScore(score), run_time=0.25)
    scene.perform(
        music,
        keys.animate.set_range("F2", "G4"),
        score=score,
        roll=roll,
        speed=4,
        instrument=None,
    )
    assert roll.beat == pytest.approx(8)
    loop = PracticeLoop(music, rounds=(PracticeRound("Play", click=False),), count_in=0)
    scene.practice(
        loop, roll=roll, score=score, speed=4, show_prompts=False, instrument=None
    )
    scene.play(EraseScore(score), run_time=0.25)
    assert {m for m in scene.get_mobject_family_members() if m.has_points()} == set(
        VGroup(keys, roll).family_members_with_points()
    )


@pytest.mark.parametrize(
    "opts",
    [
        {"window_beats": 0},
        {"height": -1},
        {"note_width": 2},
        {"subdivisions": 0},
        {"voice_colors": (BLUE,)},
        {"labels": "other"},
        {"opacity": 1.2},
    ],
)
def test_roll_rejects_bad_options(opts):
    with pytest.raises(ValueError):
        duet().to_piano_roll(PianoKeyboard(), **opts)
