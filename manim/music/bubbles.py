"""Vector dialogue bubbles anchored to a presenter or a diagram."""

from __future__ import annotations

from math import isfinite

import numpy as np

from manim.animation.fading import FadeIn, FadeOut
from manim.constants import DOWN, LEFT, RIGHT, UP
from manim.mobject.geometry.arc import Circle, Ellipse
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup, VMobject

from .palette import PAPER, STAGE
from .timing import _positive


def _anchor(speaker):
    return getattr(speaker, "eyes", speaker).get_center()


class _Bubble(VGroup):
    def __init__(
        self,
        speaker,
        content,
        *,
        side="auto",
        gap=0.48,
        rise=0.45,
        padding=0.24,
        max_width=5.5,
        max_height=2.1,
        font_size=32,
        text_color=PAPER,
        text_config=None,
        stroke_color=PAPER,
        stroke_width=2.2,
        fill_color=STAGE,
        fill_opacity=0.96,
        follow=True,
        **kwargs,
    ):
        super().__init__(**kwargs)
        if isinstance(side, str):
            if side == "auto":
                side = "left" if speaker.get_x() > 0 else "right"
            if side not in ("left", "right"):
                raise ValueError("Choose left, right or auto")
            side = LEFT if side == "left" else RIGHT
        if not (np.array_equal(side, LEFT) or np.array_equal(side, RIGHT)):
            raise ValueError("Choose LEFT or RIGHT")
        if (
            any(not isfinite(x) or x < 0 for x in (gap, rise, padding, stroke_width))
            or not 0 <= fill_opacity <= 1
        ):
            raise ValueError(
                "Choose nonnegative bubble dimensions and opacity in [0,1]"
            )
        self.side = np.array(side)
        self._last = _anchor(speaker)
        if isinstance(content, str):
            if not content.strip():
                raise ValueError("A bubble needs visible content")
            content = Text(
                content,
                **{"color": text_color, "font_size": font_size, **(text_config or {})},
            )
        if not isinstance(content, VMobject) or not content.width or not content.height:
            raise ValueError("Use text or a nonempty vector object")
        self.content = content
        factor = self._inset
        width = _positive(max_width / factor - 2 * padding, "Available text width")
        height = _positive(max_height / factor - 2 * padding, "Available text height")
        content.scale(min(1, width / content.width, height / content.height))
        w, h = (
            factor * (content.width + 2 * padding),
            factor * (content.height + 2 * padding),
        )
        start = self._last + self.side * (speaker.width / 2 + 0.07)
        self.body, self.tail = self._outline(
            start,
            gap,
            rise,
            w,
            h,
            {
                "stroke_color": stroke_color,
                "stroke_width": stroke_width,
                "fill_color": fill_color,
                "fill_opacity": fill_opacity,
            },
        )
        content.move_to(start + self.side * (gap + w / 2) + UP * (rise + h / 2))
        self.add(self.body, self.tail, content)
        self.set_z_index(self.z_index)
        if follow:

            def track(bubble):
                point = _anchor(speaker)
                bubble.shift(point - bubble._last)
                bubble._last = point

            self.add_updater(track)

    def appear(self, *, scale=0.83, shift=0.13 * UP, run_time=0.7, **kwargs):
        return FadeIn(self, scale=scale, shift=shift, run_time=run_time, **kwargs)

    def dismiss(self, *, scale=0.85, shift=0.1 * DOWN, run_time=0.5, **kwargs):
        return FadeOut(self, scale=scale, shift=shift, run_time=run_time, **kwargs)


class SpeechBubble(_Bubble):
    """A rounded speech balloon with a curved pointer built into its outline."""

    _inset = 1

    def __init__(
        self, speaker, content, *, corner_radius=0.24, tail_width=0.42, **kwargs
    ):
        self.corner_radius = _positive(corner_radius, "Corner radius")
        self.tail_width = _positive(tail_width, "Tail width")
        super().__init__(speaker, content, **kwargs)

    def _outline(self, tip, gap, rise, w, h, style):
        def p(x, y):
            return tip + (gap + x) * self.side + (rise + y) * UP

        r = min(w / 5, h / 2, self.corner_radius)
        a = r + 0.03 * w
        b = a + min(self.tail_width, 0.44 * w)
        body = VMobject(**style)
        body.start_new_path(p(r, 0)).add_line_to(p(a, 0))
        body.add_quadratic_bezier_curve_to(p(a * 0.77, -rise * 0.7), tip)
        body.add_quadratic_bezier_curve_to(p(b * 0.6, -rise), p(b, 0))
        body.add_line_to(p(w - r, 0)).add_quadratic_bezier_curve_to(p(w, 0), p(w, r))
        body.add_line_to(p(w, h - r)).add_quadratic_bezier_curve_to(
            p(w, h), p(w - r, h)
        )
        body.add_line_to(p(r, h)).add_quadratic_bezier_curve_to(p(0, h), p(0, h - r))
        body.add_line_to(p(0, r)).add_quadratic_bezier_curve_to(p(0, 0), p(r, 0))
        return body, VGroup()


class ThoughtBubble(_Bubble):
    """An ellipse joined to its owner by a trail of growing circles."""

    _inset = 1.27

    def __init__(self, speaker, content, *, dots=3, dot_radius=0.12, **kwargs):
        if type(dots) is not int or dots < 1:
            raise ValueError("Choose at least one thought dot")
        self.dots = dots
        self.dot_radius = _positive(dot_radius, "Dot radius")
        super().__init__(speaker, content, **kwargs)

    def _outline(self, tip, gap, rise, w, h, style):
        center = tip + self.side * (gap + w / 2) + UP * (rise + h / 2)
        body = Ellipse(width=w, height=h, **style).move_to(center)
        tail = VGroup()
        edge = center - 0.5 * (self.side * w + UP * h) / np.sqrt(2)
        step = (edge - tip) / (self.dots + 0.5)
        for i in range(self.dots):
            radius = min(self.dot_radius, 0.4 * np.linalg.norm(step)) * (
                0.46 + 0.54 * (i + 1) / self.dots
            )
            tail.add(Circle(radius=radius, **style).move_to(tip + (i + 0.5) * step))
        return body, tail
