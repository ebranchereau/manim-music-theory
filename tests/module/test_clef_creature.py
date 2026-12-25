"""Check the movable parts of the treble-clef presenter."""

import numpy as np
import pytest

from manim import (
    RIGHT,
    UP,
    Create,
    DrawClef,
    EraseClef,
    LaggedStart,
    MusicScene,
    Uncreate,
    linear,
)
from manim.music import ClefCreature


def test_gaze_and_blink():
    clef = ClefCreature().look_at(5 * RIGHT + UP)
    for white, pupil in clef.eyes:
        assert white.get_x() < pupil.get_x()
        assert pupil.get_right()[0] < white.get_right()[0]
    height = clef.eyes.height
    blink = clef.blink()
    blink.begin()
    blink.interpolate(0.5)
    assert clef.eyes.height < 0.1 * height
    blink.finish()
    assert clef.eyes.height == pytest.approx(height)


@pytest.mark.parametrize("height", [2, 5])
def test_scratch_returns_to_rest(height):
    clef = ClefCreature(height=height).shift(2 * RIGHT + UP)
    before = clef.curl.points.copy()
    tail = clef.tail.get_all_points().copy()
    scratch = clef.scratch_head()
    scratch.begin()
    scratch.interpolate(0.5)
    tip = clef.curl.points[0]
    assert clef.eyes.get_top()[1] < tip[1] < clef.get_top()[1]
    assert tip[0] > clef.eyes.get_right()[0]
    np.testing.assert_array_equal(clef.tail.get_all_points(), tail)
    scratch.finish()
    np.testing.assert_allclose(clef.curl.points, before, atol=1e-8)


def test_reach_is_continuous_and_retraced():
    clef = ClefCreature()
    scratch = clef.scratch_head()
    scratch.begin()
    tips = []
    for t in np.linspace(0, 1, 181):
        scratch.interpolate(t)
        tips.append(clef.curl.points[0].copy())
    scratch.finish()
    reach = np.array(tips[:55])
    np.testing.assert_allclose(reach, tips[::-1][:55], atol=1e-8)
    # No stall mid-lift or sudden jump in velocity on the way round the stem.
    velocity = np.diff(reach, axis=0)
    speed = np.linalg.norm(velocity, axis=1)
    assert speed[10:-10].min() > 0.35 * speed.max()
    assert np.linalg.norm(np.diff(velocity, axis=0), axis=1).max() < 0.35 * speed.max()


def test_tail_moves_independently():
    clef = ClefCreature().scale(0.75).shift(RIGHT)
    body = clef.curl.points.copy()
    tail = clef.tail.get_all_points().copy()
    lift = clef.raise_tail()
    lift.begin()
    lift.finish()
    assert clef.tail[1].get_y() > clef.eyes.get_y()
    np.testing.assert_array_equal(clef.curl.points, body)
    lower = clef.lower_tail()
    lower.begin()
    lower.finish()
    np.testing.assert_allclose(clef.tail.get_all_points(), tail, atol=1e-8)


def test_tail_tip_tapers_and_retraces_the_outline():
    clef = ClefCreature().stretch(1.13, 0).rotate(0.15).shift(UP)
    outline, tip = clef.tail
    assert tip.get_fill_opacity() == 0
    lift = clef.raise_tail()
    lift.begin()
    poses = []
    times = np.linspace(0, 1, 61)
    for t in times:
        lift.interpolate(t)
        assert outline.is_closed()
        np.testing.assert_allclose(tip.get_center(), outline.get_start(), atol=1e-8)
        poses.append(outline.points.copy())
    lift.finish()

    # The first and last curves meet at the tip. Their other ends span its width.
    widths = [np.linalg.norm(p[3] - p[-4]) for p in poses]
    assert widths[len(times) // 2] < 0.75 * widths[0]
    assert widths[-1] < 0.75 * widths[0]

    lower = clef.lower_tail()
    lower.begin()
    for t, pose in zip(times, reversed(poses), strict=True):
        lower.interpolate(t)
        np.testing.assert_allclose(outline.points, pose, atol=1e-8)
    lower.finish()


def test_public_gestures_and_shortcuts():
    from manim import Animation, ClefBlink, LowerTail, RaiseTail, ScratchHead, linear

    clef = ClefCreature()
    for shortcut, cls in [
        (clef.blink, ClefBlink),
        (clef.scratch_head, ScratchHead),
        (clef.raise_tail, RaiseTail),
        (clef.lower_tail, LowerTail),
    ]:
        animation = shortcut(run_time=0.7, rate_func=linear)
        assert isinstance(animation, cls)
        assert isinstance(animation, Animation)
        assert animation.run_time == 0.7
        assert animation.rate_func is linear
    with pytest.raises(ValueError, match="scratches"):
        ScratchHead(clef, scratches=0)


def test_scratch_follows_transformed_clef_with_simultaneous_blink():
    from manim import ScratchHead

    clef = ClefCreature().stretch(1.3, 0).rotate(0.35).shift(UP)
    original = clef.get_all_points().copy()
    scratch = ScratchHead(clef, scratches=2)
    blink = clef.blink()
    scratch.begin()
    blink.begin()
    scratch.interpolate(0.45)
    pose = clef.curl.points.copy()
    blink.interpolate(0.5)
    scratch.interpolate(0.45)
    np.testing.assert_allclose(clef.curl.points, pose)
    blink.finish()
    scratch.finish()
    np.testing.assert_allclose(clef.get_all_points(), original, atol=1e-8)


def test_face_stays_above_moving_curl():
    clef = ClefCreature(z_index=3)
    assert clef.eyes[0][0].z_index > clef.curl.z_index
    assert clef.mouth.z_index > clef.curl.z_index


def test_create_traces_closed_strokes_and_preserves_pose():
    host = ClefCreature(mood="surprised").stretch(1.2, 0).rotate(0.35).shift(UP)
    host.look_at(4 * RIGHT).fix_in_frame()
    pose = host.get_all_points().copy()
    draw = Create(host, rate_func=linear)
    assert isinstance(draw, DrawClef)
    draw.begin()
    assert not host.curl.has_points()
    assert not host.tail[0].has_points()
    assert host.eyes[0][0].get_fill_opacity() == 0
    assert all(mark.is_fixed_in_frame for mark in draw.marks)
    for t in np.linspace(0.01, 1, 100):
        draw.interpolate(t)
        assert host.curl.is_closed()
        if t < 0.6:
            assert not host.tail[0].has_points()
        if t > 0.75:
            assert host.tail[0].is_closed()
    draw.finish()
    np.testing.assert_allclose(host.get_all_points(), pose, atol=1e-10)


def test_erase_retraces_draw_even_when_seeking():
    a = ClefCreature(mood="curious")
    b = a.copy()
    opts = {"highlight": None, "face_start": 0.46, "eye_lag": 0.23, "tip": 0.4}
    draw, erase = a.appear(**opts), Uncreate(b, **opts)
    assert isinstance(erase, EraseClef)
    draw.begin()
    erase.begin()
    assert len(a) == len(b) == len(draw.starting_mobject)
    for t in [0.87, 0.12, 0.004, 0.63, 0.78, 0, 1]:
        draw.interpolate(t)
        erase.interpolate(1 - t)
        np.testing.assert_allclose(a.get_all_points(), b.get_all_points(), atol=1e-9)
        assert a.curl.get_fill_opacity() == pytest.approx(b.curl.get_fill_opacity())
    draw.finish()
    erase.finish()
    assert not b.curl.has_points()
    assert not b.tail[0].has_points()


def test_clef_returns_after_erase_with_gestures_and_opacity_intact(dry_run):
    scene = MusicScene()
    host = ClefCreature().look_at(RIGHT).shift(UP)
    viewer = ClefCreature(height=2).shift(4 * RIGHT)
    host.curl.set_fill(opacity=0.65)
    before = host.get_all_points().copy()
    scene.play(LaggedStart(host.appear(), viewer.appear(), lag_ratio=0.17))
    scene.play(host.scratch_head(), viewer.wave())
    scene.play(LaggedStart(viewer.disappear(), host.disappear(), lag_ratio=0.15))
    assert host not in scene.get_mobject_family_members()
    assert viewer not in scene.get_mobject_family_members()
    np.testing.assert_allclose(host.get_all_points(), before, atol=1e-8)
    assert host.curl.get_fill_opacity() == pytest.approx(0.65)
    scene.play(Create(host, trail=0))
    assert host in scene.get_mobject_family_members()
    np.testing.assert_allclose(host.get_all_points(), before, atol=1e-8)


@pytest.mark.parametrize(
    "option", ["tip", "trail", "highlight_opacity", "face_start", "eye_lag"]
)
def test_clef_stroke_rejects_invalid_fractions(option):
    with pytest.raises(ValueError):
        ClefCreature().appear(**{option: 1.5})
