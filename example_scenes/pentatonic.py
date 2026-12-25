"""Render with python -m manim -qm example_scenes/pentatonic.py Pentatonic."""

from pathlib import Path

from manim import *
from manim.music import palette

BG, PAPER, MUTED = palette.STAGE, palette.PAPER, palette.MUTED
COLORS = {
    "C": palette.BRASS,
    "G": palette.CLAY,
    "D": palette.SAGE,
    "A": palette.BLUE,
    "E": palette.LAVENDER,
}
# Sounding pitches A2 through C4 in open position.
POSITIONS = tuple(
    GuitarNote(s, f)
    for s, f in [(5, 0), (5, 3), (4, 0), (4, 2), (3, 0), (3, 2), (2, 1)]
)
MAJOR, MINOR = POSITIONS[1:], POSITIONS[:-1]


def label(words, size=28, color=PAPER, serif=False):
    return Text(words, font="Serif" if serif else "Sans", font_size=size, color=color)


def token(key):
    return VGroup(
        Dot(radius=0.43, color=COLORS[key]),
        Text(key, font="Sans", weight=BOLD, color=BG, font_size=34),
    )


def row(keys):
    return VGroup(*(token(key) for key in keys)).arrange(RIGHT, buff=0.27)


class Pentatonic(Scene):
    """Use one set of pitches to compare two tonal centers."""

    def cue(self, seconds):
        # Correct for frame rounding at different preview qualities.
        if seconds - self.time >= 1 / config.frame_rate:
            self.wait(seconds - self.time)

    def construct(self):
        self.camera.background_color = BG
        self.add_sound(str(Path(__file__).with_name("assets") / "pentatonic.wav"))
        host = ClefCreature(height=3.85).shift(5.1 * LEFT)
        student = ClefCreature(palette.SAGE, height=3).shift(5.1 * RIGHT + 0.42 * DOWN)
        title = label("Five notes", 64, serif=True).shift(1.27 * UP)
        notes = row("CDEGA")
        question = label("Major or minor?", 37, MUTED).shift(1.27 * DOWN)
        host.look_at(notes)
        student.look_at(notes).puzzled()
        self.add(host, student, title)
        self.play(
            LaggedStart(*(GrowFromCenter(n) for n in notes), lag_ratio=0.22),
            run_time=1.3,
        )
        self.play(
            FadeIn(question), ScratchHead(student), Succession(Wait(0.8), host.blink())
        )
        self.cue(4.65)
        self.play(FadeOut(Group(*self.mobjects)), run_time=0.45)

        wheel = CircleOfFifths(2.82).shift(3.60 * RIGHT)
        heading = label("The circle of fifths", 42, serif=True).move_to([-3.25, 2.4, 0])
        hint = label("Start on C", 28, MUTED).move_to([-3.25, 1.42, 0])
        chain = row("CGDAE").move_to([-3.25, 0.25, 0])
        guide = (
            ClefCreature(height=2.4).move_to([-3.25, -2, 0]).look_at(wheel.label("C"))
        )
        self.play(
            FadeIn(wheel), FadeIn(heading), FadeIn(hint), FadeIn(guide), run_time=0.6
        )
        self.play(
            wheel.sector("C").animate.set_fill(COLORS["C"]),
            wheel.label("C").animate.set_color(BG),
            run_time=0.4,
        )
        self.cue(6.6)
        self.play(
            Transform(hint, label("Four steps clockwise", 28, MUTED).move_to(hint)),
            run_time=0.45,
        )
        for i, k in enumerate("GDAE"):
            arc = Arc(
                radius=3,
                start_angle=PI / 2 - i * PI / 6,
                angle=-PI / 6,
                arc_center=wheel.get_center(),
                color=COLORS[k],
                stroke_width=5,
            )
            self.play(
                Create(arc),
                guide.animate.look_at(wheel.label(k)),
                wheel.sector(k).animate.set_fill(COLORS[k]),
                wheel.label(k).animate.set_color(BG),
                run_time=0.6,
            )
        for t, k, chip in zip(
            (10.25, 11.08, 11.9, 12.58, 13.3), "CGDAE", chain, strict=True
        ):
            self.cue(t)
            self.play(
                GrowFromCenter(chip),
                Indicate(wheel.label(k), color=BG, scale_factor=1.35),
                run_time=0.32,
            )
        self.cue(14.4)
        self.play(
            Transform(hint, label("From low to high", 28, MUTED).move_to(hint)),
            guide.animate.look_at(chain),
            run_time=0.65,
        )
        ordered = row("CDEGA").move_to(chain)
        self.play(
            *(
                chip.animate(path_arc=PI / 2).move_to(ordered["CDEGA".index(k)])
                for chip, k in zip(chain, "CGDAE", strict=True)
            ),
            run_time=1.65,
        )
        self.cue(17.65)
        self.play(chain[0].animate(rate_func=there_and_back).scale(1.2), run_time=0.7)
        self.cue(19)
        self.play(
            Transform(
                heading, label("C major pentatonic", 43, serif=True).move_to(heading)
            ),
            guide.blink(),
            run_time=0.65,
        )
        self.cue(21.65)
        self.play(
            Transform(hint, label("Penta means five", 28, MUTED).move_to(hint)),
            run_time=0.55,
        )
        self.cue(23.1)
        self.play(FadeOut(Group(*self.mobjects)), run_time=0.55)
        self.exercise(MAJOR, "C major pentatonic", 29)
        self.cue(35.25)
        self.play(FadeOut(Group(*self.mobjects)), run_time=0.48)
        self.exercise(MINOR, "A minor pentatonic", 41)
        self.cue(49)
        self.play(FadeOut(Group(*self.mobjects)), run_time=0.45)
        ending = label("Same five notes", 48, serif=True).shift(2.72 * UP)
        self.play(FadeIn(ending), run_time=0.45)
        for keys, words, y in [("CDEGA", "C major", 0.98), ("ACDEG", "A minor", -0.7)]:
            chips = row(keys).move_to([1.52, y, 0])
            name = label(words, 34, COLORS[keys[0]]).next_to(chips, LEFT, buff=0.78)
            ring = Circle(0.53, color=COLORS[keys[0]], stroke_width=3).move_to(chips[0])
            self.play(FadeIn(name), FadeIn(chips), Create(ring), run_time=0.55)
        self.play(
            FadeIn(label("Which note feels like home?", 30, MUTED).shift(2.45 * DOWN)),
            run_time=0.65,
        )
        self.cue(54.5)

    def exercise(self, scale, title, start):
        root = scale[0]
        color = COLORS[root.name]
        heading = label(title, 46, serif=True).to_edge(LEFT, buff=0.6).set_y(3.27)
        start_text = "Open fifth string" if not root.fret else "Fifth string  ·  Fret 3"
        hint = label(start_text, 25, color).to_edge(RIGHT, buff=0.6).set_y(3.24)
        rule = Line(6.5 * LEFT, 6.5 * RIGHT, color=palette.SLATE, stroke_width=2).set_y(
            2.69
        )
        neck = Fretboard(frets=4, length=7.6, spacing=0.39).move_to([-2.36, 1.26, 0])
        staff = TrebleStaff(6, length=8.15, spacing=0.235).shift(
            2.36 * LEFT + 1.00 * DOWN
        )
        tab = Tablature(6, length=8.15, background=BG).shift(2.36 * LEFT + 2.8 * DOWN)
        teacher = ClefCreature(height=2.75).move_to([4.3, -1.7, 0]).look_at(neck)
        chips = (
            row("".join(n.name for n in scale[:-1]))
            .scale(0.74)
            .move_to([4.25, 1.88, 0])
        )
        home = label(f"Home note   {root.name}", 27, color).move_to([4.25, 0.83, 0])
        self.play(
            FadeIn(VGroup(heading, hint, rule, neck, staff, tab, teacher, chips, home)),
            run_time=0.65,
        )
        self.cue(start - 3.85)
        marker = neck.marker(root, color=color)
        self.play(GrowFromCenter(marker), teacher.blink(), run_time=0.45)
        self.cue(start - 0.85)
        self.play(marker.animate(rate_func=there_and_back).scale(1.3), run_time=0.58)
        previous = None
        for i, n in enumerate(scale):
            self.cue(start + i * 0.9)
            ink = COLORS[n.name]
            highlight = VGroup(
                Circle(0.405, color=ink, stroke_width=3).move_to(chips[i % 5]),
                Circle(0.225, color=ink, stroke_width=3).move_to(neck.position(n)),
            )
            cues = [
                FadeIn(staff.note(n, i, color=ink)),
                FadeIn(tab.note(n, i, color=ink)),
                teacher.animate.look_at(neck.position(n)),
                FadeIn(highlight),
            ]
            if previous is not None:
                cues.extend(
                    [FadeOut(previous), GrowFromCenter(neck.marker(n, color=ink))]
                )
            self.play(*cues, run_time=0.24)
            previous = highlight
        self.cue(start + 5.25)
        self.play(teacher.blink())
