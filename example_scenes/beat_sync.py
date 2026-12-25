"""Render with python -m manim -qh example_scenes/beat_sync.py PentatonicPractice."""

from manim import *
from manim.music import palette as p


class PentatonicPractice(MusicScene):
    """One octave, two tempos. Audio, cursor, metronome and fingers share a clock."""

    def construct(self):
        scale = Scale("A", "minor_pentatonic", box=1)
        up = scale.box_notes()[:6]
        phrase = MusicTimeline.from_notes(
            up + up[::-1],
            beats=[0.5, 0.5, 0.5, 0.5, 1, 1] * 2,
            bpm=60,
            tempo_changes=((4, 90),),
        )
        tab = phrase.to_tab(length=12.3, spacing=0.28)
        tab.move_to(1.33 * UP)
        tab.lines.set_stroke(opacity=0.72)
        tab.measure_numbers.set_color(p.MUTED)
        board = Fretboard(
            first_fret=4,
            frets=6,
            length=12,
            spacing=0.445,
            uniform_frets=True,
            numbers_below=True,
            wood_opacity=0,
        ).set_pattern(scale)
        board.shift(1.97 * DOWN)
        board.inlays.set_opacity(0)
        board.wires.set_stroke(p.WIRE, width=2)
        board.strings.set_stroke(opacity=0.76)
        for marker in board.markers:
            marker[0].set_fill(p.BOARD).set_stroke(p.BLUE, width=2.2)
            marker[1].set_color(p.PAPER)

        title = Text("A minor pentatonic", font_size=38, color=p.PAPER).move_to(
            [-3.5, 3.32, 0]
        )
        host = ClefCreature(height=1.02).next_to(title, LEFT, buff=0.35).look_at(board)
        clock = Metronome().move_to([3.17, 3.32, 0])
        slow = Text("60 bpm", color=p.BRASS, font_size=31).move_to([5.15, 3.32, 0])
        fast = Text("90 bpm", color=p.BRASS, font_size=31).move_to(slow)
        self.play(host.appear(), Write(title), FadeIn(clock, slow), run_time=1.2)
        self.play(DrawTab(tab), FadeIn(board, shift=0.18 * UP), run_time=1.55)
        self.play(host.blink())
        self.perform(
            phrase,
            phrase.cue(ChangeCaption(slow, fast), start=3.65, beats=0.55),
            phrase.cue(StagedZoomFretboard(board, 1, 12), start=1, beats=3),
            board=board,
            tab=tab,
            metronome=clock,
            click=True,
        )
        self.wait(0.65)
        self.play(
            EraseTab(tab),
            FadeOut(board, clock, fast),
            Unwrite(title),
            host.disappear(),
            run_time=1.15,
        )
