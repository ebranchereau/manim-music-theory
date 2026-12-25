"""Initial ranges affect width, while zoom retains the viewport."""

import numpy as np
import pytest

from manim import Fretboard, PianoKeyboard


def test_short_ranges_use_consistent_proportions():
    for frets in (3, 5, 8):
        board = Fretboard(frets, spacing=0.43)
        assert board.strings[0].get_length() == pytest.approx(frets * 0.43 * 2.1)
    for end in ("E4", "B4", "C5"):
        keyboard = PianoKeyboard("C4", end, key_height=2.3)
        assert keyboard.key(60).width / keyboard.key(60).height == pytest.approx(0.26)
    assert PianoKeyboard().width == pytest.approx(9.8)
    assert Fretboard(22).strings[0].get_length() == pytest.approx(9.6)


def test_diagram_proportions_and_explicit_width():
    assert PianoKeyboard(
        "C4", "E4", key_aspect=0.3, key_height=2
    ).width == pytest.approx(1.8)
    assert Fretboard(4, fret_aspect=2, spacing=0.5).strings[
        0
    ].get_length() == pytest.approx(4)
    keys = PianoKeyboard("C4", "C5", length=11.4)
    board = Fretboard(5, length=13.2)
    assert keys.width == pytest.approx(11.4)
    assert board.strings[0].get_length() == pytest.approx(13.2)
    keys.set_range("A2", "C6")
    board.set_fret_range(1, 12)
    assert keys.width == pytest.approx(11.4)
    assert board.strings[0].get_length() == pytest.approx(13.2)


@pytest.mark.parametrize("bad", [0, -1, np.nan, np.inf])
def test_bad_proportions(bad):
    with pytest.raises(ValueError):
        PianoKeyboard(key_aspect=bad)
    with pytest.raises(ValueError):
        Fretboard(fret_aspect=bad)
