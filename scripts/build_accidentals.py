"""Rebuild Manim's three original music glyphs with python scripts/build_accidentals.py.

Only the build uses fontTools. The checked-in companion face works through
the same Pango registration as the rest of the bundled fonts.
"""

from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

DEST = Path(__file__).resolve().parents[1] / "manim/mobject/text/fonts/accidentals"
FAMILY = "Manim Accidentals"


def flat():
    """A tapered bowl with an open counter and an upright stem."""
    p = TTGlyphPen(None)
    p.moveTo((43, 694))
    p.lineTo((86, 706))
    p.lineTo((86, 369))
    p.qCurveTo((137, 417), (203, 417))
    p.qCurveTo((318, 417), (318, 307))
    p.qCurveTo((318, 194), (168, 90))
    p.lineTo((57, 8))
    p.lineTo((43, 15))
    p.closePath()
    p.moveTo((86, 82))
    p.qCurveTo((220, 198), (220, 303))
    p.qCurveTo((220, 363), (171, 363))
    p.qCurveTo((124, 363), (86, 310))
    p.closePath()
    return p.glyph()


def polygon(pen, points):
    pen.moveTo(points[0])
    for pt in points[1:]:
        pen.lineTo(pt)
    pen.closePath()


def sharp():
    """Two slender uprights crossed by two heavier, rising beams."""
    p = TTGlyphPen(None)
    polygon(
        p,
        [
            (115, 0),
            (115, 113),
            (44, 94),
            (44, 188),
            (115, 207),
            (115, 407),
            (44, 388),
            (44, 482),
            (115, 501),
            (115, 640),
            (154, 650),
            (154, 511),
            (267, 541),
            (267, 680),
            (306, 690),
            (306, 551),
            (376, 570),
            (376, 476),
            (306, 457),
            (306, 257),
            (376, 276),
            (376, 182),
            (306, 163),
            (306, 49),
            (267, 39),
            (267, 153),
            (154, 123),
            (154, 10),
        ],
    )
    polygon(p, [(154, 217), (267, 247), (267, 447), (154, 417)])
    return p.glyph()


def natural():
    p = TTGlyphPen(None)
    polygon(
        p,
        [
            (46, 700),
            (87, 710),
            (87, 481),
            (279, 535),
            (279, -10),
            (238, -20),
            (238, 209),
            (46, 155),
        ],
    )
    polygon(p, [(87, 262), (238, 304), (238, 428), (87, 386)])
    return p.glyph()


def build():
    fb = FontBuilder(1000, isTTF=True)
    glyphs = {
        ".notdef": TTGlyphPen(None).glyph(),
        "flat": flat(),
        "natural": natural(),
        "sharp": sharp(),
    }
    fb.setupGlyphOrder(list(glyphs))
    fb.setupCharacterMap({0x266D: "flat", 0x266E: "natural", 0x266F: "sharp"})
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(
        {
            ".notdef": (400, 0),
            "flat": (355, 43),
            "natural": (325, 46),
            "sharp": (420, 44),
        }
    )
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable(
        {
            "familyName": FAMILY,
            "styleName": "Regular",
            "uniqueFontIdentifier": FAMILY + " Regular 1.0",
            "fullName": FAMILY + " Regular",
            "psName": "ManimAccidentals-Regular",
            "version": "Version 1.0",
        }
    )
    fb.setupOS2(
        sTypoAscender=800,
        sTypoDescender=-200,
        usWinAscent=800,
        usWinDescent=200,
        sCapHeight=680,
    )
    fb.setupPost()
    fb.font.recalcTimestamp = False
    fb.font["head"].created = fb.font["head"].modified = 3800000000
    DEST.mkdir(parents=True, exist_ok=True)
    fb.save(DEST / "ManimAccidentals-Regular.ttf")


if __name__ == "__main__":
    build()
