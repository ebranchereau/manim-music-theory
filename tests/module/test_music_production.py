"""Lesson timing, view fitting and recorded narration on the music clock."""

import numpy as np
import pytest
from scipy.io import wavfile

from manim import (
    RIGHT,
    AnimatedSubtitles,
    AudioWaveform,
    CaptionCue,
    Dot,
    FadeIn,
    Fretboard,
    GuitarNote,
    HarmonicTone,
    LessonLayout,
    MusicLink,
    MusicScene,
    MusicTimeline,
    Narration,
    Rectangle,
    ScanWaveforms,
    Voiceover,
    config,
    lesson_config,
    tempconfig,
)
from manim.scene.audio_mixer import SAMPLE_RATE


@pytest.fixture
def recording(tmp_path):
    # Three separated bursts, one internal breath, and opposite stereo phases.
    rate = 16000
    pcm = np.zeros(3 * rate, dtype=np.int16)
    for a, b in [(0.1, 0.3), (0.5, 0.7), (1.2, 1.8), (2.3, 2.7)]:
        start, stop = round(a * rate), round(b * rate)
        pcm[start:stop] = 9000 * np.sin(
            np.arange(stop - start) * 2 * np.pi * 200 / rate
        )
    path = tmp_path / "take.wav"
    wavfile.write(path, rate, np.column_stack([pcm, -pcm]))
    return Voiceover(path, gain=-2, duck=-8)


def test_detect_phrases_and_assign_notes(recording):
    script = Narration.from_voiceover(
        recording, ["First", "Second", "Last"], pause=0.1, padding=0.05
    )
    assert script.duration == pytest.approx(3)
    np.testing.assert_allclose(
        [(c.start, c.end) for c in script.captions],
        [(0.05, 0.75), (1.15, 1.85), (2.25, 2.75)],
        atol=0.011,
    )
    assert script.voice == recording
    a, b = GuitarNote(6, 5), GuitarNote(4, 7)
    music = script.to_timeline([a, None, (a, b)], gate=0.75, bpm=125)
    assert music.duration == pytest.approx(script.duration)
    assert music.events[0].note is None
    assert music.events[-1].note is None
    notes = [event for event in music.events if event.note is not None]
    assert [event.note for event in notes] == [a, a, b]
    assert music.seconds_at(notes[0].start) == pytest.approx(script.captions[0].start)
    assert music.seconds_at(notes[-1].start) == pytest.approx(script.captions[-1].start)
    assert music.seconds_at(notes[-1].beats) == pytest.approx(
        (script.captions[-1].end - script.captions[-1].start) * 0.75
    )


def test_pause_errors_and_padding(recording, tmp_path):
    with pytest.raises(ValueError, match="Too few pauses"):
        Narration.from_voiceover(recording, ["a", "b", "c", "d"])
    script = Narration.from_voiceover(recording, ["a", "b", "c"], padding=1)
    assert script.captions[0].start == 0
    assert script.captions[0].end == script.captions[1].start
    assert script.captions[-1].end == pytest.approx(3)
    path = tmp_path / "quiet.wav"
    wavfile.write(path, 48000, np.zeros(4800, dtype=np.int16))
    with pytest.raises(ValueError, match="audible"):
        Narration.from_voiceover(Voiceover(path), "silence")
    with pytest.raises(ValueError, match="beat zero"):
        Narration.from_voiceover(Voiceover(path, beat=1), "offset")


def test_srt_timing_and_cue_length(tmp_path, recording):
    path = tmp_path / "lyrics.srt"
    path.write_text(
        "1\n00:00:00,125 --> 00:00:01,550\nA♭\nmajor\n\n2\n00:00:02,100 --> 00:00:02,800\nC\n",
        encoding="utf-8-sig",
    )
    script = Narration.from_srt(path, voice=recording)
    assert script.duration == pytest.approx(3)
    assert script.captions[0] == CaptionCue(0.125, 1.55, "A♭\nmajor")
    animation = FadeIn(Dot(), run_time=4)
    cue = script.cue(animation, 0, offset=0.125, duration=0.5)
    assert [a.run_time for a in cue.animations] == pytest.approx([0.25, 0.5, 2.25])
    assert animation.run_time == 4
    with pytest.raises(ValueError, match="fit"):
        script.cue(animation, 1, duration=1)


def test_beat_captions_follow_tempo_and_speed():
    music = MusicTimeline.from_notes(
        [45, 57], beats=2, bpm=60, tempo_changes=((2, 120),)
    )
    script = Narration.from_beats(music, [(0, 1, "First"), (2, 4, "Second")], speed=2)
    assert script.duration == pytest.approx(1.5)
    assert script.captions[1] == CaptionCue(1, 1.5, "Second")


def test_subtitles_fade_seek_wrap_and_clear():
    script = Narration(
        (CaptionCue(0, 0.4, "Hello"), CaptionCue(0.6, 1, "A longer caption to wrap"))
    )
    subtitles = AnimatedSubtitles(
        script, position=RIGHT, max_width=2, max_height=0.75, fade_in=0.1, fade_out=0.1
    )
    first, second = subtitles.mobject
    assert second.width <= 2.00001
    assert second.height <= 0.75001
    for t, index in [(0.2, 0), (0.5, None), (0.8, 1), (0.05, 0), (1, None), (0.2, 0)]:
        subtitles.interpolate(t)
        assert subtitles.active == index
        opacity = first[0].get_fill_opacity()
        assert opacity == pytest.approx((0.5 if t == 0.05 else 1) if index == 0 else 0)
        if t == 0.2:
            np.testing.assert_allclose(first.get_center(), RIGHT, atol=1e-8)


@pytest.mark.parametrize("portrait", [True, False])
def test_export_and_layout_restore_project_config(portrait):
    before = (config.frame_width, config.frame_height, config.transparent)
    with tempconfig(lesson_config(portrait=portrait, transparent=True)):
        assert config.transparent
        assert config.format == "mov"
        assert config.pixel_width / config.pixel_height == pytest.approx(
            config.frame_width / config.frame_height
        )
        layout = LessonLayout(margin=0.6, top=0.65, bottom=1)
        assert layout.portrait == portrait
        a, b = Rectangle(width=4, height=2), Rectangle(width=2, height=3)
        views = layout.arrange(a, b, weights=[2, 1])
        assert a.width / a.height == pytest.approx(2)
        assert views.width <= layout.width + 1e-7
        assert views.height <= layout.height + 1e-7
        assert layout.header("Title").get_bottom()[1] > views.get_top()[1]
        assert layout.subtitles()["position"][1] < views.get_bottom()[1]
        if portrait:
            assert a.get_bottom()[1] > b.get_top()[1]
        else:
            assert a.get_right()[0] < b.get_left()[0]
    assert (config.frame_width, config.frame_height, config.transparent) == before


def test_scan_uses_time_instead_of_arc_length():
    waves = [
        AudioWaveform(window=1, length=6, trigger=False, resolution=n)
        for n in (80, 160)
    ]
    data = np.zeros(8000)
    data[:4000] = np.sin(np.arange(4000) * 0.01)
    for wave in waves:
        wave.seek(data, 1, sample_rate=8000)
    scan = ScanWaveforms(*waves)
    for alpha in (0.25, 0.8, 0.5):
        scan.interpolate(alpha)
        for dot in scan.mobject:
            assert dot.get_x() == pytest.approx(6 * alpha - 3, abs=1e-7)


def test_narrate_with_tab_and_voice(dry_run, tmp_path, recording, monkeypatch):
    scene = MusicScene()
    scene.animation_speed = 2
    script = Narration.from_voiceover(recording, ["One", "Two", "Three"])
    phrase = MusicTimeline.from_notes(
        [GuitarNote(6, 5), GuitarNote(4, 7)], beats=2, bpm=60
    )
    board = Fretboard(8)
    tab = phrase.to_tab()
    scene.add(board, tab)
    sounds = []
    captions = []
    monkeypatch.setattr(
        scene, "add_sound", lambda file, **kw: sounds.append((file, kw))
    )
    monkeypatch.setattr(
        scene, "add_subcaption", lambda text, **kw: captions.append((text, kw))
    )
    with tempconfig({"media_dir": str(tmp_path)}):
        scene.narrate(
            script,
            music=phrase,
            board=board,
            tab=tab,
            link=MusicLink(tab),
            instrument=HarmonicTone(),
        )
        assert scene.time == pytest.approx(3, abs=0.04)
        assert len(sounds) == 2
        assert wavfile.read(sounds[0][0])[1].size == 3 * SAMPLE_RATE
        assert sounds[1] == (
            str(recording.path),
            {"gain": -2, "gain_to_background": -8, "time_offset": 0},
        )
        assert [c[0] for c in captions] == ["One", "Two", "Three"]
        assert captions[1][1]["offset"] == script.captions[1].start
        scene.narrate(script, show_subtitles=False, export_subtitles=False)
        assert scene.time == pytest.approx(6, abs=0.04)
        assert len(captions) == 3
        assert len(sounds) == 3


@pytest.mark.parametrize(
    "bad",
    [
        lambda: CaptionCue(1, 1, "phrase"),
        lambda: CaptionCue(0, 1, " "),
        lambda: Narration(()),
        lambda: Narration((CaptionCue(0, 2, "A"), CaptionCue(1, 3, "B"))),
        lambda: Narration((CaptionCue(0, 2, "A"),), duration=1),
        lambda: Narration((CaptionCue(0, 2, "A"),)).to_timeline([]),
        lambda: LessonLayout(width=1, margin=1),
        lambda: LessonLayout().arrange(Dot(), weights=[1, 2]),
        lambda: lesson_config(short_edge=721),
        lambda: ScanWaveforms(),
    ],
)
def test_invalid_production_arguments(bad):
    with pytest.raises(ValueError):
        bad()
