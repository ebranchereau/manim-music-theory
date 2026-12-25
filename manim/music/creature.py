"""The treble-clef presenter. Its inner spiral and its tail are movable strokes."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.interpolate import CubicSpline
from svgelements import Path

from manim.animation.animation import Animation, override_animation
from manim.animation.creation import Create, Uncreate
from manim.constants import DOWN, LEFT, RIGHT, UP
from manim.mobject.geometry.arc import CubicBezier, Dot, Ellipse
from manim.mobject.mobject import Mobject
from manim.mobject.svg.svg_mobject import VMobjectFromSVGPath
from manim.mobject.types.vectorized_mobject import VectorizedPoint, VGroup
from manim.typing import Point3D
from manim.utils.color import BLACK, WHITE, ParsableManimColor
from manim.utils.rate_functions import linear, there_and_back

from .bubbles import SpeechBubble, ThoughtBubble
from .clef_stroke import DrawClef, EraseClef
from .palette import CLEF

# Each drawing starts at the free tip, passes through the same fixed back
# of the clef, then follows the inside edge back to the rounded fingertip.
_BACK = """
C -1.24 -1.44 -1.74 -.28 -.68 .72
C .21 1.56 .67 1.94 .34 2.25
C -.10 2.04 -.17 1.61 -.09 1.08
C -.09 1.02 -.16 1.02 -.185 1.08
C -.42 1.82 .02 2.45 .34 2.60
C 1.23 2.06 .74 1.33 -.21 .52
C -1.34 -.44 -.99 -1.27 -.06 -1.30
"""


def _touch(rub: float) -> str:
    x, y = 0.80 - 0.04 * rub, 2.11 + 0.16 * rub
    return (
        f"""M {x} {y + 0.075}
        C {x + 0.68} {y + 0.28} 1.61 1.10 1.39 .08
        C 1.17 -.96 .71 -1.53 -.10 -1.49 """
        + _BACK
        + f"""C .55 -1.33 .96 -.77 1.12 .11
        C 1.27 .94 {x + 0.44} {y + 0.03} {x + 0.02} {y - 0.075}
        Q {x - 0.13} {y - 0.06} {x} {y + 0.075} Z"""
    )


# Unroll away from the stem, lead with the tip, then fold it toward the head.
# The same cubic segments correspond across all poses.
_REACH = (
    "M -.35 -.87 C -1.32 -.40 -.49 .26 .20 .12 C 1.57 -.20 1.00 -1.54 -.10 -1.49 "
    + _BACK
    + "C .79 -1.34 1.00 -.32 .13 -.21 C -.38 -.21 -.61 -.56 -.30 -.79 Q -.23 -.90 -.35 -.87 Z",
    "M -.54 -.16 C -.60 .20 -.16 .36 .38 .16 C 1.52 -.25 .98 -1.54 -.10 -1.49 "
    + _BACK
    + "C .76 -1.34 1.01 -.36 .28 -.15 C -.10 -.04 -.36 .02 -.42 -.17 Q -.49 -.31 -.54 -.16 Z",
    "M .21 .47 C .61 .60 1.04 .24 1.10 -.19 C 1.21 -.91 .77 -1.54 -.10 -1.49 "
    + _BACK
    + "C .60 -1.33 .96 -.82 .81 -.15 C .74 .18 .46 .35 .24 .33 Q .08 .36 .21 .47 Z",
    "M 1.10 .75 C 1.32 .52 1.38 .12 1.29 -.24 C 1.09 -1.04 .69 -1.53 -.10 -1.49 "
    + _BACK
    + "C .55 -1.33 .86 -.85 1.01 -.20 C 1.09 .15 1.09 .47 .98 .66 Q .95 .82 1.10 .75 Z",
    "M 1.51 1.51 C 1.61 1.03 1.55 .50 1.40 -.02 C 1.11 -1.00 .71 -1.53 -.10 -1.49 "
    + _BACK
    + "C .55 -1.33 .94 -.78 1.13 .05 C 1.26 .62 1.38 1.08 1.36 1.49 Q 1.42 1.65 1.51 1.51 Z",
    "M 1.25 2.12 C 1.61 1.93 1.65 1.03 1.43 .06 C 1.19 -.97 .71 -1.53 -.10 -1.49 "
    + _BACK
    + "C .55 -1.33 .96 -.77 1.15 .10 C 1.30 .88 1.45 1.74 1.18 1.98 Q 1.10 2.14 1.25 2.12 Z",
    _touch(0),
)

# Each outline starts at the free end, runs down the inside of the stroke,
# up the fixed stem, then back around the outside to the same point. Matching
# cubic handles let the terminal unroll, taper and yield against the head.
_STEM = "L -.178 1.43 L -.087 1.44 L .47 -1.88 "
_TAIL_TIMES = (0, 0.16, 0.34, 0.56, 0.77, 0.89, 0.96, 1)
_TAIL = (
    """M -.45 -1.82
    C -.32 -1.82 -.219 -1.944 -.243 -2.06
    C -.267 -2.176 -.388 -2.193 -.364 -2.31
    C -.34 -2.427 -.24 -2.495 -.10125 -2.485
    C .1175 -2.47 .355 -2.29 .29 -1.91 """
    + _STEM
    + """C .54 -2.395 .1875 -2.635 -.13375 -2.63875
    C -.39 -2.642 -.562 -2.51 -.633 -2.314
    C -.672 -2.206 -.699 -2.1 -.664 -1.986
    C -.636 -1.895 -.566 -1.82 -.45 -1.82 Z""",
    """M -1.04 -1.51
    C -.94 -1.545 -.92 -1.656 -.925 -1.77
    C -.93 -1.884 -.917 -2.025 -.807 -2.16
    C -.697 -2.295 -.50 -2.477 -.255 -2.49
    C .045 -2.506 .35 -2.325 .29 -1.91 """
    + _STEM
    + """C .55 -2.47 .118 -2.703 -.29 -2.662
    C -.61 -2.63 -.856 -2.46 -1.018 -2.20
    C -1.115 -2.044 -1.217 -1.823 -1.184 -1.63
    C -1.167 -1.532 -1.115 -1.484 -1.04 -1.51 Z""",
    """M -1.66 -.67
    C -1.585 -.683 -1.56 -.785 -1.536 -.918
    C -1.512 -1.051 -1.48 -1.36 -1.32 -1.67
    C -1.16 -1.98 -.855 -2.472 -.372 -2.49
    C -.018 -2.503 .358 -2.37 .29 -1.91 """
    + _STEM
    + """C .554 -2.534 .02 -2.7 -.413 -2.665
    C -.92 -2.624 -1.298 -2.128 -1.489 -1.723
    C -1.607 -1.472 -1.839 -1.02 -1.767 -.782
    C -1.745 -.71 -1.723 -.66 -1.66 -.67 Z""",
    """M -1.69 .63
    C -1.594 .609 -1.617 .493 -1.642 .319
    C -1.667 .145 -1.537 -.906 -1.31 -1.64
    C -1.123 -2.245 -.83 -2.51 -.368 -2.49
    C .01 -2.474 .362 -2.353 .29 -1.91 """
    + _STEM
    + """C .559 -2.531 .023 -2.687 -.40 -2.659
    C -1.023 -2.618 -1.356 -2.13 -1.48 -1.67
    C -1.61 -1.187 -1.925 -.144 -1.853 .357
    C -1.825 .552 -1.77 .647 -1.69 .63 Z""",
    """M -1.08 1.723
    C -1.019 1.672 -1.076 1.555 -1.183 1.407
    C -1.412 1.09 -1.615 -.52 -1.31 -1.64
    C -1.126 -2.316 -.793 -2.51 -.368 -2.49
    C .01 -2.472 .362 -2.353 .29 -1.91 """
    + _STEM
    + """C .559 -2.531 .023 -2.687 -.40 -2.659
    C -1.023 -2.618 -1.343 -2.177 -1.48 -1.67
    C -1.738 -.715 -1.848 .948 -1.36 1.545
    C -1.231 1.703 -1.142 1.775 -1.08 1.723 Z""",
    """M -.27 2.118
    C -.257 2.029 -.373 2.019 -.539 1.989
    C -1.431 1.828 -1.615 -.52 -1.31 -1.64
    C -1.126 -2.316 -.793 -2.51 -.368 -2.49
    C .01 -2.472 .362 -2.353 .29 -1.91 """
    + _STEM
    + """C .559 -2.531 .023 -2.687 -.40 -2.659
    C -1.023 -2.618 -1.343 -2.177 -1.48 -1.67
    C -1.77 -.597 -1.72 2.104 -.555 2.197
    C -.392 2.21 -.281 2.194 -.27 2.118 Z""",
    """M -.081 2.121
    C -.101 2.047 -.245 1.99 -.427 1.987
    C -1.425 1.971 -1.615 -.52 -1.31 -1.64
    C -1.126 -2.316 -.793 -2.51 -.368 -2.49
    C .01 -2.472 .362 -2.353 .29 -1.91 """
    + _STEM
    + """C .559 -2.531 .023 -2.687 -.40 -2.659
    C -1.023 -2.618 -1.343 -2.177 -1.48 -1.67
    C -1.77 -.597 -1.72 2.107 -.51 2.191
    C -.272 2.208 -.044 2.258 -.081 2.121 Z""",
    """M -.044 2.203
    C -.103 2.077 -.242 1.946 -.452 1.975
    C -1.442 2.112 -1.615 -.52 -1.31 -1.64
    C -1.126 -2.316 -.793 -2.51 -.368 -2.49
    C .01 -2.472 .362 -2.353 .29 -1.91 """
    + _STEM
    + """C .559 -2.531 .023 -2.687 -.40 -2.659
    C -1.023 -2.618 -1.343 -2.177 -1.48 -1.67
    C -1.77 -.597 -1.73 2.265 -.51 2.19
    C -.223 2.172 .024 2.348 -.044 2.203 Z""",
)


def _shape(spec: str, color: ParsableManimColor = WHITE) -> VMobjectFromSVGPath:
    return VMobjectFromSVGPath(
        Path(spec), fill_color=color, fill_opacity=1, stroke_width=0
    )


def _ease(t: float) -> float:
    return t * t * (3 - 2 * t)


class ClefCreature(VGroup):
    """A treble clef with eyes in the upper loop and two independent gestures.

    Use ``scene.play(clef.scratch_head())`` to scratch with the inner curl.
    The lower stroke can move separately with ``raise_tail()`` and ``lower_tail()``.
    """

    def __init__(
        self,
        color: ParsableManimColor = CLEF,
        height: float = 4,
        *,
        mood: str = "smile",
        intensity: float = 1,
        eye_color: ParsableManimColor = WHITE,
        pupil_color: ParsableManimColor = BLACK,
        mouth_color: ParsableManimColor = BLACK,
        highlight_color: ParsableManimColor = WHITE,
        **kwargs: Any,
    ) -> None:
        if height <= 0:
            raise ValueError("Height must be positive")
        outline = _shape(_TAIL[0], color)
        # Keep tail[1] as an addressable tip for gaze and tracking.
        self.tail = VGroup(outline, VectorizedPoint(outline.get_start()))
        self.curl = _shape(_REACH[0], color)
        self.eyes = VGroup()
        for side in (-1, 1):
            white = Ellipse(
                width=0.475,
                height=0.52,
                fill_color=eye_color,
                fill_opacity=1,
                stroke_color=pupil_color,
                stroke_width=0.35 * height,
            )
            pupil = VGroup(
                Dot(radius=0.131, color=pupil_color),
                Dot(0.045 * UP - 0.047 * RIGHT, radius=0.038, color=highlight_color),
            )
            self.eyes.add(
                VGroup(white, pupil).shift((0.21 + 0.253 * side) * RIGHT + 1.63 * UP)
            )
        self.mouth = CubicBezier(
            LEFT, DOWN, DOWN, RIGHT, color=mouth_color, stroke_width=0.8 * height
        )
        # These points follow the same affine transforms as the drawing, even
        # while the eyes blink or the lower stroke moves.
        self._anchors = VGroup(
            VectorizedPoint(), VectorizedPoint(RIGHT), VectorizedPoint(UP)
        )
        super().__init__(
            self.tail, self.curl, self.eyes, self.mouth, self._anchors, **kwargs
        )
        # A sub-animation can bring the curl to the front of the scene.
        self.eyes.set_z_index(self.z_index + 1)
        self.mouth.set_z_index(self.z_index + 1)
        self.express(mood, intensity=intensity)
        self.center().scale_to_fit_height(height)

    def _frame(self) -> tuple[Point3D, Point3D, Point3D]:
        origin, right, up = (point.get_center() for point in self._anchors)
        return origin, right - origin, up - origin

    def _place(self, points: np.ndarray) -> np.ndarray:
        origin, x, y = self._frame()
        return origin + points[:, :2] @ np.array([x, y])

    def look_at(self, target: Point3D | Mobject) -> ClefCreature:
        """Aim both pupils at a point in the scene."""
        if isinstance(target, Mobject):
            target = target.get_center()
        for white, pupil in self.eyes:
            direction = np.array(target) - white.get_center()
            direction[2] = 0
            offset = direction / max(np.linalg.norm(direction), white.width)
            pupil.move_to(white.get_center() + 0.20 * white.width * offset)
        return self

    def _expression(self, bend: float, tilt: float) -> ClefCreature:
        controls = np.array([[-0.13, 0], [-0.07, bend], [0.07, bend], [0.13, tilt]])
        controls[:, 1] -= (controls[:, 1].min() + controls[:, 1].max()) / 2
        self.mouth.set_points(self._place(controls + [0.24, 1.235]))
        return self

    def express(self, mood: str, *, intensity: float = 1) -> ClefCreature:
        """Pose the face in the clef's local coordinates, retaining the current gaze."""
        poses = {
            "neutral": (1, 1, 0, 0),
            "smile": (1, 1, -0.095, 0),
            "puzzled": (1, 1, 0.078, -0.028),
            "curious": (0.83, 1.14, -0.032, 0.049),
            "focused": (0.74, 0.74, 0.015, 0),
            "surprised": (1.13, 1.13, 0, 0),
            "delighted": (0.84, 0.84, -0.16, 0.015),
        }
        if mood not in poses or not 0 <= intensity <= 1:
            raise ValueError(
                f"Choose a mood from {tuple(poses)} and intensity in [0,1]"
            )
        left, right, bend, tilt = poses[mood]
        origin, x, y = self._frame()
        for (white, pupil), side, opening in zip(
            self.eyes, (-1, 1), (left, right), strict=True
        ):
            offset = pupil.get_center() - white.get_center()
            height = 1 + (opening - 1) * intensity
            points = Ellipse(width=0.475, height=0.52 * height).points
            center = (
                origin + (0.21 + 0.253 * side) * x + (1.63 + 0.12 * (height - 1)) * y
            )
            white.set_points(center + points[:, :2] @ np.array([x, y]))
            pupil.move_to(center + offset)
        self._expression(bend * intensity, tilt * intensity)
        if mood == "surprised" and intensity:
            oval = Ellipse(width=0.18, height=0.18 * intensity)
            self.mouth.set_points(self._place(oval.points[:, :2] + [0.24, 1.19]))
        return self

    def smile(self) -> ClefCreature:
        return self.express("smile")

    def puzzled(self) -> ClefCreature:
        return self.express("puzzled")

    def say(self, content, **kwargs) -> SpeechBubble:
        """Make a dialogue bubble for this character."""
        return SpeechBubble(self, content, **kwargs)

    def think(self, content, **kwargs) -> ThoughtBubble:
        """Make a thought bubble for this character."""
        return ThoughtBubble(self, content, **kwargs)

    def nod(self, run_time: float = 0.9, **kwargs) -> ClefGesture:
        return ClefGesture(self, "nod", run_time=run_time, **kwargs)

    def shake(self, run_time: float = 1, **kwargs) -> ClefGesture:
        return ClefGesture(self, "shake", run_time=run_time, **kwargs)

    def wave(self, run_time: float = 2, **kwargs) -> ClefWave:
        return ClefWave(self, run_time=run_time, **kwargs)

    @override_animation(Create)
    def appear(self, run_time: float = 2.2, **kwargs: Any) -> DrawClef:
        """Write the clef from the center of the curl to the end of the tail."""
        return DrawClef(self, run_time=run_time, **kwargs)

    @override_animation(Uncreate)
    def disappear(self, run_time: float = 1.85, **kwargs: Any) -> EraseClef:
        """Retrace the same curves in reverse."""
        return EraseClef(self, run_time=run_time, **kwargs)

    def blink(self, run_time: float = 0.22, **kwargs: Any) -> ClefBlink:
        """Close and reopen the eyes."""
        return ClefBlink(self, run_time=run_time, **kwargs)

    def scratch_head(self, run_time: float = 3, **kwargs: Any) -> ScratchHead:
        """Scratch with the middle curl."""
        return ScratchHead(self, run_time=run_time, **kwargs)

    def raise_tail(self, run_time: float = 1, **kwargs: Any) -> RaiseTail:
        """Lift the independent lower stroke."""
        return RaiseTail(self, run_time=run_time, **kwargs)

    def lower_tail(self, run_time: float = 1, **kwargs: Any) -> LowerTail:
        """Return the lower stroke to rest."""
        return LowerTail(self, run_time=run_time, **kwargs)


class ClefBlink(Animation):
    """Blink in the clef's local coordinates, preserving its gaze."""

    def __init__(
        self, clef: ClefCreature, run_time: float = 0.22, **kwargs: Any
    ) -> None:
        self.clef = clef
        kwargs.setdefault("rate_func", linear)
        super().__init__(clef.eyes, run_time=run_time, **kwargs)

    def interpolate_mobject(self, alpha: float) -> None:
        amount = 0.95 * there_and_back(self.get_sub_alpha(alpha, 0, 1))
        origin, x, y = self.clef._frame()
        axis = y / max(np.linalg.norm(y), 1e-12)
        center = origin + 1.63 * y
        for eye, start in zip(
            self.mobject.family_members_with_points(),
            self.starting_mobject.family_members_with_points(),
            strict=True,
        ):
            offsets = (start.points - center) @ axis
            eye.set_points(start.points - amount * offsets[:, None] * axis)


class ScratchHead(Animation):
    """Unroll the middle curl, scratch and retrace the reach.

    Parameters
    ----------
    clef
        Character to animate. Its tail and eyes can animate independently.
    scratches
        Number of strokes during contact.
    run_time
        Duration in seconds, including the reach and return.
    """

    def __init__(
        self,
        clef: ClefCreature,
        *,
        scratches: int = 3,
        run_time: float = 3,
        **kwargs: Any,
    ) -> None:
        if type(scratches) is not int or scratches < 1:
            raise ValueError("scratches must be a positive integer")
        self.clef = clef
        self.scratches = scratches
        self.reach = CubicSpline(
            [0, 0.17, 0.37, 0.57, 0.76, 0.91, 1],
            [_shape(p).points for p in _REACH],
            bc_type="natural",
        )
        self.stroke = _shape(_touch(1)).points - self.reach(1)
        kwargs.setdefault("rate_func", linear)
        super().__init__(clef.curl, run_time=run_time, **kwargs)

    def interpolate_mobject(self, alpha: float) -> None:
        t = self.get_sub_alpha(alpha, 0, 1)
        travel = min(t, 1 - t)
        if travel < 0.3:
            points = self.reach(_ease(travel / 0.3))
        else:
            u = (t - 0.3) / 0.4
            envelope = _ease(
                min(1, u * 4 * self.scratches, (1 - u) * 4 * self.scratches)
            )
            points = self.reach(1) + self.stroke * envelope * np.sin(
                2 * self.scratches * np.pi * u
            )
        self.clef.curl.set_points(self.clef._place(points))


class RaiseTail(Animation):
    """Uncurl the lower stroke and lift its tip up the left side."""

    def __init__(self, clef: ClefCreature, run_time: float = 1, **kwargs: Any) -> None:
        self.clef = clef
        self.path = CubicSpline(
            _TAIL_TIMES, [_shape(p).points for p in _TAIL], bc_type="natural"
        )
        kwargs.setdefault("rate_func", _ease)
        super().__init__(clef.tail, run_time=run_time, **kwargs)

    def interpolate_mobject(self, alpha: float) -> None:
        u = self.get_sub_alpha(alpha, 0, 1)
        tail = self.clef.tail
        tail[0].set_points(self.clef._place(self.path(u)))
        tail[1].move_to(tail[0].get_start())


class LowerTail(RaiseTail):
    """Return a raised tail to rest along the same path."""

    def interpolate_mobject(self, alpha: float) -> None:
        super().interpolate_mobject(1 - alpha)


class ClefGesture(Animation):
    """Nod or shake from the base, then return to the exact starting pose."""

    def __init__(
        self,
        clef: ClefCreature,
        gesture: str,
        *,
        cycles: int = 2,
        amount: float = 0.08,
        **kwargs,
    ):
        if (
            gesture not in ("nod", "shake")
            or type(cycles) is not int
            or cycles < 1
            or not 0 <= amount < 1
        ):
            raise ValueError(
                "Choose nod or shake, positive cycles and an amount in [0,1)"
            )
        self.gesture, self.cycles, self.amount = gesture, cycles, amount
        kwargs.setdefault("rate_func", linear)
        super().__init__(clef, **kwargs)

    def interpolate_mobject(self, alpha):
        t = self.get_sub_alpha(alpha, 0, 1)
        origin, x, y = self.starting_mobject._frame()
        axis = np.linalg.pinv(np.array([x, y]))[:, 1]
        phase = 2 * np.pi * self.cycles * t
        if self.gesture == "nod":
            shift = -y * (1 - np.cos(phase)) * 0.5
        else:
            shift = x * np.sin(phase) * np.sin(np.pi * t)
        for part, base in zip(
            self.mobject.family_members_with_points(),
            self.starting_mobject.family_members_with_points(),
            strict=True,
        ):
            weight = (base.points - origin) @ axis + 2.6
            part.set_points(base.points + self.amount * weight[:, None] * shift)


class ClefWave(RaiseTail):
    """Unroll the tail partway and flex its free end to wave."""

    def __init__(
        self,
        clef: ClefCreature,
        *,
        waves: int = 2,
        amplitude: float = 0.44,
        reach: float = 0.29,
        run_time: float = 2,
        **kwargs,
    ):
        if (
            type(waves) is not int
            or waves < 1
            or not 0 <= amplitude <= 1
            or not 0 < reach < 0.5
        ):
            raise ValueError(
                "Choose positive waves, amplitude in [0,1] and reach in (0,0.5)"
            )
        self.waves, self.amplitude, self.reach = waves, amplitude, reach
        kwargs.setdefault("rate_func", linear)
        super().__init__(clef, run_time=run_time, **kwargs)

    def interpolate_mobject(self, alpha):
        t = self.get_sub_alpha(alpha, 0, 1)
        travel = _ease(min(1, t / self.reach, (1 - t) / self.reach))
        points = self.path(0.65 * travel)
        u = np.clip((t - self.reach) / (1 - 2 * self.reach), 0, 1)
        swing = self.amplitude * np.sin(2 * np.pi * u * self.waves) * np.sin(np.pi * u)
        # Keep the stem fixed. Both edges of the free stroke bend together.
        weight = (
            np.clip((-points[:, 0] - 0.64) * 1.5, 0, 1)
            * np.clip((points[:, 1] + 1.7) / 2.8, 0, 1) ** 2
        )
        points[:, 0] += swing * weight
        tail = self.clef.tail
        tail[0].set_points(self.clef._place(points))
        tail[1].move_to(tail[0].get_start())
