"""Beat alignment across rhythm diagrams, score, keyboard and practice."""

import numpy as np
import pytest

from manim import (
    GOLD,
    RIGHT,
    UP,
    FollowRhythm,
    GuitarNote,
    HarmonicTone,
    InstrumentTrack,
    MusicEvent,
    MusicScene,
    MusicTimeline,
    PhaseDial,
    PianoKeyboard,
    PracticeLoop,
    PracticeRound,
    RhythmGrid,
    RhythmPattern,
    RhythmWheel,
    VGroup,
    render_audio,
)


def test_one_bar_matches_grand_staff_and_both_guides():
    music = MusicTimeline.polyrhythm()
    assert music.beats == music.bar_beats == 3
    assert len(music.to_grand_staff().heads) == 5
    wheel, grid = music.to_rhythm_wheel(), music.to_rhythm_grid()
    for view in (wheel, grid):
        assert view.steps == 6
        assert [d.attack for d in view.dots] == [0, 1, 2, 0, 1.5]
        assert [d.music_voice for d in view.dots] == [0, 0, 0, 1, 1]
        assert len(view.labels) == 6
    assert len(wheel.connections) == 2
    for dot, i in zip(grid.dots, [0, 2, 4, 0, 3], strict=True):
        assert dot.get_x() == pytest.approx(grid.labels[i].get_x())


def test_independent_gate_meter_and_guitar_voices():
    notes = GuitarNote(1, 3), GuitarNote(5, 3)
    music = MusicTimeline.polyrhythm(
        5,
        4,
        notes=notes,
        beats_per_bar=6,
        beat_unit=8,
        gate=0.25,
        velocities=(0.9, 0.6),
    )
    assert music.beats == 3
    assert music.to_rhythm_grid(labels=False).steps == 20
    for voice, count in enumerate([5, 4]):
        events = [e for e in music.events if e.voice == voice]
        assert len(events) == 2 * count
        assert all(e.note == notes[voice] for e in events[::2])
        assert all(e.note is None for e in events[1::2])
        assert sum(e.beats for e in events[::2]) == pytest.approx(0.75)
        assert events[-1].end == pytest.approx(3)


def test_chords_rests_and_rolled_attacks():
    music = MusicTimeline(
        (
            MusicEvent(60, 0),
            MusicEvent(64, 0),
            MusicEvent(67, 0, delay=0.125),
            MusicEvent(None, 1),
        )
    )
    grid = RhythmGrid(music, steps=4, labels=("1", "&", "2", "&"), length=8)
    assert len(grid.lanes) == 1
    assert len(grid.dots) == 2
    assert grid.dots[1].get_x() - grid.dots[0].get_x() == pytest.approx(0.5)
    assert grid.labels[1].text == "&"
    assert not len(RhythmWheel(MusicTimeline.from_notes([None])).seek(0).dots)


@pytest.mark.parametrize("view_class", [RhythmWheel, RhythmGrid])
def test_solo_mutes_pulses_tempo_changes_and_rewind(view_class):
    music = MusicTimeline.polyrhythm(bpm=60, tempo_changes=((1, 120),))
    view = view_class(music, decay=0.2, flash_color=GOLD)
    follow = view.follow(music.solo(1))
    assert follow.run_time == 2
    follow.interpolate(0)
    assert view.flashes[0][1].get_fill_opacity() == 0
    assert view.flashes[3][1].get_fill_opacity() == pytest.approx(0.9)
    follow.interpolate(0.625)
    assert view.beat == pytest.approx(1.5)
    assert view.flashes[-1][1].get_fill_opacity() == pytest.approx(0.9)
    follow.interpolate(1)
    assert view.cursor.get_stroke_opacity() == 0
    reverse = FollowRhythm(view, start=3, end=1)
    assert reverse.run_time == 1
    reverse.interpolate(1)
    assert view.beat == pytest.approx(1)
    assert view.flashes[1][1].get_fill_opacity() > 0
    view.seek(None)
    assert all(f[0].get_stroke_opacity() == 0 for f in view.flashes)
    with pytest.raises(ValueError, match="matching"):
        view.follow(MusicTimeline.polyrhythm(4, 3))


def test_cursor_tracks_transformed_lanes_without_drift():
    music = MusicTimeline.polyrhythm()
    wheel = RhythmWheel(music, rotation=0.6, clockwise=False)
    grid = RhythmGrid(music)
    VGroup(wheel, grid).shift(UP + RIGHT).rotate(0.36).scale(1.4)
    for beat in (0, 2, 1, 0):
        wheel.seek(beat)
        grid.seek(beat)
        np.testing.assert_allclose(
            wheel.cursor.get_end(), wheel.dots[beat].get_center(), atol=1e-6
        )
        np.testing.assert_allclose(
            grid.cursor.get_center(), grid.ticks[2 * beat].get_center(), atol=1e-6
        )


def test_follow_alongside_notation_roll_and_practice(dry_run):
    music = MusicTimeline.polyrhythm()
    keys = PianoKeyboard("C3", "C5")
    roll = music.to_piano_roll(keys)
    score = music.to_grand_staff()
    views = music.to_rhythm_wheel(), music.to_rhythm_grid()
    scene = MusicScene()
    scene.add(keys, roll, score, *views)
    scene.perform(
        music, roll=roll, score=score, rhythm_views=views, instrument=None, speed=4
    )
    for view in views:
        assert view.beat == roll.beat == music.beats
        view.seek(None)
    loop = PracticeLoop(
        music,
        rounds=(PracticeRound("Tap", click=False, hidden_beats=(0,), repeats=2),),
        count_in=0,
    )
    scene.practice(
        loop, rhythm_views=iter(views), instrument=None, speed=4, show_prompts=False
    )
    assert all(v.beat == music.beats for v in views)


@pytest.mark.parametrize(
    "options",
    [
        {"upper": 0},
        {"lower": 1.5},
        {"gate": 0},
        {"gate": 1.1},
        {"notes": (60,)},
        {"beat_unit": 0},
    ],
)
def test_bad_rhythm_options(options):
    with pytest.raises(ValueError):
        MusicTimeline.polyrhythm(**options)


def test_custom_diagrams_and_invalid_options():
    music = MusicTimeline.polyrhythm()
    wheel = RhythmWheel(
        music, labels=False, connect=False, show_ticks=False, show_cursor=False
    )
    assert not len(wheel.connections)
    assert not len(wheel.labels)
    assert not len(wheel.ticks)
    assert wheel.seek(0).cursor.get_stroke_opacity() == 0
    for options in (
        {"steps": 0},
        {"labels": ["1"]},
        {"decay": 0},
        {"voice_colors": (GOLD,)},
    ):
        with pytest.raises(ValueError):
            RhythmGrid(music, **options)
    with pytest.raises(ValueError):
        wheel.follow(start=1, end=1)


def test_rotations_groups_and_even_distribution():
    pattern = RhythmPattern.from_groups(3, 3, 2)
    assert pattern == RhythmPattern.euclidean(3, 8) == RhythmPattern("X..x..x.")
    assert pattern.rotate(-1) == RhythmPattern("..x..x.X")
    assert pattern.rotate(9).rotate(-1) == pattern
    for steps in range(1, 17):
        for hits in range(steps + 1):
            rhythm = RhythmPattern.euclidean(hits, steps, rotation=-2)
            indexes = [i for i, s in enumerate(rhythm.steps) if s != "."]
            assert len(indexes) == hits
            if indexes:
                spans = np.diff([*indexes, steps + indexes[0]])
                assert max(spans) - min(spans) <= 1


def test_pattern_gate_levels_meter_and_existing_views():
    pattern = RhythmPattern.from_groups(3, 3, 2)
    note = GuitarNote(2, 5)
    music = pattern.to_timeline(
        note, bars=2, velocity=0.5, accent=0.92, gate=0.5, beats_per_bar=6, beat_unit=8
    )
    hits = [e for e in music.events if e.note]
    assert [e.velocity for e in hits] == [0.92, 0.5, 0.5] * 2
    assert [e.start for e in hits] == [0, 1.125, 2.25, 3, 4.125, 5.25]
    assert all(e.beats == 0.1875 for e in hits)
    assert music.beats == 6
    melody = pattern.to_timeline(note)
    score, tab = melody.to_score_tab()
    assert len(score.heads) == 3
    assert tab.event_onsets == score.event_onsets
    together = MusicTimeline.from_voices(
        melody, RhythmPattern("X.x.x.x.").to_timeline(45)
    )
    assert len(together.to_grand_staff().heads) == 7
    assert len(together.to_piano_roll(PianoKeyboard()).bars) == 7


def test_swing_preserves_delayed_attacks_and_incomplete_final_pair():
    music = MusicTimeline(
        (
            MusicEvent(60, 0, 0.5, delay=0.25),
            MusicEvent(62, 0.5, 0.5),
            MusicEvent(48, 0, 1, voice=1),
            MusicEvent(None, 1, 0.5),
        ),
        tempo_changes=((1, 120),),
    )
    swung = music.swing()
    assert music.swing(0.5) is music
    assert swung.duration == music.duration
    assert swung.tempo_changes == music.tempo_changes
    assert swung.events[0].attack == pytest.approx(1 / 3)
    assert swung.events[0].end == swung.events[2].start == pytest.approx(2 / 3)
    assert swung.events[1] == music.events[1]
    assert swung.events[-1] == music.events[-1]
    assert music.events[0].attack == 0.25
    assert RhythmPattern("xxxxxxxx").to_timeline().swing().to_rhythm_grid().steps == 12


def test_bounces_track_attacks_under_transforms_solos_and_rewind():
    music = MusicTimeline.polyrhythm(4, 3, beats_per_bar=4, tempo_changes=((2, 95),))
    grid = music.to_rhythm_grid(bounce_height=0.5, number_hits=True, show_arcs=False)
    assert len(grid.balls) == 2
    assert len(grid.arcs) == 7
    assert [x.text for x in grid.numbers] == list("1234123")
    assert grid.arcs[0].get_stroke_opacity() == 0
    grid.seek(0.5)
    a, b = (d.get_center() for d in grid.dots[:2])
    np.testing.assert_allclose(
        grid.balls[0].get_center(), (a + b) / 2 + 0.5 * UP, atol=1e-8
    )
    grid.shift(RIGHT).rotate(0.4).scale(1.3)
    for t in (3, 1, 0):
        grid.seek(t, timeline=music.solo(0))
        assert grid.balls[1].get_fill_opacity() == 0
        np.testing.assert_allclose(
            grid.balls[0].get_center(), grid.dots[t].get_center(), atol=1e-8
        )
    grid.follow().interpolate(1)
    assert all(ball.get_fill_opacity() == 0 for ball in grid.balls)
    grid.seek(0)
    assert all(ball.get_fill_opacity() == 1 for ball in grid.balls)


def test_dual_tuning_follows_voice_order(dry_run, monkeypatch):
    scene = MusicScene()
    music = MusicTimeline.polyrhythm(1, 1, beats_per_bar=1, notes=(69, 69))
    dial = PhaseDial()
    scene.add(dial)
    monkeypatch.setattr(scene, "add_sound", lambda path: None)
    scene.perform(
        music, instrument=(HarmonicTone(reference_hz=432), "piano"), phase_dial=dial
    )
    assert dial.cycles == pytest.approx(8)


def test_separate_instruments_match_two_solo_tracks():
    music = MusicTimeline.polyrhythm(4, 3, bpm=100, gate=0.6)
    sounds = (HarmonicTone((1, 0.25), attack=0.001), "bass")
    pair = render_audio(music, instrument=sounds, speed=1.2)
    expected = render_audio(
        music,
        instrument=None,
        speed=1.2,
        parts=tuple(
            InstrumentTrack(music.solo(v), sound, volume=1)
            for v, sound in enumerate(sounds)
        ),
    )
    np.testing.assert_array_equal(pair, expected)
    via_track = render_audio(
        music,
        instrument=None,
        speed=1.2,
        parts=[InstrumentTrack(music, sounds, volume=1)],
    )
    np.testing.assert_array_equal(via_track, pair)
    assert np.any(pair)
    with pytest.raises(ValueError):
        render_audio(music, instrument=("bass",))


@pytest.mark.parametrize(
    "build",
    [
        lambda: RhythmPattern(""),
        lambda: RhythmPattern("x-x"),
        lambda: RhythmPattern.euclidean(5, 4),
        lambda: RhythmPattern.from_groups(0, 3),
        lambda: RhythmPattern("x").rotate(0.5),
        lambda: RhythmPattern("x").to_timeline(gate=0),
        lambda: RhythmPattern("x").to_timeline(bars=-2),
        lambda: MusicTimeline.polyrhythm().swing(1),
        lambda: MusicTimeline.polyrhythm().swing(subdivision=0),
        lambda: MusicTimeline.polyrhythm().to_rhythm_grid(bounce_height=-1),
    ],
)
def test_pattern_errors(build):
    with pytest.raises(ValueError):
        build()
