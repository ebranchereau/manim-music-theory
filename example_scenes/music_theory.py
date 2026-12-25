"""Render with python -m manim -qm example_scenes/music_theory.py FifthsOnGuitar."""

from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    PI,
    RIGHT,
    TAU,
    UP,
    Arc,
    Arrow,
    Circle,
    CircleOfFifths,
    Create,
    Dot,
    FadeIn,
    FadeOut,
    Fretboard,
    GrowFromCenter,
    GuitarNote,
    Line,
    Scene,
    Tablature,
    Text,
    TrebleStaff,
    VGroup,
)
from manim.music import palette

BACKGROUND = palette.STAGE
PAPER = palette.PAPER
MUTED = palette.MUTED
COLORS = (palette.BRASS, palette.CLAY, palette.SAGE, palette.BLUE)
NOTES = (
    GuitarNote(5, 3),  # C3
    GuitarNote(4, 5),  # G3
    GuitarNote(2, 3),  # D4
    GuitarNote(1, 5),  # A4
)


def caption(index):
    """Show the current interval and the destination on the neck."""
    note = NOTES[index]
    pair = VGroup()
    if index:
        pair.add(
            Text(NOTES[index - 1].name, font="Serif", color=COLORS[index - 1]),
            Arrow(0.27 * LEFT, 0.27 * RIGHT, buff=0, color=MUTED, stroke_width=3),
        )
    pair.add(Text(note.name, font="Serif", color=COLORS[index]))
    pair.arrange(RIGHT, buff=0.16).scale_to_fit_height(0.62)
    if pair.width > 2.85:
        pair.scale_to_fit_width(2.85)
    title = Text(
        "Perfect fifth" if index else "Start on", font="Sans", color=PAPER, font_size=23
    )
    position = Text(
        f"String {note.string}  ·  Fret {note.fret}",
        font="Sans",
        color=MUTED,
        font_size=20,
    )
    return VGroup(title, pair, position).arrange(DOWN, buff=0.24)


class FifthsOnGuitar(Scene):
    """Walk clockwise through three perfect fifths on a standard guitar."""

    def construct(self):
        self.camera.background_color = BACKGROUND
        title = Text("The circle of fifths", font="Serif", font_size=52, color=PAPER)
        if title.width > 6.4:
            title.scale_to_fit_width(6.4)
        title.to_edge(LEFT, buff=0.53).set_y(3.28)
        hint = Text(
            "Each step clockwise adds 7 semitones.",
            font="Sans",
            font_size=24,
            color=MUTED,
        )
        if hint.width > 6.4:
            hint.scale_to_fit_width(6.4)
        hint.to_edge(RIGHT, buff=0.53).set_y(3.23)
        rule = Line(
            6.58 * LEFT, 6.58 * RIGHT, color=palette.SLATE, stroke_width=1.5
        ).set_y(2.71)

        center = 3.79 * LEFT + 0.49 * DOWN
        wheel = CircleOfFifths(radius=2.63).move_to(center)
        track = Circle(radius=2.8, color=palette.SLATE, stroke_width=1.5).move_to(
            center
        )
        ticks = VGroup(
            Line(2.75 * UP, 2.85 * UP, color=palette.WIRE, stroke_width=2)
            .rotate(i * TAU / 12, about_point=ORIGIN)
            .shift(center)
            for i in range(12)
        )
        neck = Fretboard().move_to(3.14 * RIGHT + 1.24 * UP)
        staff = TrebleStaff(len(NOTES)).shift(3.08 * RIGHT + 1.1 * DOWN)
        tab = Tablature(len(NOTES), background=BACKGROUND).shift(
            3.08 * RIGHT + 2.88 * DOWN
        )

        self.add(title, hint, rule)
        self.play(
            FadeIn(wheel, scale=0.94),
            Create(track),
            FadeIn(ticks),
            FadeIn(neck),
            FadeIn(staff),
            FadeIn(tab),
            run_time=0.9,
        )
        previous = None
        for i, (note, color) in enumerate(zip(NOTES, COLORS, strict=True)):
            angle = PI / 2 - i * TAU / 12
            point = track.point_at_angle(angle)
            current = caption(i).move_to(center)
            if previous is not None:
                step = Arc(
                    radius=2.8,
                    start_angle=angle + TAU / 12,
                    angle=-TAU / 12,
                    arc_center=center,
                    color=color,
                    stroke_width=5,
                )
                self.play(
                    Create(step), FadeOut(previous, shift=0.12 * UP), run_time=0.55
                )
            self.play(
                wheel.sector(note.midi).animate.set_fill(color),
                wheel.label(note.midi).animate.set_color(BACKGROUND),
                GrowFromCenter(Dot(point, radius=0.078, color=color).set_z_index(1)),
                FadeIn(current, shift=0.12 * UP),
                run_time=0.55,
            )
            # Guitar is written one octave above its sounding pitch.
            self.play(
                GrowFromCenter(neck.marker(note, color=color)),
                FadeIn(staff.note(note, i, color=color), shift=0.08 * UP),
                FadeIn(tab.note(note, i, color=color)),
                run_time=0.45,
            )
            previous = current
            self.wait(1.45)
        self.wait(1)
