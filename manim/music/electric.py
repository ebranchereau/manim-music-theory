"""Solid-body instruments using the shared guitar camera and performer."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

from . import palette
from ._acoustic.model import NUT, SCALE
from .acoustic import Guitar3D
from .audio import ElectricTone


@dataclass(frozen=True)
class _Hardware:
    body: str
    thickness: float
    headstock: str
    head_color: object
    pickups: str
    centers: tuple[float, ...]
    pickup_color: object
    selector: int
    angle: float
    knobs: int
    knob_color: object
    tremolo: bool
    inlays: str | None


class ElectricGuitar(Guitar3D):
    """Six-string solid body. Pickup codes run from bridge to neck.

    S is a single coil and H a humbucker. The zero-based selector sets the
    switch and the equivalent simulated pickup. The remaining arguments are
    shared with AcousticGuitar, including player, chord, hand_view and camera.
    """

    _max_frets = 24

    def __init__(
        self,
        *,
        body="double",
        thickness=4.35,
        headstock="inline",
        top="#246775",
        sides="#12303B",
        binding=palette.BLUE,
        head_color=None,
        fingerboard=palette.BOARD,
        pickguard="#A9C6C7",
        hardware=palette.BRASS,
        strings=palette.PAPER,
        frets=22,
        pickups="HSS",
        pickup_color=palette.BOARD,
        selector=0,
        bridge_angle=-0.12,
        inlays="dots",
        knobs=3,
        knob_color=palette.BOARD,
        tremolo=False,
        drive=0.38,
        sustain=2.4,
        tone=4300,
        volume=0.7,
        **kwargs,
    ):
        if body not in ("single", "double") or headstock not in ("inline", "split"):
            raise ValueError(
                "Choose single or double cutaway and inline or split tuners"
            )
        if not 3 <= thickness <= 6:
            raise ValueError("Body thickness must be 3 to 6 cm")
        if (
            not isinstance(pickups, str)
            or not 1 <= len(pickups) <= 3
            or set(pickups) - {"H", "S"}
        ):
            raise ValueError(
                "Choose one to three pickups using H or S, from bridge to neck"
            )
        if type(selector) is not int or not 0 <= selector < len(pickups):
            raise ValueError(
                "Selector must index an installed pickup, starting at zero"
            )
        if type(knobs) is not int or not 0 <= knobs <= 3:
            raise ValueError("Use zero to three knobs")
        if inlays not in ("dots", "blocks", None):
            raise ValueError("Choose dots, blocks or None for inlays")
        if not isfinite(bridge_angle) or abs(bridge_angle) > 0.24:
            raise ValueError("Bridge pickup angle must be within ±0.24 radians")
        centers = {1: (-28.6,), 2: (-28.6, -19.5), 3: (-28.6, -24.05, -19.5)}[
            len(pickups)
        ]
        self._electric = _Hardware(
            body,
            thickness,
            headstock,
            top if head_color is None else head_color,
            pickups,
            centers,
            pickup_color,
            selector,
            bridge_angle,
            knobs,
            knob_color,
            tremolo,
            inlays,
        )
        self.instrument = ElectricTone(
            position=(NUT + centers[selector]) / SCALE,
            humbucker=pickups[selector] == "H",
            drive=drive,
            sustain=sustain,
            tone=tone,
            volume=volume,
        )
        super().__init__(
            top=top,
            sides=sides,
            binding=binding,
            hardware=hardware,
            strings=strings,
            fingerboard=fingerboard,
            pickguard=pickguard,
            frets=frets,
            **kwargs,
        )
