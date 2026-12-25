"""Write a treble clef along the paired edges of its calligraphic strokes."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from manim.animation.animation import Animation
from manim.mobject.types.vectorized_mobject import VMobject
from manim.utils.bezier import partial_bezier_points
from manim.utils.rate_functions import smoothstep

from .palette import PAPER
from .zoom import _Layer

if TYPE_CHECKING:
    from .creature import ClefCreature


class _Ribbon:
    """Trace the two edges in parallel, measuring travel along their midpoint."""

    def __init__(self, path, *, stem=False):
        self.path = path
        self.original = path.points.copy()
        curves = self.original.reshape(-1, 4, 3)
        # Both outlines have five cubics on either side. The stem starts
        # at its hand, so start at the shoulder where it meets the loop.
        if stem:
            curves = np.roll(curves, -6, axis=0)
        self.left = curves[:5]
        self.right = curves[-2:-7:-1, ::-1]
        self.start = curves[-1]
        self.end = np.repeat(curves[4, -1:], 4, axis=0) if stem else curves[5]
        u = np.linspace(0, 1, 65)
        basis = np.array(
            [(1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u**3]
        )
        self.samples = np.linspace(0, len(self.left), len(self.left) * (len(u) - 1) + 1)
        self.edges = []
        for edge in (self.left, self.right):
            points = np.einsum("ijk,jt->itk", edge, basis)
            self.edges.append(np.vstack([points[:, :-1].reshape(-1, 3), edge[-1, -1]]))
        self.center = (self.edges[0] + self.edges[1]) / 2
        self.dist = np.r_[
            0, np.cumsum(np.linalg.norm(np.diff(self.center, axis=0), axis=1))
        ]
        self.length = self.dist[-1]

    def draw(self, distance, tip):
        if distance <= 0:
            self.path.clear_points()
            return
        if distance >= self.length * (1 - 1e-12):
            self.path.set_points(self.original.copy())
            return
        progress = np.interp(distance, self.dist, self.samples)
        index = min(4, int(progress))
        t = progress - index
        a = partial_bezier_points(self.left[index], 0, t)
        b = partial_bezier_points(self.right[index], 0, t)
        # The brush turns with the local tangents. Blend into the existing
        # terminal rather than attaching a fixed-size circle to the end.
        reach = min(
            np.linalg.norm(a[-1] - b[-1]) * tip, distance, self.length - distance
        )
        cap = np.array([a[-1], a[-1], b[-1], b[-1]])
        for i, edge in ((1, self.left[index]), (2, self.right[index])):
            tangent = np.array([(1 - t) ** 2, 2 * t * (1 - t), t**2]) @ np.diff(
                edge, axis=0
            )
            cap[i] += reach * tangent / max(1e-12, np.linalg.norm(tangent))
        if index == 4:
            cap[1:3] += smoothstep(t) * (self.end[1:3] - self.end[[0, 3]])
        self.path.set_points(
            np.vstack(
                [
                    self.left[:index].reshape(-1, 3),
                    a,
                    cap,
                    b[::-1],
                    self.right[:index].reshape(-1, 3)[::-1],
                    self.start,
                ]
            )
        )

    def highlight(self, mark, distance, length, strength):
        # A tapered sliver of reflected light following the moving pen.
        start = max(0, distance - length)
        stop = min(self.length, distance)
        if stop <= start or not strength:
            mark.clear_points()
            return
        s = np.linspace(start, stop, 40)
        left, right = [
            np.stack([np.interp(s, self.dist, col) for col in edge.T], axis=1)
            for edge in self.edges
        ]
        mid = (left + right) / 2
        u = (s - start) / (stop - start)
        weight = (u**2 * (1 - u) * 6.75)[:, None]
        delta = (left - right) * 0.33 * weight
        mark.set_points_as_corners(
            np.vstack([mid + delta, (mid - delta)[::-1], mid[0]])
        )
        mark.set_fill(opacity=strength * min(1, (stop - start) / length))


class DrawClef(Animation):
    """Trace the inner spiral, upper loop, stem and flexible tail, then open the eyes."""

    def __init__(
        self,
        clef: ClefCreature,
        *,
        run_time: float = 2.2,
        tip: float = 0.55,
        highlight=PAPER,
        highlight_opacity: float = 0.72,
        trail: float = 0.10,
        face_start: float = 0.70,
        eye_lag: float = 0.12,
        **kwargs,
    ):
        if not (0 <= tip <= 1 and 0 <= trail <= 1 and 0 <= highlight_opacity <= 1):
            raise ValueError("Tip, trail and highlight opacity must be in [0,1]")
        if not 0 <= face_start < 1 or not 0 <= eye_lag < 1:
            raise ValueError("Face start and eye lag must be in [0,1)")
        self.tip = tip
        self.trail = trail
        self.highlight = highlight
        self.highlight_opacity = highlight_opacity
        self.face_start = face_start
        self.eye_lag = eye_lag
        kwargs.setdefault("rate_func", smoothstep)
        kwargs.setdefault("introducer", True)
        super().__init__(clef, run_time=run_time, **kwargs)

    def begin(self):
        clef = self.mobject
        self.curl = _Ribbon(clef.curl)
        self.stem = _Ribbon(clef.tail[0], stem=True)
        # Start the stem as the curl crosses its top, hiding the join.
        near = np.linalg.norm(self.curl.center - self.stem.center[0], axis=1)
        self.join = self.curl.dist[np.argmin(near)]
        self.length = self.join + self.stem.length
        self.ink = _Layer(clef.curl)
        self.face = [_Layer(part) for part in (*clef.eyes, clef.mouth)]
        self.marks = []
        if self.highlight is not None and self.trail and self.highlight_opacity:
            for ribbon in (self.curl, self.stem):
                mark = VMobject(stroke_width=0, fill_color=self.highlight)
                mark.set_z_index(ribbon.path.z_index)
                if ribbon.path.is_fixed_in_frame:
                    mark.fix_in_frame()
                self.marks.append(mark)
        super().begin()
        clef.add(*self.marks)

    def _face(self, t):
        clef = self.mobject
        old = self.starting_mobject
        progress = np.clip((t - self.face_start) / (1 - self.face_start), 0, 1)
        _, x, y = old._frame()
        axis = np.linalg.pinv(np.array([x, y]))[:, 1]
        for i, (eye, base) in enumerate(zip(clef.eyes, old.eyes, strict=True)):
            u = np.clip((progress - i * self.eye_lag) / (1 - self.eye_lag), 0, 1)
            self.face[i].reveal(smoothstep(min(1, u * 3)))
            opening = smoothstep(u) + 0.23 * np.sin(np.pi * u) ** 2
            center = base[0].get_center()
            for part, source in zip(
                eye.family_members_with_points(),
                base.family_members_with_points(),
                strict=True,
            ):
                vertical = (source.points - center) @ axis
                part.set_points(source.points + (opening - 1) * vertical[:, None] * y)
        smile = smoothstep(progress)
        self.face[-1].reveal(smile)
        clef.mouth.pointwise_become_partial(old.mouth, 0, smile)

    def interpolate_mobject(self, alpha):
        t = float(np.clip(self.get_sub_alpha(alpha, 0, 1), 0, 1))
        distance = self.length * t
        # Feather the rounded starting cap over the first 1.5% of the path.
        self.ink.reveal(smoothstep(min(1, t / 0.015)))
        self.curl.draw(distance, self.tip)
        self.stem.draw(distance - self.join, self.tip)
        if self.marks:
            for ribbon, mark, s in (
                (self.curl, self.marks[0], distance),
                (self.stem, self.marks[1], distance - self.join),
            ):
                power = self.highlight_opacity * ribbon.path.get_fill_opacity()
                ribbon.highlight(
                    mark,
                    s,
                    self.length * self.trail,
                    power * smoothstep(min(1, (1 - t) * 15)),
                )
        self._face(t)

    def finish(self):
        super().finish()
        self.mobject.remove(*self.marks)


class EraseClef(DrawClef):
    """Close the eyes and unwind back to the tip of the inner spiral."""

    def __init__(self, clef: ClefCreature, *, run_time: float = 1.85, **kwargs):
        kwargs.setdefault("reverse_rate_function", True)
        kwargs.setdefault("introducer", False)
        kwargs.setdefault("remover", True)
        super().__init__(clef, run_time=run_time, **kwargs)

    def clean_up_from_scene(self, scene):
        super().clean_up_from_scene(scene)
        if self.is_remover():
            # Restore the original geometry offstage for the next entrance.
            self.ink.reveal(1)
            self.curl.path.set_points(self.curl.original.copy())
            self.stem.path.set_points(self.stem.original.copy())
            self._face(1)
