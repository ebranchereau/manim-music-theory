"""Render with python -m manim -qh example_scenes/phase_five.py OneString."""

from manim import *
from manim.music import palette as p


class OneString(MusicScene):
    """Isolate three modes of one open A string, then combine them."""

    note = GuitarNote(5, 0)
    weights = (1, 0.76, 0.53)
    colors = (p.BLUE, p.SAGE, p.LAVENDER)
    bpm = 72
    beats = 3
    slowdown = 120
    show_nodes = True
    guide_opacity = 0.36
    volume = 0.58
    show_guitar = True

    def construct(self):
        hz = pitch_frequency(self.note)

        def label(text, size, x, y, color=p.PAPER):
            return Text(text, font_size=size, color=color).move_to([x, y, 0])

        title = label("One string, three harmonics", 40, -2.16, 3.33)
        host = ClefCreature(height=1.04).next_to(title, LEFT, buff=0.35).look_at(ORIGIN)
        detail = label(
            f"Open {self.note.name} string"
            if self.note.fret == 0
            else f"{self.note.name} at fret {self.note.fret}",
            29,
            4.54,
            3.55,
            p.BRASS,
        )
        slow = label(f"Motion slowed {self.slowdown:g}×", 21, 4.54, 3.06, p.MUTED)
        rule = Line(
            [-6.22, -0.95, 0], [6.22, -0.95, 0], color=p.SLATE, stroke_width=1.45
        )
        wave = AudioWaveform(
            length=5.43,
            window=2 / hz,
            amplitude=0.73,
            gain=1.85,
            color=p.BLUE,
            stroke_width=3.5,
        ).move_to([-3.34, -2.61, 0])
        spectrum = FrequencySpectrum(
            length=5.5,
            amplitude=1.32,
            window=0.13,
            max_hz=4 * hz,
            gain=1.85,
            ticks=[round(i * hz, 1) for i in range(4)],
            label_size=0.19,
        )
        spectrum.shift([3.32, -3.15, 0] - spectrum.axis.get_center())
        graphs = VGroup(
            wave,
            spectrum,
            label("Sound wave", 27, -3.34, -1.37, p.MUTED),
            label("Frequency  (Hz)", 27, 3.32, -1.37, p.MUTED),
        )
        self.play(host.appear(), Write(title), FadeIn(detail, slow), run_time=1.35)
        self.play(
            Create(rule), FadeIn(graphs, shift=0.12 * UP), host.blink(), run_time=0.95
        )
        rows = []
        for i, (name, color) in enumerate(
            zip(
                ("Fundamental", "2nd harmonic", "3rd harmonic"),
                self.colors,
                strict=True,
            ),
            1,
        ):
            y = 2.16 - 1.23 * (i - 1)
            tone = HarmonicTone.harmonic(
                i, volume=self.volume, attack=0.1, release=0.21
            )
            string = VibratingString(
                tone,
                amplitude=0.46,
                length=7.24,
                stroke_width=4.2,
                slowdown=self.slowdown,
                color=color,
                guide_opacity=self.guide_opacity,
                show_nodes=self.show_nodes,
            ).shift([0.46, y, 0])
            caption = label(name, 27, -4.98, y, color)
            pitch = label(f"{hz * i:.0f} Hz", 30, 5.38, y)
            row = VGroup(string, caption, pitch)
            rows.append(row)
            hints = []
            if i == 2 and self.show_nodes:
                nodes = label("Gold dots mark fixed points.", 23, 4.54, 3.55, p.BRASS)
                hints.append(ChangeCaption(detail, nodes))
                detail = nodes
            self.play(
                *hints,
                Write(caption),
                FadeIn(string, shift=0.13 * UP),
                FadeIn(pitch),
                run_time=0.84,
            )
            self.perform(
                MusicTimeline.from_notes([self.note], beats=self.beats, bpm=self.bpm),
                instrument=tone,
                string=string,
                analyzers=(wave, spectrum),
            )
            self.wait(0.23)
        mix = HarmonicTone(self.weights, volume=self.volume, attack=0.13, release=0.28)
        combined = VibratingString(
            mix,
            length=11.4,
            amplitude=1,
            slowdown=self.slowdown,
            stroke_width=4.4,
            color=p.BLUE,
        ).shift(UP * 1.03)
        together = label(
            "Listen for one note with a richer sound.", 31, 0, 2.38, p.BRASS
        )
        mix_label = label("Three harmonics together", 23, 4.54, 3.55, p.BRASS)
        self.play(
            LaggedStart(
                *(FadeOut(row, shift=(1.03 - row.get_y()) * UP) for row in rows),
                lag_ratio=0.1,
            ),
            host.blink(),
            ChangeCaption(detail, mix_label),
            run_time=0.94,
        )
        detail = mix_label
        self.play(Write(together), FadeIn(combined), run_time=1.02)
        self.perform(
            MusicTimeline.from_notes([self.note], beats=self.beats * 2, bpm=self.bpm),
            instrument=mix,
            string=combined,
            analyzers=(wave, spectrum),
        )
        final = VGroup(combined, together)
        if self.show_guitar:
            node_fret = self.note.fret + 12
            board = Fretboard(
                first_fret=max(1, node_fret - 5),
                frets=9,
                length=11.6,
                spacing=0.396,
                numbers_below=True,
                wood_opacity=0,
                tuning=self.note.tuning,
            ).move_to([0, 0.77, 0])
            board.wires.set_stroke(p.WIRE, width=2)
            board.inlays.set_opacity(0.45)
            board.strings.set_stroke(opacity=0.8)
            node = board.harmonic_nodes(
                self.note.string, 2, radius=0.41, fill_opacity=0.63, stroke_width=3
            )
            touch = label(
                f"Lightly touch string {self.note.string} directly over fret {node_fret}.",
                29,
                0,
                2.52,
                p.PAPER,
            )
            sound = label(
                f"Pluck and lift. The octave rings at {2 * hz:.0f} Hz.",
                29,
                0,
                2.52,
                p.BRASS,
            )
            octave = label("The octave harmonic", 26, 4.54, 3.33, p.BRASS)
            self.play(
                FadeOut(final, shift=0.15 * UP),
                ChangeCaption(VGroup(detail, slow), octave),
                host.blink(),
                run_time=0.92,
            )
            detail = octave
            self.play(FadeIn(board, shift=0.15 * UP), Write(touch), run_time=1.22)
            self.play(FadeIn(node), run_time=0.55)
            self.wait(0.48)
            self.play(ChangeCaption(touch, sound), run_time=1.02)
            self.perform(
                MusicTimeline.from_notes([self.note], beats=self.beats, bpm=self.bpm),
                FadeOut(node),
                instrument=HarmonicTone.harmonic(2, volume=self.volume, decay=0.65),
                analyzers=(wave, spectrum),
            )
            final = VGroup(board, sound)
        else:
            final.add(slow)
        self.wait(0.35)
        self.play(
            host.disappear(),
            Unwrite(title),
            FadeOut(detail, final, graphs, rule),
            run_time=1.38,
        )
