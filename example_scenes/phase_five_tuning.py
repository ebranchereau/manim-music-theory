"""Render with python -m manim -qh example_scenes/phase_five_tuning.py TuneByEar."""

from manim import *
from manim.music import palette as p


def label(text, size, x, y, color=p.PAPER):
    return Text(text, font_size=size, color=color).move_to([x, y, 0])


class TuneByEar(MusicScene):
    """Tune the sixth string against the open fifth string by listening to beats."""

    bpm = 60
    sharp_hz = 2
    volume = 0.46
    reference_color = p.BLUE
    test_color = p.BRASS
    history = 2
    hold = 5
    slide = 4
    sustain = 4
    show_guide = True

    def construct(self):
        blue, gold = self.reference_color, self.test_color
        board = Fretboard(
            frets=6,
            length=11.9,
            spacing=0.42,
            wood_opacity=0,
            numbers_below=True,
            uniform_frets=True,
        ).move_to([0, -1.62, 0])
        board.inlays.set_opacity(0.42)
        board.strings.set_stroke(opacity=0.7)
        board.wires.set_stroke(p.WIRE, width=2)
        ref, test = board.note(5, 0), board.note(6, 5)
        hz = pitch_frequency(ref)
        high = hz + self.sharp_hz
        offset = cents_between(hz, high)
        title = label("Tuning by ear", 41, -3.85, 3.33)
        host = ClefCreature(height=1.05).next_to(title, LEFT, buff=0.33).look_at(board)
        a = label(f"Open A   ·   {hz:g} Hz", 28, 1.05, 3.32, blue)
        b = label(f"Fret 5   ·   {high:g} Hz", 28, 4.76, 3.32, gold)
        rule = Line([-6.15, 2.77, 0], [6.15, 2.77, 0], color=p.SLATE, stroke_width=1.6)
        marker1 = board.marker(ref, color=blue)
        marker2 = board.marker(test, color=gold)
        intro = label("These two positions should sound the same.", 32, 0, 2.06)
        meter = PitchMeter(
            ref,
            length=8.9,
            span=50,
            divisions=20,
            color=gold,
            tolerance=2,
            label_size=0.21,
            needle_size=0.11,
        ).move_to(0.89 * UP)
        units = label("cents", 22, 5.25, 0.99, p.MUTED)
        self.play(host.appear(), Write(title), Create(rule), run_time=1.2)
        self.play(
            FadeIn(board, shift=0.14 * UP),
            Write(intro),
            FadeIn(meter, units),
            run_time=1.24,
        )
        tone = HarmonicTone(volume=self.volume, attack=0.06, release=0.14)
        self.play(FadeIn(marker1, scale=0.65), Write(a), run_time=0.74)
        self.perform(
            MusicTimeline.from_notes([ref], beats=1.9, bpm=self.bpm),
            instrument=tone,
            analyzers=(meter,),
        )
        sharp = label(
            f"The low E string is {offset:.0f} cents sharp.", 32, 0, 2.06, gold
        )
        self.play(
            FadeIn(marker2, scale=0.65),
            Write(b),
            ChangeCaption(intro, sharp),
            run_time=0.94,
        )
        self.perform(
            MusicTimeline.from_notes([test], cents=offset, beats=2.15, bpm=self.bpm),
            instrument=tone,
            analyzers=(meter,),
        )
        dial = PhaseDial(radius=1.32, reference_color=blue, moving_color=gold).move_to(
            [-4.48, 0.06, 0]
        )
        level = BeatEnvelope(
            history=self.history,
            length=8.26,
            amplitude=1.35,
            gain=1.21,
            window=4 / hz,
            grid_seconds=0.5 if self.show_guide else None,
            color=blue,
            dot_color=gold,
            stroke_width=3.0,
        ).move_to([1.98, 0.06, 0])
        dial_label = label("Relative phase", 25, -4.48, -1.80, p.MUTED)
        graph_label = label(
            f"Sound level over the last {self.history:g} seconds",
            25,
            1.98,
            -1.80,
            p.MUTED,
        )
        rate = label(
            f"{high:g} Hz  −  {hz:g} Hz  =  {self.sharp_hz:g} beats per second",
            33,
            0,
            2.11,
        )
        prompt = label("Listen for the pulses as the dots meet.", 30, 0, -2.98, gold)
        self.play(
            FadeOut(board, marker1, marker2, meter, units, shift=0.18 * DOWN),
            ChangeCaption(sharp, rate),
            host.blink(),
            run_time=0.94,
        )
        self.play(
            FadeIn(dial, level),
            FadeIn(dial_label, graph_label),
            Write(prompt),
            run_time=1.14,
        )
        total = self.hold + self.slide + self.sustain
        curve = PitchCurve(
            (
                (0, offset),
                (self.hold / total, offset),
                ((self.hold + self.slide) / total, 0),
                (1, 0),
            )
        )
        duet = MusicTimeline(
            (MusicEvent(ref, 0, total), MusicEvent(test, 0, total, cents=curve)),
            bpm=self.bpm,
        )
        lowering = label("Lower the pitch of the fretted note.", 32, 0, 2.11)
        slower = label("A smaller gap makes the pulses slower.", 30, 0, -2.98, gold)
        adjusting = label("Fret 5   ·   tuning", 28, 4.76, 3.32, gold)
        steady = label(f"{hz:g} Hz  −  {hz:g} Hz  =  0 beats per second", 33, 0, 2.11)
        resolved = label(
            "The pulses have stopped. Both notes are in tune.", 30, 0, -2.98, p.SAGE
        )
        tuned = label(f"Fret 5   ·   {hz:g} Hz", 28, 4.76, 3.32, p.SAGE)
        cues = [
            duet.cue(ChangeCaption(old, new, group=Group()), start=beat, beats=0.7)
            for old, new, beat in [
                (b, adjusting, self.hold - 0.3),
                (rate, lowering, self.hold - 0.35),
                (prompt, slower, self.hold + 0.38),
                (lowering, steady, self.hold + self.slide),
                (adjusting, tuned, self.hold + self.slide),
                (slower, resolved, self.hold + self.slide + 1),
            ]
        ]
        self.perform(duet, *cues, instrument=tone, phase_dial=dial, analyzers=(level,))
        self.wait(0.45)
        self.play(
            host.disappear(),
            Unwrite(title),
            FadeOut(
                a, tuned, steady, resolved, dial, level, dial_label, graph_label, rule
            ),
            run_time=1.4,
        )


class PureThird(MusicScene):
    """Compare two tunings of the same keys by isolating two nearby partials."""

    bpm = 60
    beats = 6
    reference_hz = 440
    volume = 0.48
    weights = (1, 0, 0, 0.7, 0.7)
    window = 0.96
    bandwidth = 20
    show_guides = True
    key_color = p.BLUE
    spectrum_color = p.BRASS

    def construct(self):
        a, cs = 45, 49
        tone = HarmonicTone(
            self.weights,
            reference_hz=self.reference_hz,
            volume=self.volume,
            attack=0.07,
            release=0.16,
        )
        third = MusicTimeline(
            (MusicEvent(a, 0, self.beats), MusicEvent(cs, 0, self.beats)), bpm=self.bpm
        )
        just = Temperament.just("A")
        root = pitch_frequency(a, reference_hz=self.reference_hz)
        equal_hz = pitch_frequency(cs, reference_hz=self.reference_hz)
        pure_hz = pitch_frequency(cs, reference_hz=self.reference_hz, temperament=just)
        center = 5 * root
        difference = beat_frequency(root, equal_hz, partials=(5, 4))
        keys = PianoKeyboard(
            "E2",
            "F3",
            labels={a: "A", cs: "C♯"},
            length=5.1,
            key_height=1.86,
            label_size=0.34,
        ).move_to([-3.5, 1.43, 0])
        keys.labels[1].set_stroke(p.BOARD, width=3, background=True)
        link = MusicLink(keys, color=self.key_color)
        title = label("One major third, two tunings", 38, -2.05, 3.32)
        host = ClefCreature(height=1.05).next_to(title, LEFT, buff=0.3).look_at(keys)
        rule = Line([-6.15, 2.77, 0], [6.15, 2.77, 0], color=p.SLATE, stroke_width=1.6)
        name = label("Equal temperament", 30, 4.12, 3.31, self.key_color)
        new_name = label("Just intonation", 30, 4.12, 3.31, p.SAGE)
        lower = label(f"A     ·    {root:g} Hz  ×  5  =  {center:g} Hz", 28, 3.03, 1.85)
        upper = label(
            f"C♯   ·    {equal_hz:.3f} Hz  ×  4  ≈  {4 * equal_hz:.2f} Hz",
            28,
            3.03,
            1.02,
            self.spectrum_color,
        )
        tuned = label(
            f"C♯   ·    {pure_hz:g} Hz  ×  4  =  {4 * pure_hz:g} Hz",
            28,
            3.03,
            1.02,
            p.SAGE,
        )
        chart = FrequencySpectrum(
            length=11.46,
            amplitude=1.85,
            window=self.window,
            min_hz=center - self.bandwidth / 2,
            max_hz=center + self.bandwidth / 2,
            ticks=tuple(center + k * self.bandwidth / 4 for k in range(-2, 3)),
            gain=4,
            color=self.spectrum_color,
            show_guides=self.show_guides,
            stroke_width=3.4,
            label_size=0.24,
        ).move_to([0, -1.15, 0])
        units = label("Hz", 22, 6.32, -2.14, p.MUTED)
        prompt = label(
            "Listen to the fifth harmonic of A and the fourth of C♯.", 29, 0, -3.2
        )
        beats = label(
            f"Their peaks are {difference:.2f} Hz apart. Hear the shimmer?",
            30,
            0,
            -3.2,
            self.spectrum_color,
        )
        change = label(
            f"Lower C♯ by {-just.offset(cs):.1f} cents for a pure 5:4 ratio.",
            29,
            0,
            -3.2,
        )
        result = label(
            f"The harmonics meet at {center:g} Hz. The shimmer is gone.",
            29,
            0,
            -3.2,
            p.SAGE,
        )

        self.play(host.appear(), Write(title), Create(rule), run_time=1.42)
        self.play(
            FadeIn(keys, shift=UP * 0.2),
            Write(name),
            Write(lower),
            Write(upper),
            run_time=1.65,
        )
        self.play(FadeIn(chart, units), Write(prompt), run_time=1.48)
        for tuning, before, after in [(None, prompt, beats), (just, change, result)]:
            if tuning is not None:
                self.play(
                    ChangeCaption(name, new_name),
                    ChangeCaption(upper, tuned),
                    ChangeCaption(beats, change),
                    host.blink(),
                    run_time=1.6,
                )
                self.wait(1.05)
            self.perform(
                third,
                third.cue(
                    ChangeCaption(before, after, group=Group()),
                    start=0.33 * self.beats,
                    beats=0.18 * self.beats,
                ),
                instrument=tone,
                link=link,
                analyzers=(chart,),
                temperament=tuning,
            )
        self.wait(0.55)
        self.play(
            host.disappear(),
            Unwrite(title),
            FadeOut(rule, new_name, keys, lower, tuned, chart, units, result),
            run_time=1.4,
        )


class HearTheBend(MusicScene):
    """Reuse the marker motion to control the pitch of the generated guitar."""

    bpm = 72
    beats = 3
    string_number = 3
    fret = 2
    semitones = 2
    cycles = 7
    peak_cents = 32
    depth = 0.16
    instrument = "guitar"
    marker_color = p.BRASS
    meter_color = p.BLUE
    meter_window = 0.055

    def construct(self):
        board = Fretboard(
            frets=max(6, self.fret + self.semitones + 1),
            length=11.6,
            spacing=0.52,
            wood_opacity=0,
            numbers_below=True,
            uniform_frets=True,
        ).move_to([0, -1.62, 0])
        board.inlays.set_opacity(0.35)
        board.strings.set_stroke(opacity=0.7)
        board.wires.set_stroke(p.WIRE, width=2)
        start = board.note(self.string_number, self.fret)
        target = board.note(self.string_number, self.fret + self.semitones)
        dot = board.marker(start, color=self.marker_color).set_z_index(3)
        title = label("How far does the pitch move?", 38, -2.05, 3.32)
        host = ClefCreature(height=1.05).next_to(title, LEFT, buff=0.33).look_at(dot)
        rule = Line([-6.15, 2.77, 0], [6.15, 2.77, 0], color=p.SLATE, stroke_width=1.6)
        unit = label("100 cents per fret", 27, 4.35, 3.32, p.MUTED)
        span = self.semitones * 100 + 50
        meter = PitchMeter(
            start,
            length=10,
            span=span,
            divisions=span // 25,
            search=span + 50,
            window=self.meter_window,
            color=self.meter_color,
            label_size=0.21,
            needle_size=0.12,
        ).move_to(0.94 * UP)
        meter.pointer.set_z_index(2)
        destination = meter.axis.point_from_proportion(0.5 + 50 * self.semitones / span)
        goal = label(f"+{100 * self.semitones}", 22, 0, 0, self.marker_color).next_to(
            destination, DOWN, buff=0.35
        )
        guide = Line(
            destination + 0.21 * UP,
            destination - 0.21 * UP,
            color=self.marker_color,
            stroke_width=3,
        )
        first = label(
            f"Bend {start.name} up to {target.name}, then release.", 32, 0, 2.12
        )
        second = label(
            f"Slide to fret {target.fret} to reach the same {target.name}.", 32, 0, 2.12
        )
        last = label(
            f"Vibrato moves {self.peak_cents:g} cents above and below {target.name}.",
            32,
            0,
            2.12,
        )
        self.play(host.appear(), Write(title), Write(unit), Create(rule), run_time=1.35)
        self.play(
            FadeIn(board, shift=UP * 0.15),
            FadeIn(meter, guide, goal),
            Write(first),
            run_time=1.45,
        )
        self.play(FadeIn(dot, scale=0.6), run_time=0.55)

        def play_gesture(action):
            phrase = MusicTimeline.from_notes(
                [dot.note], cents=action.pitch_curve(), beats=self.beats, bpm=self.bpm
            )
            self.perform(phrase, action, instrument=self.instrument, analyzers=(meter,))

        play_gesture(Bend(board, dot, semitones=self.semitones))
        self.play(ChangeCaption(first, second), host.blink(), run_time=1.14)
        play_gesture(Slide(board, dot, target.fret))
        self.play(ChangeCaption(second, last), run_time=1.14)
        play_gesture(
            Vibrato(
                board,
                dot,
                cycles=self.cycles,
                depth=self.depth,
                peak_cents=self.peak_cents,
            )
        )
        self.wait(0.5)
        self.play(
            host.disappear(),
            Unwrite(title),
            FadeOut(unit, rule, board, dot, meter, guide, goal, last),
            run_time=1.36,
        )
