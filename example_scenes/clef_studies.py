"""Small silhouette studies. Render with manim -s -r 960,560 example_scenes/clef_studies.py ClefStudies."""

import numpy as np
from svgelements import Path

from manim import (
    BLACK,
    BOLD,
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    WHITE,
    ClefCreature,
    CubicBezier,
    Dot,
    Ellipse,
    Line,
    Scene,
    Succession,
    Text,
    Transform,
    UpdateFromAlphaFunc,
    VGroup,
    VMobjectFromSVGPath,
    Wait,
    linear,
    there_and_back,
)
from manim.music import palette

BLUE = palette.CLEF

# The spiral and the top loop stay fixed. Only the free end of the descending
# stroke uncoils to reach the eyes.
REST_TIP = """
M -.35 -.87
C -1.32 -.40 -.49 .26 .20 .12
C 1.57 -.20 1.00 -1.54 -.10 -1.49
"""
LOWER_LEFT = "C -1.24 -1.44 -1.74 -.28 -.68 .72"
OUTER = REST_TIP + LOWER_LEFT
CROWN = """
C .21 1.56 .67 1.94 .34 2.25
C -.10 2.04 -.17 1.61 -.09 1.08
C -.09 1.02 -.16 1.02 -.185 1.08
C -.42 1.82 .02 2.45 .34 2.60
C 1.23 2.06 .74 1.33 -.21 .52
"""
RETURN = "C -1.34 -.44 -.99 -1.27 -.06 -1.30"
INNER = (
    RETURN
    + """
C .79 -1.34 1.00 -.32 .13 -.21
C -.38 -.21 -.61 -.56 -.30 -.79
Q -.23 -.90 -.35 -.87 Z
"""
)
LOOP = OUTER + CROWN + INNER
STEM = "M -.178 1.43 L -.087 1.44 L .47 -1.88 "
REST = """
C .61 -2.91 -.94 -2.84 -.55 -1.98
L -.38 -2.07 C -.66 -2.63 .42 -2.67 .29 -1.91 Z
"""
# Eye centres and the point where the raised tip touches the clef.
POSES = (
    (0.21, 1.63, -0.17, 2.01),
    (-0.04, 0.89, -0.21, 1.31),
    (-0.10, 0.29, -0.53, 0.81),
    (0.07, -0.52, -0.96, -0.08),
)


def shape(spec):
    return VMobjectFromSVGPath(
        Path(spec), fill_color=BLUE, fill_opacity=1, stroke_width=0
    )


def study(pose, raised):
    x, y, a, b = pose
    body = shape(LOOP)
    if raised:
        end = f"""C .61 -2.94 -1.12 -2.88 -1.46 -1.67
        C -1.78 -.51 -1.74 {b + 0.38} {a} {b + 0.085}
        L {a} {b - 0.085}
        C -1.49 {b + 0.15} -1.58 -.53 -1.31 -1.64
        C -1.00 -2.65 .44 -2.68 .29 -1.91 Z"""
        tip = Dot([a, b, 0], radius=0.122, color=BLUE)
    else:
        end = REST
        tip = Dot([-0.46, -2.05, 0], radius=0.235, color=BLUE)
    character = VGroup(shape(STEM + end), tip, body)
    for side in (-1, 1):
        spot = (x + 0.253 * side) * RIGHT + y * UP
        white = Ellipse(
            width=0.475,
            height=0.52,
            fill_color=WHITE,
            fill_opacity=1,
            stroke_color=BLACK,
            stroke_width=1.8,
        ).move_to(spot)
        gaze = spot + (0.064 * RIGHT + 0.066 * UP if raised else 0.067 * RIGHT)
        character.add(
            white,
            Dot(gaze, radius=0.131, color=BLACK),
            Dot(gaze + 0.045 * UP - 0.047 * RIGHT, radius=0.038, color=WHITE),
        )
    # Set each mouth directly on the nearest broad part of the ribbon.
    mx, my = ((0.24, 1.235), (-0.44, 0.50), (-0.03, -0.06), (-0.04, -1.395))[
        POSES.index(pose)
    ]
    bend = 0.078 if raised else -0.095
    mouth = CubicBezier(
        [-0.13, 0, 0],
        [-0.07, bend, 0],
        [0.07, bend, 0],
        [0.13, -0.028 if raised else 0, 0],
        color=BLACK,
        stroke_width=4.2,
    ).move_to(mx * RIGHT + my * UP)
    character.add(mouth)
    if raised:
        for index in (-1, 0, 1):
            start = (a - 0.34) * RIGHT + (b + 0.26) * UP
            character.add(
                Line(
                    start + index * 0.13 * RIGHT,
                    start + index * 0.215 * RIGHT + (0.18 - 0.035 * abs(index)) * UP,
                    stroke_width=3,
                    color=palette.BRASS,
                )
            )
    return character


class ClefStudies(Scene):
    def construct(self):
        for i, pose in enumerate(POSES):
            anchor = (i - 1.5) * 3.42 * RIGHT
            label = Text(
                "ABCD"[i], font="Sans", weight=BOLD, font_size=26, color=palette.MUTED
            )
            self.add(label.move_to(anchor + 3.68 * UP))
            for raised in (False, True):
                clef = study(pose, raised).scale(0.62, about_point=0 * UP)
                clef.shift(anchor + (2.12 * DOWN if raised else 1.66 * UP))
                self.add(clef)


def upper_loop(pose, rub=0):
    """The thin return stroke releases at the crossing. The broad side stays anchored."""
    tip = -0.509 + 0.204 * rub
    contact = 1.109 + 0.136 * rub - 0.068 * rub**2
    ribbon = {
        "closed": CROWN,
        "open": """
            C .21 1.56 .43 2.01 .13 2.24
            C -.23 2.45 -.79 2.17 -.99 1.74
            C -1.05 1.62 -1.20 1.69 -1.15 1.82
            C -.99 2.39 -.35 2.89 .32 2.55
            C 1.15 2.09 .74 1.33 -.21 .52
        """,
        "scratch": f"""
            C .21 1.56 .33 1.99 -.10 2.09
            C -.66 2.19 -1.41 1.46 {tip + 0.055} {contact + 0.14}
            C {tip + 0.16} {contact + 0.075} {tip + 0.055} {contact - 0.055} {tip - 0.06} {contact + 0.02}
            C -1.72 1.58 -.70 2.68 .08 2.42
            C 1.00 2.11 .74 1.33 -.21 .52
        """,
    }[pose]
    return shape(OUTER + ribbon + INNER)


def crossing(pose="closed", rub=0):
    clef = study(POSES[1], False)
    clef[0].become(shape("M -.13 .94 L -.02 .94 L .47 -1.88 " + REST))
    clef[2].become(upper_loop(pose, rub))
    if pose != "closed":
        for i in (4, 7):
            for part in (clef[i], clef[i + 1]):
                part.shift(0.135 * LEFT + 0.074 * UP)
        clef[9].become(study(POSES[1], True)[9])
    return clef


class LoopOptions(Scene):
    def construct(self):
        for i, (name, clef) in enumerate(
            (
                ("A", study(POSES[0], False)),
                ("B", crossing()),
                ("B opens", crossing("open")),
                ("B scratches", crossing("scratch", -0.35)),
            )
        ):
            at = (i - 1.5) * 3.47 * RIGHT
            self.add(clef.scale(1.10, about_point=ORIGIN).shift(at + 0.42 * DOWN))
            self.add(
                Text(name, font="Sans", font_size=28, color=palette.MUTED).move_to(
                    at + 3.18 * UP
                )
            )


class LoopScratch(Scene):
    def construct(self):
        closed = crossing()
        opened = crossing("open")
        scratch = crossing("scratch")
        clef = closed.copy()
        self.add(clef)
        self.wait(0.65)
        self.play(Transform(clef, opened), run_time=0.38)
        self.wait(0.15)
        self.play(Transform(clef, scratch), run_time=0.31)

        def rub(loop, t):
            loop.become(upper_loop("scratch", np.sin(6 * np.pi * t)))

        self.play(UpdateFromAlphaFunc(clef[2], rub, rate_func=linear), run_time=1.2)
        self.wait(0.15)
        self.play(Transform(clef, opened), run_time=0.31)
        self.play(Transform(clef, closed), run_time=0.42)
        self.wait(0.45)


def middle_curl(pose, rub=0):
    """Unwind the inner spiral from its free end, keeping the outer arc fixed."""
    # The moving stroke joins the fixed loop at the two bottom tangents.
    base = LOWER_LEFT + CROWN + RETURN
    if pose == "lift":
        return shape(
            """M .045 .41
            C .18 .64 .68 .57 .948 .08
            C 1.32 -.61 .83 -1.54 -.10 -1.49 """
            + base
            + """C .65 -1.335 .96 -.61 .69 -.045
            C .54 .275 .29 .43 .125 .325
            Q -.02 .26 .045 .41 Z"""
        )
    x = 0.579 + 0.105 * rub
    y = 1.355 + 0.185 * rub
    return shape(
        f"""M {x} {y + 0.075}
        C {x + 0.49} {y + 0.28} 1.34 .98 1.29 .15
        C 1.23 -.92 .71 -1.53 -.10 -1.49 """
        + base
        + f"""C .55 -1.33 .96 -.77 1.01 .13
        C 1.05 .82 {x + 0.39} {y + 0.075} {x + 0.05} {y - 0.075}
        Q {x - 0.10} {y - 0.09} {x} {y + 0.075} Z"""
    )


class MiddleScratch(Scene):
    """B uses the middle curl as a hand while the upper loop stays closed."""

    def construct(self):
        clef = crossing()
        rest = clef.copy()
        puzzled = crossing()
        puzzled[9].become(study(POSES[1], True)[9])
        for i in (4, 5, 7, 8):
            puzzled[i].shift(0.075 * UP + 0.015 * LEFT)
        lift = middle_curl("lift")
        touch = middle_curl("touch")
        self.add(clef)
        self.wait(0.45)
        self.play(Transform(clef, puzzled), run_time=0.32)
        self.play(Transform(clef[2], lift), run_time=0.34)
        self.play(Transform(clef[2], touch), run_time=0.33)

        def scratch(curve, t):
            curve.become(middle_curl("touch", np.sin(6 * np.pi * t)))

        marks = VGroup(
            Line([0.94, 1.72, 0], [1.02, 1.92, 0], color=palette.BRASS, stroke_width=3),
            Line([1.10, 1.63, 0], [1.26, 1.78, 0], color=palette.BRASS, stroke_width=3),
        )

        def pulse(lines, t):
            lines.set_stroke(opacity=max(0, np.sin(6 * np.pi * t)) ** 2)

        eyes = VGroup(*clef[3:9])
        self.play(
            UpdateFromAlphaFunc(clef[2], scratch, rate_func=linear, run_time=1.2),
            UpdateFromAlphaFunc(marks, pulse, rate_func=linear, run_time=1.2),
            Succession(
                Wait(0.57),
                eyes.animate(rate_func=there_and_back, run_time=0.19).stretch(0.05, 1),
            ),
        )
        self.remove(marks)
        self.wait(0.12)
        self.play(Transform(clef[2], lift), run_time=0.32)
        self.play(Transform(clef[2], rest[2]), run_time=0.34)
        self.play(Transform(clef, rest), run_time=0.3)
        self.wait(0.35)


def a_tail(stage, rub=0):
    """Keep the stem in place while the end sweeps around the left side."""
    if stage == "rest":
        # Subdivide both curves so the same points line up throughout the lift.
        end = """C .54 -2.395 .1875 -2.635 -.13375 -2.63875
        C -.455 -2.6425 -.745 -2.41 -.55 -1.98
        L -.38 -2.07
        C -.52 -2.35 -.32 -2.50 -.10125 -2.485
        C .1175 -2.47 .355 -2.29 .29 -1.91 Z"""
        x, y, radius = -0.46, -2.05, 0.235
    elif stage == "lift":
        end = """C .61 -2.94 -1.12 -2.88 -1.46 -1.67
        C -1.62 -1.10 -1.98 -.24 -1.83 .46
        L -1.65 .44
        C -1.79 -.24 -1.47 -1.07 -1.31 -1.64
        C -1.00 -2.65 .44 -2.68 .29 -1.91 Z"""
        x, y, radius = -1.74, 0.45, 0.16
    else:
        x = -0.19 + 0.083 * rub
        y = 2.105 + 0.18 * rub
        radius = 0.122
        end = f"""C .61 -2.94 -1.12 -2.88 -1.46 -1.67
        C -1.78 -.51 -1.90 {y + 0.41} {x} {y + 0.087}
        L {x} {y - 0.087}
        C -1.53 {y + 0.17} -1.58 -.53 -1.31 -1.64
        C -1.00 -2.65 .44 -2.68 .29 -1.91 Z"""
    return VGroup(shape(STEM + end), Dot([x, y, 0], radius=radius, color=BLUE))


def animate_a(scene, gesture):
    """Give the two gestures identical framing, expression and timing."""
    tail = gesture is a_tail
    clef = study(POSES[0], False)
    moving = VGroup(clef[0], clef[1]) if tail else clef[2]
    moving.become(gesture("rest"))
    rest = clef.copy()
    puzzled = clef.copy()
    puzzled[9].become(study(POSES[0], True)[9])
    for i in (4, 5, 7, 8):
        puzzled[i].shift(0.073 * UP + (0.134 if tail else 0.005) * LEFT)
    scene.add(clef)
    scene.wait(0.45)
    scene.play(Transform(clef, puzzled), run_time=0.32)
    scene.play(Transform(moving, gesture("lift")), run_time=0.34)
    scene.play(Transform(moving, gesture("touch")), run_time=0.33)

    side = -1 if tail else 1
    origin = (-0.62 if tail else 1.16) * RIGHT + 2.51 * UP
    marks = VGroup(
        Line(
            origin,
            origin + 0.085 * side * RIGHT + 0.19 * UP,
            color=palette.BRASS,
            stroke_width=3,
        ),
        Line(
            origin + 0.15 * side * RIGHT - 0.08 * UP,
            origin + 0.32 * side * RIGHT + 0.06 * UP,
            color=palette.BRASS,
            stroke_width=3,
        ),
    )

    def scratch(curve, t):
        curve.become(gesture("touch", np.sin(6 * np.pi * t)))

    def pulse(lines, t):
        lines.set_stroke(opacity=max(0, np.sin(6 * np.pi * t)) ** 2)

    eyes = VGroup(*clef[3:9])
    scene.play(
        UpdateFromAlphaFunc(moving, scratch, rate_func=linear, run_time=1.2),
        UpdateFromAlphaFunc(marks, pulse, rate_func=linear, run_time=1.2),
        Succession(
            Wait(0.57),
            eyes.animate(rate_func=there_and_back, run_time=0.19).stretch(0.05, 1),
        ),
    )
    scene.remove(marks)
    scene.wait(0.12)
    scene.play(Transform(moving, gesture("lift")), run_time=0.32)
    scene.play(Transform(moving, gesture("rest")), run_time=0.34)
    scene.play(Transform(clef, rest), run_time=0.3)
    scene.wait(0.35)


class ATailScratch(Scene):
    def construct(self):
        animate_a(self, a_tail)


class AMiddleScratch(Scene):
    """A's middle stroke extends while the tail stays relaxed."""

    def construct(self):
        clef = ClefCreature(height=5.28)

        clef.look_at(clef.eyes.get_center() + 4 * RIGHT)
        neutral = clef.copy()
        marks = VGroup(
            Line(
                [1.16, 2.51, 0], [1.245, 2.70, 0], color=palette.BRASS, stroke_width=3
            ),
            Line([1.31, 2.43, 0], [1.48, 2.57, 0], color=palette.BRASS, stroke_width=3),
        )

        def pulse(lines, t):
            u = np.clip((t - 0.3) / 0.4, 0, 1)
            lines.set_stroke(opacity=max(0, np.sin(6 * np.pi * u)) ** 2)

        self.add(clef)
        self.wait(0.45)
        self.play(clef.animate.look_at(3 * RIGHT + 5 * UP).puzzled(), run_time=0.32)
        self.play(
            clef.scratch_head(),
            UpdateFromAlphaFunc(marks, pulse, rate_func=linear, run_time=3),
            Succession(Wait(1.47), clef.blink(0.19)),
        )
        self.remove(marks)
        self.play(Transform(clef, neutral), run_time=0.3)
        self.wait(0.35)
