"""Model coordinates, action timing and the 3D-to-vector transition."""

import numpy as np
import pytest

from manim import (
    RIGHT,
    UP,
    AcousticGuitar,
    Fretboard,
    GuitarNote,
    MusicEvent,
    MusicTimeline,
    Scene,
)
from manim.music._acoustic.model import pitch, string_y, wire
from manim.music.acoustic import _angle, _strokes


@pytest.mark.parametrize(("first", "count"), [(1, 6), (6, 9), (12, 9)])
def test_neck_and_diagram_share_spacing(first, count):
    board = Fretboard(frets=count, first_fret=first)
    left, right = wire(first - 1), wire(board.last_fret)
    for f in range(first - 1, board.last_fret + 1):
        assert (left - wire(f)) / (left - right) == pytest.approx(board._fraction(f))
        for s in range(1, 7):
            assert string_y(s, wire(f)) / pitch(wire(f)) == pytest.approx(s - 3.5)


def test_timed_contacts():
    music = MusicTimeline(
        tuple(MusicEvent(GuitarNote(s, 0), b) for b in range(2) for s in range(1, 7)),
        tempo_changes=((1, 130),),
    ).strum(("down", "up"), spread=0.25)
    curve = _strokes(music, 0.07)
    for event in music.events:
        assert curve(event.attack) == pytest.approx(_angle(event.note.string))
    assert curve(0.35) < curve(0.25)
    assert curve(1.35) > curve(1.25)
    with pytest.raises(ValueError, match="strum"):
        _strokes(MusicTimeline.from_notes([60]), 0)


@pytest.mark.parametrize(
    "arguments",
    [
        {"light": (0, 0, 0)},
        {"frets": 21},
        {"samples": 3},
        {"depth": 0},
        {"span": -1},
        {"resolution": (0, 60)},
    ],
)
def test_bad_arguments_need_no_context(arguments):
    with pytest.raises(ValueError):
        AcousticGuitar(**arguments)


@pytest.fixture
def graphics():
    from manim.music._acoustic.render import _context

    try:
        _context()
    except Exception as error:
        pytest.skip(f"Offscreen OpenGL not available: {error}")


@pytest.mark.parametrize("uniform", [True, False])
def test_transition_and_reuse(graphics, uniform):
    guitar = AcousticGuitar(resolution=(640, 360), samples=2)
    original = guitar.get_pixel_array().copy()
    assert original[:, :, 3].min() == 0
    assert original[:, :, 3].max() == 255
    board = Fretboard(first_fret=5, frets=8, uniform_frets=uniform, spacing=0.48).shift(
        0.54 * RIGHT + 0.65 * UP
    )
    scene = Scene()
    scene.add(guitar)
    transition = guitar.to_fretboard(board, dissolve=0.2, clockwise=True)
    transition._setup_scene(scene)
    transition.begin()
    transition.interpolate(0.8)
    image = guitar.get_pixel_array()
    # Check every interior fret against the projected pixel at a point
    # halfway between strings, away from position dots.
    y = board.strings[0].get_y() - 0.5 * board.string_step()[1]
    row = round(360 * (0.5 - y / guitar.height))
    for fret in board.wires[1:-1]:
        col = round(640 * (0.5 + fret.get_x() / guitar.width))
        assert image[row, col - 2 : col + 3, 0].max() > image[row, col + 6, 0] + 20
    transition.finish()
    transition.clean_up_from_scene(scene)
    assert board in scene.mobjects
    assert guitar not in scene.mobjects
    assert np.array_equal(guitar.get_pixel_array(), original)
    board.set_fret_range(1, 6)
    assert board.last_fret == 6


def test_playing_pose_and_camera(graphics):
    guitar = AcousticGuitar(player=True, resolution=(320, 180))
    music = MusicTimeline(
        tuple(MusicEvent(GuitarNote(s, 0), 0) for s in [1, 2, 3, 6])
    ).strum()
    animation = guitar.follow(music, camera={"yaw": 0.3})
    animation.begin()
    first = guitar.get_pixel_array().copy()
    animation.interpolate(0.15)
    assert guitar._pose[0] == pytest.approx(_angle(1))
    assert not np.array_equal(guitar.get_pixel_array(), first)
    animation.finish()
    assert guitar._view.yaw == pytest.approx(0.3)
    orbit = guitar.orbit(span=117)
    orbit.begin()
    orbit.finish()
    assert guitar._view.span == pytest.approx(117)
    assert guitar._view.yaw == pytest.approx(0.3)


@pytest.mark.parametrize("player", [True, False])
def test_guitar_and_neck_stay_inside_frame(graphics, player):
    guitar = AcousticGuitar(player=player, resolution=(320, 180), samples=2)
    board = Fretboard(frets=6, spacing=0.62, fret_aspect=2.4, numbers_below=True).shift(
        -0.64 * UP
    )
    transition = guitar.to_fretboard(board)
    transition.begin()
    for alpha in np.linspace(0, 0.79, 40):
        transition.interpolate(alpha)
        visible = guitar.get_pixel_array()[:, :, 3] > 24
        assert visible.any()
        assert not visible[:, :10].any()
        assert not visible[:, -10:].any()
        assert not visible[:5, :].any()
        assert not visible[-5:, :].any()
    transition.finish()


def _track(music, **kwargs):
    from manim.music._acoustic.grip import GripTrack

    settings = {
        "capo": 0,
        "frets": 20,
        "offset": 0.45,
        "radius": 0.47,
        "transition": 0.5,
        "stagger": 0.12,
        "lift": 1.5,
    }
    return GripTrack(music, **{**settings, **kwargs})


@pytest.mark.parametrize(
    "name", ["C", "Em", "G", "D", "A", "Am", "F", "Bm", "Dm7", "Dmaj7"]
)
def test_contacts_match_chart(name):
    from manim import ChordDiagram

    chart = ChordDiagram(name)
    music = chart.to_timeline(direction="down")
    pose = _track(music).at(0)
    active = set()
    for e in music.events:
        s, f = e.note.string, e.note.fret
        if not f:
            continue
        active.add(e.finger)
        pad = pose.pads[e.finger]
        assert wire(f) < pad.x < wire(f - 1)
        assert pad.heel <= string_y(s, pad.x) <= pad.y
    assert {i for i, pad in enumerate(pose.pads) if pad.pressure} == active


def test_common_notes_and_barre_land_on_time():
    from manim import ChordProgression

    row = ChordProgression(
        ["C", "Am", "Bm"], beats=[2, 2, 3], tempo_changes=((1.3, 112),)
    )
    music = row.to_guitar_timeline()
    assert music.duration == pytest.approx(row.timeline.duration)
    assert music.picking == ("down", "up") * 3
    track = _track(music)
    assert track.at(0) == track.at(1.5)
    before, mid, after = map(track.at, (1.5, 1.75, 2))
    for i in [1, 2]:
        assert before.pads[i] == mid.pads[i]
        assert mid.pads[i] == after.pads[i]
    assert mid.pads[3].z > after.pads[3].z + 1
    assert track.at(4).pads[1].y > track.at(4).pads[1].heel
    assert track.at(1.75) == mid


def test_custom_shape_capo_and_timeline_fallback():
    from manim import ChordDiagram, ChordProgression

    chart = ChordDiagram("F#m", positions="022000", capo=2, fingers="012000")
    music = ChordProgression(["F#m"]).to_guitar_timeline(
        diagrams=[chart], directions="up"
    )
    pose = _track(music, capo=2).at(0)
    assert wire(4) < pose.pads[1].x < wire(3)
    assert pose.pads[1].y == string_y(5, pose.pads[1].x)
    assert not pose.pads[3].pressure
    fallback = MusicTimeline(
        tuple(
            MusicEvent(GuitarNote(s, 2 if s in (4, 5) else 0), 0) for s in range(1, 7)
        )
    ).strum()
    assert _track(fallback).at(0) == _track(ChordDiagram("Em").to_timeline()).at(0)


def test_invalid_grip_data():
    from manim import ChordProgression

    with pytest.raises(ValueError, match="different frets"):
        _track(
            MusicTimeline(
                (
                    MusicEvent(GuitarNote(3, 2), 0, finger=1),
                    MusicEvent(GuitarNote(1, 1), 0, finger=1),
                )
            )
        )
    with pytest.raises(ValueError, match="barre"):
        _track(
            MusicTimeline(
                (
                    MusicEvent(GuitarNote(3, 1), 0, finger=1),
                    MusicEvent(GuitarNote(2, 0), 0),
                    MusicEvent(GuitarNote(1, 1), 0, finger=1),
                )
            )
        )
    with pytest.raises(ValueError, match="last fret"):
        _track(MusicTimeline.from_notes([GuitarNote(1, 21)]))
    with pytest.raises(ValueError, match="Spread"):
        ChordProgression(["G"], beats=0.2).to_guitar_timeline(spread=0.12)


def test_hand_view_and_change_chord(graphics):
    from manim import ChordDiagram

    player = AcousticGuitar(
        player=True, chord="Em", hand_view=True, resolution=(210, 210)
    )
    initial = player.get_pixel_array().copy()
    assert not initial[0, 0, 3]
    chart = ChordDiagram("C")
    move = player.change_chord(chart, run_time=1)
    move.begin()
    move.interpolate(0.5)
    assert not np.array_equal(initial, player.get_pixel_array())
    move.finish()
    expected = player.get_pixel_array().copy()
    player.set_chord("C")
    assert np.array_equal(expected, player.get_pixel_array())
    assert player._grip == _track(chart.to_timeline()).at(0)


def test_music_scene_guitar_integration(graphics, monkeypatch):
    from manim import ChordProgression, MusicScene

    player = AcousticGuitar(player=True, resolution=(320, 180))
    row = ChordProgression(["Em", "G", "D"], bpm=75)
    scene = MusicScene()
    calls = []
    monkeypatch.setattr(scene, "play", lambda *a, **kw: calls.append((a, kw)))
    scene.perform(
        row,
        guitar=player,
        instrument=None,
        strum_config={"directions": "down"},
        guitar_config={"lift": 0.83},
    )
    actions, opts = calls[0]
    assert opts["run_time"] == pytest.approx(row.timeline.duration)
    assert actions[-1].track.lift == 0.83
    assert len(actions[-1].track.poses) == 3
