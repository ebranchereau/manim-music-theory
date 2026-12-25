"""Ear-training questions and reusable Manim answer labels."""

from __future__ import annotations

from dataclasses import dataclass, replace
from random import Random

from manim.animation.transform import Transform
from manim.constants import DOWN, RIGHT
from manim.mobject.geometry.line import Line
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup

from .harmony import Chord, Interval
from .palette import BRASS, MUTED, PAPER, SLATE
from .piano import _pitch
from .practice import PracticeLoop, PracticeRound
from .timing import MusicEvent, MusicTimeline, _positive


def _interval_label(interval):
    quality, degree = interval.name
    kind = {
        "m": "Minor",
        "M": "Major",
        "P": "Perfect",
        "d": "Diminished",
        "A": "Augmented",
    }[quality]
    name = (
        "unison",
        "second",
        "third",
        "fourth",
        "fifth",
        "sixth",
        "seventh",
        "octave",
    )[int(degree) - 1]
    return f"{kind} {name}"


@dataclass(frozen=True)
class EarQuestion:
    """One phrase, its answer and the choices shown to the viewer."""

    music: MusicTimeline
    answer: str
    choices: tuple[str, ...]
    prompt: str = "What do you hear?"

    def __post_init__(self):
        choices = tuple(self.choices)
        if (
            len(choices) < 2
            or len(set(choices)) != len(choices)
            or self.answer not in choices
        ):
            raise ValueError("Provide distinct choices including the answer")
        if not all(isinstance(s, str) and s.strip() for s in (*choices, self.prompt)):
            raise ValueError("Use visible labels and a prompt")
        object.__setattr__(self, "choices", choices)

    @classmethod
    def interval(
        cls,
        root,
        interval,
        *,
        options=None,
        beats=1,
        bpm=72,
        descending=False,
        together=False,
        prompt="Which interval do you hear?",
        label=_interval_label,
        **timeline,
    ):
        """Use a MIDI pitch, guitar position or octave name such as A3 as the first note."""
        target = interval if isinstance(interval, Interval) else Interval(interval)
        first = _pitch(root)
        second = first + (-1 if descending else 1) * target.semitones
        if options is None:
            options = sorted({target.semitones, 3, 4, 7})
            options[options.index(target.semitones)] = target
        intervals = tuple(
            i if isinstance(i, Interval) else Interval(i) for i in options
        )
        if len({i.semitones for i in intervals}) != len(intervals):
            raise ValueError("Interval choices must sound different")
        music = MusicTimeline(
            (
                MusicEvent(first, 0, beats),
                MusicEvent(second, 0 if together else beats, beats),
            ),
            bpm=bpm,
            **timeline,
        )
        return cls(music, label(target), tuple(map(label, intervals)), prompt)

    @classmethod
    def chord(
        cls,
        chord,
        *,
        options=None,
        octave=4,
        beats=2,
        bpm=72,
        arpeggiate=False,
        prompt="Which chord do you hear?",
        **timeline,
    ):
        """Compare chord symbols. Arpeggios divide the same duration among tones."""
        chord = Chord.parse(chord)
        notes = chord.midi_notes(octave)
        length = beats / len(notes) if arpeggiate else beats
        music = MusicTimeline(
            tuple(
                MusicEvent(midi, i * length if arpeggiate else 0, length)
                for i, midi in enumerate(notes)
            ),
            bpm=bpm,
            **timeline,
        )
        if options is None:
            options = [
                Chord(chord.root, k)
                for k in ("major", "minor", "diminished")
                if k != chord.kind
            ]
            options.insert(1, chord)
        chords = tuple(Chord.parse(c) for c in options)
        if len({c.midi_notes(octave) for c in chords}) != len(chords):
            raise ValueError("Chord choices must sound different")
        return cls(music, chord.symbol, tuple(c.symbol for c in chords), prompt)

    def shuffled(self, seed: int) -> EarQuestion:
        """Return a reproducible order without changing global random state."""
        choices = list(self.choices)
        Random(seed).shuffle(choices)
        return replace(self, choices=tuple(choices))

    def loop(
        self,
        *,
        listens=1,
        attempts=1,
        think="Choose your answer",
        explanation=None,
        click=False,
        **kwargs,
    ) -> PracticeLoop:
        """Listen, leave space to answer, then replay with linked highlights."""
        return PracticeLoop(
            self.music,
            (
                PracticeRound(
                    self.prompt, click=click, repeats=listens, hidden_beats=None
                ),
                PracticeRound(
                    think, lead=False, click=click, repeats=attempts, hidden_beats=None
                ),
                PracticeRound(
                    self.answer if explanation is None else explanation, click=click
                ),
            ),
            **{"count_in": 0, **kwargs},
        )


class AnswerChoices(VGroup):
    """Arrange options in a row or column and underline the correct answer."""

    def __init__(
        self,
        question: EarQuestion,
        *,
        vertical=False,
        gap=0.56,
        width=3.25,
        font_size=32,
        text_config=None,
        color=PAPER,
        accent=BRASS,
        muted=MUTED,
        rule_color=SLATE,
        rule_width=1.6,
        active_width=4,
        rule_gap=0.16,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.question = question
        self.accent, self.muted = accent, muted
        self.active_width = active_width
        self.color_normal, self.rule_color, self.rule_width = (
            color,
            rule_color,
            rule_width,
        )
        for option in question.choices:
            text = Text(
                option,
                **{"font_size": font_size, "color": color, **(text_config or {})},
            )
            if text.width > _positive(width, "Choice width"):
                text.scale_to_fit_width(width)
            rule = Line(
                0.5 * width * -RIGHT,
                0.5 * width * RIGHT,
                color=rule_color,
                stroke_width=rule_width,
            )
            self.add(VGroup(text, rule).arrange(DOWN, buff=rule_gap))
        self.arrange(
            DOWN if vertical else RIGHT,
            buff=gap,
            aligned_edge=RIGHT if vertical else DOWN,
        )

    def _pose(self, reveal):
        target = self.copy()
        for option, (text, line) in zip(self.question.choices, target, strict=True):
            correct = reveal and option == self.question.answer
            text.set_color(
                self.accent if correct else self.muted if reveal else self.color_normal
            )
            line.set_stroke(
                self.accent if correct else self.rule_color,
                width=self.active_width if correct else self.rule_width,
            )
        return target

    def cues(self, step, *, beats=0.5):
        """Use as practice(cues=choices.cues) with EarQuestion.loop()."""
        if step.count_in:
            return
        if step.music != self.question.music:
            raise ValueError("Use the question's own practice loop")
        if step.instruction.lead and step.repetition == 1:
            action = (
                self.conceal()
                if step.instruction.hidden_beats is None
                else self.reveal()
            )
            yield step.music.cue(
                action,
                start=0,
                beats=min(_positive(beats, "Reveal beats"), step.music.beats),
            )

    def reveal(self, **kwargs) -> Transform:
        return Transform(self, self._pose(True), **kwargs)

    def conceal(self, **kwargs) -> Transform:
        return Transform(self, self._pose(False), **kwargs)
