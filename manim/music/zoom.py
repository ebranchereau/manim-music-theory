"""Animations of a fretboard's musical contents inside a fixed frame."""

from __future__ import annotations

from typing import Any

import numpy as np

from manim.animation.animation import Animation
from manim.constants import ORIGIN
from manim.mobject.geometry.arc import Dot
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup, VMobject
from manim.utils.rate_functions import linear, smootherstep, smoothstep

from .guitar import Fretboard, FretMarker, _inlay_offsets
from .harmony import Box, Chord, Scale
from .palette import SLATE


class _Layer:
    """Snapshot paints once so seeking or reversing never compounds a fade."""

    def __init__(self, mob: VMobject):
        self.mob = mob
        self.paints = [
            (part, part.fill, part.stroke, part.background_stroke)
            for part in mob.family_members_with_points()
        ]
        self.opacity = 1.0

    def reveal(self, opacity: float) -> None:
        if self.opacity == opacity:
            return
        self.opacity = opacity
        for part, fill, stroke, background in self.paints:
            part.fill = fill
            part.stroke = stroke
            part.background_stroke = background
            if opacity < 1:
                part.fade(1 - opacity, family=False)


class ChangeFretPattern(Animation):
    """Fade between note maps, keeping common markers stationary."""

    def __init__(
        self,
        board: Fretboard,
        pattern: Scale | Chord | None,
        *,
        box: Box | None = None,
        labels: str = "notes",
        **kwargs: Any,
    ):
        self.board = board
        self.pattern = board._pattern_for(pattern, box, labels)
        self.labels = labels
        super().__init__(board, **kwargs)

    def begin(self) -> None:
        board = self.board
        self.old = (board.pattern, board.pattern_labels, list(board.markers))
        board.set_pattern(self.pattern, labels=self.labels)

        # Match by string and fret, not by repeated pitch names.
        def identity(marker):
            return marker.note, marker[1].text, marker[0].get_fill_color().to_hex()

        existing = {identity(m): m for m in self.old[2]}
        self.new = [existing.get(identity(m), m) for m in board.markers]
        self.entering = [_Layer(m) for m in self.new if m not in self.old[2]]
        self.leaving = [_Layer(m) for m in self.old[2] if m not in self.new]
        board.markers.submobjects = [*self.new, *(x.mob for x in self.leaving)]
        super().begin()

    def interpolate_mobject(self, alpha: float) -> None:
        self.progress = min(1.0, max(0.0, self.get_sub_alpha(alpha, 0, 1)))
        for layer in self.leaving:
            layer.reveal(1 - self.progress)
        for layer in self.entering:
            layer.reveal(self.progress)

    def finish(self) -> None:
        super().finish()
        if self.progress == 0:
            (
                self.board.pattern,
                self.board.pattern_labels,
                self.board.markers.submobjects,
            ) = self.old
        else:
            self.board.markers.submobjects = self.new


class _Item(_Layer):
    """One wire, inlay, number or finger, projected from its absolute fret."""

    def __init__(self, mob: VMobject, fret: int, board: Fretboard, *, wire=False):
        super().__init__(mob)
        self.fret = fret
        self.wire = wire
        # Preserve offsets normal to the strings, including custom inlay positions.
        axis = board.strings[0].get_unit_vector()
        delta = mob.get_center() - board.strings[0].get_start()
        # A rotated glyph's axis-aligned bounding box can be asymmetric. Keep
        # its original optical offset instead of centering that box on each frame.
        if isinstance(mob, Text):
            self.offset = (
                delta - board._center_fraction(fret) * board.strings[0].get_vector()
            )
        else:
            self.offset = delta - np.dot(axis, delta) * axis
        self.scale = (
            board._marker_scale(fret) if isinstance(mob, (FretMarker, Text)) else 1.0
        )


class ZoomFretboard(Animation):
    """Pan or zoom to inclusive fret boundaries without moving the strings.

    Attach custom markers with ``board.add(marker)`` or supply a separate group
    using ``markers=``. The board's own pattern always follows the view.
    """

    def __init__(
        self,
        board: Fretboard,
        first_fret: int,
        last_fret: int,
        *,
        markers: FretMarker | VGroup | None = None,
        **kwargs: Any,
    ):
        if (
            type(first_fret) is not int
            or type(last_fret) is not int
            or not 1 <= first_fret <= last_fret <= 63
        ):
            raise ValueError("Choose an inclusive fret range from 1 to 63")
        self.board = board
        self.target = (first_fret, last_fret)
        super().__init__(board if markers is None else VGroup(board, markers), **kwargs)

    def begin(self) -> None:
        b = self.board
        self.source = (b.first_fret, b.last_fret)
        first, last = (
            min(b.first_fret, self.target[0]),
            max(b.last_fret, self.target[1]),
        )
        self.start = b.strings[0].get_start().copy()
        self.span = b.strings[0].get_vector()
        self.groups: list[tuple[VGroup, list[_Item]]] = []
        self._prepare_frets(first, last)
        manual = [
            m
            for m in self.mobject.get_family()
            if isinstance(m, FretMarker) and m not in b.markers
        ]
        existing = {m.note: m for m in b.markers}
        markers = [existing.get(m.note, m) for m in b._pattern_markers(first, last)]
        self._register(b.markers, [(m, m.note.fret) for m in markers])
        self.manual = []
        for marker in manual:
            if hasattr(marker, "_hidden_paints"):
                for part, paints in zip(
                    marker.family_members_with_points(),
                    marker._hidden_paints,
                    strict=True,
                ):
                    part.fill, part.stroke, part.background_stroke = paints
                del marker._hidden_paints
            self.manual.append(_Item(marker, marker.note.fret, b))
        super().begin()

    def _register(self, group, objects):
        group.submobjects = [m for m, _ in objects]
        self.groups.append(
            (
                group,
                [
                    _Item(m, f, self.board, wire=group is self.board.wires)
                    for m, f in objects
                ],
            )
        )

    def _prepare_frets(self, first: int, last: int) -> None:
        # Construct only missing glyphs, once per zoom. Reuse user-styled objects.
        b = self.board
        step = b.string_step()
        spacing = np.linalg.norm(step)
        angle = b.strings[0].get_angle()
        ref = b.numbers[0]
        upright = ref.copy().rotate(-angle, about_point=ORIGIN)
        wires = []
        dots = []
        numbers = []
        inlays = iter(b.inlays)
        for fret in range(first - 1, last + 1):
            index = fret - b.first_fret
            if -1 <= index < len(b.numbers):
                wire = b.wires[index + 1]
            else:
                wire = b.wires[-1].copy()
                if fret == 0:
                    wire.set_stroke(b.strings[0].get_stroke_color(), width=8)
            wires.append((wire, fret))
            if fret == first - 1:
                continue
            present = 0 <= index < len(b.numbers)
            if present:
                number = b.numbers[index]
            else:
                number = Text(str(fret), font=ref.font).match_style(ref)
                number.scale_to_fit_height(
                    upright.height
                    * b._marker_scale(fret)
                    / b._marker_scale(b.first_fret)
                ).move_to(upright)
                number.rotate(angle, about_point=ORIGIN).set_z_index(ref.z_index)
                number.shift(
                    (b._center_fraction(fret) - b._center_fraction(b.first_fret))
                    * self.span
                )
            numbers.append((number, fret))
            for offset in _inlay_offsets(fret):
                if present:
                    dot = next(inlays)
                else:
                    dot = Dot(
                        b.wood.get_center() + offset * step,
                        radius=0.13 * spacing,
                        color=SLATE,
                    )
                    if len(b.inlays):
                        dot.match_style(b.inlays[0]).set_z_index(b.inlays[0].z_index)
                dots.append((dot, fret))
        self._register(b.wires, wires)
        self._register(b.numbers, numbers)
        self._register(b.inlays, dots)

    def interpolate_mobject(self, alpha: float) -> None:
        t = min(1.0, max(0.0, self.get_sub_alpha(alpha, 0, 1)))
        self._set_view(t)
        for _, items in self.groups:
            for item in items:
                self._place(item)
        for item in self.manual:
            self._place(item)

    def _set_view(self, t: float) -> None:
        # Interpolate both boundaries in fret units. This also handles a pure pan.
        b = self.board
        b._left = self.source[0] - 1 + t * (self.target[0] - self.source[0])
        b._right = self.source[1] + t * (self.target[1] - self.source[1])

    def _item_scale(self, item: _Item) -> float:
        return self.board._marker_scale(item.fret)

    def _place(self, item: _Item) -> None:
        b = self.board
        f = item.fret
        if item.wire:
            fraction = b._fraction(f)
            opacity = 1 + min(f - b._left, b._right - f) * 5
        elif f == 0:
            item.reveal(max(0.0, 1 - b._left) if item not in self.manual else 1.0)
            return
        else:
            fraction = b._center_fraction(f)
            opacity = 2 * min(f - 0.5 - b._left, b._right - f + 0.5)
        item.reveal(max(0.0, min(1.0, opacity)))
        target = self.start + item.offset + min(1.0, max(0.0, fraction)) * self.span
        if isinstance(item.mob, (FretMarker, Text)):
            scale = self._item_scale(item)
            if scale != item.scale:
                item.mob.scale(scale / item.scale)
                item.scale = scale
        item.mob.move_to(target)

    def finish(self) -> None:
        super().finish()
        b = self.board
        b.first_fret, b.last_fret = round(b._left) + 1, round(b._right)
        for group, items in self.groups:
            group.submobjects = [item.mob for item in items if item.opacity > 0]
        for item in self.manual:
            if item.opacity == 0:
                item.mob._hidden_paints = [parts[1:] for parts in item.paints]


class StagedZoomFretboard(ZoomFretboard):
    """Resize the visible neck first, then extend it one fret at a time.

    On zoom-in the outer cells retract before the remaining section expands.
    One range must contain the other. Use ZoomFretboard for a lateral pan.
    The default clock gives each pair of new frets the same time to unfold.
    Set zoom_fraction to change the share of the duration spent resizing.
    """

    def __init__(
        self,
        board: Fretboard,
        first_fret: int,
        last_fret: int,
        *,
        zoom_fraction: float = 0.4,
        run_time: float = 3.0,
        **kwargs: Any,
    ) -> None:
        if not 0 < zoom_fraction < 1:
            raise ValueError("zoom_fraction must be between 0 and 1, exclusive")
        self.zoom_fraction = zoom_fraction
        kwargs.setdefault("rate_func", linear)
        super().__init__(board, first_fret, last_fret, run_time=run_time, **kwargs)

    def begin(self) -> None:
        # Resolve the current view at playback time so Succession can queue zooms.
        b = self.board
        current = (b.first_fret, b.last_fret)
        self.outward = self.target[0] <= current[0] and self.target[1] >= current[1]
        self.inner, self.outer = (
            (current, self.target) if self.outward else (self.target, current)
        )
        self.left_count = self.inner[0] - self.outer[0]
        self.right_count = self.outer[1] - self.inner[1]
        if min(self.left_count, self.right_count) < 0:
            raise ValueError(
                "One range must contain the other. Use ZoomFretboard to pan."
            )

        self.origin = b.strings[0].get_start().copy()
        self.axis = b.strings[0].get_vector()
        self.label_center = b.labels.get_center()
        # Project onto the neck axis once. Only wood and strings change length.
        self.frame = []
        for part in (b.wood, *b.strings):
            points = part.points.copy()
            along = (points - self.origin) @ self.axis / (self.axis @ self.axis)
            self.frame.append((part, points, along[:, None]))
        super().begin()

    def _set_view(self, t: float) -> None:
        b = self.board
        progress = t if self.outward else 1 - t
        resize = smootherstep(min(1.0, progress / self.zoom_fraction))
        grow = max(0.0, progress - self.zoom_fraction) / (1 - self.zoom_fraction)
        steps = grow * max(self.left_count, self.right_count)
        # Ease each cell separately. The shorter side stops at its final wire.
        whole = int(steps)
        added = whole + smoothstep(steps - whole)
        left = self.inner[0] - 1 - min(self.left_count, added)
        right = self.inner[1] + min(self.right_count, added)

        # Measure the cut edges in the final, wide view. Each completed fret
        # stays put while the next cell opens, including on a tapered neck.
        b._left, b._right = self.outer[0] - 1, self.outer[1]
        start = resize * b._fraction(left)
        end = 1 - resize * (1 - b._fraction(right))
        b._left, b._right = left, right
        self.start = self.origin + start * self.axis
        self.span = (end - start) * self.axis
        for part, points, along in self.frame:
            part.set_points(points + (start + along * (end - start - 1)) * self.axis)
        b.labels.move_to(self.label_center + start * self.axis)

    def _item_scale(self, item: _Item) -> float:
        # A half-uncovered cell has room for only half a marker. Grow it
        # uniformly from its center so it never hangs off the cut string ends.
        scale = super()._item_scale(item)
        return scale * max(0.001, item.opacity) if item.opacity else scale

    def _place(self, item: _Item) -> None:
        super()._place(item)
        if isinstance(item.mob, FretMarker) and item.fret == 0:
            item.mob.move_to(self.board.position(item.mob.note))


class TransformScale(ChangeFretPattern):
    """Keep shared frets fixed and slide changed degrees on the same string.

    Use TransformScale(board, target) or explicitly provide source and target.
    Unpaired notes fade in or out, including out-of-window notes.
    """

    def __init__(
        self, board, source, target=None, *, max_shift=2, labels=None, **kwargs
    ):
        self.source = source if target is not None else None
        destination = source if target is None else target
        if (
            not isinstance(destination, Scale)
            or type(max_shift) is not int
            or max_shift < 0
        ):
            raise ValueError("Supply a scale and a nonnegative maximum shift")
        self.max_shift = max_shift
        self.moves = []
        super().__init__(
            board,
            destination,
            labels=board.pattern_labels if labels is None else labels,
            **kwargs,
        )

    def begin(self):
        if self.source is not None and self.board.pattern != self.source:
            raise ValueError("The source scale must match the board's pattern")
        self.moves = []
        super().begin()
        available = list(self.entering)
        for out in self.leaving:
            start = out.mob.note
            choices = [
                into
                for into in available
                if into.mob.note.string == start.string
                and abs(into.mob.note.fret - start.fret) <= self.max_shift
            ]
            if choices:
                into = min(
                    choices, key=lambda layer: abs(layer.mob.note.fret - start.fret)
                )
                available.remove(into)
                self.moves.append(
                    (out.mob, into.mob, out.mob.get_center(), into.mob.get_center())
                )

    def interpolate_mobject(self, alpha):
        super().interpolate_mobject(alpha)
        for old, new, a, b in self.moves:
            point = (1 - self.progress) * a + self.progress * b
            old.move_to(point)
            new.move_to(point)
