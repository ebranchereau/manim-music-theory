"""Use ordinary Manim plays and sounds to perform a musical timeline."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from math import floor
from typing import Any

import numpy as np

from manim.animation.animation import Animation
from manim.constants import RIGHT
from manim.mobject.geometry.arc import Dot
from manim.mobject.types.vectorized_mobject import VGroup
from manim.scene.scene import Scene
from manim.utils.rate_functions import linear, smoothstep

from .acoustic import Guitar3D
from .acoustics import AudioWaveform, FrequencySpectrum, VibratingString
from .audio import (
    AudioTrack,
    DrumKit,
    HarmonicTone,
    Instrument,
    InstrumentSpec,
    InstrumentTrack,
    _audio_path,
    render_audio,
)
from .chords import ChordDiagram
from .drums import DrumGrid, DrumGroove, DrumIcons
from .guitar import Fretboard
from .hands import FingeringHand, PickingHand
from .harmony import Chord, Scale
from .link import MusicLink
from .listening import BeatEnvelope, PhaseDial, PitchMeter
from .palette import BRASS, SLATE, STAGE
from .practice import PracticeLoop, PracticePass
from .production import AnimatedSubtitles, Narration
from .progression import ChordProgression, VoiceLeading
from .pulse import RhythmGrid, RhythmWheel
from .review import PracticeTake, TakePlot
from .rhythm import RhythmTab, ScrollTab
from .roll import PianoRoll
from .staff import GrandStaff, RhythmStaff, ScoreRows, ScrollScore
from .tab import TabSystem
from .theory import STANDARD_TUNING, GuitarNote
from .timing import MusicEvent, MusicTimeline, _positive
from .tuning import Temperament


class Metronome(VGroup):
    """One light per beat. Place this like any other VGroup before playback."""

    def __init__(
        self,
        beats_per_bar: int = 4,
        *,
        radius: float = 0.075,
        spacing: float = 0.21,
        inactive_color=SLATE,
        active_color=BRASS,
        **kwargs: Any,
    ) -> None:
        if type(beats_per_bar) is not int or beats_per_bar < 1:
            raise ValueError("Beats per bar must be a positive integer")
        super().__init__(
            *(Dot(radius=radius, color=inactive_color) for _ in range(beats_per_bar)),
            **kwargs,
        )
        self.active_color = active_color
        self.arrange(RIGHT, buff=spacing)


class _FollowMusic(Animation):
    """Transient foreground layer driven by the same clock as the audio samples."""

    def __init__(
        self,
        timeline: MusicTimeline,
        board: Fretboard | None,
        tab: TabSystem | RhythmStaff | GrandStaff | ScoreRows | None,
        metronome: Metronome | None,
        *,
        marker_size: float = 1,
        marker_color=BRASS,
        marker_text_color=STAGE,
        show_cursor: bool = True,
        cursor_config: dict[str, Any] | None = None,
    ):
        self.timeline = timeline
        self.duration = timeline.duration
        self.board = board
        self.tab = tab
        layer = VGroup()
        self.cursor = None
        self.lights = VGroup()
        self.marker_size = _positive(marker_size, "Marker size")
        self.fingers = {}
        if tab is not None:
            if tuple(
                2 * beat
                for beat in sorted(
                    {e.start for e in timeline.events} | {timeline.beats}
                )
            ) != getattr(tab, "event_onsets", tab.onsets):
                raise ValueError("Tab or score onsets must match the music timeline")
            if show_cursor:
                self.cursor = tab.get_cursor(**(cursor_config or {}))
                layer.add(self.cursor)
        if metronome is not None:
            if len(metronome) != timeline.beats_per_bar:
                raise ValueError("Metronome must match the beats per bar")
            self.lights = metronome.copy().set_color(metronome.active_color)
            layer.add(self.lights)
        if board is not None:
            displayed = {m.note: m for m in board.markers}
            for event in timeline.events:
                note = event.note
                if note is None or note in self.fingers:
                    continue
                if not isinstance(note, GuitarNote):
                    raise ValueError(
                        "Fretboard playback needs explicit GuitarNote positions"
                    )
                if note in displayed:
                    marker = displayed[note].copy()
                    marker[0].set_fill(marker_color)
                    marker[1].set_color(marker_text_color)
                else:
                    marker = board.marker(
                        note, color=marker_color, text_color=marker_text_color
                    )
                marker[0].set_stroke(marker_color, width=2)
                marker.set_z_index(board.z_index + 3)
                self.fingers[note] = marker
                layer.add(marker)
        super().__init__(layer, rate_func=linear, remover=True)

    def interpolate_mobject(self, alpha: float) -> None:
        seconds = alpha * self.duration
        beat = self.timeline.beat_at(seconds)
        if self.cursor is not None:
            self.cursor.move_to(self.tab.playhead(beat * 2))
            self.cursor.set_opacity(smoothstep(min(1.0, alpha * 50, (1 - alpha) * 50)))
        pulse = beat / self.timeline.pulse_beats
        for i, light in enumerate(self.lights):
            active = floor(pulse) % len(self.lights) == i
            light.set_opacity((1 - (pulse % 1) ** 2) if active and alpha < 1 else 0)
        if not self.fingers:
            return
        levels = {}
        for note, _, level in self.timeline._active_notes(beat):
            levels[note] = max(levels.get(note, 0.0), level)
        for note, marker in self.fingers.items():
            level = levels.get(note, 0.0)
            if level and (
                note.fret == 0 or self.board._left < note.fret <= self.board._right
            ):
                # Query the live neck after any parallel zoom, even mid-phrase.
                spacing = np.linalg.norm(self.board.string_step())
                size = spacing * self.board._marker_scale(note.fret)
                marker.scale_to_fit_width(
                    self.marker_size * size * (0.92 + 0.13 * level)
                )
                marker.move_to(self.board.position(note))
                marker.set_opacity(level)
            else:
                marker.set_opacity(0)


class MusicScene(Scene):
    """A Scene whose musical cues use quarter-note beats.

    The scene BPM applies to play_beats, wait_beats and raw notes. An explicit
    MusicTimeline carries its own tempo map. A speed override changes the
    synthesized music and animation together. Recordings retain their duration.
    """

    bpm: float = 90

    def _speed(self, speed: float | None) -> float:
        return _positive(self.animation_speed if speed is None else speed, "Speed")

    def play_beats(
        self, *animations: Any, beats: float = 1, speed: float | None = None
    ) -> None:
        """Fit an ordinary Manim play to the indicated number of beats."""
        self.play(
            *animations,
            run_time=60 * _positive(beats, "Beats") / _positive(self.bpm, "BPM"),
            speed=self._speed(speed),
        )

    def wait_beats(self, beats: float = 1, *, speed: float | None = None) -> None:
        self.wait(
            60
            * _positive(beats, "Beats")
            / (_positive(self.bpm, "BPM") * self._speed(speed))
        )

    def narrate(
        self,
        narration: Narration,
        *animations: Any,
        music: MusicTimeline | None = None,
        show_subtitles: bool = True,
        export_subtitles: bool = True,
        subtitle_config: dict[str, Any] | None = None,
        **performance: Any,
    ) -> None:
        """Fit one play and optional MusicTimeline to a recorded or scripted clock.

        Generated instruments, beat cues and linked views follow the narration.
        Recordings keep their natural speed. Pass other perform options as usual.
        """
        if "speed" in performance:
            raise ValueError(
                "Narration sets playback speed. Set speed in Narration.from_beats instead."
            )
        if music is None and performance:
            raise ValueError("Pass music to use performance arguments")
        if show_subtitles:
            animations = (
                *animations,
                AnimatedSubtitles(narration, **(subtitle_config or {})),
            )
        if export_subtitles:
            for cue in narration.captions:
                self.add_subcaption(
                    cue.text, duration=cue.end - cue.start, offset=cue.start
                )
        voice = narration.voice
        if music is not None:
            tracks = tuple(performance.pop("tracks", ()))
            if voice is not None:
                tracks += (voice,)
            self.perform(
                music,
                *animations,
                speed=music.duration / narration.duration,
                tracks=tracks,
                **performance,
            )
        else:
            if voice is not None:
                self.add_sound(
                    str(voice.path), gain=voice.gain, gain_to_background=voice.duck
                )
            if animations:
                self.play(*animations, run_time=narration.duration, speed=1)
            else:
                self.wait(narration.duration)

    def review_take(
        self,
        take: PracticeTake,
        *animations: Any,
        plot: TakePlot | None = None,
        plot_config: dict | None = None,
        play_audio: bool = True,
        gain: float = 0,
        **performance: Any,
    ) -> None:
        """Replay the analyzed clip at recorded speed with the expected score and optional feedback."""
        if "speed" in performance:
            raise ValueError("Set speed when analyzing the recording")
        if plot is not None:
            if plot.take is not take:
                raise ValueError("The plot must describe this take")
            animations = (*animations, plot.follow(**(plot_config or {})))
        for analyzer in performance.pop("analyzers", ()):
            animations = (*animations, analyzer.follow(take.samples))
        if play_audio:
            self.add_sound(str(_audio_path(take.samples)), gain=gain)
        performance.setdefault("instrument", None)
        self.perform(take.music, *animations, speed=take.speed, **performance)

    def practice(
        self,
        loop: PracticeLoop,
        *,
        cues: Callable[[PracticePass], Iterable[Any]] | None = None,
        metronome: Metronome | None = None,
        instrument: InstrumentSpec | None = Instrument.GUITAR,
        parts: Iterable[InstrumentTrack] = (),
        accents: Iterable[int] = (0,),
        click_volume: float = 0.25,
        show_prompts: bool = True,
        export_subtitles: bool = False,
        subtitle_config: dict[str, Any] | None = None,
        speed: float | None = None,
        **performance: Any,
    ) -> None:
        """Perform a loop with count-ins, independent guide cues and response gaps.

        Add the tab, board and metronome first, as for perform. A cue factory
        returns fresh animations for each pass, including the count-in. Use
        step.music.cue(...) to schedule a gesture inside a pass. Backing parts
        and recordings repeat on each phrase, including lead-free responses.
        """
        if "click" in performance:
            raise ValueError(
                "Set click on each PracticeRound and count_click on the loop"
            )
        backing, accents = tuple(parts), tuple(accents)
        if performance.get("drum_parts") is not None and not isinstance(
            performance["drum_parts"], str
        ):
            performance["drum_parts"] = tuple(performance["drum_parts"])
        for key in ("tracks", "analyzers", "rhythm_views", "drum_views"):
            if key in performance:
                performance[key] = tuple(performance[key])
        for step in loop.passes(speed=self._speed(speed)):
            instruction = step.instruction
            actions = list(cues(step)) if cues is not None else []
            if show_prompts:
                script = Narration.from_beats(
                    step.music,
                    [(0, step.music.beats, instruction.label)],
                    speed=step.speed,
                )
                actions.append(AnimatedSubtitles(script, **(subtitle_config or {})))
            if export_subtitles:
                self.add_subcaption(instruction.label, duration=step.duration)
            lead = instrument if instruction.lead else None
            layers = () if step.count_in else backing
            # Keep the original sound when some visual hints are withheld.
            if lead is not None and step.guide is not step.music:
                layers = (InstrumentTrack(step.music, lead, volume=1), *layers)
                lead = None
            self.perform(
                step.guide,
                *actions,
                metronome=metronome,
                instrument=lead,
                parts=layers,
                click=instruction.click,
                accents=accents,
                click_volume=click_volume,
                speed=step.speed,
                **({} if step.count_in else performance),
            )

    def perform(
        self,
        music: MusicTimeline
        | Scale
        | Chord
        | ChordDiagram
        | ChordProgression
        | VoiceLeading
        | Iterable[GuitarNote | int | None],
        *animations: Any,
        guitar: Guitar3D | None = None,
        guitar_config: dict[str, Any] | None = None,
        strum_config: dict[str, Any] | None = None,
        board: Fretboard | None = None,
        tab: TabSystem | ScoreRows | None = None,
        score: RhythmStaff | GrandStaff | ScoreRows | None = None,
        roll: PianoRoll | None = None,
        rhythm_views: Iterable[RhythmWheel | RhythmGrid] = (),
        groove: DrumGroove | None = None,
        drum_views: Iterable[DrumGrid | DrumIcons] = (),
        drum_parts: Iterable[str] | str | None = None,
        drum_kit: DrumKit | None = None,
        drum_volume: float = 0.72,
        highlight_roll_keys: bool = True,
        score_color=BRASS,
        score_cursor_config: dict[str, Any] | None = None,
        show_score_cursor: bool | None = None,
        metronome: Metronome | None = None,
        link: MusicLink | None = None,
        hand: FingeringHand | None = None,
        picking_hand: PickingHand | None = None,
        marker_size: float = 1,
        marker_color=BRASS,
        marker_text_color=STAGE,
        show_cursor: bool = True,
        cursor_config: dict[str, Any] | None = None,
        click: bool = False,
        click_volume: float = 0.4,
        accents: Iterable[int] = (0,),
        parts: Iterable[InstrumentTrack] = (),
        temperament: Temperament | None = None,
        instrument: InstrumentSpec | None = "auto",
        string: VibratingString | None = None,
        phase_dial: PhaseDial | None = None,
        analyzers: Iterable[
            AudioWaveform | FrequencySpectrum | BeatEnvelope | PitchMeter
        ] = (),
        tracks: Iterable[AudioTrack] = (),
        speed: float | None = None,
    ) -> None:
        """Play a phrase with optional notation, markers, recordings and parallel animations.

        The default instrument follows the 3D guitar, or acoustic when omitted.
        Pass guitar for a 3D player. Use guitar_config for follow() options and
        strum_config for the strokes on a ChordDiagram or ChordProgression.
        Add the diagrams and visual metronome to the scene first. Pass link
        to pulse marked pitches across diagrams, and tab for a moving cursor. A boxed scale
        uses its guitar positions, an unboxed scale plays one ascending pass,
        and a Chord sounds simultaneously. For rhythmic control pass a timeline.
        Pass score to track a RhythmStaff, GrandStaff or ScoreRows. Set score_color=None to disable
        note highlights or show_score_cursor=False to hide its line.
        Pass roll for falling piano notes and automatic keyboard highlighting.
        Pass rhythm_views to synchronize rhythm wheels and count grids.
        Set groove for percussion backing and drum_views for visual guides.
        Use drum_parts to play selected rows. Omit groove for silent drum cues.
        For separate upper and lower sounds, use instrument=("piano", "bass").
        Set highlight_roll_keys=False to leave the underlying keys unchanged.
        A windowed RhythmTab scrolls automatically. Set show_cursor=False
        to hide the playhead or pass color and stroke_width in cursor_config.
        The string follows one voice and a phase dial compares simultaneous
        pairs. Temperament shifts the lead and generated backing parts while
        preserving fret and key positions. Analyzers use the generated
        mix before separate recording tracks and voiceover are added.
        """
        if instrument == "auto":
            instrument = guitar.instrument if guitar is not None else Instrument.GUITAR
        if guitar is None and (guitar_config or strum_config):
            raise ValueError("Supply a 3D guitar to use guitar_config or strum_config")
        if guitar is not None and isinstance(music, ChordProgression):
            timeline = music.to_guitar_timeline(**(strum_config or {}))
            animations = (*animations, music.follow())
        elif guitar is not None and isinstance(music, ChordDiagram):
            timeline = music.to_timeline(
                **{"bpm": self.bpm, "direction": "down", **(strum_config or {})}
            )
        elif guitar is not None and (
            not isinstance(music, MusicTimeline) or strum_config
        ):
            raise ValueError(
                "Use a chord diagram, a progression, or a pre-strummed timeline without strum_config"
            )
        elif isinstance(music, (ChordProgression, VoiceLeading)):
            timeline = music.timeline
            animations = (
                *animations,
                music.follow() if isinstance(music, ChordProgression) else music,
            )
        elif isinstance(music, MusicTimeline):
            timeline = music
        elif isinstance(music, ChordDiagram):
            timeline = music.to_timeline(bpm=self.bpm)
        elif isinstance(music, Chord):
            pitches = music.midi_notes()
            timeline = MusicTimeline(
                tuple(MusicEvent(n, 0) for n in pitches), bpm=self.bpm
            )
        else:
            if isinstance(music, Scale):
                music = (
                    music.box_notes(
                        tuning=board.tuning if board is not None else STANDARD_TUNING
                    )
                    if music.box is not None
                    else music.midi_notes()
                )
            timeline = MusicTimeline.from_notes(music, bpm=self.bpm)
        factor = self._speed(speed)
        duration = timeline.duration / factor
        actions = list(animations)
        if guitar is not None:
            actions.append(guitar.follow(timeline, **(guitar_config or {})))
        actions.extend(view.follow(timeline) for view in rhythm_views)
        if drum_parts is not None and not isinstance(drum_parts, str):
            drum_parts = tuple(drum_parts)
        for view in drum_views:
            if groove is not None and view.groove is not groove:
                raise ValueError("Create the drum views from the backing groove")
            actions.append(view.follow(timeline, only=drum_parts))
        if string is not None or phase_dial is not None:
            tuned = timeline if temperament is None else timeline.retune(temperament)
            if string is not None:
                actions.append(string.follow(tuned, speed=factor))
            if phase_dial is not None:

                def tuning_for(sound):
                    return (
                        sound.reference_hz if isinstance(sound, HarmonicTone) else 440
                    )

                reference = (
                    tuple(map(tuning_for, instrument))
                    if isinstance(instrument, tuple)
                    else tuning_for(instrument)
                )
                actions.append(
                    phase_dial.follow(tuned, speed=factor, reference_hz=reference)
                )
        if isinstance(tab, RhythmTab) and tab.scrolling:
            actions.append(ScrollTab(tab, timeline=timeline))
        if roll is not None:
            actions.append(roll.follow(timeline))
            if highlight_roll_keys and (
                link is None or roll.keyboard not in link.views
            ):
                colors = tuple(
                    roll.voice_colors[v]
                    for v in sorted({e.voice for e in timeline.events})
                )
                actions.append(
                    MusicLink(roll.keyboard, voice_colors=colors).follow(timeline)
                )
        if hand is not None:
            actions.append(hand.follow(timeline))
        if picking_hand is not None:
            actions.append(
                picking_hand.follow(
                    timeline, directions=getattr(tab, "directions", None)
                )
            )
        if score is not None:
            if score.scrolling:
                actions.append(ScrollScore(score, timeline=timeline))
            actions.append(
                _FollowMusic(
                    timeline,
                    None,
                    score,
                    None,
                    show_cursor=show_cursor
                    if show_score_cursor is None
                    else show_score_cursor,
                    cursor_config={
                        **(cursor_config or {}),
                        **(score_cursor_config or {}),
                    },
                )
            )
            if score_color is not None and (link is None or score not in link.views):
                actions.append(MusicLink(score, color=score_color).follow(timeline))
        if link is not None:
            actions.append(link.follow(timeline))
        if any(m is not None for m in (board, tab, metronome)):
            actions.append(
                _FollowMusic(
                    timeline,
                    board,
                    tab,
                    metronome,
                    marker_size=marker_size,
                    marker_color=marker_color,
                    marker_text_color=marker_text_color,
                    show_cursor=show_cursor,
                    cursor_config=cursor_config,
                )
            )
        parts = tuple(parts)
        if groove is not None:
            parts += (
                groove.track(
                    timeline, only=drum_parts, kit=drum_kit, volume=drum_volume
                ),
            )
        analyzers = tuple(analyzers)
        if instrument is not None or click or parts or analyzers:
            samples = render_audio(
                timeline,
                instrument=instrument,
                click=click,
                speed=factor,
                parts=parts,
                temperament=temperament,
                accents=accents,
                click_volume=click_volume,
            )
            actions.extend(view.follow(samples) for view in analyzers)
            if instrument is not None or click or parts:
                self.add_sound(str(_audio_path(samples)))
        for track in tracks:
            self.add_sound(
                str(track.path),
                time_offset=timeline.seconds_at(track.beat) / factor,
                gain=track.gain,
                gain_to_background=track.duck,
            )
        # One play per phrase avoids accumulating a frame of rounding per note.
        if actions:
            self.play(*actions, run_time=duration, speed=1)
        else:
            self.wait(duration)
