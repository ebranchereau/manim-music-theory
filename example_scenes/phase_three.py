"""Render with python -m manim -qh example_scenes/phase_three.py PhaseThree."""

from manim import *
from manim.music import palette as p


def neck(frets, first=1, spacing=0.42):
    board = Fretboard(
        frets,
        first_fret=first,
        spacing=spacing,
        uniform_frets=True,
        length=12,
        numbers_below=True,
        wood_opacity=0,
    ).shift(1.86 * DOWN)
    board.inlays.set_opacity(0)
    board.wires.set_stroke(p.WIRE, width=2)
    board.strings.set_stroke(opacity=0.68)
    return board


def words(s, size=40, color=p.PAPER):
    return Text(s, font_size=size, color=color)


def harmony(notes, seconds=1.6):
    return MusicTimeline([MusicEvent(n, 0, seconds) for n in notes], bpm=60)


class PhaseThree(MusicScene):
    """Six short lessons on shapes, sounds and harmony."""

    bpm = 84

    chapters = ("open_shapes", "caged", "voice_leading", "modes", "geometry", "lattice")

    def __init__(self, *args, chapters=None, **kwargs):
        super().__init__(*args, **kwargs)
        if chapters is not None:
            self.chapters = tuple(chapters)
            if not set(self.chapters) <= set(PhaseThree.chapters):
                raise ValueError("Choose chapters from PhaseThree.chapters")

    def construct(self):
        for name in self.chapters:
            getattr(self, name)()

    def open_shapes(self):
        title = words("What changes from A minor to C major?", 45).shift(3.18 * UP)
        am = ChordDiagram("Am", labels="notes", spacing=0.59, fret_height=0.7).move_to(
            [-4.4, -0.17, 0]
        )
        c = ChordDiagram("C", labels="notes", spacing=0.59, fret_height=0.7)
        keys = PianoKeyboard(
            "A2", "G4", length=7.6, labels="notes", key_height=2.15
        ).move_to([2, -0.54, 0])
        caption = words("Listen for C and E.", 33, p.BLUE).move_to([2.31, 1.48, 0])
        host = ClefCreature(height=1.38).move_to([-1.38, 1.52, 0]).look_at(am)
        self.play(Write(title), host.appear(), run_time=1.35)
        self.play(
            DrawChord(am), FadeIn(keys, shift=0.2 * UP), Write(caption), run_time=1.8
        )
        self.perform(harmony(am.sounding), link=MusicLink(am, keys, color=p.SAGE))
        next_caption = words("Both chords keep C and E.", 32, p.BRASS).move_to(caption)
        self.play(
            ChangeChord(am, c), ChangeCaption(caption, next_caption), run_time=1.55
        )
        self.perform(harmony(c.sounding), link=MusicLink(c, keys, color=p.SAGE))
        self.play(
            Succession(Wait(0.49), host.blink(), Wait(0.64)),
            MusicLink(keys, c, color=p.BLUE).highlight("C", "E"),
            run_time=1.35,
        )
        self.play(
            Unwrite(title),
            host.disappear(),
            FadeOut(c, keys, next_caption),
            run_time=1.1,
        )

    def caged(self):
        board = neck(15, spacing=0.43)
        colors = (p.BLUE, p.SAGE, p.LAVENDER, p.CLAY, p.MUTED)
        shapes = CAGED(
            board,
            "C",
            colors=colors,
            outline_config={"padding": 0.17, "fill_opacity": 0.065},
        )
        title = words("C major across the neck", 48).move_to(3 * UP)
        names = (
            VGroup(
                *(
                    words(f"{s} shape", 29, col)
                    for s, col in zip("CAGED", colors, strict=True)
                )
            )
            .arrange(RIGHT, buff=0.69)
            .move_to(1.7 * UP)
        )
        caption = words("The gold notes are all C.", 28, p.MUTED).move_to(0.76 * UP)
        self.play(Write(title), FadeIn(board, shift=0.24 * UP), run_time=1.3)
        self.play(FadeIn(shapes.markers), Write(caption), run_time=1.25)
        for i, notes in enumerate(shapes.positions.values()):
            self.perform(
                harmony(notes, 1.46),
                Create(shapes.outlines[i]),
                Write(names[i]),
                link=MusicLink(shapes.markers, color=colors[i], ring_scale=1.32),
            )
        self.wait(0.65)
        self.play(FadeOut(title, names, caption, board, shapes), run_time=1.15)

    def voice_leading(self):
        title = words("Keep the common tones still", 46).move_to(3.32 * UP)
        board = neck(7, first=2)
        row = ChordProgression(
            ["C", "Am", "F", "G", "C"], spacing=2.25, beats=2, bpm=72
        ).shift(2.15 * UP)
        keys = PianoKeyboard(
            "G3", "C5", length=10.6, key_height=1.32, labels="C"
        ).shift(0.55 * UP)
        motion = VoiceLeading(board, row, show_distances=True, transition=0.3)
        self.play(Write(title), FadeIn(row, shift=0.2 * UP), run_time=1.4)
        self.play(FadeIn(board, keys), FadeIn(motion.mobject), run_time=1.45)
        self.perform(
            motion,
            row.follow(),
            link=MusicLink(keys, color=p.SAGE),
            instrument="piano",
        )
        self.wait(0.55)
        self.play(
            Unwrite(title), FadeOut(row, keys, board, motion.mobject), run_time=1.25
        )

    def modes(self):
        minor, dorian = Scale("A", "minor"), Scale("A", "dorian")
        board = neck(6, first=4).set_pattern(minor)
        title = words("Raise the sixth by one fret", 46).move_to(3.25 * UP)
        compare = MusicComparison(
            minor,
            dorian,
            titles=("A natural minor", "A Dorian"),
            spacing=0.96,
            font_size=37,
        ).move_to(1.48 * UP)
        self.play(Write(title), FadeIn(board), run_time=1.35)
        self.play(FadeIn(compare, shift=0.2 * UP), run_time=1.15)
        for i, scale in enumerate((minor, dorian)):
            if i:
                self.play(TransformScale(board, scale), run_time=1.6)
            phrase = MusicTimeline.from_notes(scale.midi_notes(3) + (69,), bpm=148)
            self.perform(
                phrase,
                link=MusicLink(
                    board, compare.rows[i], match="pitch_class", color=p.BRASS
                ),
            )
        self.play(MusicLink(board, compare).highlight("F#"), run_time=1.3)
        self.play(Unwrite(title), FadeOut(compare, board), run_time=1.15)

    def geometry(self):
        wheel = ChromaticCircle(radius=2.15).shift(3.5 * LEFT + 0.7 * UP)
        title = words("A perfectly even chord", 39).move_to([3.17, 2.52, 0])
        detail = words("C augmented", 36, p.BRASS).move_to([3.17, 1.43, 0])
        text = words("Four semitones per side", 29, p.MUTED).move_to([3.17, 0.54, 0])
        keys = PianoKeyboard(
            "C3",
            "B5",
            length=11.2,
            key_height=1.42,
            labels="notes",
            show_black_labels=False,
        ).move_to(2.94 * DOWN)
        self.play(FadeIn(wheel, scale=0.85), Write(title), FadeIn(keys), run_time=1.45)
        chord = Chord("C", "augmented")
        poly = wheel.polygon(chord)
        self.play(
            Write(detail),
            Write(text),
            Create(poly),
            keys.animate.set_range("C4", "C5"),
            run_time=1.7,
        )
        self.perform(
            chord.midi_notes(),
            link=MusicLink(wheel, keys, color=p.BRASS),
            instrument="piano",
        )
        new = words("A third of a turn lands on the same notes.", 25, p.BLUE).move_to(
            [3.17, -0.55, 0]
        )
        self.play(
            Rotate(poly, angle=wheel.step * 4, about_point=wheel.rim.get_center()),
            Write(new),
            run_time=2.35,
        )
        self.perform(
            harmony(chord.midi_notes()), link=MusicLink(wheel, keys), instrument="piano"
        )
        self.play(FadeOut(wheel, poly, keys, title, detail, text, new), run_time=1.2)

    def lattice(self):
        title = words("Two maps of the same harmony", 45).move_to(3.36 * UP)
        wheel = CircleOfFifths(
            radius=2.42, relative_minors=True, key_signatures=True, roman_numerals=True
        ).move_to([-3.78, 0.07, 0])
        lattice = Tonnetz(
            rows=6, columns=7, spacing=0.88, dot_radius=0.193, font_size=21
        ).move_to([3.03, 0.05, 0])
        face = lattice.triangle("C")
        row = ChordProgression(
            ["C", "Am", "F", "Dm"], roman_numerals=False, font_size=36, spacing=2.12
        ).move_to(3.12 * DOWN)
        self.play(Write(title), FadeIn(wheel, lattice), run_time=1.65)
        self.play(FadeIn(row), Create(face), run_time=1.25)
        for i, chord in enumerate(row.chords):
            if i:
                self.play(lattice.transition_to(face, chord), run_time=0.95)
            link = MusicLink(wheel, lattice, match="pitch_class", color=p.BRASS).bind(
                row.symbols[i], chord.root
            )
            self.perform(
                harmony(chord.midi_notes(3), 1.28), link=link, instrument="piano"
            )
        self.play(Unwrite(title), FadeOut(wheel, lattice, face, row), run_time=1.45)
