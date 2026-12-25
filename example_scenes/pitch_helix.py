"""Run with python -m manim -qh example_scenes/pitch_helix.py PitchHelix."""

import numpy as np

from manim import *
from manim.music import palette as p


class PitchHelix(ThreeDScene):
    def construct(self):
        # Looking down the pitch axis makes the two octaves coincide.
        self.set_camera_orientation(phi=0, theta=-PI / 2, focal_distance=5000)

        def point(n):
            angle = TAU * n / 12
            return np.array(
                [2.84 + 2.72 * np.cos(angle), 2.72 * np.sin(angle), (n - 12) * 0.204]
            )

        title = Text("A minor pentatonic", color=p.PAPER, font_size=41)
        title.move_to([-3.57, 1.94, 0])
        detail = Text("One turn = one octave", font_size=30, color=p.BRASS)
        detail.next_to(title, DOWN, buff=0.32)
        host = ClefCreature(height=2.54).move_to([-3.62, -0.91, 0]).look_at(point(0))
        self.add_fixed_in_frame_mobjects(title, host)
        self.play(Write(title), FadeIn(host, shift=UP * 0.22), run_time=1.15)

        path = ParametricFunction(
            point, t_range=[0, 24, 0.08], color=p.BLUE, stroke_width=3
        )
        notes = {}
        for n in range(25):
            i = n % 12
            name = {0: "A", 3: "C", 5: "D", 7: "E", 10: "G"}.get(i)
            if name:
                color = p.BRASS if i == 0 else p.BLUE
                badge = Dot(radius=0.265, color=color)
                label = Text(name, font_size=27, color=BLACK).move_to(badge)
                marker = VGroup(badge, label)
            else:
                marker = Dot(radius=0.052, color=p.MUTED)
            notes[n] = marker.move_to(point(n))
            marker.fix_orientation()

        self.play(
            Create(path),
            LaggedStart(*(FadeIn(m) for m in notes.values()), lag_ratio=0.065),
            run_time=1.85,
        )
        self.play(host.blink())
        self.wait(0.32)
        self.move_camera(phi=60 * DEGREES, run_time=3.0)
        self.add_fixed_in_frame_mobjects(detail)
        guide = DashedLine(
            point(0),
            point(24),
            dash_length=0.095,
            color=p.BRASS,
            stroke_opacity=0.7,
            stroke_width=2,
        ).set_z_index(-1)
        self.play(Create(guide), FadeIn(detail, shift=UP * 0.15), run_time=0.85)
        rings = [
            Circle(radius=0.36, color=p.BRASS, stroke_width=2).move_to(point(n))
            for n in (0, 12, 24)
        ]
        self.add_fixed_orientation_mobjects(*rings)
        self.play(
            LaggedStart(*(Create(r) for r in rings), lag_ratio=0.5), run_time=1.12
        )
        self.play(host.blink())
        self.wait(1.35)
        self.play(
            *(
                FadeOut(m)
                for m in [*rings, guide, detail, path, *notes.values(), title, host]
            ),
            run_time=0.72,
        )
