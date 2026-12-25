"""Planar camera framing and note-aware transitions for lesson diagrams."""

from __future__ import annotations

from math import isfinite

import numpy as np
from scipy.optimize import linear_sum_assignment

from manim.animation.animation import Animation
from manim.animation.composition import AnimationGroup
from manim.animation.fading import FadeIn, FadeOut
from manim.animation.transform import Transform
from manim.constants import ORIGIN, UP
from manim.mobject.geometry.arc import Dot
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup
from manim.utils.paths import path_along_arc
from manim.utils.rate_functions import smoothstep

from .harmony import Chord, Scale
from .link import MusicLink, _midi
from .palette import BRASS, STAGE
from .theory import GuitarNote, _pitch_class, pitch_name
from .timing import _positive
from .zoom import _Layer


class LessonCamera:
    """Return normal Transform animations on a scene's two-dimensional camera frame.

    The opening frame is the wide shot. Offsets and padding are measured
    in the original screen coordinates, so the margins survive a zoom.
    """

    def __init__(
        self, camera, *, layout=None, padding=0.28, run_time=1.4, **animation_config
    ):
        self.frame = camera.frame
        self.layout = layout
        self.padding = padding
        self.settings = {"run_time": run_time, **animation_config}
        self._frames = {}
        self.mark("wide")

    def mark(self, name):
        """Remember the camera's current pose under a reusable name."""
        self._frames[name] = self.frame.copy()
        return self

    def _move(self, target, options):
        return Transform(self.frame, target, **{**self.settings, **options})

    def recall(self, name, **kwargs):
        """Move back to a named framing."""
        return self._move(self._frames[name].copy(), kwargs)

    def wide(self, **kwargs):
        return self.recall("wide", **kwargs)

    def _frame_on(self, center, scale, offset, options):
        anchor = self.layout.center if self.layout is not None else ORIGIN
        frame = self._frames["wide"].copy().scale(scale)
        frame.move_to(center - scale * (anchor + np.asarray(offset)))
        return self._move(frame, options)

    def focus(self, *targets, padding=None, zoom=1, offset=ORIGIN, **kwargs):
        """Fit one or more objects into the diagram area. Positive offsets move them right or up."""
        if not targets:
            raise ValueError("A focus shot needs at least one target")
        pad = self.padding if padding is None else padding
        if not isfinite(pad) or pad < 0:
            raise ValueError("Padding must be nonnegative and finite")
        region = self.layout if self.layout is not None else self._frames["wide"]
        w = _positive(region.width - 2 * pad, "Available width")
        h = _positive(region.height - 2 * pad, "Available height")
        left = min(obj.get_left()[0] for obj in targets)
        right = max(obj.get_right()[0] for obj in targets)
        top = max(obj.get_top()[1] for obj in targets)
        bottom = min(obj.get_bottom()[1] for obj in targets)
        center = np.array([(left + right) / 2, (top + bottom) / 2, 0])
        scale = _positive(
            max((right - left) / w, (top - bottom) / h), "Target size"
        ) / _positive(zoom, "Zoom")
        return self._frame_on(center, scale, offset, kwargs)

    def close_up(self, target, *, zoom=2, offset=ORIGIN, **kwargs):
        """Center a subject at a fixed magnification relative to the wide frame."""
        return self._frame_on(
            target.get_center(), 1 / _positive(zoom, "Zoom"), offset, kwargs
        )

    def pan_to(self, target, *, offset=ORIGIN, **kwargs):
        """Keep the current magnification and move the center to another object."""
        return self._frame_on(
            target.get_center(),
            self.frame.width / self._frames["wide"].width,
            offset,
            kwargs,
        )


def _anchors(view, match, notes):
    link = MusicLink(view, match=match)
    selected = None if notes is None else MusicLink._selection(notes)
    anchors = []
    for obj, note, _, _ in link._targets():
        if selected is not None and not any(
            link._matches(key[0], note) for key in selected
        ):
            continue
        if getattr(obj, "music_visibility", 1) > 0:
            anchors.append((obj, note))
    return anchors


def _pairs(source, target, match, notes):
    """Match repeated pitches once each, minimizing total travel distance."""
    left = _anchors(source, match, notes)
    right = _anchors(target, match, notes)
    if not left or not right:
        return []
    link = MusicLink(match=match)
    costs = np.array(
        [
            [
                np.linalg.norm(a.get_center() - b.get_center())
                if link._matches(x, y)
                else np.inf
                for b, y in right
            ]
            for a, x in left
        ]
    )
    valid = np.isfinite(costs)
    penalty = (1 + costs[valid].max(initial=0)) * (min(costs.shape) + 1)
    rows, cols = linear_sum_assignment(np.where(valid, costs, penalty))
    return [
        (left[i][0], right[j][0], left[i][1])
        for i, j in zip(rows, cols, strict=True)
        if valid[i, j]
    ]


class _CarryNotes(Animation):
    def __init__(
        self,
        pairs,
        *,
        path_arc,
        spread,
        radius,
        color,
        colors,
        show_labels,
        flats,
        text_color,
        text_config,
        z_index,
    ):
        self.pairs = pairs
        self.spread = spread
        self.path = path_along_arc(path_arc)
        palette = {_pitch_class(name): paint for name, paint in (colors or {}).items()}
        markers = VGroup()
        for source, _, note in pairs:
            pitch = _midi(note)
            name = pitch if isinstance(pitch, str) else pitch_name(pitch, flats=flats)
            dot = Dot(radius=radius, color=palette.get(_pitch_class(pitch), color))
            token = VGroup(dot)
            if show_labels:
                label = Text(
                    name.replace("b", "♭").replace("#", "♯"),
                    **{"color": text_color, **(text_config or {})},
                )
                label.scale(min(radius / label.height, 1.52 * radius / label.width))
                token.add(label.move_to(dot))
            markers.add(token.move_to(source))
        self.layers = [_Layer(token) for token in markers.set_z_index(z_index)]
        for layer in self.layers:
            layer.reveal(0)
        super().__init__(markers, remover=True)

    def begin(self):
        self.positions = [
            (a.get_center()[None, :], b.get_center()[None, :]) for a, b, _ in self.pairs
        ]
        super().begin()

    def interpolate_mobject(self, alpha):
        count = len(self.layers)
        for i, (layer, (start, end)) in enumerate(
            zip(self.layers, self.positions, strict=True)
        ):
            delay = self.spread * i / max(1, count - 1)
            t = np.clip((alpha - delay) / (1 - self.spread if count > 1 else 1), 0, 1)
            layer.mob.move_to(self.path(start, end, self.rate_func(t))[0])
            layer.reveal(smoothstep(min(1, t * 5, (1 - t) * 5)))


class DiagramTransition(AnimationGroup):
    """Crossfade diagrams and carry common pitches between their musical anchors.

    The target remains a fully interactive diagram. Match by sounding MIDI,
    pitch class, or guitar position, with optional pitch and color selection.
    """

    def __init__(
        self,
        source,
        target,
        *,
        match="pitch",
        notes=None,
        path_arc=0.62,
        spread=0.17,
        radius=0.19,
        color=BRASS,
        colors=None,
        show_labels=True,
        flats=False,
        fade_fraction=0.55,
        text_color=STAGE,
        text_config=None,
        z_index=20,
        carry=True,
        shift=0.16 * UP,
        run_time=1.65,
        **kwargs,
    ):
        if source is target:
            raise ValueError("Use separate source and target diagrams")
        if not 0 <= spread < 1 or not isfinite(path_arc) or abs(path_arc) >= 2 * np.pi:
            raise ValueError(
                "Use a spread in [0,1) and an arc smaller than a full turn"
            )
        _positive(radius, "Marker radius")
        if isinstance(notes, (Chord, Scale, GuitarNote, str, int)):
            notes = (notes,)
        if notes is not None:
            notes = tuple(notes)
        self.pairs = _pairs(source, target, match, notes) if carry else []
        if not 0 < fade_fraction <= 1:
            raise ValueError("Choose a fade fraction in (0, 1]")
        fraction = fade_fraction if self.pairs else 1
        actions = [
            FadeOut(
                source,
                shift=shift,
                rate_func=lambda t: smoothstep(min(1, t / fraction)),
            ),
            FadeIn(
                target,
                shift=shift,
                rate_func=lambda t: smoothstep(max(0, 1 - (1 - t) / fraction)),
            ),
        ]
        if self.pairs:
            # Read both sets of anchors before FadeIn shifts its target.
            actions.insert(
                0,
                _CarryNotes(
                    self.pairs,
                    path_arc=path_arc,
                    spread=spread,
                    radius=radius,
                    color=color,
                    colors=colors,
                    show_labels=show_labels,
                    flats=flats,
                    text_color=text_color,
                    text_config=text_config,
                    z_index=z_index,
                ),
            )
        super().__init__(*actions, run_time=run_time, **kwargs)
