"""Original, four-bar call and response. Render with

python -m manim -qh example_scenes/blues_study.py BluesStudy
python -m manim -qh example_scenes/blues_study.py BluesStudyNoRhythm
python -m manim -qh example_scenes/blues_study.py LitBluesStudy

For stills, use -s and select StudyTab or StudyTabNoRhythm.

Each event uses (string, fret, eighth notes, gesture, destination fret).
String 1 is high E. Each line of tab covers two bars of 4/4.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

from manim import *
from manim.music import palette


@dataclass(frozen=True)
class Event:
    string: int
    fret: int
    length: int
    gesture: str = "Pick"
    target: int | None = None

    @property
    def note(self):
        return GuitarNote(self.string, self.fret)

    @property
    def cycles(self):
        return 2 * self.length

    def motion(self, board, marker):
        if self.target is not None:
            move = {"Slide": Slide, "Hammer-on": HammerOn, "Pull-off": PullOff}
            return move[self.gesture](board, marker, self.target)
        if self.gesture == "Bend & release":
            return Bend(board, marker)
        if self.gesture == "Vibrato":
            return Vibrato(board, marker, cycles=self.cycles, depth=0.15)
        return None


CALL = (
    Event(4, 5, 3, "Slide", 7),
    Event(3, 5, 1),
    Event(2, 5, 2),
    Event(3, 7, 1),
    Event(3, 5, 1),
    Event(3, 7, 4, "Bend & release"),
    Event(3, 5, 2, "Hammer-on", 7),
    Event(4, 7, 2, "Vibrato"),
)
ANSWER = (
    Event(2, 8, 2, "Pull-off", 5),
    Event(3, 7, 1),
    Event(3, 5, 1),
    Event(4, 7, 2),
    Event(3, 5, 1),
    Event(4, 5, 1),
    Event(5, 7, 3, "Slide", 5),
    Event(5, 3, 1),
    Event(6, 5, 4, "Vibrato"),
)
PAGES = (("Call", CALL), ("Answer", ANSWER))
TEMPOS = (75, 50)
RATE = 48000


def pluck(event, eighth, rng):
    """Synthesize the fretted pitch with its own continuous articulation."""
    t = np.arange(round(event.length * eighth * RATE)) / RATE
    u = t / eighth
    phase_time = u / event.length
    offset = np.zeros_like(u)
    accent = np.zeros_like(u)
    if event.target is not None:
        if event.gesture == "Slide":
            progress = np.clip((u - 0.25) / 0.75, 0, 1)
            offset = (event.target - event.fret) * (1 - np.cos(PI * progress)) / 2
        else:
            offset = (event.target - event.fret) * (u >= 1)
            accent = 0.45 * np.exp(-3 * np.maximum(0, t - eighth)) * (u >= 1)
    elif event.gesture == "Bend & release":
        ramp = np.minimum(1, np.minimum(phase_time, 1 - phase_time) / 0.4)
        offset = 1 - np.cos(PI * ramp)
    elif event.gesture == "Vibrato":
        envelope = np.minimum(1, 6 * np.minimum(phase_time, 1 - phase_time))
        offset = 0.21 * np.sin(TAU * event.cycles * phase_time) * envelope

    frequency = 440 * 2 ** ((event.note.midi + offset - 69) / 12)
    phase = TAU * np.cumsum(frequency) / RATE
    wave = np.zeros_like(t)
    for partial in range(1, 21):
        # Pluck position, pickup response, and quicker decay of upper partials.
        weight = np.sin(0.61 * partial) * np.sin(0.92 * partial) / partial**1.25
        wave += (
            weight
            * np.sin(partial * phase + 0.06 * partial)
            * (np.exp(-(0.83 + partial * 0.27) * t) + accent)
        )
    wave += 0.05 * rng.normal(size=len(t)) * np.exp(-95 * t)
    attack = 1 - np.exp(-850 * t)
    release = np.minimum(1, (t[-1] - t) / 0.045)
    return np.tanh(2.2 * wave) * attack * release


def soundtrack():
    """Use the same events for the score, string positions, and audio."""
    rng = np.random.default_rng(16)
    parts = []
    for bpm in TEMPOS:
        eighth = 30 / bpm
        for beat in range(4):
            t = np.arange(round(2 * eighth * RATE)) / RATE
            click = np.sin(TAU * (1250 if beat == 0 else 880) * t)
            parts.append(0.32 * click * np.exp(-65 * t))
        for _, events in PAGES:
            parts.extend(pluck(event, eighth, rng) for event in events)
    audio = np.concatenate([*parts, np.zeros(RATE)])
    audio = sosfilt(butter(3, 4800, fs=RATE, output="sos"), audio)
    dry = audio.copy()
    for delay, gain in [(0.037, 0.11), (0.079, 0.08), (0.147, 0.06), (0.245, 0.04)]:
        n = round(delay * RATE)
        audio[n:] += gain * dry[:-n]
    return np.int16(audio * (26500 / np.max(np.abs(audio))))


def text(words, size=28, color=WHITE):
    return Text(words, font="Serif", font_size=size, color=color)


def tempo_mark(tempo):
    head = Ellipse(
        width=0.16, height=0.113, fill_opacity=1, color=WHITE, stroke_width=0
    ).rotate(0.38)
    stem = Line([0.068, 0.02, 0], [0.068, 0.34, 0], color=WHITE, stroke_width=2)
    marking = Text(f"= {tempo}", font="Serif", weight=BOLD, font_size=25, color=WHITE)
    marking.next_to(head, RIGHT, buff=0.09).shift(UP * 0.058)
    return VGroup(head, stem, marking)


def legato(start, end, letter, tab):
    gap = tab.spacing
    p, q = start.get_center() + 0.55 * gap * UP, end.get_center() + 0.55 * gap * UP
    arc = VMobject(fill_color=tab.ink, fill_opacity=1, stroke_width=0)
    arc.start_new_path(p)
    arc.add_cubic_bezier_curve_to(
        p + gap * (0.39 * RIGHT + 0.58 * UP), q + gap * (0.39 * LEFT + 0.58 * UP), q
    )
    arc.add_cubic_bezier_curve_to(
        q + gap * (0.46 * LEFT + 0.41 * UP), p + gap * (0.46 * RIGHT + 0.41 * UP), p
    )
    mark = Text(letter, font="Serif", slant=ITALIC, color=tab.ink)
    mark.scale_to_fit_height(gap * 0.7).next_to(arc, UP, buff=0.02)
    mark.set_stroke(tab.background, width=5, background=True)
    return VGroup(arc, mark)


def bend_mark(start, tab, stop):
    gap = tab.spacing
    p = start.get_right() + gap * 0.27 * RIGHT
    q = tab.playhead(tab.onsets[stop]) + gap * 1.65 * LEFT
    q[1] = p[1]
    crest = p + (q - p) * 0.34
    crest[1] = tab.lines[0].get_y() + gap * 0.8
    shoulder = crest + 0.29 * (q - p)
    rising = CubicBezier(
        p, p + 0.88 * (crest[0] - p[0]) * RIGHT, crest + DOWN * gap, crest
    )
    falling = CubicBezier(
        shoulder, shoulder + 0.82 * (q[0] - shoulder[0]) * RIGHT, q + UP * gap, q
    )
    level = DashedLine(crest, shoulder, dash_length=0.045)
    path = VGroup(rising, level, falling).set_stroke(tab.ink, width=2.2)
    for point, angle in [(crest, 0), (q, PI)]:
        path.add(
            Triangle(fill_opacity=1, color=tab.ink, stroke_width=0)
            .scale_to_fit_height(0.47 * gap)
            .rotate(angle)
            .move_to(point)
        )
    word = Text("full", font="Serif", weight=BOLD, color=tab.ink).scale_to_fit_height(
        0.76 * gap
    )
    return VGroup(path, word.next_to(crest, UP, buff=0.10))


def tab_page(events, first_measure=1, header=True, *, show_rhythm=True):
    durations = []
    for event in events:
        if event.target is None:
            durations.append(event.length)
        else:
            durations.extend((1, event.length - 1))
    tab = TabSystem(
        durations,
        first_measure=first_measure,
        show_header=header,
        show_rhythm=show_rhythm,
        spacing=0.285,
        length=13.0,
    )
    tab.shift((1.63 - tab.lines.get_y()) * UP)
    notes = []
    col = 0
    gap = tab.spacing
    for event in events:
        start = tab.add_fret(event.note, col)
        end = None
        if event.target is not None:
            col += 1
            end = tab.add_fret(GuitarNote(event.string, event.target), col)
            if event.gesture == "Slide":
                offset = gap * 0.42 * (UP if event.target > event.fret else DOWN)
                tab.add(
                    Line(
                        start.get_right() + gap * 0.37 * RIGHT - offset,
                        end.get_left() + gap * 0.37 * LEFT + offset,
                        color=tab.ink,
                        stroke_width=2.3,
                    )
                )
            else:
                tab.add(
                    legato(
                        start, end, "H" if event.gesture == "Hammer-on" else "P", tab
                    )
                )
        elif event.gesture == "Bend & release":
            tab.add(bend_mark(start, tab, col + 1))
        elif event.gesture == "Vibrato":
            left = start.get_x() - 0.06
            right = tab.playhead(tab.onsets[col + 1])[0] - 0.15
            y = tab.lines[0].get_y() + 0.27
            wave = VMobject(color=tab.ink, stroke_width=3).set_points_as_corners(
                [
                    [
                        left + t * (right - left),
                        y + 0.047 * np.sin(TAU * event.cycles * t),
                        0,
                    ]
                    for t in np.linspace(0, 1, 150)
                ]
            )
            tab.add(wave)
        notes.append((start, end))
        col += 1
    return tab, notes


def section_title(name, tempo=None):
    caption = Text(name, font="Serif", weight=BOLD, font_size=30, color=WHITE)
    group = VGroup(caption)
    if tempo is not None:
        group.add(tempo_mark(tempo).next_to(caption, RIGHT, buff=0.35))
    return group.to_edge(LEFT, buff=0.77)


class BluesStudy(Scene):
    """Follow the blue playhead and the moving fret marker."""

    show_rhythm = True
    note_glow = False

    def construct(self):
        self.camera.background_color = BLACK
        audio_file = Path(config.media_dir).resolve() / "BluesStudy.wav"
        audio_file.parent.mkdir(parents=True, exist_ok=True)
        wavfile.write(audio_file, RATE, soundtrack())
        self.add_sound(str(audio_file))

        board = Fretboard(
            12,
            length=12.25,
            spacing=0.415,
            uniform_frets=True,
            numbers_below=True,
            wood_opacity=0,
            string_color=WHITE,
            label_color=WHITE,
        ).to_edge(DOWN, buff=0.25)
        board.wires.set_stroke(palette.WIRE, width=2)
        board.wires[0].set_stroke(WHITE, width=7)
        board.inlays.set_fill(GRAY_D)
        for dot in board.inlays:
            if np.isclose(dot.get_y(), board.wood.get_y()):
                dot.shift(2 * board.string_step())
        board.numbers.set_color(palette.MUTED)
        title = Text(
            "A minor pentatonic", font="Serif", weight=BOLD, font_size=35, color=WHITE
        )
        title.to_edge(LEFT, buff=0.6).set_y(3.54)
        host = ClefCreature(height=0.84).move_to([0, -0.52, 0])
        host.look_at(board)
        scale = VGroup(*(text(p, 28, palette.MUTED) for p in "ACDEG")).arrange(
            RIGHT, buff=0.39
        )
        scale.align_to(board, RIGHT).set_y(-0.49)
        # Keep the lesson text above the optional full-frame light.
        for caption in (title, board.labels, board.numbers, scale):
            caption.fix_in_frame()
        self.add(board, title, host, scale)
        for tempo in TEMPOS:
            eighth = 30 / tempo
            speed = "Play along" if tempo == TEMPOS[0] else "Slow replay"
            pace = text(f"{speed}    ·    Standard tuning", 24, GRAY_A)
            pace.align_to(board, RIGHT).set_y(3.54)
            self.add(pace.fix_in_frame())
            for index, (name, events) in enumerate(PAGES):
                sheet, notes = tab_page(
                    events, first_measure=1 + 2 * index, show_rhythm=self.show_rhythm
                )
                phrase = section_title(name, tempo).set_y(2.94)
                self.add(sheet, phrase.fix_in_frame())
                if name == "Call":
                    self.count_in(board, host, eighth)
                self.perform(board, scale, events, notes, sheet, eighth)
                if tempo == TEMPOS[-1] and name == "Answer":
                    self.play(host.blink(), run_time=0.2)
                    self.wait(0.8)
                self.remove(sheet, phrase)
            self.remove(pace)

    def count_in(self, board, host, eighth):
        cue = text("Count in", 30).align_to(board, LEFT).set_y(-0.49)
        dots = VGroup(*(Dot(radius=0.08, color=GRAY_D) for _ in range(4)))
        dots.arrange(RIGHT, buff=0.23).next_to(cue, RIGHT, buff=0.45)
        self.add(cue.fix_in_frame(), dots.fix_in_frame())
        for i, dot in enumerate(dots):
            dot.set_color(palette.BRASS)
            if i == 2:
                self.play(host.blink(), run_time=0.2)
                self.wait(2 * eighth - 0.2)
            else:
                self.wait(2 * eighth)
        self.remove(cue, dots)

    def perform(self, board, scale, events, notes, sheet, eighth):
        cursor = Line(0.93 * UP, 0.93 * DOWN, stroke_width=3.6, color=palette.BLUE)
        cursor.move_to(sheet.playhead(0) + LEFT * 0.21).set_z_index(2)
        # Keep the moving line behind the knockout around every fret number.
        sheet.masks.set_z_index(3)
        sheet.numbers.set_z_index(4)
        self.add(cursor)
        elapsed = 0
        active = palette.BRASS
        for event, (start, end) in zip(events, notes, strict=True):
            string = board.strings[event.string - 1]
            tuning = board.labels[event.string - 1]
            width = string.stroke_width
            string.set_stroke(palette.BLUE, width=5).set_z_index(1)
            tuning.set_color(palette.BLUE)
            marker = board.marker(
                event.note, color=palette.BRASS, text_color=BLACK
            ).set_z_index(3)
            marker[0].set_stroke(BLACK, width=2)
            label = text(event.gesture, 30).align_to(board, LEFT).set_y(-0.49)
            pitches = event.note.name
            if event.target is not None:
                pitches += " → " + GuitarNote(event.string, event.target).name
            elif event.gesture == "Bend & release":
                pitches += (
                    " → " + pitch_name(event.note.midi + 2) + " → " + event.note.name
                )
            info = text(pitches, 28, palette.BLUE).next_to(label, RIGHT, buff=0.38)
            if self.note_glow:
                halo = RadialGlow(
                    radius=0.93, color=palette.BRASS, opacity=0.18
                ).set_z_index(2)
                halo.add_updater(
                    lambda glow, note=marker: glow.move_to(note), call_updater=True
                )
                self.add(halo)
            self.add(marker, label.fix_in_frame(), info.fix_in_frame())
            start.set_fill(active)
            motion = event.motion(board, marker)
            duration = event.length * eighth
            actions = []
            if event.target is not None:
                slide = event.gesture == "Slide"
                delay = eighth / 4 if slide else 0.68 * eighth
                motion.set_run_time(0.75 * eighth if slide else eighth)
                motion.rate_func = rate_functions.ease_in_out_sine if slide else linear
                actions.append(
                    Succession(
                        Wait(delay), motion, Wait(duration - delay - motion.run_time)
                    )
                )
            elif motion is not None:
                actions.append(motion.set_run_time(duration))

            def highlight(row, alpha, event=event, start=start, end=end, marker=marker):
                if end is not None:
                    landed = alpha * event.length >= 1
                    start.set_fill(sheet.ink if landed else active)
                    end.set_fill(active if landed else sheet.ink)
                for letter in row:
                    letter.set_fill(
                        palette.BRASS
                        if letter.text == marker[1].text
                        else palette.MUTED
                    )

            def advance(point, alpha, onset=elapsed, length=event.length):
                point.move_to(sheet.playhead(onset + alpha * length) + 0.21 * LEFT)

            self.play(
                *actions,
                UpdateFromAlphaFunc(
                    cursor, advance, rate_func=linear, run_time=duration
                ),
                UpdateFromAlphaFunc(
                    scale, highlight, rate_func=linear, run_time=duration
                ),
            )
            if self.note_glow:
                self.remove(halo)
            self.remove(label, info, marker)
            elapsed += event.length
            start.set_fill(sheet.ink)
            if end is not None:
                end.set_fill(sheet.ink)
            tuning.set_color(WHITE)
            string.set_stroke(WHITE, width=width).set_z_index(0)
        self.remove(cursor)
        scale.set_fill(palette.MUTED)


class LitBluesStudy(BluesStudy):
    """The same study with a blue center light and a vignette."""

    lighting = True


class BluesStudyNoRhythm(BluesStudy):
    """Play the same study without the stems, flags and beams."""

    show_rhythm = False


class StudyTab(Scene):
    """Two lines of tab for the original exercise. Render with -s."""

    show_rhythm = True

    def construct(self):
        self.camera.background_color = BLACK
        title = Text(
            "A minor pentatonic", font="Serif", weight=BOLD, font_size=38, color=WHITE
        )
        title.to_edge(LEFT, buff=0.6).set_y(3.43)
        tuning = Text(
            "Tuning: E A D G B E    ·    Capo: None",
            font="Sans",
            font_size=20,
            color=GRAY_A,
        )
        tuning.to_edge(RIGHT, buff=0.6).set_y(3.43)
        self.add(title, tuning)
        for i, (name, events) in enumerate(PAGES):
            tab, _ = tab_page(
                events,
                first_measure=1 + 2 * i,
                header=i == 0,
                show_rhythm=self.show_rhythm,
            )
            center = 1.26 - i * 3.34
            tab.shift((center - tab.lines.get_y()) * UP)
            caption = section_title(name, TEMPOS[0] if i == 0 else None)
            self.add(tab, caption.set_y(center + 1.37))


class StudyTabNoRhythm(StudyTab):
    """The same two lines with the rhythm marks hidden."""

    show_rhythm = False
