"""Ear questions, isolated pitch and attack feedback, and playback in Manim."""

from dataclasses import replace

import numpy as np
import pytest
from scipy.io import wavfile

from manim import (
    RED,
    AnswerChoices,
    AudioWaveform,
    Chord,
    EarQuestion,
    Fretboard,
    GuitarNote,
    Interval,
    MusicEvent,
    MusicLink,
    MusicScene,
    MusicTimeline,
    PianoKeyboard,
    PitchCurve,
    PracticeLoop,
    PracticeTake,
    TakePlot,
    render_audio,
    tempconfig,
)
from manim.scene.audio_mixer import SAMPLE_RATE


def test_interval_and_chord_prompts_share_theory_objects():
    q = EarQuestion.interval("C4", Interval("m3"), descending=True, beats=2, bpm=120)
    assert q.answer == "Minor third"
    assert [e.midi for e in q.music.events] == [60, 57]
    assert q.music.duration == 2
    assert q.shuffled(4) == q.shuffled(4)
    assert set(q.shuffled(4).choices) == set(q.choices)
    harmonic = EarQuestion.interval(GuitarNote(3, 5), "P5", together=True)
    assert [e.start for e in harmonic.music.events] == [0, 0]
    chord = Chord("A", "minor").invert()
    arpeggio = EarQuestion.chord(chord, octave=3, arpeggiate=True, beats=3)
    assert arpeggio.answer == chord.symbol
    assert tuple(e.midi for e in arpeggio.music.events) == chord.midi_notes(3)
    assert [e.start for e in arpeggio.music.events] == [0, 1, 2]
    with pytest.raises(ValueError, match="different"):
        EarQuestion.interval("C4", "A4", options=["A4", "d5"])
    with pytest.raises(ValueError, match="including"):
        EarQuestion.chord("Am", options=["A", "C"])


def test_quiz_conceals_guides_then_reveals_its_answer(dry_run):
    question = EarQuestion.chord("Am", octave=3, beats=2, bpm=120)
    loop = question.loop(listens=2, attempts=2, speeds=(1, 2))
    steps = list(loop.passes())
    assert len(steps) == 10
    assert not list(steps[0].guide._active_notes(0.5))
    assert not steps[2].instruction.lead
    assert len(list(steps[4].guide._active_notes(0.5))) == 3
    keys = PianoKeyboard("F3", "E4")
    choices = AnswerChoices(question, accent=RED, vertical=True)
    scene = MusicScene()
    scene.add(choices, keys)
    scene.practice(
        loop,
        cues=choices.cues,
        link=MusicLink(keys),
        instrument=None,
        show_prompts=False,
    )
    assert scene.time == pytest.approx(loop.duration)
    i = question.choices.index(question.answer)
    assert choices[i][1].get_stroke_color() == RED
    scene.play(choices.conceal())
    assert choices[i][1].get_stroke_color() != RED


@pytest.mark.parametrize("instrument", ["piano", "guitar", "synth"])
def test_pitch_and_time_are_independent(instrument):
    music = MusicTimeline.from_notes([57, 60, 62, 64], bpm=72)
    notes = list(music.events)
    notes[1] = replace(notes[1], delay=0.14)
    notes[2] = replace(notes[2], cents=38)
    notes[3] = replace(notes[3], cents=-50)
    samples = render_audio(replace(music, events=tuple(notes)), instrument=instrument)
    take = PracticeTake.from_audio(music, samples)
    np.testing.assert_array_equal(take.samples, samples)
    assert take.accuracy == 0.25
    a, b, c, d = take.results
    assert a.passed
    assert b.timing_ms == pytest.approx(116.67, abs=7)
    assert b.in_tune
    assert not b.on_time
    assert c.on_time
    assert not c.in_tune
    assert c.cents == pytest.approx(38, abs=3)
    assert d.cents == pytest.approx(-50, abs=3)
    loose = PracticeTake.from_audio(
        music, samples, pitch_tolerance=60, timing_tolerance_ms=140
    )
    assert loose.accuracy == 1


def test_file_offset_and_tempo_map_from_practice_pass(tmp_path):
    music = MusicTimeline.from_notes(
        [57, None, 60, 62], bpm=60, tempo_changes=((2, 120),)
    )
    step = list(PracticeLoop(music, speeds=(2,)).passes())[2]
    samples = render_audio(music, speed=step.speed, instrument="piano")
    raw = np.r_[
        np.zeros(round((step.start + 0.1) * SAMPLE_RATE), dtype=np.int16), samples
    ]
    path = tmp_path / "take.wav"
    wavfile.write(path, SAMPLE_RATE, np.column_stack([raw, raw]))
    take = PracticeTake.from_pass(step, path, whole_loop=True, offset=0.1)
    assert take.accuracy == 1
    assert take.duration == pytest.approx(1.5)
    assert [r.expected for r in take.results] == [0, 1, 1.25]
    assert len(take.samples) == len(samples)


def test_missing_notes_no_pitch_and_short_clips():
    music = MusicTimeline.from_notes([57, 60, 62, 64])
    samples = render_audio(MusicTimeline.from_notes([57, None, 67, 64]))
    result = PracticeTake.from_audio(music, samples).results
    assert result[1].onset is None
    assert result[1].cents is None
    assert result[2].on_time
    assert result[2].cents is None
    silent = PracticeTake.from_audio(music, np.zeros(3000))
    assert not any(r.passed for r in silent.results)
    assert all(r.timing_ms is None for r in silent.results)
    assert len(silent.samples) == round(music.duration * SAMPLE_RATE)


def test_resampled_early_note_and_pitch_curve():
    curve = PitchCurve(((0, 0), (1, 40)))
    music = MusicTimeline.from_notes([57, 60], bpm=60, cents=(curve, 0))
    played = MusicTimeline(
        (MusicEvent(57, 0, 0.8, cents=curve), MusicEvent(60, 0.9, 1.1)), bpm=60
    )
    take = PracticeTake.from_audio(
        music, render_audio(played, instrument="synth")[::2], sample_rate=24000
    )
    assert take.results[0].in_tune
    assert take.results[1].timing_ms == pytest.approx(-100, abs=7)


def test_replay_uses_actual_samples_and_score_clock(dry_run, monkeypatch, tmp_path):
    notes = [GuitarNote(3, 5), GuitarNote(3, 7), GuitarNote(2, 5), GuitarNote(2, 8)]
    music = MusicTimeline.from_notes(notes, bpm=60)
    raw = render_audio(music, speed=2)
    take = PracticeTake.from_audio(music, raw, speed=2)
    plot = TakePlot(take).scale(0.7)
    animation = plot.follow()
    animation.begin()
    for t in (0.85, 0.2, 0.6, 0):
        animation.interpolate(t)
        assert [m[0].get_fill_opacity() > 0 for m in plot.marks] == [
            r.expected + 0.1 < t * take.duration for r in take.results
        ]
    animation.finish()
    scene = MusicScene()
    scene.animation_speed = 0.5
    board = Fretboard(8)
    tab = music.to_tab()
    wave = AudioWaveform()
    scene.add(board, tab, wave, plot.axes)
    clips = []
    monkeypatch.setattr(
        scene,
        "add_sound",
        lambda path, gain: clips.append((wavfile.read(path)[1], gain)),
    )
    with tempconfig({"media_dir": str(tmp_path)}):
        scene.review_take(
            take, plot=plot, tab=tab, board=board, analyzers=[wave], gain=-4
        )
    assert scene.time == pytest.approx(2)
    assert len(clips) == 1
    np.testing.assert_array_equal(clips[0][0], raw)
    assert clips[0][1] == -4
    assert all(m[0].get_fill_opacity() == 1 for m in plot.marks)


@pytest.mark.parametrize(
    "settings",
    [
        {"speed": 0},
        {"offset": -1},
        {"timing_tolerance_ms": -2},
        {"window": 0},
        {"rise": 1.1},
        {"measurements": 0},
    ],
)
def test_bad_take_parameters(settings):
    with pytest.raises(ValueError):
        PracticeTake.from_audio(
            MusicTimeline.from_notes([60]), np.zeros(200), **settings
        )


def test_take_rejects_polyphony():
    with pytest.raises(ValueError, match="non-overlapping"):
        PracticeTake.from_audio(EarQuestion.chord("Am").music, np.zeros(200))
