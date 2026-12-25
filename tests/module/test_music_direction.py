"""Camera, presenter and pitch transfers in actual Manim plays."""

import numpy as np
import pytest

from manim import (
    LEFT,
    RIGHT,
    UP,
    CaptionCue,
    ChordDiagram,
    ClefCreature,
    DiagramTransition,
    Dot,
    Fretboard,
    GuitarNote,
    LessonCamera,
    LessonLayout,
    MusicLink,
    MusicScene,
    MusicTimeline,
    Narration,
    PianoKeyboard,
    Rectangle,
    SpeechBubble,
    ThoughtBubble,
    VGroup,
    lesson_config,
    linear,
    tempconfig,
)


def test_expression_resets_on_a_transformed_character():
    host = ClefCreature().stretch(1.2, 0).rotate(0.35).shift(UP).look_at(RIGHT * 3)
    initial = host.get_all_points().copy()
    for mood in ("focused", "curious", "surprised", "puzzled", "delighted", "neutral"):
        host.express(mood, intensity=0.8)
        before = host.eyes.get_all_points().copy()
        blink = host.blink()
        blink.begin()
        blink.interpolate(0.5)
        blink.finish()
        np.testing.assert_allclose(host.eyes.get_all_points(), before, atol=1e-8)
        host.smile()
        np.testing.assert_allclose(host.get_all_points(), initial, atol=1e-8)


@pytest.mark.parametrize("gesture", ["wave", "nod", "shake"])
def test_gesture_can_be_scrubbed_and_returns_home(gesture):
    host = ClefCreature(mood="curious").scale(0.75).rotate(-0.2).shift(2 * RIGHT)
    pose = host.get_all_points().copy()
    action = getattr(host, gesture)(run_time=1.6)
    action.begin()
    action.interpolate(0.37)
    mid = host.get_all_points().copy()
    assert not np.allclose(mid, pose)
    action.interpolate(0.72)
    action.interpolate(0.37)
    np.testing.assert_allclose(host.get_all_points(), mid, atol=1e-8)
    action.finish()
    np.testing.assert_allclose(host.get_all_points(), pose, atol=1e-8)


def test_bubbles_can_follow_or_remain_independent(dry_run):
    scene = MusicScene()
    host = ClefCreature(height=2).shift(3 * LEFT)
    text = host.say("Which note?", max_width=3)
    thought = host.think(VGroup(Dot(), Dot(RIGHT)), side=LEFT, dots=4, follow=False)
    assert isinstance(text, SpeechBubble)
    assert isinstance(thought, ThoughtBubble)
    assert len(thought.tail) == 4
    assert text.body.is_closed()
    assert text.content.get_x() > host.get_x() > thought.content.get_x()
    assert text.content.width <= 3
    before = text.get_center()
    fixed = thought.get_center()
    scene.add(host, thought)
    scene.play(text.appear())
    scene.play(host.animate.shift(UP))
    np.testing.assert_allclose(text.get_center(), before + UP, atol=1e-8)
    np.testing.assert_allclose(thought.get_center(), fixed, atol=1e-8)
    scene.play(text.dismiss())
    assert text not in scene.mobjects
    assert host in scene.mobjects


@pytest.mark.parametrize("portrait", [True, False])
def test_shots_fit_layout_and_return_to_named_frames(dry_run, portrait):
    with tempconfig(lesson_config(portrait=portrait, short_edge=360, fps=15)):
        scene = MusicScene()
        camera = scene.camera
        home = camera.frame.get_all_points().copy()
        layout = LessonLayout(header_height=1.4, bottom=0.8)
        shots = LessonCamera(camera, layout=layout, padding=0.4, run_time=0.5)
        a, b = Rectangle(width=1, height=2).shift(2 * LEFT), Dot(2 * RIGHT)
        scene.add(a, b)
        scene.play(shots.focus(a, b))
        scale = camera.frame_width / (home[:, 0].max() - home[:, 0].min())
        group = VGroup(a, b)
        np.testing.assert_allclose(
            (group.get_center() - camera.frame_center) / scale, layout.center, atol=1e-7
        )
        assert group.width <= (layout.width - 0.8) * scale + 1e-7
        assert group.height <= (layout.height - 0.8) * scale + 1e-7
        shots.mark("comparison")
        comparison = camera.frame.get_all_points().copy()
        scene.play(shots.close_up(a, zoom=2))
        w = camera.frame_width
        scene.play(shots.pan_to(b))
        assert camera.frame_width == pytest.approx(w)
        np.testing.assert_allclose(
            camera.frame_center, b.get_center() - layout.center / 2, atol=1e-7
        )
        scene.play(shots.recall("comparison"))
        np.testing.assert_allclose(camera.frame.get_all_points(), comparison, atol=1e-7)
        scene.play(shots.wide())
        np.testing.assert_allclose(camera.frame.get_all_points(), home, atol=1e-7)


def test_unique_short_paths_for_repeated_notes():
    def tagged(x, pitch):
        dot = Dot(x * RIGHT)
        dot.music_note = pitch
        dot.music_column = None
        return dot

    a, b = tagged(-3, 60), tagged(3, 60)
    c, d = tagged(2, 60), tagged(-2, 60)
    source, target = VGroup(a, b, tagged(0, 63)), VGroup(c, d, tagged(0, 75))
    motion = DiagramTransition(source, target, show_labels=False, spread=0, path_arc=0)
    assert [(x, y) for x, y, _ in motion.pairs] == [(a, d), (b, c)]
    motion.begin()
    motion.interpolate(0.5)
    carried = motion.animations[0].mobject
    assert carried[0].get_x() == pytest.approx(-2.5)
    assert carried[1].get_x() == pytest.approx(2.5)
    assert carried[0].get_y() == pytest.approx(0, abs=1e-8)
    motion.finish()
    selected = DiagramTransition(
        source, target, match="pitch_class", notes="Eb", flats=True
    )
    assert len(selected.pairs) == 1
    assert selected.animations[0].mobject[0][1].text == "E♭"


def test_transition_leaves_a_live_target_for_playback(dry_run):
    scene = MusicScene()
    chord = ChordDiagram("C", labels="notes")
    keys = PianoKeyboard("C3", "G4", labels="notes")
    scene.add(chord)
    before = keys.get_all_points().copy()
    animation = DiagramTransition(chord, keys, notes="C", rate_func=linear)
    assert len(animation.pairs) == 2
    script = Narration((CaptionCue(0.2, 1.3, "Same C"),), duration=1.6)
    scene.narrate(
        script, script.cue(animation, 0), show_subtitles=False, export_subtitles=False
    )
    assert chord not in scene.mobjects
    assert keys in scene.mobjects
    np.testing.assert_allclose(keys.get_all_points(), before, atol=1e-7)
    scene.perform(MusicTimeline.from_notes([60]), link=MusicLink(keys), instrument=None)
    assert len(MusicLink(keys).selection(60)) == 1
    scene.play(DiagramTransition(keys, chord, carry=False))
    assert chord in scene.mobjects
    assert keys not in scene.mobjects


def test_match_guitar_position_or_sounding_pitch():
    a, b = Fretboard(10), Fretboard(10)
    a.markers.add(a.marker(GuitarNote(6, 5)))
    b.markers.add(b.marker(GuitarNote(5, 0)))
    assert not DiagramTransition(a, b, match="position").pairs
    assert len(DiagramTransition(a, b).pairs) == 1


@pytest.mark.parametrize(
    "invalid",
    [
        lambda: ClefCreature(mood="unknown"),
        lambda: ClefCreature().express("focused", intensity=2),
        lambda: ClefCreature().nod(cycles=0),
        lambda: ClefCreature().wave(reach=0.7),
        lambda: ClefCreature().think("why", dots=0),
        lambda: ClefCreature().say("", side=LEFT),
        lambda: SpeechBubble(Dot(), "hi", max_width=0.1),
        lambda: ThoughtBubble(Dot(), "hi", side="north"),
        lambda: DiagramTransition(Dot(), Dot(), spread=1),
        lambda: DiagramTransition(Dot(), Dot(), fade_fraction=0),
        lambda: LessonCamera(MusicScene().camera).focus(),
        lambda: LessonCamera(MusicScene().camera).close_up(Dot(), zoom=0),
    ],
)
def test_bad_direction_arguments(invalid):
    with pytest.raises(ValueError):
        invalid()
