"""Build a drum groove one layer at a time and play a guitar part over it."""

from manim import *
from manim.music import palette as p


class BuildTheBeat(MusicScene):
    """A backbeat lesson with a persistent drum grid and optional guitar."""

    def __init__(
        self,
        *args,
        bpm=80,
        title="Building a backbeat",
        groove=None,
        groove_config=None,
        music=None,
        passes=None,
        guitar_passes=None,
        colors=None,
        show_guitar=True,
        show_host=True,
        show_subtitles=True,
        export_subtitles=True,
        blink_passes=(1, 3),
        kit_config=None,
        icon_config=None,
        grid_config=None,
        board_config=None,
        host_config=None,
        layout_config=None,
        title_config=None,
        subtitle_config=None,
        performance_config=None,
        view_weights=(1, 1.14),
        view_gap=0.46,
        intro_time=1.5,
        draw_time=1.8,
        switch_time=1.0,
        exit_time=1.4,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.groove = (
            groove if groove is not None else DrumGroove(**(groove_config or {}))
        )
        self.title, self.colors = title, colors or {}
        self.show_guitar, self.show_host = show_guitar, show_host
        self.show_subtitles, self.export_subtitles = show_subtitles, export_subtitles
        self.blink_passes = tuple(blink_passes)
        self.kit = DrumKit(**(kit_config or {}))
        self.icon_config, self.grid_config = icon_config or {}, grid_config or {}
        self.board_config, self.host_config = board_config or {}, host_config or {}
        self.layout_config, self.title_config = layout_config or {}, title_config or {}
        self.subtitle_config, self.performance = (
            subtitle_config or {},
            performance_config or {},
        )
        self.weights, self.gap = view_weights, view_gap
        self.intro_time, self.draw_time, self.switch_time, self.exit_time = (
            intro_time,
            draw_time,
            switch_time,
            exit_time,
        )
        drum = self.groove
        if music is None:
            a, e, g = GuitarNote(6, 5), GuitarNote(5, 7), GuitarNote(4, 5)
            music = MusicTimeline.from_notes(
                [a, None, e, g, e, None, a],
                beats=[n * drum.bar_beats / 8 for n in (2, 1, 1, 1, 1, 1, 1)],
                bpm=bpm,
                beats_per_bar=drum.beats_per_bar,
                beat_unit=drum.beat_unit,
            )
        self.music = music
        self.clock = MusicTimeline.from_notes(
            [None],
            beats=drum.bar_beats,
            bpm=music.bpm,
            beats_per_bar=drum.beats_per_bar,
            beat_unit=drum.beat_unit,
        )
        if passes is None:
            if groove is None and not groove_config:
                passes = (
                    ("kick", "Start with the kick on 1 and 3.", 1),
                    (("kick", "snare"), "The snare answers on 2 and 4.", 1),
                    ("hat", "Count two hi-hat taps per beat.", 1),
                    (None, "Now listen to all three together.", 1),
                    (None, "Clap with the snare on 2 and 4.", 1),
                )
            else:
                passes = [
                    (name, f"Listen to the {name}.", 1) for name in drum.parts
                ] + [(None, "Now put the parts together.", 1)]
        self.passes = tuple(passes)
        self.guitar_passes = (
            tuple(guitar_passes)
            if guitar_passes is not None
            else (
                (None, "Keep the beat under the guitar.", 1),
                (None, "Can you tap along with the drums?", 1),
                (None, "Try it a little faster.", 1.25),
                (None, "Keep the pulse steady.", 1.25),
            )
        )

    def construct(self):
        vertical = config.frame_height > config.frame_width
        layout = LessonLayout(
            **{
                "margin": 0.46 if vertical else 0.65,
                "header_height": 1.7 if vertical else 1.12,
                "subtitle_height": (1.7 if vertical else 1)
                if self.show_subtitles
                else 0,
                **self.layout_config,
            }
        )
        host = (
            ClefCreature(**{"height": 1.08, **self.host_config})
            if self.show_host
            else None
        )
        title = layout.header(
            self.title, host=host, **{"font_size": 45, **self.title_config}
        )[-1]
        icons = DrumIcons(
            self.groove,
            **{
                "colors": self.colors,
                "gap": 0.52 if vertical else 0.95,
                **self.icon_config,
            },
        )
        grid = self.groove.to_grid(
            **{
                "colors": self.colors,
                "length": 6.9 if layout.portrait else 9.4,
                "font_size": 34 if vertical else 29,
                "row_gap": 1.25 if vertical else 0.74,
                "radius": 0.143 if vertical else 0.112,
                **self.grid_config,
            }
        )
        board = None
        if self.show_guitar:
            board = Fretboard(
                **{
                    "frets": 7 if vertical else 10,
                    "first_fret": 2 if vertical else 1,
                    "numbers_below": True,
                    "tuning": self.music.tuning,
                    **self.board_config,
                }
            )
            layout.arrange(board, grid, stack=True, weights=self.weights, buff=self.gap)
        layout.arrange(icons, grid, stack=True, weights=self.weights, buff=self.gap)
        intro = [Write(title)]
        outro = [Unwrite(title), FadeOut(grid, shift=DOWN * 0.12)]
        if host is not None:
            host.look_at(icons)
            intro.append(host.appear())
            outro.append(host.disappear())
        self.play(*intro, run_time=self.intro_time)
        self.play(
            LaggedStart(
                DrawBorderThenFill(icons),
                Create(grid.rows),
                FadeIn(grid.guides, grid.labels),
                FadeIn(grid.symbols),
                lag_ratio=0.28,
            ),
            run_time=self.draw_time,
        )
        self.add(grid)

        def play_passes(music, passes, lead):
            options = {
                "instrument": "guitar" if lead else None,
                "groove": self.groove,
                "drum_views": (grid,) if lead else (grid, icons),
                "drum_kit": self.kit,
                "drum_volume": 0.83,
                "board": board if lead else None,
                **self.performance,
            }
            speed = self._speed(options.pop("speed", None))
            for i, (parts, caption, rate) in enumerate(passes):
                script = Narration.from_beats(
                    music, [(0, music.beats, caption)], speed=speed * self._speed(rate)
                )
                actions = []
                if host is not None and i in self.blink_passes:
                    actions.append(
                        music.cue(
                            host.blink(),
                            start=0.72 * music.beats,
                            beats=0.08 * music.beats,
                        )
                    )
                self.narrate(
                    script,
                    *actions,
                    music=music,
                    drum_parts=parts,
                    show_subtitles=self.show_subtitles,
                    export_subtitles=self.export_subtitles,
                    subtitle_config=layout.subtitles(
                        **{"font_size": 32, "color": p.PAPER, **self.subtitle_config}
                    ),
                    **options,
                )

        play_passes(self.clock, self.passes, False)
        if board is not None:
            self.play(
                LaggedStart(
                    FadeOut(icons, shift=UP * 0.12),
                    FadeIn(board, shift=UP * 0.12),
                    lag_ratio=0.75,
                ),
                run_time=self.switch_time,
            )
            play_passes(self.music, self.guitar_passes, True)
        outro.append(FadeOut(board if board is not None else icons))
        self.play(*outro, run_time=self.exit_time)
