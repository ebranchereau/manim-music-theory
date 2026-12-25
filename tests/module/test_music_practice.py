"""Practice timing, hidden pitches and response turns."""

import numpy as np
import pytest
from scipy.io import wavfile

from manim import (
    BLUE,
    RED,
    UP,
    ClefCreature,
    Fretboard,
    GuitarNote,
    InstrumentTrack,
    Metronome,
    MusicEvent,
    MusicLink,
    MusicScene,
    MusicTimeline,
    PracticeLoop,
    PracticeRound,
    TabQuestion,
    render_audio,
    tempconfig,
)
from manim.music.performance import _FollowMusic


def test_practice_passes_preserve_meter_and_tempo_map():
    music = MusicTimeline.from_notes(
        [60, 62, 64],
        bpm=60,
        beats_per_bar=6,
        beat_unit=8,
        tempo_changes=((1, 120),),
    )
    loop = PracticeLoop(
        music,
        rounds=(PracticeRound("Listen"), PracticeRound("Play", lead=False, repeats=2)),
        speeds=(0.5, 1),
    )
    steps = list(loop.passes())
    assert [s.duration for s in steps] == [6, 4, 4, 4, 3, 2, 2, 2]
    assert [s.start for s in steps] == [0, 6, 10, 14, 18, 21, 23, 25]
    assert steps[0].music.beats_per_bar == 6
    assert steps[0].music.pulse_beats == 0.5
    assert steps[0].count_in
    assert steps[2].repetition == 1
    assert steps[3].repetition == 2
    assert steps[-1].music is music
    assert loop.duration == steps[-1].end == 27
    assert sum(s.duration for s in loop.passes(speed=2)) == 13.5


def test_hidden_chord_keeps_tab_cursor_and_other_markers():
    notes = [GuitarNote(2, 5), GuitarNote(3, 5)]
    music = MusicTimeline(tuple(MusicEvent(n, b, 2) for b in (0, 2) for n in notes))
    guide = PracticeRound("Listen", hidden_beats=(2,)).guide(music)
    assert list(guide._active_notes(2.5)) == []
    assert len(list(music._active_notes(2.5))) == 2
    assert (
        list(PracticeRound("Listen", hidden_beats=None).guide(music)._active_notes(1))
        == []
    )
    tab = music.to_tab()
    board = Fretboard()
    track = _FollowMusic(
        guide, board, tab, None, marker_color=RED, marker_text_color=BLUE
    )
    track.begin()
    track.interpolate(0.75)
    np.testing.assert_allclose(track.cursor.get_center(), tab.playhead(6), atol=1e-8)
    assert all(marker[0].fill_opacity == 0 for marker in track.fingers.values())
    track.interpolate(0.25)
    for marker in track.fingers.values():
        assert marker[0].get_fill_color() == RED
        assert marker[0].fill_opacity > 0
    track.finish()


def test_question_masks_every_tied_chord_digit_and_reveals_again(dry_run):
    music = MusicTimeline(
        (
            MusicEvent(None, 0, 3),
            MusicEvent(GuitarNote(1, 12), 3, 3),
            MusicEvent(GuitarNote(2, 10), 3, 3),
            MusicEvent(GuitarNote(3, 7), 6, 2),
        )
    )
    tab = music.to_tab().scale(0.8).shift(UP)
    before = [n.get_center() for n in tab.numbers]
    original = tab.numbers[-1].get_all_points().copy()
    question = TabQuestion(tab, [3], color=RED).hide()
    assert len(question.numbers) == 4
    assert all(number.music_column == 1 for number in question.numbers)
    scene = MusicScene()
    scene.add(tab)
    for anim in (question.reveal(), question.conceal(), question.reveal()):
        scene.play(anim)
        np.testing.assert_allclose(
            [n.get_center() for n in tab.numbers], before, atol=1e-7
        )
        np.testing.assert_array_equal(tab.numbers[-1].get_all_points(), original)
    for digit in question.numbers:
        assert digit[0].get_fill_color() == tab.ink
    assert tab.numbers[0].music_note == GuitarNote(1, 12)


def test_practice_audio_and_cues_follow_each_pass(dry_run, tmp_path, monkeypatch):
    music = MusicTimeline.from_notes(
        [GuitarNote(3, i) for i in (5, 7, 5, 7)], bpm=60, tempo_changes=((2, 120),)
    )
    loop = PracticeLoop(
        music,
        rounds=(
            PracticeRound("Listen", hidden_beats=(3,)),
            PracticeRound("Play", lead=False, click=False),
            PracticeRound("Check"),
        ),
    )
    tab, board, clock, host = music.to_tab(), Fretboard(8), Metronome(), ClefCreature()
    scene = MusicScene()
    scene.animation_speed = 2
    scene.add(tab, board, clock, host)
    audio, prompts, steps = [], [], []
    monkeypatch.setattr(
        scene,
        "add_sound",
        lambda path: audio.append((scene.time, wavfile.read(path)[1])),
    )
    monkeypatch.setattr(
        scene, "add_subcaption", lambda text, duration: prompts.append((text, duration))
    )

    def cues(step):
        steps.append(step)
        return [step.music.cue(host.blink(), start=1, beats=0.5)]

    backing = InstrumentTrack(MusicTimeline.from_notes([45], beats=4))
    with tempconfig({"media_dir": str(tmp_path)}):
        scene.practice(
            loop,
            cues=cues,
            board=board,
            metronome=clock,
            tab=tab,
            link=MusicLink(tab),
            parts=iter([backing]),
            export_subtitles=True,
            instrument="piano",
            click_volume=0.15,
        )
    assert scene.time == pytest.approx(loop.duration / 2)
    assert [t for t, _ in audio] == pytest.approx([0, 2, 3.5, 5])
    assert prompts == [(s.instruction.label, s.duration) for s in steps]
    np.testing.assert_array_equal(
        audio[0][1],
        render_audio(
            steps[0].music, instrument=None, click=True, speed=2, click_volume=0.15
        ),
    )
    np.testing.assert_array_equal(audio[1][1], audio[3][1])
    np.testing.assert_array_equal(
        audio[2][1], render_audio(music, instrument=None, parts=[backing], speed=2)
    )
    # Manim can regroup the eyes after a blink. All original glyphs should
    # remain in the scene, without leftover prompts, lights or playheads.
    expected = {
        m for obj in (tab, board, clock, host) for m in obj.family_members_with_points()
    }
    assert {m for m in scene.get_mobject_family_members() if m.has_points()} == expected


def test_response_can_be_completely_silent(dry_run, monkeypatch):
    scene = MusicScene()
    loop = PracticeLoop(
        MusicTimeline.from_notes([60], bpm=60),
        rounds=(PracticeRound("Play", lead=False, click=False),),
        count_in=0,
    )
    monkeypatch.setattr(
        scene, "add_sound", lambda *a, **k: pytest.fail("Unexpected response audio")
    )
    scene.practice(loop, show_prompts=False)
    assert scene.time == pytest.approx(1)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"rounds": ()},
        {"speeds": ()},
        {"speeds": (1, 0)},
        {"count_in": -1},
        {"rounds": (PracticeRound("Listen", hidden_beats=(1,)),)},
    ],
)
def test_bad_practice_parameters(kwargs):
    with pytest.raises(ValueError):
        PracticeLoop(MusicTimeline.from_notes([60, None]), **kwargs)


def test_question_rejects_rest_and_empty_selection():
    tab = MusicTimeline.from_notes([GuitarNote(2, 5), None], beats=2).to_tab()
    for beats in ((), (2,), (1.5,)):
        with pytest.raises(ValueError):
            TabQuestion(tab, beats)


def test_reveal_follows_a_new_tab_layout():
    tab = MusicTimeline.from_notes([GuitarNote(1, 5)] * 4).to_tab()
    reference = tab.copy().scale(0.7).rotate(0.22).shift(UP)
    question = TabQuestion(tab, (1, 3)).hide()
    tab.scale(0.7).rotate(0.22).shift(UP)
    centers = [n.get_center() for n in reference.numbers]
    reveal = question.reveal()
    reveal.begin()
    reveal.finish()
    np.testing.assert_allclose(
        [n.get_center() for n in tab.numbers], centers, atol=1e-8
    )


def test_scrolling_question_is_registered_to_the_window(dry_run):
    music = MusicTimeline.from_notes([GuitarNote(2, 12)] * 8, bpm=120)
    tab = music.to_tab(window_beats=3, length=9)
    q = TabQuestion(tab, (6,)).hide()
    number, symbol = q.numbers[0], q.symbols[0]
    assert number.music_visibility == 0
    assert symbol.music_visibility == 0
    tab.scale(0.78).rotate(0.15).shift(UP)
    tab.seek(6)
    assert number.music_visibility == 0
    assert symbol.music_visibility == 1
    assert symbol.width > 0
    np.testing.assert_allclose(number.get_center(), symbol.get_center(), atol=0.02)
    scene = MusicScene()
    tab.seek(0)
    scene.add(tab)
    scene.perform(
        music, music.cue(q.reveal(), start=6, beats=1), tab=tab, instrument=None
    )
    for beat in (0, 6, 3, 6):
        tab.seek(beat)
        assert symbol.music_visibility == 0
        assert number.music_visibility == int(beat == 6)
    scene.play(q.conceal())
    assert symbol.music_visibility == 1
    assert number.music_visibility == 0
    with pytest.raises(ValueError, match="Reuse"):
        TabQuestion(tab, (6,))
