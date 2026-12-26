"""Drum parts, clock alignment and rendering in ordinary music scenes."""

import numpy as np
import pytest

from manim import (
    RIGHT,
    UP,
    DrumGrid,
    DrumGroove,
    DrumIcons,
    DrumKit,
    MusicScene,
    MusicTimeline,
    PianoKeyboard,
    PracticeLoop,
    PracticeRound,
    RhythmPattern,
    Temperament,
    VGroup,
    render_audio,
    tempconfig,
)


def test_backbeat_and_bar_repetition():
    groove = DrumGroove()
    music = groove.to_timeline(bars=2)
    assert music.beats == 8
    for pitch, expected in (
        (36, [0, 2, 4, 6]),
        (38, [1, 3, 5, 7]),
        (42, np.arange(0, 8, 0.5).tolist()),
    ):
        assert [e.start for e in music.events if e.midi == pitch] == expected
    snare = groove.to_timeline(only="snare")
    assert [e.midi for e in snare.events] == [38, 38]
    assert snare.beats == 4
    silent = groove.to_timeline(only=())
    assert silent.beats == 4
    assert not np.any(render_audio(silent, instrument=DrumKit()))


def test_independent_lanes_swing_levels_and_count_alignment():
    groove = DrumGroove(
        {"hat": RhythmPattern("XxXxXxXx"), "kick": "xxx"},
        swing=2 / 3,
        levels={"hat": 0.5},
        velocity=0.6,
    )
    assert groove.hits["hat"][1] == pytest.approx((2 / 3, 0.3))
    assert len(groove.hits["kick"]) == 3
    grid = groove.to_grid()
    grid.seek(2 / 3)
    assert grid.cursor.get_x() == pytest.approx(grid.guides[1].get_x())
    assert grid.cursor.get_x() == pytest.approx(grid.symbols[1].get_x())
    assert grid.rings[1].get_stroke_opacity() == pytest.approx(0.3)


def test_backing_fits_lead_across_tempos_and_partial_bar():
    lead = MusicTimeline.from_notes(
        [60, 64, 67], beats=[2, 2, 1.25], bpm=60, tempo_changes=((3, 120),)
    )
    part = DrumGroove().track(lead, only=("kick", "snare"), volume=0.4)
    assert part.music.tempo_changes == lead.tempo_changes
    assert part.music.duration == lead.duration
    assert [e.start for e in part.music.events] == [0, 1, 2, 3, 4, 5]
    assert part.music.events[-1].beats == 0.25
    samples = render_audio(lead, instrument=None, parts=[part], speed=1.5)
    assert samples.shape == (round(48000 * lead.duration / 1.5),)
    assert np.any(samples)
    np.testing.assert_array_equal(
        samples,
        render_audio(
            lead,
            instrument=None,
            parts=[part],
            speed=1.5,
            temperament=Temperament.just("A"),
        ),
    )


def test_synth_has_silent_leadin_and_distinct_kits():
    music = DrumGroove().to_timeline(only="snare", bpm=60)
    sound = render_audio(music, instrument=DrumKit())
    assert not sound[:48000].any()
    assert sound[48000:49000].any()
    assert not np.array_equal(
        sound, render_audio(music, instrument=DrumKit(snare_hz=220))
    )
    np.testing.assert_array_equal(sound, render_audio(music, instrument=DrumKit()))
    with pytest.raises(ValueError, match="DrumKit"):
        render_audio(MusicTimeline.from_notes([60]), instrument=DrumKit())


def test_rotated_grid_and_icons_use_one_tempo_map():
    groove = DrumGroove()
    grid = DrumGrid(groove)
    icons = DrumIcons(groove, colors={"snare": "#ffaa22"})
    VGroup(grid, icons).scale(0.8).rotate(0.22).shift(UP + RIGHT)
    neutral = icons.heads["snare"].get_fill_color()
    music = groove.to_timeline(bars=2, bpm=60, tempo_changes=((4, 120),))
    for obj in (grid, icons):
        animation = obj.follow(music, only="snare")
        assert animation.run_time == 6
        animation.interpolate(0.75)
        assert obj.beat == pytest.approx(5)
    np.testing.assert_allclose(
        grid.cursor.get_center(), grid.guides[2].get_center(), atol=1e-8
    )
    assert sum(r.get_stroke_opacity() for r in grid.rings) == pytest.approx(1)
    assert icons.heads["snare"].get_fill_color() != neutral
    icons.seek(1, only="hat")
    assert icons.heads["snare"].get_fill_color() == neutral
    grid.follow(music).interpolate(1)
    assert grid.cursor.get_stroke_opacity() == 0
    assert all(r.get_stroke_opacity() == 0 for r in grid.rings)


def test_groove_with_roll_practice_and_silent_guides(dry_run, tmp_path, monkeypatch):
    scene = MusicScene()
    sounds = []
    monkeypatch.setattr(scene, "add_sound", sounds.append)
    music = MusicTimeline.from_notes([60, 62, 64, 65])
    groove = DrumGroove()
    grid, icons = groove.to_grid(), DrumIcons(groove)
    keys = PianoKeyboard("C4", "C5")
    roll = music.to_piano_roll(keys)
    scene.add(grid, icons, keys, roll)
    with tempconfig({"media_dir": str(tmp_path)}):
        scene.perform(music, instrument=None, drum_views=(grid,), speed=4)
        assert not sounds
        scene.perform(
            music,
            instrument="piano",
            roll=roll,
            groove=groove,
            drum_views=(grid, icons),
            speed=4,
        )
        assert roll.beat == pytest.approx(4)
        assert grid.beat is None
        loop = PracticeLoop(
            music,
            rounds=(PracticeRound("Tap", lead=False, click=False, repeats=2),),
            count_in=0,
        )
        scene.practice(
            loop,
            groove=groove,
            drum_views=iter((grid, icons)),
            drum_parts=iter(("snare",)),
            show_prompts=False,
            speed=4,
        )
    assert len(sounds) == 3
    assert sounds[1] == sounds[2]


@pytest.mark.parametrize(
    "build",
    [
        lambda: DrumGroove({}),
        lambda: DrumGroove({"tom": "X..."}),
        lambda: DrumGroove(levels={"snare": -1}),
        lambda: DrumGroove().to_timeline(only="tom"),
        lambda: DrumGroove().to_timeline(bars=0),
        lambda: DrumGroove().track(MusicTimeline.polyrhythm()),
        lambda: DrumGrid(DrumGroove(), counts=("1", "2")),
        lambda: DrumIcons(DrumGroove(), order=("kick", "kick")),
        lambda: DrumKit(hat_cutoff=24000),
        lambda: DrumKit(snare_decay=0),
    ],
)
def test_bad_options(build):
    with pytest.raises(ValueError):
        build()
