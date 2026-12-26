"""One bar of a polyrhythm, seen as a circle and a straight line."""

from math import lcm

from manim import *
from manim.music import palette as p


class PolyrhythmLesson(MusicScene):
    """Count the common subdivisions, hear each pulse and combine them."""

    def __init__(
        self,
        *args,
        upper=3,
        lower=2,
        bpm=56,
        notes=(67, 48),
        music=None,
        steps=None,
        instrument="piano",
        music_config=None,
        passes=None,
        title=None,
        colors=(p.BRASS, p.BLUE),
        show_host=True,
        show_keyboard=True,
        show_fretboard=False,
        show_subtitles=True,
        export_subtitles=True,
        host_config=None,
        title_config=None,
        wheel_config=None,
        grid_config=None,
        keyboard_config=None,
        board_config=None,
        marker_config=None,
        link_config=None,
        performance_config=None,
        subtitle_config=None,
        layout_config=None,
        view_weights=None,
        view_gap=0.68,
        keyboard_gap=0.65,
        intro_time=1.6,
        draw_time=2.1,
        exit_time=1.4,
        blink_passes=(1, 3, 5),
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.music = (
            music
            if music is not None
            else MusicTimeline.polyrhythm(
                upper,
                lower,
                **{"bpm": bpm, "notes": notes, "gate": 0.44, **(music_config or {})},
            )
        )
        self.colors = tuple(colors)
        if len(self.colors) != 2:
            raise ValueError("Choose a color for each pulse")
        self.count = lcm(upper, lower) if steps is None and music is None else steps
        self.instrument = instrument
        if music is not None:
            if title is None:
                title = "Rhythm practice"
            if passes is None:
                passes = ((None, "Listen to the pattern.", 1), (None, "Tap along.", 1))
        elif steps is not None and steps != lcm(upper, lower) and passes is None:
            passes = (
                (0, "Follow the outer ring.", 1),
                (1, "Follow the inner ring.", 1),
                (None, "Now try both together.", 1),
            )
        self.title = title if title is not None else f"{upper} against {lower}"

        def counts(n):
            subdivisions = lcm(upper, lower)
            values = [str(i) for i in range(1, subdivisions + 1, subdivisions // n)]
            return ", ".join(values[:-1]) + " and " + values[-1] if n > 1 else values[0]

        self.passes = (
            tuple(passes)
            if passes is not None
            else (
                (0, f"Tap the high note on {counts(upper)}.", 1),
                (1, f"Tap the low note on {counts(lower)}.", 1),
                (None, f"Now fit both into {self.count} equal steps.", 1),
                (None, "Listen for both notes on 1.", 1),
                (None, f"A little faster. Keep counting to {self.count}.", 1.24),
                (None, "Can you tap both rhythms?", 1.24),
            )
        )
        self.show_host, self.show_keyboard = show_host, show_keyboard
        self.show_fretboard = show_fretboard
        self.board_options, self.marker_options = (
            board_config or {},
            marker_config or {},
        )
        self.blink_passes = tuple(blink_passes)
        self.show_subtitles, self.export_subtitles = show_subtitles, export_subtitles
        self.host_options, self.title_options = host_config or {}, title_config or {}
        self.wheel_options, self.grid_options = wheel_config or {}, grid_config or {}
        self.keyboard_options = keyboard_config or {}
        self.link_options, self.performance = (
            link_config or {},
            performance_config or {},
        )
        self.subtitle_options, self.layout_options = (
            subtitle_config or {},
            layout_config or {},
        )
        self.weights, self.gap, self.key_gap = view_weights, view_gap, keyboard_gap
        self.intro_time, self.draw_time, self.exit_time = (
            intro_time,
            draw_time,
            exit_time,
        )

    def construct(self):
        layout = LessonLayout(
            **{
                "margin": 0.75,
                "header_height": 1.1,
                "subtitle_height": 0.95 if self.show_subtitles else 0,
                **self.layout_options,
            }
        )
        host = (
            ClefCreature(**{"height": 1.08, **self.host_options})
            if self.show_host
            else None
        )
        title = layout.header(
            self.title, host=host, **{"font_size": 48, **self.title_options}
        )[-1]
        common = {"voice_colors": self.colors, "steps": self.count}
        wheel = self.music.to_rhythm_wheel(**{**common, **self.wheel_options})
        grid = self.music.to_rhythm_grid(
            **{**common, "length": 5.6, "row_gap": 0.78, **self.grid_options}
        )
        panel = VGroup(grid)
        play = {"instrument": self.instrument, "rhythm_views": (wheel, grid)}
        instruments = []
        if self.show_keyboard:
            keys = PianoKeyboard(
                **{
                    "start": "A2",
                    "end": "C5",
                    "labels": "notes",
                    "show_black_labels": False,
                    "key_height": 1.35,
                    **self.keyboard_options,
                }
            )
            instruments.append(keys)
        if self.show_fretboard:
            if any(
                e.note is not None and not isinstance(e.note, GuitarNote)
                for e in self.music.events
            ):
                raise ValueError("Use GuitarNote positions to show the fretboard")
            board = Fretboard(
                **{
                    "frets": 7,
                    "spacing": 0.34,
                    "numbers_below": True,
                    "tuning": self.music.tuning,
                    **self.board_options,
                }
            )
            for event in self.music.events:
                if event.note is None or any(
                    marker.note == event.note for marker in board.markers
                ):
                    continue
                board.markers.add(
                    board.marker(
                        event.note,
                        **{"color": self.colors[event.voice], **self.marker_options},
                    )
                )
            instruments.append(board)
        if instruments:
            panel.add(*instruments).arrange(DOWN, buff=self.key_gap)
            colors = tuple(
                self.colors[v] for v in sorted({e.voice for e in self.music.events})
            )
            play["link"] = MusicLink(
                *instruments, **{"voice_colors": colors, **self.link_options}
            )
        play.update(self.performance)
        speed = self._speed(play.pop("speed", None))
        weights = self.weights or ((1.25, 1) if layout.portrait else (0.8, 1))
        layout.arrange(wheel, panel, weights=weights, buff=self.gap)
        intro = [Write(title)]
        outro = [Unwrite(title), FadeOut(wheel), FadeOut(panel, shift=DOWN * 0.12)]
        if host is not None:
            host.look_at(wheel)
            intro.append(host.appear())
            outro.append(host.disappear())
        self.play(*intro, run_time=self.intro_time)
        reveal = [
            DrawBorderThenFill(wheel.lanes),
            FadeIn(wheel.ticks, wheel.labels),
            Create(wheel.connections),
            FadeIn(wheel.dots, wheel.numbers),
            FadeIn(grid, shift=0.15 * UP),
        ]
        reveal.extend(FadeIn(view, shift=0.15 * UP) for view in instruments)
        self.play(LaggedStart(*reveal, lag_ratio=0.28), run_time=self.draw_time)
        self.add(wheel, panel)
        for i, (voice, line, rate) in enumerate(self.passes):
            take = self.music if voice is None else self.music.solo(voice)
            actions = []
            if host is not None and i in self.blink_passes:
                actions.append(
                    take.cue(
                        host.blink(), start=0.72 * take.beats, beats=0.08 * take.beats
                    )
                )
            narration = Narration.from_beats(
                take, [(0, take.beats, line)], speed=speed * self._speed(rate)
            )
            self.narrate(
                narration,
                *actions,
                music=take,
                show_subtitles=self.show_subtitles,
                export_subtitles=self.export_subtitles,
                subtitle_config=layout.subtitles(
                    **{
                        "color": p.PAPER if voice is None else self.colors[voice],
                        "font_size": 32,
                        **self.subtitle_options,
                    }
                ),
                **play,
            )
        self.play(*outro, run_time=self.exit_time)


class ThreeAgainstTwo(PolyrhythmLesson):
    """The original three-against-two exercise."""


class _BouncingLesson(PolyrhythmLesson):
    """Presets share the original scene's switches and nested style arguments."""

    settings = {}

    def __init__(self, *args, **kwargs):
        options = {
            "wheel_config": {
                "number_hits": True,
                "dot_radius": 0.155,
                "number_config": {"weight": BOLD},
                "label_radius": 1.24,
            },
            "grid_config": {
                "bounce_height": 0.48,
                "row_gap": 0.96,
                "label_gap": 0.78,
                "ball_color": p.PAPER,
                "ball_radius": 0.078,
                "arc_opacity": 0.68,
                "dot_radius": 0.087,
                "cursor_width": 1.5,
                "cursor_color": p.WIRE,
            },
            "keyboard_gap": 0.46,
            "music_config": {"beats_per_bar": 4, "gate": 0.48},
        }
        for layer in (self.settings, kwargs):
            for key, value in layer.items():
                if key.endswith("_config") and isinstance(value, dict):
                    options[key] = {**options.get(key, {}), **value}
                else:
                    options[key] = value
        if (
            any(k in kwargs for k in ("upper", "lower", "music"))
            and "passes" not in kwargs
        ):
            options.pop("passes", None)
        super().__init__(*args, **options)


class FourAgainstThree(_BouncingLesson):
    """Trace a square and a triangle on a twelve-step clock."""

    settings = {
        "upper": 4,
        "lower": 3,
        "bpm": 72,
        "notes": (69, 50),
        "instrument": ("piano", "bass"),
        "grid_config": {"font_size": 21},
        "wheel_config": {"font_size": 23},
        "passes": (
            (0, "Count four even taps around the square.", 1),
            (1, "Fit three taps into the same time.", 1),
            (None, "Both hands start on 1.", 1),
            (None, "The square lands every third step.", 1),
            (None, "The triangle lands every fourth step.", 1),
            (None, "Try both hands a little faster.", 1.25),
            (None, "Keep going. Meet again on 1.", 1.25),
        ),
    }


class FiveAgainstFour(_BouncingLesson):
    """One guitar position per voice. Follow the thumb and a higher string."""

    settings = {
        "upper": 5,
        "lower": 4,
        "bpm": 64,
        "notes": (GuitarNote(2, 5), GuitarNote(6, 5)),
        "instrument": ("guitar", "bass"),
        "show_keyboard": False,
        "show_fretboard": True,
        "board_config": {"first_fret": 2, "frets": 8},
        "link_config": {"ring_width": 5, "ring_scale": 1.35},
        "colors": (p.BRASS, p.SAGE),
        "wheel_config": {"labels": False, "inner_ratio": 0.63},
        "grid_config": {"labels": False, "show_ticks": False, "bounce_height": 0.43},
        "passes": (
            (1, "Keep four steady taps on the low A.", 1),
            (0, "Play five even notes on the B string.", 1),
            (None, "Start both strings together.", 1),
            (None, "The second E comes just before the second A.", 1),
            (None, "Keep the four steady as the five move past.", 1),
            (1, "Your turn. Add five over the bass.", 1),
            (None, "Play both parts together.", 1),
        ),
    }


class SevenAgainstFive(_BouncingLesson):
    """Follow the changing distance between two independent pulses."""

    settings = {
        "upper": 7,
        "lower": 5,
        "bpm": 60,
        "notes": (72, 53),
        "show_keyboard": False,
        "instrument": (
            HarmonicTone(
                (1, 0.22, 0.06), attack=0.004, release=0.05, decay=10, volume=0.88
            ),
            "piano",
        ),
        "colors": (p.BRASS, p.BLUE),
        "wheel_config": {
            "labels": False,
            "inner_ratio": 0.65,
            "dot_radius": 0.168,
            "polygon_opacity": 0.10,
        },
        "grid_config": {
            "labels": False,
            "show_ticks": False,
            "row_gap": 1.42,
            "bounce_height": 0.88,
            "dot_radius": 0.14,
            "number_hits": True,
            "ball_radius": 0.095,
            "show_cursor": False,
        },
        "passes": (
            (1, "Start with five low notes.", 1),
            (0, "Now fit seven into the same space.", 1),
            (None, "Listen for the close pairs.", 1),
            (None, "Tap five and listen to the seven.", 1),
            (None, "Switch hands as the tempo picks up.", 1.25),
            (None, "One more time, together.", 1.25),
        ),
    }


class ThreeThreeTwo(_BouncingLesson):
    """Compare uneven groups of eighth notes with steady quarters."""

    settings = {
        "show_keyboard": False,
        "instrument": ("guitar", "piano"),
        "colors": (p.BRASS, p.BLUE),
        "grid_config": {
            "font_size": 26,
            "bounce_height": 0.65,
            "row_gap": 1.22,
            "label_gap": 0.98,
            "number_hits": True,
            "dot_radius": 0.135,
        },
    }

    def __init__(
        self,
        *args,
        groups=(3, 3, 2),
        bass_pattern="X.x.x.x.",
        notes=(64, 45),
        bpm=80,
        music_config=None,
        bass_config=None,
        steps=None,
        title=None,
        passes=None,
        swing=0.5,
        **kwargs,
    ):
        pattern = RhythmPattern.from_groups(*groups)
        options = {"bpm": bpm, "gate": 0.8, **(music_config or {})}
        high = pattern.to_timeline(notes[0], **options)
        low = RhythmPattern(bass_pattern).to_timeline(
            notes[1], **{**options, **(bass_config or {})}
        )
        music = MusicTimeline.from_voices(high, low).swing(swing)
        if (
            passes is None
            and tuple(groups) == (3, 3, 2)
            and bass_pattern == "X.x.x.x."
            and swing == 0.5
        ):
            passes = (
                (1, "Start with four steady beats.", 1),
                (0, "Now tap on 1, 4 and 7.", 1),
                (None, "Count three steps, three more, then two.", 1),
                (None, "The middle tap falls between two bass notes.", 1),
                (None, "The last tap lands with the bass on 7.", 1),
                (1, "Can you add the three taps?", 1),
                (None, "Play both parts at full speed.", 1.25),
            )
        super().__init__(
            *args,
            music=music,
            steps=len(pattern.steps) if steps is None else steps,
            title=" + ".join(map(str, groups)) if title is None else title,
            passes=passes,
            **kwargs,
        )
