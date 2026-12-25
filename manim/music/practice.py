"""Beat-based listen, respond and check exercises."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from math import isfinite

from manim.animation.animation import Animation
from manim.animation.transform import Transform
from manim.animation.updaters.update import UpdateFromAlphaFunc
from manim.mobject.text.text_mobject import Text
from manim.mobject.types.vectorized_mobject import VGroup

from .palette import BRASS
from .tab import TabSystem
from .timing import MusicTimeline, _positive


def _onsets(beats: Iterable[float]) -> tuple[float, ...]:
    starts = tuple(beats)
    if any(isinstance(t, bool) or not isfinite(t) or t < 0 for t in starts):
        raise ValueError("Choose finite nonnegative onset beats")
    return starts


@dataclass(frozen=True)
class PracticeRound:
    """One instruction. Hidden beats silence visual cues only, including whole chords."""

    label: str
    lead: bool = True
    click: bool = True
    repeats: int = 1
    hidden_beats: tuple[float, ...] | None = ()

    def __post_init__(self):
        if not isinstance(self.label, str) or not self.label.strip():
            raise ValueError("Give each round a prompt")
        if type(self.repeats) is not int or self.repeats < 1:
            raise ValueError("Repeats must be a positive integer")
        if self.hidden_beats is not None:
            object.__setattr__(self, "hidden_beats", _onsets(self.hidden_beats))

    def guide(self, music: MusicTimeline) -> MusicTimeline:
        """Keep all columns and timing for the playhead, even on a silent turn."""
        if self.hidden_beats == ():
            return music
        notes = {e.start for e in music.events if e.note is not None}
        hidden = notes if self.hidden_beats is None else set(self.hidden_beats)
        if not hidden <= notes:
            raise ValueError("Hidden beats must be note onsets in the phrase")
        return replace(
            music,
            events=tuple(
                replace(e, velocity=0) if e.start in hidden else e for e in music.events
            ),
        )


@dataclass(frozen=True)
class PracticePass:
    """One scheduled play. Times are in seconds from the start of practice."""

    instruction: PracticeRound
    music: MusicTimeline
    guide: MusicTimeline
    speed: float
    start: float
    repetition: int
    count_in: bool = False

    @property
    def duration(self) -> float:
        return self.music.duration / self.speed

    @property
    def end(self) -> float:
        return self.start + self.duration


@dataclass(frozen=True)
class PracticeLoop:
    """Repeat the complete round sequence at each speed, preserving the tempo map.

    Count-in bars use the opening tempo and meter before each new speed.
    For example, speeds=(0.75, 1) plays slowly first, then at written tempo.
    """

    music: MusicTimeline
    rounds: tuple[PracticeRound, ...] = (
        PracticeRound("Listen"),
        PracticeRound("Your turn", lead=False),
        PracticeRound("Play together"),
    )
    speeds: tuple[float, ...] = (1,)
    count_in: int = 1
    count_label: str = "Get ready"
    count_click: bool = True

    def __post_init__(self):
        if type(self.count_in) is not int or self.count_in < 0:
            raise ValueError("Count-in must be a nonnegative number of bars")
        rounds = tuple(self.rounds)
        speeds = tuple(_positive(s, "Practice speed") for s in self.speeds)
        if not rounds or not speeds:
            raise ValueError("Provide at least one round and speed")
        for instruction in rounds:
            instruction.guide(self.music)
        if self.count_in and not self.count_label.strip():
            raise ValueError("Give the count-in a prompt")
        object.__setattr__(self, "rounds", rounds)
        object.__setattr__(self, "speeds", speeds)

    def passes(self, *, speed: float = 1) -> Iterator[PracticePass]:
        """Iterate in performance order, including count-ins and repeated turns."""
        factor = _positive(speed, "Speed")
        music = self.music
        start = 0.0
        if self.count_in:
            count = MusicTimeline.from_notes(
                [None],
                beats=self.count_in * music.bar_beats,
                bpm=music.bpm,
                beats_per_bar=music.beats_per_bar,
                beat_unit=music.beat_unit,
            )
            ready = PracticeRound(self.count_label, lead=False, click=self.count_click)
        for tempo in self.speeds:
            rate = factor * tempo
            if self.count_in:
                step = PracticePass(ready, count, count, rate, start, 1, count_in=True)
                yield step
                start = step.end
            for instruction in self.rounds:
                guide = instruction.guide(music)
                for i in range(1, instruction.repeats + 1):
                    step = PracticePass(instruction, music, guide, rate, start, i)
                    yield step
                    start = step.end

    @property
    def duration(self) -> float:
        return sum(step.duration for step in self.passes())


class TabQuestion:
    """Mask selected fret numbers on a positioned tab, then animate their return.

    Select quarter-note onsets, including all strings of chords and tied continuations.
    The original pitch metadata, string cutouts and cursor positions stay in place.
    """

    def __init__(
        self,
        tab: TabSystem,
        beats: Iterable[float],
        *,
        symbol: str = "?",
        color=BRASS,
        scale: float = 1,
        text_config: dict | None = None,
    ):
        self.beats = _onsets(beats)
        self._window = tab if getattr(tab, "scrolling", False) else None
        starts = getattr(tab, "event_onsets", tab.onsets)
        columns = {starts[n.music_column] / 2 for n in tab.numbers}
        if not self.beats or not set(self.beats) <= columns:
            raise ValueError("Choose one or more beats with fret numbers")
        self.numbers = VGroup(
            *(n for n in tab.numbers if starts[n.music_column] / 2 in self.beats)
        )
        self._line = tab.lines[0]
        self._origin = self._line.copy()
        self.answers = self.numbers.copy()
        self.symbols = VGroup()
        if not symbol.strip():
            raise ValueError("Choose a visible question symbol")
        mark = Text(symbol, **{"color": color, **(text_config or {})})
        angle = self._line.get_angle()
        _positive(scale, "Scale")
        if self._window is not None:
            self.symbols = self._window._question_symbols(self.numbers, mark, scale)
            return
        for number in self.numbers:
            upright = number.copy().rotate(-angle)
            glyph = mark.copy().scale_to_fit_height(upright.height * scale)
            if glyph.width > upright.width:
                glyph.scale_to_fit_width(upright.width)
            glyph.rotate(angle).move_to(number).set_z_index(number.z_index)
            if number.is_fixed_in_frame:
                glyph.fix_in_frame()
            self.symbols.add(glyph)

    def _target(self, source: VGroup) -> VGroup:
        # Keep the reveal registered to the staff after a layout change.
        origin, live = self._origin, self._line
        target = source.copy()
        target.scale(
            live.get_length() / origin.get_length(), about_point=origin.get_start()
        )
        target.rotate(
            live.get_angle() - origin.get_angle(), about_point=origin.get_start()
        )
        return target.shift(live.get_start() - origin.get_start())

    def _blend(self, window, alpha):
        for number, symbol in zip(self.numbers, self.symbols, strict=True):
            number._question_opacity = alpha
            symbol._question_opacity = 1 - alpha
        window.seek(window._beat)

    def hide(self) -> TabQuestion:
        """Set up the initial question before DrawTab."""
        if self._window is not None:
            self._blend(self._window, 0)
        else:
            self.numbers.become(self._target(self.symbols))
        return self

    def conceal(self, **kwargs) -> Animation:
        """Turn the displayed answer back into a question."""
        if self._window is not None:
            return UpdateFromAlphaFunc(
                self._window, lambda tab, t: self._blend(tab, 1 - t), **kwargs
            )
        return Transform(self.numbers, self._target(self.symbols), **kwargs)

    def reveal(self, **kwargs) -> Animation:
        """Transform the question marks into the original fret numbers."""
        if self._window is not None:
            return UpdateFromAlphaFunc(self._window, self._blend, **kwargs)
        return Transform(self.numbers, self._target(self.answers), **kwargs)
