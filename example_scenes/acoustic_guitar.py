"""One E minor voicing, from the instrument to a live Manim fretboard."""

import numpy as np

from manim import *
from manim.music import palette as p


def open_e_minor():
    return tuple(
        GuitarNote(s, f)
        for s, f in zip(range(6, 0, -1), (0, 2, 2, 0, 0, 0), strict=True)
    )


def strums(notes, bpm=76, directions=("down", "up", "down", "up"), spread=0.24):
    return MusicTimeline(
        tuple(
            MusicEvent(note, i, 1, velocity=0.8 if d == "up" else 1)
            for i, d in enumerate(directions)
            for note in notes
        ),
        bpm=bpm,
    ).strum(directions, spread=spread)


class AcousticToDiagram(MusicScene):
    guitar_type = AcousticGuitar

    def __init__(
        self,
        *args,
        player=False,
        bpm=76,
        guitar_config=None,
        board_config=None,
        move_config=None,
        strum_config=None,
        camera=None,
        performance_config=None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.with_player = player
        self.tempo = bpm
        self.guitar_config = guitar_config or {}
        self.board_config = board_config or {}
        self.move_config = move_config or {}
        self.strum_config = strum_config or {}
        self.performance_config = performance_config or {}
        self.orbit_camera = camera

    def construct(self):
        guitar = self.guitar_type(player=self.with_player, **self.guitar_config)
        sound = {"instrument": guitar.instrument, **self.performance_config}
        board = Fretboard(
            **{
                "frets": 6,
                "spacing": 0.62,
                "fret_aspect": 2.4,
                "numbers_below": True,
                **self.board_config,
            }
        ).shift(DOWN * 0.64)
        notes = open_e_minor()
        rhythm = strums(notes, self.tempo, **self.strum_config)
        self.play(FadeIn(guitar), run_time=1.1)
        if self.with_player:
            move = guitar.follow(
                rhythm,
                camera=self.orbit_camera or {"yaw": 0.14, "tilt": -0.12},
            )
        else:
            move = guitar.orbit(
                **(
                    self.orbit_camera
                    or {
                        "yaw": 0.32,
                        "tilt": 0.18,
                        "roll": 0.17,
                        "target": (-2, -2, 0),
                        "span": 122,
                    }
                )
            )
        self.perform(rhythm, move, **sound)
        self.play(guitar.to_fretboard(board, **{"run_time": 5.1, **self.move_config}))
        title = Text("E minor", font_size=56, color=p.PAPER)
        colors = {"E": p.BRASS, "G": p.BLUE, "B": p.SAGE}
        pitches = VGroup(
            *(Text(name, font_size=43, color=c) for name, c in colors.items())
        ).arrange(RIGHT, buff=0.42)
        legend = (
            VGroup(
                title,
                Line(0.3 * DOWN, 0.3 * UP, color=p.SLATE, stroke_width=2),
                pitches,
            )
            .arrange(RIGHT, buff=0.58)
            .move_to(UP * 2.56)
        )
        self.play(
            Write(title),
            Create(legend[1]),
            LaggedStart(*map(FadeIn, pitches), lag_ratio=0.26),
            run_time=1.35,
        )
        markers = VGroup(
            *(board.marker(note, color=colors[note.name]) for note in notes)
        )
        broken = MusicTimeline.from_notes(notes, beats=0.68, bpm=self.tempo)
        self.perform(
            broken,
            LaggedStart(
                *(GrowFromCenter(m) for m in markers), lag_ratio=1, rate_func=linear
            ),
            **sound,
        )
        self.wait(0.38)
        self.perform(
            strums(notes, self.tempo, ("down",), 0.42),
            board=board,
            **sound,
        )
        self.wait(1.05)
        self.play(
            FadeOut(legend, shift=0.12 * UP),
            FadeOut(board),
            FadeOut(markers),
            run_time=1.25,
        )


class PlayAcoustic(AcousticToDiagram):
    def __init__(self, *args, player=True, **kwargs):
        super().__init__(*args, player=player, **kwargs)


class AcousticChanges(MusicScene):
    """Match the player's fingertips to the numbered dots in each chart."""

    guitar_type = AcousticGuitar

    def __init__(
        self,
        *args,
        chords=("Em", "C", "G", "D", "Am", "Bm", "Em"),
        beats=2,
        bpm=72,
        directions=("down", "up"),
        spread=0.21,
        colors=None,
        progression_config=None,
        diagrams=None,
        diagram_config=None,
        player_config=None,
        lens_config=None,
        show_lens=True,
        follow_config=None,
        performance_config=None,
        entrance=1.15,
        exit_time=1.2,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.colors = (
            {1: p.BRASS, 2: p.BLUE, 3: p.SAGE, 4: p.LAVENDER}
            if colors is None
            else colors
        )
        self.chords = tuple(chords)
        self.progression_config = {
            "bpm": bpm,
            "beats": beats,
            "roman_numerals": False,
            "arrows": False,
            "spacing": 2.4,
            "font_size": 44,
            **(progression_config or {}),
        }
        self.diagram_config = {
            "show_title": False,
            "finger_colors": self.colors,
            **(diagram_config or {}),
        }
        self.strum_config = {"directions": directions, "spread": spread}
        self.diagrams = diagrams
        self.player_config = player_config or {}
        self.lens_config = lens_config or {}
        self.show_lens = show_lens
        self.follow_config = {
            "transition": 0.63,
            "lift": 1.55,
            "blink_beats": (2.6, 7.15, 11.8),
            **(follow_config or {}),
        }
        self.performance_config = performance_config or {}
        self.entrance = entrance
        self.exit_time = exit_time

    def construct(self):
        row = ChordProgression(self.chords, **self.progression_config)
        charts = (
            VGroup(*self.diagrams)
            if self.diagrams is not None
            else row.diagrams(height=2.2, buff=0.25, **self.diagram_config)
        )
        if self.diagrams is not None:
            for chart, symbol in zip(charts, row.symbols, strict=True):
                chart.scale_to_fit_height(2.2).next_to(symbol, DOWN, buff=0.25)
        music = row.to_guitar_timeline(diagrams=charts, **self.strum_config)
        strip = VGroup(row, charts)
        strip.scale(min(12.4 / strip.width, 2.18 / strip.height)).move_to(2.37 * DOWN)
        style = {
            "player": True,
            "chord": charts[0],
            "capo": charts[0].capo,
            "finger_colors": self.colors,
            **self.player_config,
        }
        player = self.guitar_type(**style)
        player.scale_to_fit_height(5.65).move_to(
            1.32 * UP + (2.65 * LEFT if self.show_lens else ORIGIN)
        )
        motions = [player.follow(music, **self.follow_config), row.follow()]
        views = Group(player)
        if self.show_lens:
            side = round(config.pixel_height * 0.62)
            lens = self.guitar_type(
                **{
                    **style,
                    "hand_view": True,
                    "roll": 0.04,
                    "resolution": (side, side),
                    **self.lens_config,
                }
            )
            lens.move_to(4.06 * RIGHT + 1.36 * UP)
            rim = Circle(
                radius=lens.width / 2, color=p.SLATE, stroke_width=2.3
            ).move_to(lens)
            views.add(lens, rim)
            motions.append(lens.follow(music, **{**self.follow_config, "camera": None}))
        # Follow the same beat map during tempo changes and repeated chords.
        guide = Line(0.5 * LEFT, 0.5 * RIGHT, stroke_width=3, color=p.BRASS)
        guide.scale_to_fit_width(charts[0].grid.width).next_to(
            charts[0].grid, DOWN, buff=0.16
        )

        def point_to_chord(line, alpha):
            beat = music.beat_at(alpha * music.duration)
            x = charts[0].grid.get_x()
            for start, chart in zip(row.starts[1:], charts[1:], strict=True):
                x = interpolate(
                    x,
                    chart.grid.get_x(),
                    smooth(np.clip(1 + (beat - start) / 0.32, 0, 1)),
                )
            line.set_x(x)

        views.add(guide)
        motions.append(UpdateFromAlphaFunc(guide, point_to_chord, rate_func=linear))
        self.play(
            FadeIn(views),
            LaggedStart(
                *(FadeIn(chart, shift=0.12 * UP) for chart in charts), lag_ratio=0.09
            ),
            FadeIn(row),
            run_time=self.entrance,
        )
        self.perform(
            music,
            *motions,
            **{"instrument": player.instrument, **self.performance_config},
        )
        self.wait(0.45)
        self.play(
            FadeOut(views), FadeOut(strip, shift=0.12 * DOWN), run_time=self.exit_time
        )
