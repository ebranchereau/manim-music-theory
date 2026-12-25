from __future__ import annotations

import pytest

from manim import BOLD, DEFAULT_FONT, NORMAL, RED, WHITE, Paragraph
from manim.mobject.text.text_mobject import MarkupText, Text


def test_bundled_font_is_the_default_for_plain_and_rich_text():
    assert DEFAULT_FONT == "CMU Serif"
    assert DEFAULT_FONT in Text.font_list()
    assert DEFAULT_FONT in MarkupText.font_list()
    assert Text("Chord").font == DEFAULT_FONT
    assert Paragraph("A minor", "Pentatonic").lines_text.font == DEFAULT_FONT
    assert MarkupText("<b>Root</b>").font == DEFAULT_FONT
    assert "Bebas Neue" in Text.font_list()
    assert Text("Custom", font="Bebas Neue").font == "Bebas Neue"


@pytest.mark.parametrize("weight", [NORMAL, BOLD])
@pytest.mark.parametrize("text_type", [Text, MarkupText])
def test_accidentals_use_the_bundled_companion_face(weight, text_type):
    assert "Manim Accidentals" in Text.font_list()
    text = text_type("B♭F♯C♮", weight=weight)
    signs = Text("♭♯♮", font="Manim Accidentals", weight=weight)
    assert text.font == DEFAULT_FONT
    assert len(text) == 6
    for letter, glyph, expected in zip(text[::2], text[1::2], signs, strict=True):
        assert glyph.height == pytest.approx(letter.height, rel=0.1)
        assert glyph.width == pytest.approx(expected.width, abs=0.002)
        assert glyph.height == pytest.approx(expected.height, abs=0.002)


def test_font_size():
    """Test that Text and MarkupText return the
    correct font_size value after being scaled.
    """
    text_string = Text("0").scale(0.3)
    markuptext_string = MarkupText("0").scale(0.3)

    assert round(text_string.font_size, 5) == 14.4
    assert round(markuptext_string.font_size, 5) == 14.4


def test_font_warnings(manim_caplog):
    def warning_logged(font: str, **kwargs) -> bool:
        manim_caplog.clear()
        Text("hi!", font=font, **kwargs)
        return any(
            record.levelname == "WARNING" and record.getMessage().startswith("Font ")
            for record in manim_caplog.records
        )

    # check for normal fonts (no warning)
    assert not warning_logged("System-ui", warn_missing_font=True)
    # should be converted to sans before checking
    assert not warning_logged("Sans-serif", warn_missing_font=True)

    # check random string (should be warning)
    assert warning_logged("Manim!" * 3, warn_missing_font=True)


def test_gen_chars_raises_clear_error_on_glyph_mismatch():
    """``_gen_chars`` should raise a clear, actionable error instead of an
    opaque ``IndexError`` when a font renders fewer glyphs than there are
    non-space characters. This happens when a font implements some of its
    ligatures (e.g. programming ligatures like ``<=``) through an OpenType
    feature that ``disable_ligatures`` doesn't disable, such as ``calt``
    (see issue #3237). This test simulates that mismatch directly, without
    depending on any particular font being installed.
    """
    text = Text("ab", disable_ligatures=True)
    # Simulate a font that merged "ab" into a single ligature glyph.
    text.submobjects = text.submobjects[:1]
    with pytest.raises(ValueError, match="glyph"):
        text._gen_chars()


def test_gen_chars_handles_spaces_with_disable_ligatures():
    """``_gen_chars`` must not raise for ordinary text containing spaces when
    ``disable_ligatures=True``. Spaces are rendered as their own glyph, so the
    number of submobjects legitimately exceeds the number of non-space
    characters; this should not be mistaken for a glyph/char mismatch.
    """
    text = Text("fl ligature", disable_ligatures=True)
    chars = text._gen_chars()
    # One entry per character of the (whitespace-stripped) indexing text.
    assert len(chars) == len(text.text)


def test_text_color_attribute_applied():
    """``Text``/``MarkupText`` should apply the ``color`` argument to the mobject itself.

    Regression test for #4817: the color was baked into the SVG glyphs but not
    propagated to the :class:`~.SVGMobject`, so ``get_color()`` reported black
    regardless of the ``color`` argument.
    """
    assert Text("test", color=WHITE).get_color() == WHITE
    assert Text("test", color=RED).get_color() == RED
    assert MarkupText("test", color=RED).get_color() == RED
    # the default color is white
    assert Text("test").get_color() == WHITE


def test_text_color_does_not_break_t2c():
    """Per-character colors from ``t2c`` should still override the default color."""
    text = Text("ab", t2c={"a": RED})
    assert text.get_color() == WHITE
    assert [c.get_color() for c in text.chars] == [RED, WHITE]
