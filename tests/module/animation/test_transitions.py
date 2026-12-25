"""Public transitions and scene timing on ordinary Manim objects."""

import numpy as np
import pytest

from manim import (
    LEFT,
    RIGHT,
    AnimationGroup,
    ChangeCaption,
    Circle,
    Dot,
    FadeIn,
    Line,
    Scene,
    Square,
    SweepIn,
    SweepOut,
    Text,
    TraceLines,
    TransferAlongArcs,
    VGroup,
)


def test_play_speed_applies_after_run_time_and_does_not_compound(dry_run):
    scene = Scene()
    dot = Dot()
    enter = SweepIn(dot, run_time=2)
    scene.play(enter, speed=0.5)
    assert scene.time == pytest.approx(4)
    assert enter.run_time == 2
    assert dot in scene.mobjects
    scene.play(dot.animate.shift(RIGHT), run_time=2, speed=4)
    assert scene.time == pytest.approx(4.5)
    np.testing.assert_allclose(dot.get_center(), RIGHT, atol=1e-8)
    scene.play(SweepOut(dot), speed=2, run_time=1)
    assert dot not in scene.mobjects
    assert scene.time == pytest.approx(5)


def test_scene_speed_override_parallel_timing_and_wait(dry_run):
    class Demo(Scene):
        animation_speed = 0.5

    scene = Demo()
    group = AnimationGroup(FadeIn(Circle()), FadeIn(Square()), run_time=1)
    compiled = scene.compile_animations(group, FadeIn(Dot(), run_time=0.25))
    assert [a.run_time for a in compiled] == [2, 0.5]
    assert group.run_time == 1
    scene.play(group)
    scene.play(FadeIn(Dot()), speed=1)
    scene.wait(0.5)
    assert scene.time == pytest.approx(3.5)


@pytest.mark.parametrize("speed", [0, -0.5, np.inf, np.nan])
def test_invalid_speed(speed, dry_run):
    with pytest.raises(ValueError, match="speed"):
        Scene().play(SweepIn(Dot()), speed=speed)


def test_general_transitions_leave_only_their_destinations(dry_run):
    scene = Scene()
    lines = VGroup(Line(LEFT, RIGHT), Line(RIGHT, LEFT))
    old, new = Text("One"), Text("Two")
    source, target = Circle(), Square()
    scene.add(old, source)
    scene.play(TraceLines(lines), ChangeCaption(old, new))
    scene.play(TraceLines(lines, erase=True), TransferAlongArcs((source, target, 0.6)))
    visible = scene.get_mobject_family_members()
    assert target in visible
    assert new in visible
    assert old not in visible
    assert source not in visible
    assert all(line not in visible for line in lines)
