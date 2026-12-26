"""Electric hardware, shared fretting, automatic voice and diagram handoff."""

import numpy as np
import pytest

from manim import (
    AcousticGuitar,
    ChordDiagram,
    ChordProgression,
    ElectricGuitar,
    ElectricTone,
    Fretboard,
    GuitarNote,
    MusicScene,
    MusicTimeline,
    PitchCurve,
    render_audio,
)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"body": "round"},
        {"headstock": "other"},
        {"frets": 25},
        {"thickness": 0},
        {"pickups": ""},
        {"pickups": "XYZ"},
        {"pickups": "HH", "selector": 2},
        {"knobs": 4},
        {"inlays": "rings"},
        {"bridge_angle": 1.0},
        {"drive": -1},
        {"sustain": 0},
        {"volume": -1},
        {"tone": 30000},
    ],
)
def test_bad_options(kwargs):
    with pytest.raises(ValueError):
        ElectricGuitar(**kwargs)


def test_tone_responds_to_magnetic_pickup_and_pitch_curve():
    tone = ElectricTone(position=0.06)
    phrase = MusicTimeline.from_notes([GuitarNote(6, 0), None], bpm=120)
    samples = render_audio(phrase, instrument=tone)
    assert np.array_equal(samples, render_audio(phrase, instrument=tone))
    assert np.any(samples)
    assert not np.array_equal(
        samples, render_audio(phrase, instrument=ElectricTone(position=0.2))
    )
    assert not np.array_equal(
        samples,
        render_audio(phrase, instrument=ElectricTone(position=0.06, humbucker=True)),
    )
    assert not np.any(render_audio(phrase, instrument=ElectricTone(volume=0)))
    bend = MusicTimeline.from_notes(
        [GuitarNote(6, 0), None], bpm=120, cents=[PitchCurve(((0, 0), (1, 100))), 0]
    )
    assert not np.array_equal(samples, render_audio(bend, instrument=tone))


@pytest.fixture
def graphics():
    from manim.music._acoustic.render import _context

    try:
        _context()
    except Exception as error:
        pytest.skip(f"Offscreen OpenGL not available: {error}")


def test_shared_player_and_pickup_selection(graphics):
    config = {"resolution": (480, 270), "player": True, "chord": "Bm"}
    acoustic = AcousticGuitar(**config)
    bridge = ElectricGuitar(**config, pickups="HSS", selector=0, tremolo=True)
    neck = ElectricGuitar(**config, pickups="HSS", selector=2)
    assert bridge.instrument.humbucker
    assert not neck.instrument.humbucker
    assert bridge.instrument.position < neck.instrument.position
    assert not np.array_equal(bridge.get_pixel_array(), acoustic.get_pixel_array())
    assert bridge._grip == acoustic._grip
    music = ChordProgression(["Bm", "Am", "C"]).to_guitar_timeline()
    moves = [g.follow(music) for g in (acoustic, bridge)]
    for move in moves:
        move.begin()
    for t in [0.26, 0.31, 0.4, 0.61, 0.8, 1]:
        for move in moves:
            move.interpolate(t)
        assert bridge._grip == acoustic._grip
    for move in moves:
        move.finish()


def test_single_cut_high_frets_and_frame_margins(graphics):
    guitar = ElectricGuitar(
        body="single",
        headstock="split",
        frets=24,
        inlays="blocks",
        knobs=0,
        pickguard=None,
        pickups="S",
        resolution=(480, 270),
    )
    board = Fretboard(first_fret=17, frets=8, uniform_frets=True)
    turn = guitar.to_fretboard(board, dissolve=0.2)
    turn.begin()
    for t in np.linspace(0, 0.8, 25):
        turn.interpolate(t)
        y, x = np.where(guitar.get_pixel_array()[:, :, 3] > 24)
        assert x.min() > 4
        assert x.max() < 475
        assert y.min() > 4
        assert y.max() < 265
    turn.finish()


def test_scene_selects_electric_with_silent_override(graphics, monkeypatch):
    from manim.music import performance

    chart = ChordDiagram("C")
    guitar = ElectricGuitar(
        player=True, chord=chart, resolution=(210, 210), hand_view=True
    )
    scene = MusicScene()
    calls = []

    def record(music, *, instrument, **kwargs):
        calls.append(instrument)
        return np.zeros(48, dtype=np.int16)

    monkeypatch.setattr(performance, "render_audio", record)
    monkeypatch.setattr(performance, "_audio_path", lambda data: "example.wav")
    monkeypatch.setattr(scene, "add_sound", lambda path: None)
    monkeypatch.setattr(scene, "play", lambda *a, **kw: None)
    scene.perform(chart, guitar=guitar)
    scene.perform(chart, guitar=guitar, instrument=None)
    scene.perform(chart, guitar=guitar, instrument="piano")
    assert calls == [guitar.instrument, "piano"]
