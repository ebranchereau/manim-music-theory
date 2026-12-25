"""Manim mobjects and pitch helpers for music theory and guitar lessons."""

from .acoustics import AudioWaveform, FrequencySpectrum, VibratingString
from .annotations import FretInterval, FretOutline, HarmonicNodes
from .audio import (
    AudioTrack,
    HarmonicTone,
    Instrument,
    InstrumentTrack,
    Voiceover,
    pitch_frequency,
    render_audio,
)
from .chords import CAGED, ChangeChord, ChordDiagram, DrawChord
from .circle import CircleOfFifths
from .creature import ClefBlink, ClefCreature, LowerTail, RaiseTail, ScratchHead
from .geometry import ChromaticCircle, MusicComparison, Tonnetz
from .guitar import Fretboard, FretMarker
from .hands import FingeringHand, PickingHand
from .harmony import Chord, Interval, Key, Scale
from .link import MusicLink
from .listening import BeatEnvelope, PhaseDial, PitchMeter
from .notation import Tablature, TrebleStaff
from .performance import Metronome, MusicScene
from .piano import PianoKeyboard, ZoomKeyboard
from .progression import ChordProgression, VoiceLeading
from .rhythm import RhythmTab, ScrollTab
from .tab import TabSystem
from .tab_animations import DrawTab, EraseTab, MoveTabCursor
from .techniques import Bend, HammerOn, PullOff, Slide, Vibrato
from .theory import DADGAD, DROP_D, STANDARD_TUNING, GuitarNote, pitch_name
from .timing import MusicEvent, MusicTimeline
from .tuning import PitchCurve, Temperament, beat_frequency, cents_between
from .zoom import ChangeFretPattern, StagedZoomFretboard, TransformScale, ZoomFretboard

__all__ = [
    "ChordDiagram",
    "DrawChord",
    "ChangeChord",
    "CAGED",
    "ChromaticCircle",
    "Tonnetz",
    "MusicComparison",
    "PianoKeyboard",
    "ZoomKeyboard",
    "ChordProgression",
    "VoiceLeading",
    "TransformScale",
    "MusicLink",
    "FretOutline",
    "HarmonicNodes",
    "FretInterval",
    "MusicScene",
    "MusicTimeline",
    "MusicEvent",
    "Instrument",
    "HarmonicTone",
    "pitch_frequency",
    "PitchCurve",
    "Temperament",
    "cents_between",
    "beat_frequency",
    "VibratingString",
    "AudioWaveform",
    "BeatEnvelope",
    "PhaseDial",
    "PitchMeter",
    "FrequencySpectrum",
    "InstrumentTrack",
    "Metronome",
    "AudioTrack",
    "Voiceover",
    "render_audio",
    "Scale",
    "Key",
    "Chord",
    "Interval",
    "ZoomFretboard",
    "StagedZoomFretboard",
    "ChangeFretPattern",
    "STANDARD_TUNING",
    "DROP_D",
    "DADGAD",
    "CircleOfFifths",
    "ClefCreature",
    "ClefBlink",
    "ScratchHead",
    "RaiseTail",
    "LowerTail",
    "Fretboard",
    "FingeringHand",
    "PickingHand",
    "FretMarker",
    "Slide",
    "Bend",
    "Vibrato",
    "HammerOn",
    "PullOff",
    "GuitarNote",
    "Tablature",
    "TabSystem",
    "RhythmTab",
    "ScrollTab",
    "DrawTab",
    "EraseTab",
    "MoveTabCursor",
    "TrebleStaff",
    "pitch_name",
]
