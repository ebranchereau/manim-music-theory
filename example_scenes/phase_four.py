"""Render with python -m manim -qh example_scenes/phase_four.py PhaseFour."""

from manim import *
from manim.music import palette as p


class PhaseFour(MusicScene):
    """Five measures of A minor pentatonic with changing subdivisions."""

    bpm = 68
    window_beats = 7
    cursor_anchor = 0.38
    instrument = "guitar"
    click = True
    show_rhythm = True
    show_picking = True

    def construct(self):
        scale = Scale("A", "minor_pentatonic", box=1)
        a, c, d, e, g, high = scale.box_notes()[:6]
        phrase = MusicTimeline.from_notes(
            [
                a,
                c,
                d,
                e,
                g,
                high,
                g,
                e,
                d,
                None,
                a,
                c,
                d,
                e,
                g,
                high,
                high,
                g,
                e,
                d,
                c,
                d,
                a,
            ],
            beats=[1] * 4
            + [0.75, 0.25, 0.5, 0.5, 1, 1]
            + [1 / 3] * 3
            + [1, 1, 1]
            + [1.5, 0.5, 1, 2]
            + [1, 1, 1],
            bpm=self.bpm,
        )
        strokes = (
            ["down"] * 4
            + ["down", "up", "down", "up", "down", None]
            + ["down", "up", "down"]
            + ["down"] * 3
            + ["down", "up"]
            + ["down"] * 5
        )
        tab = phrase.to_tab(
            length=12.3,
            spacing=0.255,
            window_beats=self.window_beats,
            cursor_anchor=self.cursor_anchor,
            show_rhythm=self.show_rhythm,
            picking=strokes,
            show_picking=self.show_picking,
            pick_color=p.BLUE,
            ink=p.PAPER,
            rule=p.MUTED,
            rhythm_color=p.PAPER,
        ).move_to(1.48 * UP)
        tab.lines.set_stroke(opacity=0.68)
        board = Fretboard(
            first_fret=4,
            frets=6,
            length=12.2,
            spacing=0.416,
            uniform_frets=True,
            numbers_below=True,
            wood_opacity=0,
        ).set_pattern(scale)
        board.shift(2.07 * DOWN)
        board.inlays.set_opacity(0)
        board.wires.set_stroke(p.WIRE, width=2)
        board.strings.set_stroke(opacity=0.68)
        for marker in board.markers:
            marker[0].set_fill(p.BOARD).set_stroke(p.BLUE, width=2.2)
            marker[1].set_color(p.PAPER)

        title = Text("A minor pentatonic", font_size=40, color=p.PAPER).move_to(
            [-3.38, 3.34, 0]
        )
        host = ClefCreature(height=1.04).next_to(title, LEFT, buff=0.33).look_at(tab)
        clock = Metronome().move_to([3.06, 3.34, 0])
        tempo = Text(f"{self.bpm} bpm", font_size=31, color=p.BRASS).move_to(
            [5.13, 3.34, 0]
        )
        instructions = [
            (0, "Play one note on each click."),
            (3.39, "The dot adds half the note’s length."),
            (6.34, "Rest for one beat."),
            (7.39, "Fit three even notes into one beat."),
            (11.54, "Hold the dotted note for a beat and a half."),
            (14.4, "Let the tied note ring across the bar."),
            (16.71, "Resolve to A."),
        ]
        captions = [
            Text(line, font_size=29, color=p.BRASS).move_to(0.276 * DOWN)
            for _, line in instructions
        ]
        cues = [
            phrase.cue(
                ChangeCaption(captions[i - 1], captions[i], group=Group()),
                start=instructions[i][0],
                beats=0.48,
            )
            for i in range(1, len(captions))
        ]
        self.play(host.appear(), Write(title), FadeIn(clock, tempo), run_time=1.32)
        self.play(DrawTab(tab), FadeIn(board, shift=0.18 * UP), run_time=1.8)
        self.play(host.blink(), Write(captions[0]), run_time=1.05)
        self.perform(
            phrase,
            *cues,
            board=board,
            tab=tab,
            metronome=clock,
            link=MusicLink(tab),
            click=self.click,
            instrument=self.instrument,
            cursor_config={"color": p.BLUE, "stroke_width": 3},
        )
        self.wait(0.75)
        self.play(
            EraseTab(tab),
            FadeOut(board, clock, tempo, captions[-1]),
            Unwrite(title),
            host.disappear(),
            run_time=1.45,
        )
