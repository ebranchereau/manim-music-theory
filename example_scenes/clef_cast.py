"""A presenter and two viewers try to work out where a note belongs."""

from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    ClefBlink,
    ClefCreature,
    Ellipse,
    FadeOut,
    GrowFromCenter,
    LaggedStart,
    Line,
    Scene,
    ScratchHead,
    Succession,
    Transform,
    VGroup,
    Wait,
)
from manim.music import palette


class ClefCast(Scene):
    def construct(self):
        host = ClefCreature(palette.CLEF, height=5.1).shift(4.1 * LEFT + 0.58 * DOWN)
        first = ClefCreature(palette.DEEP_BLUE, height=3.85).shift(
            0.55 * RIGHT + 1.18 * DOWN
        )
        second = ClefCreature(palette.SAGE, height=3.6).shift(4.45 * RIGHT + 1.3 * DOWN)
        cast = (host, first, second)
        host.look_at(first.eyes)
        for viewer in cast[1:]:
            viewer.look_at(host.eyes.get_center())
        self.play(LaggedStart(*(c.appear() for c in cast), lag_ratio=0.17))
        gold = palette.BRASS
        note = VGroup(
            Ellipse(
                width=0.65, height=0.46, stroke_width=0, fill_opacity=1, fill_color=gold
            ).rotate(0.35),
            Line([0.29, 0, 0], [0.29, 1.08, 0], color=gold, stroke_width=9),
        ).move_to(2 * LEFT + 2.35 * UP)
        self.wait(0.45)
        self.play(host.blink())
        self.play(GrowFromCenter(note), run_time=0.48)
        self.play(
            LaggedStart(
                *(c.animate.look_at(note.get_center()) for c in cast), lag_ratio=0.28
            ),
            run_time=0.62,
        )
        target = 1.95 * RIGHT + 2.42 * UP
        self.play(
            note.animate(path_arc=-0.45).move_to(target),
            *(c.animate.look_at(target).puzzled() for c in cast),
            run_time=1.05,
        )
        self.wait(0.3)
        self.play(
            LaggedStart(*(ScratchHead(c) for c in cast), lag_ratio=0.19),
            Succession(Wait(0.72), ClefBlink(first)),
            Succession(Wait(1.47), host.blink()),
        )
        self.wait(0.35)
        self.play(
            host.animate.look_at(first.eyes.get_center()).smile(),
            *(c.animate.look_at(host.eyes.get_center()) for c in cast[1:]),
            run_time=0.42,
        )
        self.play(second.blink())
        self.play(*(c.animate.smile() for c in cast[1:]), run_time=0.4)
        self.wait(0.75)
        self.play(
            FadeOut(note),
            LaggedStart(*(c.disappear() for c in reversed(cast)), lag_ratio=0.15),
        )


class ClefReaction(Scene):
    """Standalone overlay with a neutral pose at both ends."""

    def construct(self):
        host = ClefCreature(palette.CLEF, height=6.9)
        neutral = host.copy()
        self.add(host)
        self.wait(0.25)
        self.play(host.animate.look_at(5 * RIGHT + 4 * UP).puzzled(), run_time=0.45)
        self.play(host.scratch_head(), Succession(Wait(0.85), host.blink()))
        self.wait(0.28)
        self.play(Transform(host, neutral), run_time=0.38)
        self.wait(0.35)


class ClefEntrance(Scene):
    """A transparent-ready entrance, glance and exit for a lesson."""

    def construct(self):
        host = ClefCreature(palette.CLEF, height=6.1).look_at(4 * RIGHT + UP)
        self.wait(0.2)
        self.play(host.appear(run_time=2.55))
        self.wait(0.35)
        self.play(
            host.animate.look_at(4 * LEFT + 2 * UP).express("curious"), run_time=0.52
        )
        self.wait(0.25)
        self.play(host.blink())
        self.play(host.animate.look_at(4 * RIGHT + UP).smile(), run_time=0.48)
        self.wait(0.55)
        self.play(host.disappear(run_time=2.1))
        self.wait(0.2)
