"""A short, playable scale lesson.

python -m manim -qh example_scenes/a_minor.py AMinorPentatonic
python -m manim -qh example_scenes/a_minor.py CMUPentatonic
"""

from contextlib import ExitStack
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

from example_scenes.blues_study import RATE, Event, pluck, tempo_mark
from manim import *
from manim.music import palette as p

# The first box in standard tuning, from low E to high E.
BOX = tuple(
    GuitarNote(string, fret)
    for string, upper in zip(range(6, 0, -1), (8, 7, 7, 7, 8, 8), strict=True)
    for fret in (5, upper)
)
OCTAVE = BOX[:6]
MINOR = (BOX[0], GuitarNote(6, 7), *BOX[1:4], GuitarNote(5, 8), BOX[4])
TEMPO = 50


def pitch_circle(caption):
    """Twelve equal semitones, clockwise from A. Each spoke is one pitch."""
    center = 3.60 * LEFT
    radius = 2.45
    rays = [np.sin(i * TAU / 12) * RIGHT + np.cos(i * TAU / 12) * UP for i in range(12)]
    points = [center + radius * u for u in rays]
    rim = Circle(radius=radius, stroke_width=2, color=p.WIRE).move_to(center)
    spokes = VGroup(
        *(
            Line(
                center + 0.82 * u,
                pt,
                color=p.SLATE,
                stroke_width=1.2,
                stroke_opacity=0.45,
            )
            for pt, u in zip(points, rays, strict=True)
        )
    )
    ticks = VGroup(*(Dot(pt, radius=0.053, color=p.MUTED) for pt in points))
    grid = VGroup(spokes, rim, ticks)
    vertices = {}
    for note in MINOR:
        k = note.midi - MINOR[0].midi
        accent = p.BRASS if k == 0 else BLUE_B
        node = Dot(points[k], radius=0.123, color=accent).set_stroke(BLACK, 2)
        letter = caption(note.name, 41, p.BRASS if k == 0 else WHITE)
        letter.move_to(points[k] + 0.47 * rays[k])
        vertices[note.name] = VGroup(node, letter).set_z_index(2)
    return grid, vertices


def neck(caption):
    board = Fretboard(
        6,
        first_fret=4,
        length=11.94,
        spacing=0.526,
        uniform_frets=True,
        numbers_below=True,
        wood_opacity=0,
        string_color=p.PAPER,
    ).to_edge(DOWN, buff=0.32)
    board.inlays.set_opacity(0)
    board.wires.set_stroke(p.WIRE, width=2.15)
    board.strings.set_stroke(opacity=0.76)
    for i, digit in enumerate(board.numbers):
        digit.become(caption(str(i + board.first_fret), 26, p.MUTED).move_to(digit))
    for label in board.labels:
        label.become(caption(label.text, 26, p.PAPER).move_to(label))
    return board


def marker_at(board, note, caption):
    marker = board.marker(note, color=p.BOARD)
    marker[0].scale(0.90).set_stroke(BLUE_B, width=2.7)
    marker[1].become(caption(note.name, 25, WHITE).move_to(marker))
    return marker


def played(marker):
    """The sounding pose, used as an animation target."""
    target = marker.copy().scale(1.09)
    target[0].set_fill(p.BRASS).set_stroke(p.BRASS)
    target[1].set_fill(BLACK)
    return target


def underline_for(letter):
    return Underline(letter, buff=0.09, stroke_width=3, color=p.BRASS)


class AMinorPentatonic(Scene):
    """Hear the five pitches, play an octave, then see the whole shape."""

    lighting = False
    animation_speed = 0.8
    font = "Bebas Neue"
    # Load both before Pango first resolves a font. The font map can be
    # cached across scenes when both variants render in the same process.
    font_files = ("bebas/BebasNeue-Regular.ttf", "cmu/cmunrm.otf", "cmu/cmunti.otf")

    def construct(self):
        fonts = Path(__file__).with_name("assets") / "fonts"
        with ExitStack() as stack:
            for file in self.font_files:
                stack.enter_context(register_font(fonts / file))
            self.lesson()

    def caption(self, words, size=32, color=p.PAPER, italic=False):
        condensed = self.font == "Bebas Neue"
        if condensed:
            size *= 1.22 if size >= 40 and len(words) > 1 else 1.08
        else:
            size *= 0.975
        return Text(
            words,
            font=self.font,
            font_size=size,
            color=color,
            slant=ITALIC if italic and not condensed else NORMAL,
        )

    def lesson(self):
        self.camera.background_color = BLACK
        self.attacks = []
        board = neck(self.caption)
        markers = VGroup(
            *(marker_at(board, n, self.caption).set_z_index(2) for n in BOX)
        )
        title, tokens, host = self.derive(board, markers)
        self.play_octave(tokens, host, markers)
        self.show_box(title, tokens, host, board, markers)
        self.mix_audio()

    def pick(self, note, duration, level=1):
        self.attacks.append((self.time, note, duration / self.animation_speed, level))

    def mix_audio(self):
        # Record actual animation times so changing the frame rate keeps sync.
        rng = np.random.default_rng(42)
        audio = np.zeros(round(self.time * RATE))
        for onset, note, duration, level in self.attacks:
            start = round(onset * RATE)
            tone = pluck(Event(note.string, note.fret, 1), duration, rng)
            segment = audio[start : start + len(tone)]
            segment += level * tone[: len(segment)]
        audio = sosfilt(butter(3, 4100, fs=RATE, output="sos"), audio)
        dry = audio.copy()
        for delay, gain in [(0.037, 0.11), (0.079, 0.08), (0.147, 0.06), (0.245, 0.04)]:
            n = round(delay * RATE)
            audio[n:] += gain * dry[:-n]
        path = Path(config.media_dir).resolve() / f"{type(self).__name__}.wav"
        path.parent.mkdir(parents=True, exist_ok=True)
        wavfile.write(path, RATE, np.int16(audio * (26500 / np.max(np.abs(audio)))))
        self.add_sound(str(path), time_offset=-self.time)

    def derive(self, board, markers):
        caption = self.caption
        grid, vertices = pitch_circle(caption)
        center = grid.get_center()
        x = 3.32
        title = caption("A minor pentatonic", 51).move_to([x, 2.77, 0])
        title[0].set_color(p.BRASS)
        rule = Underline(title, buff=0.17, stroke_width=2).set_color_by_gradient(
            BLUE_E, BLUE_A, BLUE_E
        )
        host = ClefCreature(height=2.27).move_to([x, -2.14, 0])
        letters = (
            VGroup(
                *(
                    caption(n.name, 43, p.BRASS if n.name == "A" else WHITE)
                    for n in MINOR
                )
            )
            .arrange(RIGHT, buff=0.56 if self.font == "Bebas Neue" else 0.41)
            .move_to([x, 1.04, 0])
        )
        host.look_at(letters[0])
        hint = caption("Start with A natural minor.", 31, p.PAPER, True).move_to(
            [x, -0.23, 0]
        )
        spokes, rim, ticks = grid
        rim.rotate(PI / 2).reverse_points()
        self.play(
            Write(title, stroke_width=1.3, run_time=1.55),
            Create(rim, run_time=1.65),
            TraceLines(spokes, lag_ratio=0.12, run_time=1.6),
            LaggedStart(
                *(GrowFromCenter(dot) for dot in ticks), lag_ratio=0.14, run_time=1.7
            ),
            SweepIn(host),
        )
        self.play(
            Create(rule, run_time=0.65),
            Write(hint, stroke_width=1.1, run_time=1.02),
            host.blink(),
        )
        edges = []
        for i, note in enumerate(MINOR):
            node = vertices[note.name]
            self.pick(note, 0.54, 0.82)
            actions = [
                Write(letters[i], stroke_width=1.2),
                GrowFromPoint(node, node[0].get_center()),
                host.animate.look_at(letters[i]),
            ]
            if i:
                edge = Line(
                    vertices[MINOR[i - 1].name][0].get_center(),
                    node[0].get_center(),
                    color=BLUE_B,
                    stroke_width=3,
                )
                edges.append(edge)
                actions.append(Create(edge))
            self.play(*actions, run_time=0.4)

        shape = Polygon(
            *(vertices[n.name][0].get_center() for n in MINOR),
            color=BLUE_B,
            stroke_width=3,
            fill_color=BLUE_D,
            fill_opacity=0.12,
        )

        count = caption("7", 70, BLUE_A).move_to(center + 0.23 * UP)
        word = caption("notes", 28).move_to(center + 0.46 * DOWN)
        self.play(
            FadeOut(*edges),
            FadeIn(shape),
            GrowFromCenter(count),
            Write(word, stroke_width=1.1),
            host.animate.puzzled(),
            run_time=0.66,
        )
        skip = caption("Leave out B and F.", 31, p.PAPER, True).move_to(hint)
        omit = VGroup(letters[1], letters[5])
        marks = VGroup(
            *(
                Line(0.32 * DL, 0.32 * UR, color=p.CLAY, stroke_width=4).move_to(n)
                for n in omit
            )
        )
        self.play(
            ScratchHead(host, scratches=2, run_time=2.2),
            ChangeCaption(hint, skip),
            Succession(Wait(0.4), Create(marks, run_time=0.8)),
            *(vertices[k].animate(run_time=0.85).set_color(p.CLAY) for k in "BF"),
        )
        tokens = VGroup(*(letters[i] for i in (0, 2, 3, 4, 6)))
        home = caption("Five notes, with A as home.", 31, p.PAPER, True).move_to(hint)
        # Collapse B and F onto their neighboring chords without rotating the other notes.
        target = shape.copy()
        corners = [v[0].get_center() for v in vertices.values()]
        for i in (1, 5):
            corners[i] = (corners[i - 1] + corners[i + 1]) / 2
        target.set_points_as_corners([*corners, corners[0]])
        self.play(
            FadeOut(omit, marks, vertices["B"], vertices["F"], shift=0.25 * DOWN),
            Transform(shape, target),
            Transform(count, caption("5", 70, BLUE_A).move_to(count)),
            ChangeCaption(skip, home),
            tokens.animate.arrange(
                RIGHT, buff=0.94 if self.font == "Bebas Neue" else 0.77
            ).move_to([x, 1.04, 0]),
            host.animate.smile().look_at(tokens[0]),
            run_time=1,
        )
        degrees = VGroup(
            *(
                caption(degree, 23, BLUE_A).move_to(token.get_center() + 0.55 * DOWN)
                for degree, token in zip(
                    ("1", "♭3", "4", "5", "♭7"), tokens, strict=True
                )
            )
        )
        self.play(
            LaggedStart(
                *(FadeIn(d, shift=DOWN * 0.16) for d in degrees), lag_ratio=0.18
            ),
            host.blink(),
            Flash(
                vertices["A"][0],
                color=p.BRASS,
                flash_radius=0.24,
                line_length=0.14,
                num_lines=9,
            ),
            run_time=0.8,
        )
        self.wait(0.8)
        # The first three chromatic steps run clockwise through a quarter turn.
        arc = Arc(
            radius=2.45,
            start_angle=PI / 2,
            angle=-PI / 2,
            arc_center=center,
            color=p.BRASS,
            stroke_width=5,
        )
        steps = VGroup(
            *(
                Dot(
                    arc.point_from_proportion(i / 3), radius=0.078, color=p.BRASS
                ).set_stroke(BLACK, 2)
                for i in (1, 2)
            )
        )
        brace = BraceBetweenPoints(
            tokens[0].get_left() + 0.38 * DOWN,
            tokens[1].get_right() + 0.38 * DOWN,
            color=p.BRASS,
            buff=0.02,
            sharpness=1,
        )
        third = caption("A to C is a minor third.", 31, p.PAPER, True).move_to(hint)
        unit = caption("semitones", 25).move_to(word)
        self.pick(BOX[0], 1.7)
        self.play(
            Indicate(tokens[0], color=p.BRASS),
            Create(arc),
            Succession(
                Wait(0.26),
                GrowFromCenter(steps[0], run_time=0.2),
                GrowFromCenter(steps[1], run_time=0.2),
            ),
            Succession(
                FadeOut(degrees, run_time=0.25), GrowFromCenter(brace, run_time=0.55)
            ),
            ChangeCaption(home, third),
            FadeOut(count, word),
            run_time=0.8,
        )
        self.pick(BOX[1], 1.65)
        three = caption("3", 70, p.BRASS).move_to(count)
        self.play(
            Indicate(tokens[1], color=p.BRASS),
            GrowFromCenter(three),
            Write(unit, stroke_width=1.1),
            vertices["C"][0].animate.set_color(p.BRASS),
            host.animate.look_at(tokens[1]),
            run_time=0.8,
        )
        self.wait(1)
        # Carry the actual vertices across to the neck. The clef stays onstage.
        self.play(
            FadeOut(grid, shape, shift=0.22 * DOWN, scale=0.83),
            Uncreate(arc),
            FadeOut(steps, three, unit, shift=0.16 * DOWN),
            Uncreate(rule),
            FadeOut(brace, third, shift=0.22 * UP),
            host.animate.look_at(vertices["A"]),
            run_time=0.8,
        )
        self.play(
            # E passes below D. A swings around the left side before G lands.
            TransferAlongArcs(
                (vertices["E"], markers[3], 1.33),
                (vertices["A"], markers[0], 1.48),
                (vertices["D"], markers[2], 0),
                (vertices["C"], markers[1], -0.30),
                (vertices["G"], markers[4], -0.8),
                run_time=1.6,
            ),
            title.animate(path_arc=-0.09, run_time=1.33)
            .scale(0.78)
            .to_edge(LEFT, buff=0.83)
            .set_y(3.34),
            tokens.animate(run_time=1.45, rate_func=squish_rate_func(smooth, 0.22, 1))
            .scale(0.85)
            .to_edge(RIGHT, buff=0.83)
            .set_y(3.34),
            host.animate(
                path_arc=0.36, run_time=1.65, rate_func=squish_rate_func(smooth, 0.2, 1)
            )
            .scale(0.42)
            .move_to([-0.68, 3.33, 0])
            .look_at(board),
            Succession(
                Wait(0.55),
                TraceLines(reversed(board.strings), lag_ratio=0.11, run_time=1.1),
            ),
        )
        self.play(
            TraceLines(board.wires),
            Write(board.labels, stroke_width=1),
            Write(board.numbers, stroke_width=1),
            TransformFromCopy(markers[0], markers[5], path_arc=-0.55),
            host.blink(),
            run_time=0.85,
        )
        return title, tokens, host

    def play_octave(self, tokens, host, markers):
        pitches = OCTAVE + OCTAVE[::-1]
        lengths = [1, 1, 1, 1, 2, 2] * 2
        tab = TabSystem(lengths, spacing=0.303, length=12.50)
        digits = [tab.add_fret(note, i) for i, note in enumerate(pitches)]
        tab.shift((1.71 - tab.lines.get_y()) * UP)
        tab.lines.set_stroke(opacity=0.72)
        tab.measure_numbers.set_color(p.MUTED)
        tempo = (
            tempo_mark(f"{TEMPO * self.animation_speed:g}", font=self.font)
            .move_to([0.38, 3.34, 0])
            .set_color(p.MUTED)
        )
        self.play(
            DrawTab(tab),
            Write(tempo, stroke_width=1.2, run_time=0.75),
            host.animate(run_time=0.75).look_at(tab.position(0)),
        )
        cursor = tab.get_cursor(color=BLUE_B)
        underline = underline_for(tokens[0])
        self.play(GrowFromCenter(cursor), Create(underline), run_time=0.4)
        for i, note in enumerate(pitches):
            beat, length = tab.onsets[i], lengths[i]
            duration = length * 30 / TEMPO
            self.pick(note, duration + 0.06)
            marker = markers[OCTAVE.index(note)]
            token = tokens["ACDEG".index(note.name)]

            # Keep the playhead linear. Ease the ink and scale independently,
            # with a short attack and release even on long notes.
            def accent(alpha, seconds=duration):
                return there_and_back_with_pause(alpha, pause_ratio=1 - 0.24 / seconds)

            actions = [
                MoveTabCursor(cursor, tab, beat, beat + length),
                Transform(marker, played(marker), rate_func=accent),
                digits[i].animate(rate_func=accent).set_fill(p.BRASS),
                token.animate(rate_func=accent).set_color(p.BRASS).shift(UP * 0.045),
                host.animate.look_at(marker),
            ]
            if i + 1 < len(pitches):
                next_token = tokens["ACDEG".index(pitches[i + 1].name)]
                actions.append(
                    Transform(
                        underline,
                        underline_for(next_token),
                        rate_func=squish_rate_func(smooth, 1 - 0.20 / duration, 1),
                    )
                )
            self.play(*actions, run_time=duration)
        self.play(Uncreate(cursor), Uncreate(underline), Unwrite(tempo), run_time=0.4)
        self.play(
            EraseTab(tab),
            host.animate(
                path_arc=-1.85,
                run_time=1.96,
                rate_func=squish_rate_func(smooth, 0.52, 1),
            )
            .scale_to_fit_height(2.17)
            .move_to([-5.18, 1.27, 0])
            .look_at(markers[0]),
        )

    def show_box(self, title, tokens, host, board, markers):
        caption = self.caption
        line = caption("The same five notes repeat.", 40).set_y(1.82)
        prompt = caption("Where are the three A’s?", 31, BLUE_A, True).set_y(0.78)
        self.play(Write(line, stroke_width=1.2), host.blink(), run_time=1.05)
        for i, (note, marker) in enumerate(zip(BOX, markers, strict=True)):
            self.pick(note, 0.43, 0.85)
            if i < len(OCTAVE):
                action = Transform(
                    marker, played(marker), rate_func=there_and_back_with_pause
                )
            else:
                # The upper octave grows out of the string in the sounding pose.
                rest = marker.copy()
                marker.become(played(marker))
                action = Succession(
                    GrowFromCenter(marker, run_time=0.23),
                    Transform(marker, rest, run_time=0.17),
                )
            self.play(
                action,
                host.animate.look_at(marker),
                Indicate(
                    tokens["ACDEG".index(note.name)], color=p.BRASS, scale_factor=1.18
                ),
                run_time=0.4,
            )
        self.play(Write(prompt, stroke_width=1.1), host.animate.puzzled(), run_time=0.9)
        self.wait(0.8)
        for i in (0, 5, 10):
            self.pick(BOX[i], 1.6)
            self.play(
                Transform(markers[i], played(markers[i])),
                host.animate.look_at(markers[i]).smile(),
                run_time=0.6,
            )
        answer = caption("A is the root in every octave.", 31, p.BRASS, True).move_to(
            prompt
        )
        self.play(ChangeCaption(prompt, answer), run_time=0.95)
        self.wait(1.25)
        # Preserve the heading and note names to make the last frame a recap.
        self.play(
            FadeOut(line, answer, shift=0.32 * UP),
            LaggedStart(
                *(FadeOut(m, scale=0.45) for m in reversed(markers)), lag_ratio=0.055
            ),
            FadeOut(board.labels, board.numbers, shift=DOWN * 0.21),
            run_time=0.8,
        )
        self.play(
            TraceLines(board.wires, erase=True, lag_ratio=0.09, run_time=0.75),
            TraceLines(
                reversed(board.strings), erase=True, lag_ratio=0.09, run_time=1.05
            ),
            title.animate(run_time=1.36, rate_func=squish_rate_func(smooth, 0.16, 1))
            .scale(1.42)
            .move_to([0.63, 1.02, 0]),
            tokens.animate(run_time=1.15).scale(1.52).move_to([0.63, -0.65, 0]),
            host.animate(
                path_arc=0.4, run_time=1.34, rate_func=squish_rate_func(smooth, 0.21, 1)
            )
            .scale_to_fit_height(3.25)
            .move_to([-4.65, 0, 0])
            .look_at(ORIGIN),
        )
        underline_for_root = underline_for(tokens[0])
        self.play(host.raise_tail(), Create(underline_for_root), run_time=0.72)
        self.play(host.blink(), run_time=0.22)
        self.play(host.lower_tail(), run_time=0.66)
        self.wait(0.6)
        self.play(
            Uncreate(underline_for_root, run_time=0.35),
            LaggedStart(
                *(FadeOut(t, shift=0.43 * DOWN) for t in reversed(tokens)),
                lag_ratio=0.12,
                run_time=0.93,
            ),
            Unwrite(title, stroke_width=1.3, run_time=1.28),
            SweepOut(host),
        )
        self.wait(0.25)


class CMUPentatonic(AMinorPentatonic):
    """The same animation with Computer Modern Unicode text."""

    font = "CMU Serif"
