"""Render with python -m manim -qh example_scenes/linked_triads.py LinkedTriads."""

from manim import *
from manim.music import palette as p


class LinkedTriads(MusicScene):
    """Three voicings of C major on the top strings, in standard tuning."""

    bpm = 72
    outline_style = "smooth"
    colors = (p.BLUE, p.SAGE, p.LAVENDER)
    instrument = "guitar"

    def construct(self):
        chord = Chord("C")
        shapes = chord.guitar_voicings(
            strings=(1, 2, 3),
            first_fret=2,
            last_fret=14,
            inversions=(0, 1, 2),
            max_stretch=3,
        )
        board = Fretboard(
            first_fret=2,
            frets=13,
            spacing=0.442,
            length=12,
            numbers_below=True,
            uniform_frets=True,
            wood_opacity=0,
        ).shift(1.76 * DOWN)
        board.inlays.set_opacity(0)
        board.wires.set_stroke(p.WIRE, width=2)
        board.strings.set_stroke(opacity=0.68)
        outlines = []
        for shape, color in zip(shapes, self.colors, strict=True):
            for note in shape:
                board.add(
                    board.marker(note, color=p.BRASS if note.name == "C" else color)
                )
            outlines.append(
                board.outline(
                    shape,
                    style=self.outline_style,
                    color=color,
                    padding=0.22,
                    stroke_width=3,
                    fill_opacity=0.065,
                )
            )
        board.set_fret_range(2, 7)
        wheel = CircleOfFifths(radius=1.48).move_to([-5.05, 1.94, 0])
        wheel.sectors_for(chord).set_fill(p.DEEP_BLUE)
        name = Text("C major", font_size=27, color=p.PAPER).move_to(wheel)
        title = Text("Three ways to play C major", font_size=36, color=p.PAPER).move_to(
            [1.62, 3.55, 0]
        )
        captions = [
            Text(text, font_size=32, color=color).move_to(title)
            for text, color in zip(
                (
                    "Root position   ·   C in the bass",
                    "First inversion   ·   E in the bass",
                    "Second inversion   ·   G in the bass",
                ),
                self.colors,
                strict=True,
            )
        ]
        events = []
        for i, shape in enumerate(shapes):
            events.extend(MusicEvent(note, 4 * i + j) for j, note in enumerate(shape))
            events.extend(MusicEvent(note, 4 * i + 3) for note in shape)
        phrase = MusicTimeline(events, bpm=self.bpm)
        tab = phrase.to_tab(length=9.4, spacing=0.202, show_rhythm=False).move_to(
            [1.65, 0.84, 0]
        )
        tab.lines.set_stroke(opacity=0.62)
        tab.measure_numbers.set_color(p.MUTED)
        staff = TrebleStaff(columns=12, length=9.4, spacing=0.16).move_to(
            [1.65, 2.24, 0]
        )
        score = VGroup()
        for event in phrase.events:
            col = int(event.start)
            glyph = staff.note(event.note, col, color=p.PAPER)
            glyph.shift((tab.position(col)[0] - staff.position(col)[0]) * RIGHT)
            score.add(glyph)

        link = MusicLink(
            board,
            wheel,
            score,
            tab,
            match="position",
            color=p.BRASS,
            ring_scale=1.3,
            ring_width=4,
        )
        self.play(FadeIn(wheel, name), Write(title), run_time=1.32)
        self.play(
            FadeIn(board, shift=0.2 * UP),
            DrawTab(tab),
            FadeIn(staff, score),
            run_time=1.65,
        )
        self.play(Create(outlines[0]), run_time=1.05)
        self.play(StagedZoomFretboard(board, 2, 14), run_time=3.1)
        self.play(
            LaggedStart(Create(outlines[1]), Create(outlines[2]), lag_ratio=0.48),
            run_time=1.75,
        )
        self.play(ChangeCaption(title, captions[0]), run_time=0.95)
        self.perform(
            phrase,
            *(
                phrase.cue(
                    ChangeCaption(captions[i - 1], captions[i], group=Group()),
                    start=i * 4 - 0.32,
                    beats=0.82,
                )
                for i in (1, 2)
            ),
            tab=tab,
            link=link,
            instrument=self.instrument,
        )
        self.wait(0.58)
        question = Text("Where is the third?", font_size=44, color=p.PAPER).move_to(
            [1.62, 2.46, 0]
        )
        self.play(
            EraseTab(tab),
            FadeOut(score, staff, *outlines),
            ChangeCaption(captions[-1], question),
            run_time=1.36,
        )
        high_c = shapes[1][-1]
        high_e = shapes[2][-1]
        third = board.interval(
            high_c,
            "M3",
            label="Major third",
            show_semitones=True,
            label_buff=0.64,
            font_size=27,
            color=p.BRASS,
        )
        self.play(FadeIn(third, shift=0.12 * UP), run_time=0.8)
        pair = MusicLink(board, wheel, match="position", ring_scale=1.35)
        self.perform([high_c, high_e], link=pair, instrument=self.instrument, speed=0.8)
        answer = Text(
            "E is the major third of C.", font_size=37, color=p.PAPER
        ).move_to(question)
        self.play(ChangeCaption(question, answer), run_time=1.12)
        self.play(
            MusicLink(board, wheel, match="pitch_class", ring_scale=1.35).highlight(
                high_e
            ),
            run_time=2.1,
        )
        self.play(FadeOut(wheel, name, board, third), Unwrite(answer), run_time=1.25)
