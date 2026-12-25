"""Beat timing, synthesis, MIDI import and native scene synchronization."""

import numpy as np
import pytest
from scipy.io import wavfile

from manim import (
    AudioTrack,
    Chord,
    Dot,
    FadeIn,
    Fretboard,
    GuitarNote,
    Instrument,
    Metronome,
    MusicEvent,
    MusicScene,
    MusicTimeline,
    Scale,
    StagedZoomFretboard,
    TabSystem,
    Voiceover,
    render_audio,
    tempconfig,
)
from manim.music.performance import _FollowMusic
from manim.scene.audio_mixer import SAMPLE_RATE


def test_tempo_map_roundtrip_and_cue():
    music = MusicTimeline.from_notes(
        [60, None, 62, 64], bpm=120, tempo_changes=((1.5, 60), (3, 150))
    )
    assert music.seconds_at(1.5) == pytest.approx(0.75)
    assert music.seconds_at(3) == pytest.approx(2.25)
    assert music.duration == pytest.approx(2.65)
    for beat in np.linspace(-1, 5, 121):
        assert music.beat_at(music.seconds_at(beat)) == pytest.approx(beat)
    fade = FadeIn(Dot(), run_time=0.3)
    cue = music.cue(fade, start=1, beats=1)
    assert cue.run_time == pytest.approx(music.duration)
    assert [a.run_time for a in cue.animations] == pytest.approx([0.5, 0.75, 1.4])
    assert fade.run_time == 0.3
    with pytest.raises(ValueError, match="inside"):
        music.cue(fade, start=3.5)


def test_audio_clock_rounds_absolute_onsets():
    music = MusicTimeline.from_notes([None] * 8, bpm=117, tempo_changes=((3, 81),))
    for speed in (0.7, 1, 1.5):
        expected = [round(music.seconds_at(i) * SAMPLE_RATE / speed) for i in range(8)]
        audio = render_audio(music, instrument=None, click=True, speed=speed)
        assert len(audio) == round(music.duration * SAMPLE_RATE / speed)
        nonzero = np.flatnonzero(audio)
        clicks = nonzero[np.r_[True, np.diff(nonzero) > 1000]]
        np.testing.assert_array_equal(clicks, np.array(expected) + 1)


@pytest.mark.parametrize("instrument", list(Instrument))
def test_instrument_pitch_and_rest(instrument):
    music = MusicTimeline.from_notes([None, 57], bpm=60)
    audio = render_audio(music, instrument=instrument)
    assert audio.dtype == np.int16
    assert not audio[:SAMPLE_RATE].any()
    assert np.abs(audio).max() <= 26500
    tone = audio[SAMPLE_RATE:]
    spectrum = abs(np.fft.rfft(tone * np.hanning(len(tone))))
    assert np.argmax(spectrum) == pytest.approx(220, abs=1)
    np.testing.assert_array_equal(audio, render_audio(music, instrument=instrument))


def test_chord_columns_and_held_tones():
    events = tuple(
        MusicEvent(GuitarNote(s, f), beat, beats=2)
        for beat in (0, 2)
        for s, f in [(5, 3), (4, 2), (3, 0)]
    )
    music = MusicTimeline(events)
    tab = music.to_tab()
    assert tab.onsets == (0, 4, 8)
    assert len(tab.numbers) == 6
    for i, number in enumerate(tab.numbers):
        assert number.get_x() == pytest.approx(tab.position(i // 3)[0])
    with pytest.raises(ValueError, match="once"):
        MusicTimeline((events[0], events[0])).to_tab()
    with pytest.raises(ValueError, match="positions"):
        MusicTimeline.from_notes([60] * 4).to_tab()
    with pytest.raises(ValueError, match="contiguous"):
        MusicTimeline.from_notes([GuitarNote(6, 5)], beats=0.333).to_tab()


def test_cursor_and_finger_follow_variable_tempo_and_zoom():
    scale = Scale("A", "minor_pentatonic", box=1)
    notes = scale.box_notes()[:4]
    music = MusicTimeline.from_notes(notes, bpm=60, tempo_changes=((2, 120),))
    tab = music.to_tab()
    board = Fretboard(6, first_fret=4).set_pattern(scale)
    clock = Metronome()
    zoom = StagedZoomFretboard(board, 1, 12)
    track = _FollowMusic(music, board, tab, clock)
    zoom.begin()
    track.begin()
    for i in (0, 2, 1, 3):
        beat = i + 0.25
        alpha = music.seconds_at(beat) / music.duration
        zoom.interpolate(alpha)
        track.interpolate(alpha)
        np.testing.assert_allclose(
            track.cursor.get_center(), tab.playhead(beat * 2), atol=1e-8
        )
        finger = track.fingers[notes[i]]
        np.testing.assert_allclose(
            finger.get_center(), board.position(notes[i]), atol=1e-8
        )
        assert finger[0].fill_opacity == 1
        assert track.lights[i].fill_opacity > 0.9
        assert track.cursor.z_index > tab.numbers[0].z_index
    zoom.finish()
    track.finish()
    assert all(f[0].fill_opacity == 0 for f in track.fingers.values())


def test_perform_mixes_tracks_and_respects_speed(dry_run, tmp_path, monkeypatch):
    scene = MusicScene()
    scene.animation_speed = 0.5
    scene.bpm = 120
    scene.play_beats(FadeIn(Dot()), beats=1)
    scene.wait_beats(2)
    assert scene.time == pytest.approx(3)
    music = MusicTimeline.from_notes(
        Scale("A", "minor_pentatonic").box_notes()[:4],
        bpm=60,
        tempo_changes=((2, 120),),
    )
    board = Fretboard(first_fret=4, frets=6)
    tab = music.to_tab()
    scene.add(board, tab)
    before = list(scene.mobjects)
    sounds = []
    monkeypatch.setattr(
        scene, "add_sound", lambda file, **kw: sounds.append((file, kw))
    )
    with tempconfig({"media_dir": str(tmp_path)}):
        scene.perform(
            music,
            board=board,
            tab=tab,
            tracks=[AudioTrack("take.wav", gain=-4), Voiceover("talk.wav", beat=3)],
        )
        assert scene.time == pytest.approx(9)
        assert scene.mobjects == before
        rate, data = wavfile.read(sounds[0][0])
        assert rate == SAMPLE_RATE
        assert len(data) == 6 * rate
        assert sounds[1][1]["gain"] == -4
        assert sounds[2][1]["gain_to_background"] == -9
        assert sounds[2][1]["time_offset"] == 5
        scene.perform(Chord("C"), instrument="piano", speed=1)
        assert scene.time == pytest.approx(9.5)
        assert sounds[-1][0] != sounds[0][0]
        np.testing.assert_array_equal(wavfile.read(sounds[0][0])[1], data)


def test_midi_note_pairing_channels_and_tempo(tmp_path):
    mido = pytest.importorskip("mido")
    song = mido.MidiFile(ticks_per_beat=480)
    tempo = song.add_track()
    tempo.append(mido.MetaMessage("set_tempo", tempo=1_000_000))
    tempo.append(mido.MetaMessage("set_tempo", tempo=500_000, time=480))
    notes = song.add_track()
    notes.extend(
        [
            mido.Message("note_on", note=60, velocity=90),
            mido.Message("note_on", note=60, channel=2, velocity=120),
            mido.Message("note_on", note=36, channel=9, velocity=100),
            mido.Message("note_off", note=36, channel=9, time=240),
            mido.Message("note_on", note=60, channel=2, velocity=0, time=240),
            mido.Message("note_off", note=60, time=480),
        ]
    )
    path = tmp_path / "chord.mid"
    song.save(path)
    music = MusicTimeline.from_midi(path)
    assert music.duration == pytest.approx(1.5)
    assert len(music.events) == 2
    assert {e.beats for e in music.events} == {1, 2}
    assert MusicTimeline.from_midi(path, channel=2).events == (
        MusicEvent(60, 0, 1, 120 / 127),
    )
    assert MusicTimeline.from_midi(path, channel=9).duration == 0.5


@pytest.mark.parametrize("bad", [0, -1, np.nan, np.inf])
def test_bad_clocks(bad):
    with pytest.raises(ValueError, match="BPM"):
        MusicTimeline.from_notes([60], bpm=bad)
    with pytest.raises(ValueError, match="Duration"):
        MusicEvent(60, 0, beats=bad)
    with pytest.raises(ValueError, match="Speed"):
        render_audio(MusicTimeline.from_notes([60]), speed=bad)


def test_mismatched_clocks_fail_before_playback(dry_run):
    music = MusicTimeline.from_notes([60] * 4)
    scene = MusicScene()
    with pytest.raises(ValueError, match="onsets"):
        scene.perform(music, tab=TabSystem([4, 4]))
    with pytest.raises(ValueError, match="Metronome"):
        scene.perform(music, metronome=Metronome(3))
    with pytest.raises(ValueError, match="GuitarNote"):
        scene.perform(music, board=Fretboard())
    with pytest.raises(ValueError, match="increasing"):
        MusicTimeline.from_notes([60], tempo_changes=((1, 90), (1, 60)))
    with pytest.raises(ValueError, match="per note"):
        MusicTimeline.from_notes([60], beats=[1, 2])
    assert scene.time == 0


def test_assign_fingerings_without_altering_midi_performance():
    music = MusicTimeline.from_notes([45, 48, 50, 52], bpm=75, tempo_changes=((2, 95),))
    positions = Scale("A", "minor_pentatonic").box_notes()[:4]
    assigned = music.with_fingering(positions)
    assert assigned.duration == music.duration
    assert [n.text for n in assigned.to_tab().numbers] == ["5", "8", "5", "7"]
    np.testing.assert_array_equal(render_audio(music), render_audio(assigned))
    with pytest.raises(ValueError, match="MIDI"):
        music.with_fingering(reversed(positions))
    with pytest.raises(ValueError, match="Too many"):
        music.with_fingering(positions + positions)
