"""Geometry and alpha profiles for the two 2D light layers."""

import numpy as np
import pytest

from manim import (
    BLACK,
    BLUE,
    RIGHT,
    WHITE,
    RadialGlow,
    Scene,
    Square,
    Vignette,
    config,
    tempconfig,
)


def test_glow_fades_to_transparent_and_scales():
    light = RadialGlow(radius=2, color=BLUE, opacity=0.4)
    assert light.width == pytest.approx(4)
    pixels = light.get_pixel_array()
    mid = len(pixels) // 2
    np.testing.assert_array_equal(pixels[mid, mid, :3], BLUE.to_int_rgb())
    alpha = pixels[mid, mid:, 3].astype(int)
    assert alpha[0] == 102
    assert alpha[-1] == 0
    assert (np.diff(alpha) <= 0).all()
    light.set_opacity(0.5)
    assert light.get_pixel_array()[mid, mid, 3] == 51


def test_vignette_keeps_the_center_clear():
    overlay = Vignette(opacity=0.8, clear_radius=0.5)
    assert overlay.width == pytest.approx(config.frame_width)
    assert overlay.height == pytest.approx(config.frame_height)
    pixels = overlay.get_pixel_array()
    mid = len(pixels) // 2
    np.testing.assert_array_equal(pixels[0, 0, :3], BLACK.to_int_rgb())
    assert pixels[0, 0, 3] == 204
    assert pixels[mid, mid : mid + mid // 2, 3].max() == 0
    np.testing.assert_array_equal(pixels, pixels[::-1, ::-1])


@pytest.mark.parametrize("kwargs", [{"radius": 0}, {"opacity": 1.1}])
def test_bad_glow_parameters(kwargs):
    with pytest.raises(ValueError):
        RadialGlow(**kwargs)


def test_bad_vignette_radius():
    with pytest.raises(ValueError):
        Vignette(clear_radius=1)


def test_scene_lighting_is_optional_and_survives_clear():
    with tempconfig({"dry_run": True, "pixel_width": 160, "pixel_height": 90}):
        scene = Scene()
        try:
            assert not scene.lighting
            flat = np.array(scene.get_image())
            scene.lighting = True
            lit = np.array(scene.get_image())
            assert lit[45, 80, 2] > lit[45, 80, 0] > flat[45, 80, 0]
            assert lit[0, 0, 2] < lit[45, 80, 2]
            scene.add(Square()).clear()
            assert scene.mobjects == []
            scene.camera.frame.shift(RIGHT).scale(0.7)
            np.testing.assert_allclose(scene.get_image(), lit, atol=1)
            scene.lighting = False
            np.testing.assert_array_equal(scene.get_image(), flat)
        finally:
            scene.renderer.close()


def test_scene_default_and_configuration_override():
    class Lit(Scene):
        lighting = True

    for setting, expected in [(None, True), (False, False), (True, True)]:
        with tempconfig({"scene_lighting": setting, "dry_run": True}):
            scene = Lit()
            try:
                assert scene.lighting is expected
            finally:
                scene.renderer.close()


def test_overlay_keeps_alpha_and_fixed_titles_are_above_light():
    with tempconfig(
        {
            "dry_run": True,
            "pixel_width": 160,
            "pixel_height": 90,
            "scene_lighting": True,
        }
    ):
        scene = Scene()
        try:
            title = Square(fill_color=WHITE, fill_opacity=1).fix_in_frame()
            scene.add(title)
            assert scene.get_image().getpixel((80, 45)) == (255, 255, 255, 255)
            scene.clear()
            scene.camera.background_opacity = 0
            assert np.array(scene.get_image())[..., 3].max() == 0
        finally:
            scene.renderer.close()
