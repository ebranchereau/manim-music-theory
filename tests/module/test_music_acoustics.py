"""Check that the sound, string, fret wires and plots describe the same note."""

import numpy as np
import pytest

from manim import (
    DROP_D,
    RIGHT,
    AudioWaveform,
    FrequencySpectrum,
    Fretboard,
    GuitarNote,
    HarmonicTone,
    InstrumentTrack,
    MusicEvent,
    MusicScene,
    MusicTimeline,
    VibratingString,
    pitch_frequency,
    render_audio,
    tempconfig,
)
from manim.scene.audio_mixer import SAMPLE_RATE

A = GuitarNote(5, 0)


@pytest.mark.parametrize("number", [1, 2, 3, 5])
def test_one_partial_has_the_expected_pitch_at_any_speed(number):
    phrase = MusicTimeline.from_notes([A], bpm=60)
    tone = HarmonicTone.harmonic(number)
    samples = render_audio(phrase, instrument=tone, speed=2)
    assert len(samples) == SAMPLE_RATE // 2
    assert np.argmax(abs(np.fft.rfft(samples))) * 2 == 110 * number
    spectrum = FrequencySpectrum(max_hz=700).seek(samples, 0.32)
    assert spectrum.peak_hz == pytest.approx(number * 110, abs=1)
    spectrum.seek(samples, 0)
    assert spectrum.peak_hz is None
    assert pitch_frequency(69, reference_hz=432) == 432
    assert pitch_frequency(GuitarNote(6, 0, DROP_D)) == pytest.approx(
        73.41619, abs=0.0001
    )


def test_additive_mix_levels_and_nyquist():
    phrase = MusicTimeline.from_notes([A], bpm=60)
    tone = HarmonicTone([1, -0.5, 0.25], attack=0, release=0)
    samples = render_audio(
        phrase, instrument=None, parts=[InstrumentTrack(phrase, tone)]
    )
    spectrum = abs(np.fft.rfft(samples))
    np.testing.assert_allclose(
        spectrum[[110, 220, 330]] / spectrum[110], [1, 0.5, 0.25], atol=2e-4
    )
    assert not list(HarmonicTone.harmonic(2).partials(127))
    assert not render_audio(
        MusicTimeline.from_notes([127]), instrument=HarmonicTone.harmonic(2)
    ).any()


def test_string_preserves_fixed_points_after_transform_and_seek():
    string = (
        VibratingString(HarmonicTone.harmonic(3), resolution=120)
        .scale(0.7)
        .rotate(0.42)
        .shift(RIGHT)
    )
    assert len(string.nodes) == 2
    string.set_phase(1 / 12)
    crest = string.trace.points.copy()
    for phase in (0.18, 0.39, 0.7):
        string.set_phase(phase)
        for node in [*string.ends, *string.nodes]:
            assert (
                np.min(np.linalg.norm(string.trace.points - node.get_center(), axis=1))
                < 1e-8
            )
    string.set_phase(1 / 12)
    np.testing.assert_allclose(string.trace.points, crest)
    assert len(VibratingString(HarmonicTone((0, 1, 0, 1))).nodes) == 1
    assert len(VibratingString(HarmonicTone((1, 1, 1))).nodes) == 0


def test_string_uses_sounding_onsets_and_tempo_map():
    phrase = MusicTimeline(
        (MusicEvent(A, 0, 1, delay=0.25), MusicEvent(None, 1, 1)),
        bpm=60,
        tempo_changes=((1, 120),),
    )
    string = VibratingString(slowdown=110, amplitude=1)
    play = string.follow(phrase, speed=2)
    assert play.run_time == pytest.approx(0.75)
    for t, height in [(0, 0), (0.1, 0), (0.375, 1), (0.68, 0), (0.375, 1)]:
        play.interpolate(t / play.run_time)
        assert string.trace.height == pytest.approx(height)
    with pytest.raises(ValueError, match="voice"):
        string.follow(MusicTimeline([MusicEvent(A, 0), MusicEvent(60, 0)]))


@pytest.mark.parametrize("uniform", [True, False])
def test_harmonic_node_follows_fret_wire_and_reenters_after_zoom(uniform):
    board = Fretboard(15, uniform_frets=uniform).rotate(0.13)
    nodes = board.harmonic_nodes(5, 2)
    assert nodes.fret_positions == (12,)
    expected = board.wires[12].get_center() - 1.5 * board.string_step()
    np.testing.assert_allclose(nodes[0].get_center(), expected, atol=1e-7)
    board.set_fret_range(1, 8)
    nodes.update(0)
    assert not nodes[0].has_points()
    board.set_fret_range(9, 17)
    nodes.update(0)
    assert nodes[0].has_points()
    third = board.harmonic_nodes(6, 3, fret=2)
    assert third.fret_positions == pytest.approx((9.01955, 21.01955), abs=0.0001)


def test_sample_views_support_custom_rate_and_reverse_playback():
    rate = 8000
    data = np.sin(np.arange(rate) * 2 * np.pi * 440 / rate)
    for widget in (
        AudioWaveform(window=0.03),
        FrequencySpectrum(max_hz=1200, decibels=True),
    ):
        widget.scale(0.7).rotate(0.3)
        motion = widget.follow(data, sample_rate=rate)
        motion.interpolate(0.45)
        frame = widget.trace.points.copy()
        motion.interpolate(0)
        assert not np.allclose(widget.trace.points, frame)
        motion.interpolate(0.45)
        np.testing.assert_allclose(widget.trace.points, frame)
    assert widget.peak_hz == pytest.approx(440, abs=1)


def test_perform_renders_one_mix_for_tab_and_both_analyzers(
    dry_run, tmp_path, monkeypatch
):
    scene = MusicScene()
    phrase = MusicTimeline.from_notes([A] * 4, bpm=120)
    tab = phrase.to_tab(window_beats=2)
    tone = HarmonicTone.harmonic(2)
    string = VibratingString(tone)
    wave = AudioWaveform()
    spectrum = FrequencySpectrum()
    scene.add(string, wave, spectrum, tab)
    sounds = []
    monkeypatch.setattr(scene, "add_sound", sounds.append)
    with tempconfig({"media_dir": str(tmp_path)}):
        scene.perform(
            phrase,
            tab=tab,
            instrument=tone,
            string=string,
            analyzers=(wave, spectrum),
            speed=2,
        )
    assert len(sounds) == 1
    assert scene.time == pytest.approx(1, abs=0.05)
    assert tab._beat == pytest.approx(4)
    assert string.trace.height == pytest.approx(0, abs=1e-8)


@pytest.mark.parametrize(
    "factory",
    [
        lambda: HarmonicTone((0, 0)),
        lambda: HarmonicTone.harmonic(0),
        lambda: HarmonicTone((np.nan,)),
        lambda: AudioWaveform(window=0),
        lambda: FrequencySpectrum(ticks=[1500]),
        lambda: VibratingString(slowdown=0),
        lambda: Fretboard().harmonic_nodes(1, 1),
        lambda: AudioWaveform().seek(np.zeros((3, 2)), 0),
        lambda: FrequencySpectrum(max_hz=501).seek(
            np.zeros(25), 0.01, sample_rate=1000
        ),
    ],
)
def test_invalid_arguments(factory):
    with pytest.raises(ValueError):
        factory()
