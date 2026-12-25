"""Manim mobjects and pitch helpers for music theory and guitar lessons."""

from .circle import CircleOfFifths
from .creature import ClefBlink, ClefCreature, LowerTail, RaiseTail, ScratchHead
from .guitar import Fretboard, FretMarker
from .harmony import Chord, Interval, Key, Scale
from .notation import Tablature, TrebleStaff
from .tab import TabSystem
from .tab_animations import DrawTab, EraseTab, MoveTabCursor
from .techniques import Bend, HammerOn, PullOff, Slide, Vibrato
from .theory import STANDARD_TUNING, GuitarNote, pitch_name
from .zoom import ChangeFretPattern, StagedZoomFretboard, ZoomFretboard

__all__ = [
    "Scale",
    "Key",
    "Chord",
    "Interval",
    "ZoomFretboard",
    "StagedZoomFretboard",
    "ChangeFretPattern",
    "STANDARD_TUNING",
    "CircleOfFifths",
    "ClefCreature",
    "ClefBlink",
    "ScratchHead",
    "RaiseTail",
    "LowerTail",
    "Fretboard",
    "FretMarker",
    "Slide",
    "Bend",
    "Vibrato",
    "HammerOn",
    "PullOff",
    "GuitarNote",
    "Tablature",
    "TabSystem",
    "DrawTab",
    "EraseTab",
    "MoveTabCursor",
    "TrebleStaff",
    "pitch_name",
]
