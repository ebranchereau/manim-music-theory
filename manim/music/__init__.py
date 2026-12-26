"""Manim mobjects and pitch helpers for music theory and guitar lessons."""

from .acoustic import AcousticGuitar, Guitar3D
from .acoustics import AudioWaveform, FrequencySpectrum, ScanWaveforms, VibratingString
from .annotations import FretInterval, FretOutline, HarmonicNodes
from .audio import (
    AudioTrack,
    DrumKit,
    ElectricTone,
    HarmonicTone,
    Instrument,
    InstrumentTrack,
    Voiceover,
    pitch_frequency,
    render_audio,
)
from .bubbles import SpeechBubble, ThoughtBubble
from .chords import CAGED, ChangeChord, ChordDiagram, DrawChord
from .circle import CircleOfFifths
from .clef_stroke import DrawClef, EraseClef
from .creature import (
    ClefBlink,
    ClefCreature,
    ClefGesture,
    ClefWave,
    LowerTail,
    RaiseTail,
    ScratchHead,
)
from .direction import DiagramTransition, LessonCamera
from .drums import DrumGrid, DrumGroove, DrumIcons, FollowDrums
from .electric import ElectricGuitar
from .geometry import ChromaticCircle, MusicComparison, Tonnetz
from .guitar import Fretboard, FretMarker
from .hands import FingeringHand, PickingHand
from .harmony import Chord, Interval, Key, Scale
from .link import MusicLink
from .listening import BeatEnvelope, PhaseDial, PitchMeter
from .notation import BassStaff, Tablature, TrebleStaff
from .performance import Metronome, MusicScene
from .piano import PianoKeyboard, ZoomKeyboard
from .practice import PracticeLoop, PracticePass, PracticeRound, TabQuestion
from .production import (
    AnimatedSubtitles,
    CaptionCue,
    LessonLayout,
    Narration,
    lesson_config,
)
from .progression import ChordProgression, VoiceLeading
from .pulse import FollowRhythm, RhythmGrid, RhythmPattern, RhythmWheel
from .quiz import AnswerChoices, EarQuestion
from .review import NoteResult, PracticeTake, TakePlot
from .rhythm import RhythmTab, ScrollTab
from .roll import PianoRoll, ScrollPianoRoll
from .staff import (
    DrawScore,
    EraseScore,
    GrandStaff,
    RhythmStaff,
    ScoreRows,
    ScrollScore,
)
from .tab import TabSystem
from .tab_animations import DrawTab, EraseTab, MoveTabCursor
from .techniques import Bend, HammerOn, PullOff, Slide, Vibrato
from .theory import DADGAD, DROP_D, STANDARD_TUNING, GuitarNote, pitch_name
from .timing import MusicEvent, MusicTimeline
from .tuning import PitchCurve, Temperament, beat_frequency, cents_between
from .zoom import ChangeFretPattern, StagedZoomFretboard, TransformScale, ZoomFretboard

__all__ = [
    "AcousticGuitar",
    "Guitar3D",
    "ElectricGuitar",
    "ElectricTone",
    "DrumKit",
    "DrumGrid",
    "DrumGroove",
    "DrumIcons",
    "FollowDrums",
    "ChordDiagram",
    "DrawChord",
    "ChangeChord",
    "CAGED",
    "ChromaticCircle",
    "Tonnetz",
    "MusicComparison",
    "PianoKeyboard",
    "ZoomKeyboard",
    "PianoRoll",
    "ScrollPianoRoll",
    "RhythmWheel",
    "RhythmGrid",
    "RhythmPattern",
    "FollowRhythm",
    "ChordProgression",
    "VoiceLeading",
    "TransformScale",
    "MusicLink",
    "FretOutline",
    "HarmonicNodes",
    "FretInterval",
    "MusicScene",
    "PracticeLoop",
    "EarQuestion",
    "AnswerChoices",
    "PracticeTake",
    "NoteResult",
    "TakePlot",
    "PracticeRound",
    "PracticePass",
    "TabQuestion",
    "DiagramTransition",
    "LessonCamera",
    "SpeechBubble",
    "ThoughtBubble",
    "ClefGesture",
    "ClefWave",
    "AnimatedSubtitles",
    "CaptionCue",
    "LessonLayout",
    "Narration",
    "lesson_config",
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
    "ScanWaveforms",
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
    "DrawClef",
    "EraseClef",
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
    "BassStaff",
    "GrandStaff",
    "RhythmStaff",
    "DrawScore",
    "EraseScore",
    "ScrollScore",
    "ScoreRows",
    "pitch_name",
]
