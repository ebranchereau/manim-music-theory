"""One guitar part, heard and read in four synchronized views."""

from manim import *
from manim.music import palette as p


class ReadThePhrase(MusicScene):
    """Render with python -m manim -qh example_scenes/phase_eight.py ReadThePhrase."""

    def __init__(
        self,
        *args,
        music=None,
        bpm=72,
        title="A minor pentatonic",
        passes=(
            ("guitar", "Follow the notes on the staff and the frets below."),
            ("piano", "Same notes on piano. Listen for the long A."),
        ),
        show_host=True,
        show_clock=True,
        show_guitar=True,
        show_piano=True,
        export_subtitles=True,
        accent=p.BRASS,
        trace=p.BLUE,
        board_config=None,
        keys_config=None,
        score_config=None,
        tab_config=None,
        host_config=None,
        title_config=None,
        layout_config=None,
        performance_config=None,
        subtitle_config=None,
        metronome_config=None,
        staff_gap=0.26,
        bars_per_line=None,
        line_gap=0.65,
        instrument_gap=0.75,
        view_weights=None,
        view_gap=0.44,
        pause=0.55,
        rewind_time=1.5,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.music = music or MusicTimeline.from_notes(
            [
                GuitarNote(s, f)
                for s, f in (
                    (4, 7),
                    (3, 5),
                    (3, 7),
                    (2, 5),
                    (2, 8),
                    (2, 5),
                    (3, 7),
                    (3, 5),
                    (4, 7),
                    (4, 5),
                    (4, 7),
                )
            ],
            beats=(0.5, 0.5, 1, 0.5, 0.5, 1, 0.5, 0.5, 0.5, 0.5, 2),
            bpm=bpm,
        )
        self.bars_per_line, self.line_gap = bars_per_line, line_gap
        self.view_weights, self.view_gap = view_weights, view_gap
        self.rewind_time = rewind_time
        self.title, self.passes = title, tuple(passes)
        self.show_host, self.show_clock = show_host, show_clock
        self.show_guitar, self.show_piano = show_guitar, show_piano
        self.export_subtitles = export_subtitles
        self.accent, self.trace = accent, trace
        self.board_config, self.keys_config = board_config or {}, keys_config or {}
        self.tab_config, self.score_config = tab_config or {}, score_config or {}
        self.host_config, self.title_config = host_config or {}, title_config or {}
        self.layout_config, self.subtitle_config = (
            layout_config or {},
            subtitle_config or {},
        )
        self.performance_config = performance_config or {}
        self.metronome_config = metronome_config or {}
        self.staff_gap, self.instrument_gap, self.pause = (
            staff_gap,
            instrument_gap,
            pause,
        )

    def construct(self):
        music = self.music
        vertical = config.frame_height > config.frame_width
        layout = LessonLayout(
            **{
                "margin": 0.48 if vertical else 0.73,
                "header_height": 1.55 if vertical else 0.98,
                "top": 0.58 if vertical else 0.19,
                "bottom": 0.62 if vertical else 0.18,
                "subtitle_height": 1.15 if vertical else 0.7,
                "gap": 0.2,
                **self.layout_config,
            }
        )
        host = (
            ClefCreature(**{"height": 1.12, **self.host_config})
            if self.show_host
            else None
        )
        clock = (
            Metronome(
                music.beats_per_bar,
                **{"active_color": self.accent, **self.metronome_config},
            )
            if self.show_clock
            else None
        )
        header = layout.header(
            self.title, host=host, **{"font_size": 41, **self.title_config}
        )
        if clock is not None:
            row = VGroup(header, clock).arrange(
                DOWN if vertical else RIGHT, buff=0.25 if vertical else 0.85
            )
            row.scale(
                min(1, layout.width / row.width, layout.header_height / row.height)
            ).move_to(layout.header_center)
        score, tab = music.to_score_tab(
            gap=self.staff_gap,
            bars_per_line=self.bars_per_line,
            line_gap=self.line_gap,
            tab_config={
                "length": 10.2 if vertical else 16.3,
                "spacing": 0.30,
                "bar_padding": 1.9,
                "show_rhythm": False,
                "show_measure_numbers": False,
                "rule": p.MUTED,
                "ink": p.PAPER,
                **self.tab_config,
            },
            score_config={"spacing": 0.285, "ink": p.PAPER, **self.score_config},
        )
        pair = VGroup(score, tab)
        instruments = VGroup()
        board = keys = None
        if self.show_guitar:
            board = Fretboard(
                **{
                    "first_fret": 3,
                    "frets": 7,
                    "spacing": 0.46,
                    "tuning": music.tuning,
                    "uniform_frets": True,
                    "wood_opacity": 0,
                    "numbers_below": True,
                    **self.board_config,
                }
            )
            board.wires.set_stroke(width=2)
            board.inlays.set_opacity(0.3)
            board.strings.set_stroke(opacity=0.75)
            for note in dict.fromkeys(
                e.note for e in music.events if e.note is not None
            ):
                marker = board.marker(note, color=p.BOARD, text_color=p.PAPER)
                marker[0].set_stroke(self.trace, width=2)
                board.markers.add(marker)
            instruments.add(board)
        if self.show_piano:
            keys = PianoKeyboard(
                **{
                    "start": "F3",
                    "end": "A4",
                    "labels": "notes",
                    "key_height": 2.7,
                    "show_black_labels": False,
                    **self.keys_config,
                }
            )
            instruments.add(keys)
        if len(instruments):
            instruments.arrange(DOWN if vertical else RIGHT, buff=self.instrument_gap)
            layout.arrange(
                pair,
                instruments,
                weights=self.view_weights or ((1, 1.35) if vertical else (1.43, 1)),
                stack=True,
                buff=self.view_gap,
            )
        else:
            layout.arrange(pair)
        if host is not None:
            host.look_at(score.heads)
        self.play(
            Write(header[-1]),
            *([host.appear()] if host is not None else []),
            *([FadeIn(clock)] if clock is not None else []),
            run_time=1.65,
        )
        self.play(
            LaggedStart(DrawScore(score), DrawTab(tab), lag_ratio=0.31), run_time=2.1
        )
        if len(instruments):
            self.play(
                LaggedStart(
                    *(FadeIn(v, shift=0.12 * UP) for v in instruments), lag_ratio=0.2
                ),
                run_time=0.95,
            )
        for i, (voice, line) in enumerate(self.passes):
            if i:
                reset = [host.blink()] if host is not None else []
                if score.scrolling and self.rewind_time:
                    reset.extend(
                        [
                            ScrollScore(
                                score, start=music.beats, end=0, rate_func=smooth
                            ),
                            ScrollTab(tab, start=music.beats, end=0, rate_func=smooth),
                        ]
                    )
                    self.play(*reset, run_time=self.rewind_time)
                elif reset:
                    self.play(*reset)
            options = {
                "instrument": voice,
                "score": score,
                "board": board,
                "tab": tab,
                "metronome": clock,
                "link": MusicLink(keys, color=self.accent)
                if keys is not None
                else None,
                "score_color": self.accent,
                "marker_color": self.accent,
                "cursor_config": {"color": self.trace, "stroke_width": 3},
                **self.performance_config,
            }
            speed = self._speed(options.get("speed"))
            actions = []
            if line:
                script = Narration.from_beats(
                    music, [(0, music.beats, line)], speed=speed
                )
                actions.append(
                    AnimatedSubtitles(
                        script,
                        **layout.subtitles(**{"font_size": 30, **self.subtitle_config}),
                    )
                )
                if self.export_subtitles:
                    self.add_subcaption(line, duration=script.duration)
            self.perform(music, *actions, **options)
            if self.pause:
                self.wait(self.pause / speed)
        self.play(
            EraseScore(score),
            EraseTab(tab),
            Unwrite(header[-1]),
            *([FadeOut(instruments)] if len(instruments) else []),
            *([FadeOut(clock)] if clock is not None else []),
            *([host.disappear()] if host is not None else []),
            run_time=1.6,
        )


class ReadTwoVoices(ReadThePhrase):
    """The upper and lower parts have different note lengths on the same strings."""

    def __init__(
        self,
        *args,
        music=None,
        bpm=76,
        key="D",
        title="Two voices in D major",
        window_beats=None,
        voice_colors=(p.PAPER, p.BLUE),
        passes=(
            ("guitar", "Follow the white melody over the longer blue bass notes."),
        ),
        board_config=None,
        keys_config=None,
        tab_config=None,
        score_config=None,
        **kwargs,
    ):
        if music is None:
            d, e, fs, g = (
                GuitarNote(2, 3),
                GuitarNote(1, 0),
                GuitarNote(1, 2),
                GuitarNote(1, 3),
            )
            b, cs = GuitarNote(2, 0), GuitarNote(2, 2)
            melody = MusicTimeline.from_notes(
                [fs, e, d, e, fs, g, fs, e, d, b, cs, d, e, g, fs, e, d, cs, d, fs, d],
                beats=[
                    0.5,
                    0.5,
                    1,
                    1,
                    1,
                    1,
                    0.5,
                    0.5,
                    1,
                    1,
                    0.5,
                    0.5,
                    1,
                    0.5,
                    0.5,
                    1,
                    0.5,
                    0.5,
                    0.5,
                    0.5,
                    2,
                ],
                bpm=bpm,
            )
            bass = MusicTimeline.from_notes(
                [
                    GuitarNote(s, f)
                    for s, f in [(4, 0), (5, 0), (6, 3), (5, 2), (5, 0), (4, 2), (4, 0)]
                ],
                beats=[2, 2, 2, 2, 2, 2, 4],
            )
            music = MusicTimeline.from_voices(melody, bass)
        vertical = config.frame_height > config.frame_width
        kwargs.setdefault("view_weights", (1, 1.35) if vertical else (1.83, 1))
        kwargs.setdefault("view_gap", 0.18)
        super().__init__(
            *args,
            music=music,
            title=title,
            passes=passes,
            board_config={"first_fret": 1, "frets": 5, **(board_config or {})},
            keys_config={"start": "G2", "end": "A4", **(keys_config or {})},
            tab_config={
                "length": 10.2 if vertical else 21,
                "window_beats": window_beats
                if window_beats is not None
                else (None if kwargs.get("bars_per_line") else (4 if vertical else 7)),
                "cursor_anchor": 0.44,
                "voice_colors": voice_colors,
                **(tab_config or {}),
            },
            score_config={
                "key": key,
                "voice_colors": voice_colors,
                "key_color": p.BRASS,
                **(score_config or {}),
            },
            **kwargs,
        )
