"""Manim mobjects and pitch helpers for music theory and guitar lessons."""

from .circle import CircleOfFifths
from .creature import ClefBlink, ClefCreature, LowerTail, RaiseTail, ScratchHead
from .guitar import Fretboard
from .notation import Tablature, TrebleStaff
from .theory import STANDARD_TUNING, GuitarNote, pitch_name

__all__ = [
    "STANDARD_TUNING",
    "CircleOfFifths",
    "ClefCreature",
    "ClefBlink",
    "ScratchHead",
    "RaiseTail",
    "LowerTail",
    "Fretboard",
    "GuitarNote",
    "Tablature",
    "TrebleStaff",
    "pitch_name",
]
