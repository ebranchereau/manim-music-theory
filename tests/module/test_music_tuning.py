"""Pitch automation and listening displays share the existing Manim music clock."""

import numpy as np
import pytest

from manim import (
    RIGHT,
    BeatEnvelope,
    FrequencySpectrum,
    GuitarNote,
    HarmonicTone,
    Instrument,
    InstrumentTrack,
    MusicEvent,
    MusicLink,
    MusicScene,
    MusicTimeline,
    PhaseDial,
    PianoKeyboard,
    PitchCurve,
    PitchMeter,
    Temperament,
    VibratingString,
    beat_frequency,
    cents_between,
    pitch_frequency,
    render_audio,
    tempconfig,
)
from manim.scene.audio_mixer import SAMPLE_RATE

A = GuitarNote(6, 5)
CS = GuitarNote(5, 4)
SHARP = cents_between(110, 112)


def test_tuning_across_octaves_and_enharmonic_names():
    just = Temperament.just("A")
    assert just.offset("D♭") == pytest.approx(-13.686286, abs=1e-5)
    assert just.offset("C♯") == just.offset(CS)
    assert pitch_frequency(CS, temperament=just) == pytest.approx(137.5)
    assert pitch_frequency(37, temperament=just) == pytest.approx(68.75)
    assert pitch_frequency(52, temperament=just) == pytest.approx(165)
    assert pitch_frequency(
        49, temperament=Temperament.pythagorean("A")
    ) == pytest.approx(110 * 81 / 64)
    assert pitch_frequency(69, reference_hz=432, cents=-1200) == 216
    assert pitch_frequency(A, cents=SHARP) == pytest.approx(112)
    assert beat_frequency(110, 137.5, partials=(5, 4)) == 0
    assert beat_frequency(112, 110) == 2


def test_retuning_preserves_fingering_rest_and_curve():
    curve = PitchCurve(((0, 0), (0.25, 30), (1, 0)))
    music = MusicTimeline.from_notes(
        [A, None, CS], fingers=(2, None, 1), cents=curve, tempo_changes=((1, 110),)
    )
    tuned = music.retune(Temperament.just("A"))
    assert tuned.duration == music.duration
    assert tuned.events[1].cents == 0
    assert tuned.events[2].note == CS
    assert tuned.events[2].finger == 1
    assert tuned.events[2].cents.at(0.25) == pytest.approx(16.313714, abs=1e-5)
    assert music.events[2].cents == curve


def test_integrated_pitch_matches_audio_and_string_after_tempo_change():
    curve = PitchCurve(((0, 1200), (0.5, 1200), (1, 0)))
    phrase = MusicTimeline(
        (MusicEvent(A, 0, 3, delay=0.25, cents=curve),),
        bpm=60,
        tempo_changes=((1, 120),),
    )
    duration = 0.875
    tone = HarmonicTone(attack=0, release=0)
    audio = render_audio(phrase, instrument=tone, speed=2)
    assert not audio[: SAMPLE_RATE // 8].any()
    # Half a note at 220 Hz followed by an exponential descent to 110 Hz.
    assert curve.cycles(110, duration, duration) == pytest.approx(
        duration / 2 * (220 + 110 / np.log(2))
    )
    string = VibratingString(tone, slowdown=110, amplitude=1)
    animation = string.follow(phrase, speed=2)
    for t in (0.2, 0.65, 0.45):
        cycles = curve.cycles(110, t, duration)
        idx = round((t + 0.125) * SAMPLE_RATE)
        assert audio[idx] == pytest.approx(
            26500 * tone.volume * np.sin(2 * np.pi * cycles), abs=1
        )
        animation.interpolate(t + 0.125)
        assert string.trace.height == pytest.approx(
            abs(np.sin(2 * np.pi * cycles / 110))
        )


@pytest.mark.parametrize("voice", [*Instrument, HarmonicTone()])
def test_tuner_hears_built_in_voices_and_clears_on_silence(voice):
    meter = PitchMeter(A, show_labels=False).rotate(0.31).scale(0.8).shift(RIGHT)
    phrase = MusicTimeline.from_notes([A], beats=1, bpm=60, cents=[SHARP])
    samples = render_audio(phrase, instrument=voice)
    meter.seek(samples, 0.45)
    assert meter.frequency_hz == pytest.approx(112, abs=0.08)
    assert meter.cents == pytest.approx(SHARP, abs=1.3)
    meter.set_frequency(110)
    np.testing.assert_allclose(
        meter.pointer.get_center(), meter.axis.get_center(), atol=1e-8
    )
    meter.seek(samples, 0)
    assert meter.frequency_hz is None
    assert meter.pointer.get_fill_opacity() == 0


def test_tuner_rejects_an_isolated_octave_above_the_target():
    samples = render_audio(
        MusicTimeline.from_notes([A]), instrument=HarmonicTone.harmonic(2)
    )
    assert PitchMeter(A).seek(samples, 0.5).frequency_hz is None


def test_backing_part_and_visible_spectrum_use_the_same_tuning():
    voice = MusicTimeline.from_notes([CS], bpm=60, beats=2)
    samples = render_audio(
        MusicTimeline.from_notes([A], bpm=60, beats=2),
        instrument=HarmonicTone(),
        parts=[InstrumentTrack(voice, HarmonicTone.harmonic(4))],
        temperament=Temperament.just("A"),
    )
    plot = FrequencySpectrum(
        min_hz=540, max_hz=560, window=1, ticks=(540, 550, 560)
    ).seek(samples, 1.3)
    assert plot.peak_hz == pytest.approx(550, abs=0.1)
    assert np.argmax(abs(np.fft.rfft(samples))) == 220


def test_envelope_and_phase_follow_beating_reversibly():
    music = MusicTimeline((MusicEvent(A, 0), MusicEvent(A, 0, cents=SHARP)), bpm=60)
    data = render_audio(music, instrument=HarmonicTone(volume=0.4))
    dial = PhaseDial().scale(0.7).rotate(0.42).shift(RIGHT)
    envelope = BeatEnvelope(
        window=4 / 110, history=0.5, mirror=False, grid_seconds=None
    )
    phase = dial.follow(music)
    level = envelope.follow(data)
    for t in (0.25, 0.5, 0.25):
        phase.interpolate(t)
        level.interpolate(t + 2 / 110)
        assert dial.cycles == pytest.approx(2 * t)
        if t == 0.5:
            assert envelope.level > 0.6
            expected = dial.fixed.get_center()
        else:
            assert envelope.level < 0.06
            expected = 2 * dial.ring.get_center() - dial.fixed.get_center()
        np.testing.assert_allclose(dial.moving.get_center(), expected, atol=1e-7)


def test_phase_curve_with_delay_and_speed():
    curve = PitchCurve(((0, SHARP), (1, 0)))
    music = MusicTimeline(
        (MusicEvent(A, 0, 3, delay=1), MusicEvent(A, 0, 3, delay=1, cents=curve)),
        bpm=60,
    )
    dial = PhaseDial()
    motion = dial.follow(music, speed=2)
    motion.interpolate(0.25)
    assert dial.cycles == 0
    motion.interpolate(2 / 3)
    assert dial.cycles == pytest.approx(curve.cycles(110, 0.5, 1) - 55)


def test_perform_retunes_a_linked_dyad_once(dry_run, tmp_path, monkeypatch):
    scene = MusicScene()
    phrase = MusicTimeline((MusicEvent(A, 0, 4), MusicEvent(CS, 0, 4)), bpm=120)
    keys = PianoKeyboard("E2", "E3")
    tab = phrase.to_tab()
    dial = PhaseDial(partials=(5, 4))
    envelope = BeatEnvelope()
    scene.add(keys, tab, dial, envelope)
    sounds = []
    monkeypatch.setattr(scene, "add_sound", sounds.append)
    with tempconfig({"media_dir": str(tmp_path)}):
        scene.perform(
            phrase,
            tab=tab,
            link=MusicLink(keys),
            instrument=HarmonicTone((1, 0, 0, 1, 1)),
            phase_dial=dial,
            analyzers=(envelope,),
            temperament=Temperament.just("A"),
            speed=2,
        )
    assert scene.time == pytest.approx(1, abs=0.05)
    assert len(sounds) == 1
    assert dial.cycles == pytest.approx(0, abs=1e-8)
    assert phrase.events[1].cents == 0


@pytest.mark.parametrize(
    "invalid",
    [
        lambda: Temperament("A", (1,) * 12),
        lambda: PitchCurve(((0, 0), (0, 1), (1, 2))),
        lambda: PitchCurve(((0, 0), (1, float("nan")))),
        lambda: MusicTimeline.from_notes([A], cents=(0, 1)),
        lambda: MusicEvent(None, 0, cents=1),
        lambda: PitchMeter(A, divisions=3),
        lambda: PitchMeter(A, window=0.01).seek(np.zeros(100), 0.5),
        lambda: BeatEnvelope(grid_seconds=0),
        lambda: PhaseDial(partials=(0, 2)),
        lambda: PhaseDial().follow(MusicTimeline.from_notes([A])),
        lambda: FrequencySpectrum(min_hz=550, max_hz=550),
        lambda: FrequencySpectrum(min_hz=550, ticks=(300,)),
    ],
)
def test_bad_arguments(invalid):
    with pytest.raises(ValueError):
        invalid()


def test_pitch_curve_sample_handles_flat_segments_and_unordered_times():
    curve = PitchCurve.sample(lambda x: 100 * min(1, x * 4), resolution=80)
    times = np.array([0.75, 0.125, 0.5, 0, 1.0, 0.25])
    values = curve.cycles(110, times, 1)
    assert values[3] == 0
    assert values[0] - values[-1] == pytest.approx(0.5 * 110 * 2 ** (1 / 12))
    assert np.all(np.diff(values[np.argsort(times)]) > 0)
    with pytest.raises(ValueError, match="segments"):
        PitchCurve.sample(lambda t: t, resolution=0)
