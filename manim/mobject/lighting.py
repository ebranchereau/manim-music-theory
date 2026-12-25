"""Soft lighting layers for 2D scenes."""

from __future__ import annotations

from typing import Any

import numpy as np

from manim._config import config
from manim.mobject.types.image_mobject import ImageMobject
from manim.utils.color import BLACK, BLUE, ParsableManimColor, color_to_int_rgb

__all__ = ["RadialGlow", "SceneLighting", "Vignette"]


def _layer(color: ParsableManimColor, opacity: float, mask: np.ndarray) -> np.ndarray:
    if not 0 <= opacity <= 1:
        raise ValueError("Opacity must be between 0 and 1")
    pixels = np.empty((*mask.shape, 4), dtype=np.uint8)
    pixels[..., :3] = color_to_int_rgb(color)
    pixels[..., 3] = np.rint(255 * opacity * mask)
    return pixels


class RadialGlow(ImageMobject):
    """A transparent pool of color with a smooth fade at its radius.

    Place it behind a subject, or use an updater to follow a moving note.
    Stretch along one axis for an elliptical light.
    """

    def __init__(
        self,
        radius: float = 1.0,
        color: ParsableManimColor = BLUE,
        opacity: float = 0.3,
        **kwargs: Any,
    ) -> None:
        if not np.isfinite(radius) or radius <= 0:
            raise ValueError("Radius must be positive and finite")
        y, x = np.ogrid[-1:1:513j, -1:1:513j]
        intensity = np.maximum(0, 1 - x * x - y * y) ** 3
        super().__init__(_layer(color, opacity, intensity), **kwargs)
        self.scale_to_fit_width(2 * radius)


class Vignette(ImageMobject):
    """Darken a frame's edges, leaving the central ellipse untouched.

    The clear radius is a fraction of the distance from the center to an edge.
    Add this layer after the artwork and before captions to preserve contrast.
    """

    def __init__(
        self,
        opacity: float = 0.65,
        clear_radius: float = 0.32,
        color: ParsableManimColor = BLACK,
        **kwargs: Any,
    ) -> None:
        if not 0 <= clear_radius < 1:
            raise ValueError("Clear radius must be in [0, 1)")
        y, x = np.ogrid[-1:1:513j, -1:1:513j]
        t = np.clip((np.hypot(x, y) - clear_radius) / (1.18 - clear_radius), 0, 1)
        super().__init__(_layer(color, opacity, t * t * (3 - 2 * t)), **kwargs)
        self.stretch_to_fit_width(config.frame_width)
        self.stretch_to_fit_height(config.frame_height)


class SceneLighting(ImageMobject):
    """Fixed blue center light and dark edges in one transparent layer.

    Use the scene lighting switch for automatic placement, or add this
    object manually to choose the color and strengths. The vignette and
    center light are composited once, independently of the scene resolution.
    """

    def __init__(
        self,
        color: ParsableManimColor = "#689BAA",
        center_opacity: float = 0.16,
        edge_opacity: float = 0.32,
        **kwargs: Any,
    ) -> None:
        if not 0 <= center_opacity <= 1 or not 0 <= edge_opacity <= 1:
            raise ValueError("Light and edge opacities must be between 0 and 1")
        y, x = np.ogrid[-1:1:513j, -1:1:513j]
        center = (
            center_opacity * np.maximum(0, 1 - (x / 1.14) ** 2 - (y / 1.5) ** 2) ** 3
        )
        t = np.clip((np.hypot(x, y) - 0.32) / 0.86, 0, 1)
        edge = edge_opacity * t * t * (3 - 2 * t)
        # Black vignette over the colored center, stored as straight RGBA.
        light = center * (1 - edge)
        alpha = light + edge
        amount = np.divide(light, alpha, out=np.zeros_like(alpha), where=alpha > 0)
        pixels = np.empty((*alpha.shape, 4), dtype=np.uint8)
        pixels[..., :3] = np.rint(amount[..., None] * color_to_int_rgb(color))
        pixels[..., 3] = np.rint(255 * alpha)
        super().__init__(pixels, **kwargs)
        self.stretch_to_fit_width(config.frame_width)
        self.stretch_to_fit_height(config.frame_height)
        self.fix_in_frame()
