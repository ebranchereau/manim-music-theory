"""Render with manim -qh -t --format mov example_scenes/guitar_overlay.py GuitarOverlay.

GuitarOverlay leaves the spaces between strings transparent. ShadedGuitarOverlay
and PaperGuitarOverlay add a strip for busy footage. TriadOverlay and
PaperTriadOverlay show closed C major triads on strings three through one.
"""

from manim import *
from manim.music import palette


class GuitarOverlay(Scene):
    """Silent 16:9 overlay. Each technique takes two seconds, including handles."""

    panel = None
    diagram_only = False

    def make_neck(self, frets=12):
        paper = self.panel is WHITE
        self.ink = BLACK if paper else WHITE
        self.accent = palette.DEEP_BLUE if paper else palette.BLUE
        self.muted = GRAY_D if paper else GRAY_B
        if self.panel is not None:
            strip = Rectangle(
                width=config.frame_width,
                height=3.63,
                stroke_width=0,
                fill_color=self.panel,
                fill_opacity=1,
            )
            self.add(strip.to_edge(DOWN, buff=0))

        board = Fretboard(
            frets=frets,
            uniform_frets=True,
            numbers_below=True,
            length=12.25,
            spacing=0.38,
            wood_opacity=0,
            string_color=self.ink,
            label_color=self.ink,
        ).to_edge(DOWN, buff=0.25)
        board.wires.set_stroke(palette.WIRE, width=2)
        board.wires[0].set_stroke(self.ink, width=8)
        board.inlays.set_fill(palette.WIRE)
        board.numbers.set_color(self.muted)
        for i, string in enumerate(board.strings):
            string.set_stroke(width=1.6 + 0.36 * i)
        if self.panel is None:
            for obj in [*board.strings, *board.labels, *board.numbers, *board.wires]:
                obj.set_stroke(
                    BLACK, width=obj.stroke_width + 3, opacity=0.85, background=True
                )
            board.numbers.set_color(WHITE)
            board.wires[1:].set_stroke(GRAY_B)
        self.add(board)
        return board

    def heading(self, board, title, detail, notes):
        name = Text(title, font="Serif", font_size=34, color=self.ink)
        left = VGroup(name)
        if detail:
            left.add(Text(detail, font="Serif", font_size=28, color=self.accent))
            left.arrange(RIGHT, buff=0.36)
        left.set_y(-0.77).align_to(board, LEFT)
        right = Text(notes, font="Serif", font_size=28, color=self.ink)
        right.set_y(-0.77).align_to(board, RIGHT)
        header = VGroup(left, right)
        if self.panel is None:
            header.set_stroke(BLACK, width=6, opacity=0.9, background=True)
        return header

    def construct(self):
        board = self.make_neck()
        if self.diagram_only:
            return

        # Leave room for notes along the D string.
        for inlay in board.inlays:
            if np.isclose(inlay.get_y(), board.wood.get_y()):
                inlay.shift(board.string_step())
        board.strings[3].set_stroke(self.accent, width=5).set_z_index(1)
        board.labels[3].set_color(self.accent)
        marker = board.marker(
            GuitarNote(4, 5), color=palette.BRASS, text_color=BLACK
        ).set_z_index(3)
        marker[0].set_stroke(BLACK, width=2.5)
        self.add(marker)

        moves = [
            ("Slide", "5 / 7", "G → A", Slide(board, marker, 7, run_time=1.05)),
            (
                "Bend & release",
                "Whole step",
                "A → B → A",
                Bend(board, marker, run_time=1.45),
            ),
            ("Vibrato", "Fret 7", "A", Vibrato(board, marker, cycles=6, run_time=1.45)),
            ("Hammer-on", "7 h 9", "A → B", HammerOn(board, marker, 9, run_time=0.6)),
            ("Pull-off", "9 p 7", "B → A", PullOff(board, marker, 7, run_time=0.6)),
            ("Slide", "7 \\ 5", "A → G", Slide(board, marker, 5, run_time=1.05)),
        ]
        for name, detail, notes, action in moves:
            tag = self.heading(board, name, detail, notes)
            if isinstance(action, Slide):
                # HammerOn and PullOff also have a destination fret.
                target = Circle(
                    radius=0.135,
                    color=self.accent,
                    stroke_width=3.5,
                    fill_color=self.panel if self.panel is not None else BLACK,
                    fill_opacity=1,
                )
                target.move_to(board.position(action.destination)).set_z_index(2)
                tag.add(target)
            self.add(tag)
            self.wait(0.3)
            self.play(action)
            self.wait(round(1.7 - action.run_time, 4))
            self.remove(tag)


class ShadedGuitarOverlay(GuitarOverlay):
    panel = BLACK


class PaperGuitarOverlay(GuitarOverlay):
    panel = WHITE


class FretboardDiagram(GuitarOverlay):
    """Render a blank transparent fretboard with -s -t."""

    diagram_only = True


def shape_outline(markers, color):
    """Wrap the notes in a single rounded contour with even clearance."""
    radius = markers[0].width * 0.69
    angles = np.arange(64) * TAU / 64
    ring = radius * np.stack(
        [np.cos(angles), np.sin(angles), np.zeros_like(angles)], axis=1
    )
    points = np.vstack([note.get_center() + ring for note in markers])
    return ConvexHull(*points, color=color, stroke_width=4, fill_opacity=0.09)


class TriadOverlay(GuitarOverlay):
    """Play the same chord in four places, reading from G string to high E."""

    panel = BLACK

    def construct(self):
        board = self.make_neck(frets=15)
        board.labels.set_opacity(0)
        degrees = {"C": "1", "E": "3", "G": "5"}
        blue, gold, green = (
            (BLUE_E, GOLD_E, GREEN_E)
            if self.panel == WHITE
            else (palette.BLUE, palette.BRASS, palette.SAGE)
        )
        shapes = [
            ((0, 1, 0), green, "Second inversion"),
            ((5, 5, 3), blue, "Root position"),
            ((9, 8, 8), gold, "First inversion"),
            ((12, 13, 12), green, "Second inversion"),
        ]
        header = self.heading(board, "C major triads", "", "1 = C    3 = E    5 = G")
        self.add(header)
        # Keep the other chord tones visible for orientation.
        context = VGroup()
        for string in (4, 5, 6):
            for fret in range(16):
                note = GuitarNote(string, fret)
                if note.name in degrees:
                    dot = board.marker(
                        note,
                        label=degrees[note.name],
                        color=palette.WIRE,
                        text_color=self.panel,
                    )
                    context.add(dot.scale(0.76))
        # Suppress inlays where a note or its outline needs the space.
        occupied = [dot.get_center() for dot in context]
        for frets, _, _ in shapes:
            occupied.extend(
                board.position(GuitarNote(string, fret))
                for string, fret in zip((3, 2, 1), frets, strict=True)
            )
        for inlay in board.inlays:
            if any(
                np.linalg.norm(inlay.get_center() - point) < 0.3 for point in occupied
            ):
                inlay.set_opacity(0)
        self.add(context)
        for frets, color, inversion in shapes:
            markers = VGroup()
            for string, fret in zip((3, 2, 1), frets, strict=True):
                note = GuitarNote(string, fret)
                marker = board.marker(
                    note,
                    label=degrees[note.name],
                    color=self.ink,
                    text_color=self.panel,
                )
                markers.add(marker.scale(0.92))
            markers.set_z_index(2)
            outline = shape_outline(markers, color)
            reading = " ".join(marker.note.name for marker in markers)
            caption = Text(
                f"{inversion}  ·  {reading}", font="Serif", font_size=26, color=color
            )
            caption.move_to((header[0].get_right() + header[1].get_left()) / 2)
            self.play(
                LaggedStart(*(GrowFromCenter(m) for m in markers), lag_ratio=0.55),
                FadeIn(caption),
                run_time=0.8,
            )
            self.play(Create(outline), run_time=0.55)
            self.wait(0.9)
            self.play(FadeOut(caption), run_time=0.25)
        self.wait(2)


class PaperTriadOverlay(TriadOverlay):
    panel = WHITE
