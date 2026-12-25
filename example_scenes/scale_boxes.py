"""Run with python -m manim -qh example_scenes/scale_boxes.py PentatonicBoxes."""

from manim import *
from manim.music import palette as p


class PentatonicBoxes(Scene):
    """Show the same five pitches across the neck without moving the camera."""

    def construct(self):
        scale = Scale("A", "minor_pentatonic")
        board = Fretboard(
            first_fret=4,
            frets=6,
            length=12.1,
            spacing=0.56,
            uniform_frets=True,
            numbers_below=True,
            wood_opacity=0,
        ).shift(1.13 * DOWN)
        board.inlays.set_opacity(0)
        board.wires.set_stroke(p.WIRE, width=2)
        board.strings.set_stroke(opacity=0.72)
        host = ClefCreature(height=1.86).move_to([-5.8, 2.45, 0]).look_at(board)
        title = Text("A minor pentatonic", font_size=44, color=p.PAPER)
        title.next_to(host, RIGHT, buff=0.49).shift(0.35 * UP)
        notes = VGroup(
            *(
                Text(n, font_size=32, color=p.BRASS if n == scale.root else p.BLUE)
                for n in scale.notes
            )
        ).arrange(RIGHT, buff=0.55)
        notes.next_to(title, DOWN, buff=0.35).align_to(title, LEFT)
        digits = VGroup(
            *(Text(str(i), font_size=34, color=p.WIRE) for i in range(1, 6))
        )
        digits.arrange(RIGHT, buff=0.46).move_to([4.55, 2.1, 0])
        boxes = Text("Scale boxes", font_size=30, color=p.PAPER).next_to(
            digits, UP, buff=0.27
        )
        self.play(host.appear(), Write(title), run_time=1.2)
        self.play(
            Write(notes),
            FadeIn(board, shift=0.18 * UP),
            Write(boxes),
            FadeIn(digits),
            run_time=1.15,
        )

        def select(*indices):
            self.play(
                board.animate.set_pattern(scale, box=indices),
                *(
                    digit.animate.set_color(p.BRASS if i in indices else p.WIRE)
                    for i, digit in enumerate(digits, 1)
                ),
                run_time=0.68,
            )

        select(1)
        self.wait(0.7)
        self.play(board.animate.set_fret_range(1, 18), run_time=2.6)
        self.play(host.blink())
        for i in range(2, 6):
            select(*range(1, i + 1))
        self.wait(0.85)
        select(5)
        self.play(board.animate.set_fret_range(13, 18), run_time=2.2)
        self.wait(0.55)
        select(3, 4, 5)
        self.play(board.animate.set_fret_range(8, 13), run_time=2.25)
        select(3)
        self.play(host.blink())
        self.wait(0.45)
        select(1, 2, 3, 4, 5)
        self.play(ZoomFretboard(board, 1, 18), run_time=2.65)
        self.wait(1.45)
        self.play(
            FadeOut(board, shift=0.18 * DOWN),
            host.disappear(),
            FadeOut(notes, digits, boxes),
            Unwrite(title),
            run_time=1.1,
        )


class LinkedViews(Scene):
    """The score and tab stay aligned while the camera on the neck pulls back."""

    def construct(self):
        scale = Scale("Bb", "minor_pentatonic", box=1)
        positions = scale.box_notes()
        wheel = CircleOfFifths(radius=1.46).move_to(5.1 * LEFT + 2 * UP)
        name = Text("B♭ minor", font_size=25, color=p.PAPER).move_to(wheel)
        tab = TabSystem.from_notes(
            positions, length=8.7, spacing=0.20, show_rhythm=False
        )
        tab.move_to(1.7 * RIGHT + UP)
        staff = TrebleStaff(columns=len(positions), length=8.7, spacing=0.17)
        staff.move_to(1.7 * RIGHT + 2.8 * UP)
        spellings = dict(zip(scale.pitch_classes, scale.notes, strict=True))
        score = VGroup()
        for i, note in enumerate(positions):
            glyph = staff.note(note, i, spelling=spellings[note.midi % 12])
            glyph.shift((tab.position(i)[0] - staff.position(i)[0]) * RIGHT)
            score.add(glyph)

        board = Fretboard(
            6, first_fret=5, length=12, spacing=0.5, wood_opacity=0, numbers_below=True
        )
        board.set_pattern(scale, labels="degrees").shift(1.86 * DOWN)
        board.inlays.set_opacity(0)
        self.play(
            FadeIn(wheel, name, staff, score),
            DrawTab(tab),
            FadeIn(board, shift=0.2 * UP),
            run_time=1.6,
        )
        cursor = tab.get_cursor()
        self.play(
            wheel.sectors_for(scale).animate.set_fill(p.DEEP_BLUE),
            GrowFromCenter(cursor),
            run_time=0.75,
        )
        self.play(
            MoveTabCursor(cursor, tab, 0, tab.onsets[-1]),
            Succession(ZoomFretboard(board, 1, 18), ZoomFretboard(board, 5, 10)),
            run_time=7.2,
        )
        self.wait(0.45)
        self.play(
            FadeOut(wheel, name, staff, score, board, cursor),
            EraseTab(tab),
            run_time=1.2,
        )


class StagedFretZoom(Scene):
    """Pull back from the middle of the neck, unfold both ends, then return."""

    def construct(self):
        scale = Scale("A", "minor_pentatonic")
        board = Fretboard(
            first_fret=8,
            frets=6,
            length=12.1,
            spacing=0.56,
            uniform_frets=True,
            numbers_below=True,
            wood_opacity=0,
        ).shift(1.02 * DOWN)
        board.inlays.set_opacity(0)
        board.wires.set_stroke(p.WIRE, width=2)
        board.strings.set_stroke(opacity=0.72)
        board.set_pattern(scale)
        host = ClefCreature(height=1.8).look_at(DOWN + RIGHT)
        title = Text("A minor pentatonic", font_size=43, color=p.PAPER)
        notes = VGroup(
            *(
                Text(n, font_size=31, color=p.BRASS if n == scale.root else p.BLUE)
                for n in scale.notes
            )
        ).arrange(RIGHT, buff=0.56)
        heading = VGroup(title, notes).arrange(DOWN, buff=0.3)
        VGroup(host, heading).arrange(RIGHT, buff=0.5).move_to(2.38 * UP)
        self.play(
            host.appear(),
            Write(title),
            FadeIn(notes),
            FadeIn(board, shift=UP * 0.18),
            run_time=1.2,
        )
        self.wait(0.65)
        self.play(StagedZoomFretboard(board, 3, 18, run_time=4.2))
        self.play(host.blink())
        self.wait(1.1)
        self.play(StagedZoomFretboard(board, 8, 13, run_time=4.2))
        self.wait(0.85)
        self.play(
            host.disappear(), FadeOut(heading, board, shift=DOWN * 0.18), run_time=0.85
        )
