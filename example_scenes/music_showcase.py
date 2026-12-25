"""New chapters for the music reel. See scripts/music_showcase.py for assembly."""

from pathlib import Path

import numpy as np

from example_scenes.blues_study import Event, pluck, tab_page
from manim import *
from manim.music import palette as p
from manim.music.audio import _audio_path, _room


def words(s, size, color=p.PAPER):
    return Text(s, font_size=size, color=color)


def chord_audio(chord, beats=3):
    return MusicTimeline(
        tuple(MusicEvent(m, 0, beats) for m in chord.midi_notes(3)), bpm=90
    )


class Overture(MusicScene):
    def construct(self):
        scale = Scale("A", "minor_pentatonic")
        key = Key("A", "minor")
        host = ClefCreature(height=4.2).move_to(4.85 * LEFT).look_at(RIGHT + UP)
        title = words("Manim Music", 76).move_to([1.37, 1.82, 0])
        rule = Line(LEFT * 4.12, RIGHT * 4.12, color=p.BLUE, stroke_width=2)
        rule.move_to([1.37, 0.83, 0])
        question = words("Which five notes make A minor pentatonic?", 31, p.MUTED)
        question.next_to(rule, DOWN, buff=0.43)
        row = VGroup(*(words(n, 54) for n in key.scale.notes))
        for i, letter in enumerate(row):
            letter.move_to([1.37 + (i - 3) * 1.24, -1.42, 0])
        self.add_sound(
            str(
                _audio_path(render_audio(chord_audio(key.chord(1)), instrument="piano"))
            )
        )
        self.play(host.appear(), Write(title), Create(rule), run_time=1.65)
        self.play(
            Write(question),
            LaggedStart(*(FadeIn(n, shift=UP * 0.2) for n in row), lag_ratio=0.15),
            run_time=1.45,
        )
        keep = VGroup(*(n for n in row if n.text in scale.notes))
        answer = words("Leave B and F out of A natural minor.", 32, p.MUTED).move_to(
            question
        )
        self.play(
            host.scratch_head(),
            Succession(Wait(1.05), ChangeCaption(question, answer), Wait(0.95)),
            Succession(
                Wait(1.65),
                AnimationGroup(
                    *(n.animate.set_color(p.CLAY) for n in (row[1], row[5])),
                    run_time=0.7,
                ),
                Wait(0.65),
            ),
        )
        self.play(
            FadeOut(row[1], row[5], shift=0.5 * DOWN),
            *(
                n.animate.move_to([1.37 + 1.6 * (i - 2), -1.42, 0]).set_color(
                    p.BRASS if i == 0 else p.BLUE
                )
                for i, n in enumerate(keep)
            ),
            run_time=1.05,
        )
        phrase = MusicTimeline.from_notes(
            scale.midi_notes(3), beats=[1, 1, 1, 1, 2], bpm=120
        )
        self.perform(
            phrase,
            *(
                phrase.cue(
                    Indicate(n, color=p.PAPER, scale_factor=1.27), start=i, beats=1
                )
                for i, n in enumerate(keep)
            ),
        )
        self.play(host.blink())
        self.play(
            host.disappear(),
            Unwrite(title),
            Uncreate(rule),
            FadeOut(answer, keep, shift=0.2 * DOWN),
            run_time=1.18,
        )


class ThreeVoicings(MusicScene):
    def construct(self):
        title = words("One chord, three bass notes", 54).move_to(2.94 * UP)
        detail = words("A minor", 34, p.BRASS).next_to(title, DOWN, buff=0.32)
        chord = Key("A", "minor").chord(1)
        self.play(Write(title), FadeIn(detail, shift=UP * 0.15), run_time=1.4)
        groups = VGroup()
        previous = None
        for i, caption in enumerate(
            ("Root position", "First inversion", "Second inversion")
        ):
            voicing = chord.invert(i)
            x = 4.45 * (i - 1)
            staff = TrebleStaff(columns=3, length=3.98, spacing=0.3).move_to(
                [x, -0.38, 0]
            )
            labels = VGroup()
            glyphs = VGroup()
            for j, (name, midi) in enumerate(
                zip(voicing.notes, voicing.midi_notes(3), strict=True)
            ):
                color = p.BRASS if j == 0 else p.BLUE
                glyphs.add(staff.note(midi + 12, j, color=color))
                labels.add(
                    words(name, 37, color).move_to([staff.position(j)[0], 1.28, 0])
                )
            legend = words(caption, 30).move_to([x, -2.14, 0])
            bass = words(voicing.notes[0] + " in the bass", 25, p.BRASS).next_to(
                legend, DOWN, buff=0.25
            )
            if previous is None:
                enter = Write(labels)
            else:
                enter = TransferAlongArcs(
                    *(
                        (
                            previous[(j + 1) % 3].copy(),
                            labels[j],
                            -0.42 if j < 2 else -0.65,
                        )
                        for j in range(3)
                    )
                )
            self.play(
                FadeIn(staff), enter, FadeIn(legend, shift=UP * 0.16), run_time=1.3
            )
            phrase = MusicTimeline.from_notes(voicing.midi_notes(3), bpm=150)
            self.perform(
                phrase,
                *(
                    phrase.cue(GrowFromCenter(g), start=j, beats=1)
                    for j, g in enumerate(glyphs)
                ),
                instrument="guitar",
            )
            self.perform(
                chord_audio(voicing, 2.4),
                FadeIn(bass),
                Indicate(labels[0], color=p.PAPER),
                instrument="guitar",
            )
            previous = labels
            groups.add(VGroup(labels, staff, glyphs, legend, bass))
        self.wait(0.55)
        self.play(
            FadeOut(title, detail),
            LaggedStart(
                *(FadeOut(g, shift=DOWN * 0.25) for g in groups), lag_ratio=0.12
            ),
            run_time=1.15,
        )


class Touch(MusicScene):
    """The same gesture controls the string, articulation marks and pitch envelope."""

    def construct(self):
        events = (
            Event(3, 5, 2, "Slide", 7),
            Event(3, 7, 4, "Bend & release"),
            Event(3, 7, 2, "Vibrato"),
            Event(3, 7, 2, "Hammer-on", 9),
            Event(3, 9, 2, "Pull-off", 7),
            Event(3, 7, 4, "Vibrato"),
        )
        eighth = 0.65
        tab, _ = tab_page(events)
        tab.lines.set_stroke(opacity=0.68)
        tab.measure_numbers.set_color(p.MUTED).shift(UP * 0.22)
        board = Fretboard(
            first_fret=4,
            frets=7,
            length=12,
            spacing=0.435,
            uniform_frets=True,
            numbers_below=True,
            wood_opacity=0,
        ).shift(1.95 * DOWN)
        board.inlays.set_opacity(0)
        board.strings.set_stroke(opacity=0.76)
        board.wires.set_stroke(p.WIRE, width=2)
        marker = board.marker(
            events[0].note, color=p.BRASS, text_color=BLACK
        ).set_z_index(3)
        title = words("On the G string", 40).move_to([-4.4, 3.37, 0])
        captions = [
            words(e.gesture, 36, p.BRASS).move_to([4.4, 3.37, 0]) for e in events
        ]
        cursor = tab.get_cursor()
        self.play(Write(title), FadeIn(board, shift=UP * 0.24), run_time=1.15)
        self.play(DrawTab(tab), Write(captions[0]), run_time=1.6)
        self.play(GrowFromCenter(marker), GrowFromCenter(cursor), run_time=0.48)
        rng = np.random.default_rng(16)
        wave = _room(np.concatenate([pluck(e, eighth, rng) for e in events]), 4800)
        self.add_sound(str(_audio_path(np.int16(25500 * wave / np.abs(wave).max()))))
        elapsed = 0
        for i, event in enumerate(events):
            duration = eighth * event.length
            move = event.motion(board, marker)
            if event.target is not None:
                slide = event.gesture == "Slide"
                delay = eighth * (0.25 if slide else 0.68)
                move.set_run_time(eighth * (0.75 if slide else 1))
                move.rate_func = rate_functions.ease_in_out_sine if slide else linear
                move = Succession(
                    Wait(delay), move, Wait(duration - delay - move.run_time)
                )
            actions = [
                MoveTabCursor(
                    cursor, tab, elapsed, elapsed + event.length, run_time=duration
                ),
                move.set_run_time(duration),
            ]
            if i:
                actions.append(
                    ChangeCaption(captions[i - 1], captions[i], run_time=0.44)
                )
            self.play(*actions)
            elapsed += event.length
        self.wait(0.38)
        self.play(
            FadeOut(title, captions[-1], board, marker, cursor),
            EraseTab(tab),
            run_time=1.1,
        )


def midi_exercise():
    import mido

    path = Path(config.media_dir) / "music" / "five-notes.mid"
    path.parent.mkdir(parents=True, exist_ok=True)
    song = mido.MidiFile(type=0, ticks_per_beat=480)
    track = song.add_track()
    track.append(mido.MetaMessage("set_tempo", tempo=400000))
    for pitch in Scale("A", "minor_pentatonic").midi_notes(3):
        track.append(mido.Message("note_on", note=pitch, velocity=94))
        track.append(mido.Message("note_off", note=pitch, time=480))
    song.save(path)
    return MusicTimeline.from_midi(path)


class FourVoices(MusicScene):
    """A short MIDI exercise, played through four voices. Draw the actual PCM."""

    def construct(self):
        phrase = midi_exercise()
        title = words("One MIDI scale, four sounds", 52).move_to(UP * 3.06)
        letters = VGroup(
            *(words(n, 36, p.MUTED) for n in Scale("A", "minor_pentatonic").notes)
        )
        for i, n in enumerate(letters):
            n.move_to([2.02 * (i - 2) + 1, 1.97, 0])
        self.play(Write(title), FadeIn(letters, shift=UP * 0.16), run_time=1.5)
        rows = VGroup()
        for i, (voice, color) in enumerate(
            zip(Instrument, (p.BRASS, p.BLUE, p.SAGE, p.LAVENDER), strict=True)
        ):
            y = 0.96 - i * 1.25
            label = words(voice.value.capitalize(), 33, color).move_to([-5.34, y, 0])
            axis = Line([-4.05, y, 0], [6.05, y, 0], color=p.SLATE, stroke_width=1)
            self.play(FadeIn(label, shift=RIGHT * 0.2), Create(axis), run_time=0.47)
            samples = render_audio(phrase, instrument=voice)
            # Peak envelopes preserve both the attacks and the spaces between notes.
            blocks = samples.reshape(600, -1).astype(float)
            envelope = np.max(np.abs(blocks), axis=1)
            envelope *= 0.46 / envelope.max()
            bars = VMobject(color=color, stroke_width=1.9)
            for x, h in zip(
                np.linspace(-4.05, 6.05, len(envelope)), envelope, strict=True
            ):
                bars.start_new_path(np.array([x, y - h, 0]))
                bars.add_line_to(np.array([x, y + h, 0]))
            self.perform(
                phrase,
                Create(bars, rate_func=linear),
                *(
                    phrase.cue(Indicate(n, color=color, scale_factor=1.35), start=j)
                    for j, n in enumerate(letters)
                ),
                instrument=None,
                tracks=(AudioTrack(_audio_path(samples)),),
            )
            rows.add(VGroup(label, bars, axis))
        self.wait(1.12)
        self.play(
            FadeOut(title, letters),
            LaggedStart(
                *(FadeOut(row, shift=0.2 * DOWN) for row in rows), lag_ratio=0.16
            ),
            run_time=1.25,
        )


class Coda(MusicScene):
    def construct(self):
        host = ClefCreature(height=3.76).move_to(4.44 * LEFT).look_at(RIGHT + UP)
        title = words("Manim Music", 70).move_to([1.36, 0.98, 0])
        row = VGroup(
            *(
                words(n, 48, p.BRASS if n == "A" else p.BLUE)
                for n in ("A", "C", "D", "E", "G")
            )
        )
        row.arrange(RIGHT, buff=0.81).move_to([1.36, -0.87, 0])
        rule = Line(LEFT * 3.25, RIGHT * 3.25, color=p.BLUE, stroke_width=2).move_to(
            [1.36, 0, 0]
        )
        self.play(host.appear(), Write(title), Create(rule), run_time=1.35)
        self.play(
            host.raise_tail(),
            LaggedStart(*(FadeIn(n, shift=UP * 0.2) for n in row), lag_ratio=0.16),
            run_time=1.25,
        )
        takeaway = words("A minor seventh", 55, p.PAPER).move_to(title)
        self.play(
            ChangeCaption(title, takeaway),
            host.lower_tail(),
            FadeOut(row[2], shift=DOWN * 0.3),
            *(
                n.animate.move_to([1.36 + (i - 1.5) * 1.45, -0.87, 0]).set_color(
                    p.BRASS
                )
                for i, n in enumerate((row[0], row[1], row[3], row[4]))
            ),
            run_time=1.5,
        )
        self.perform(
            chord_audio(Key("A", "minor").chord(1, seventh=True), 3.6),
            Indicate(
                VGroup(row[0], row[1], row[3], row[4]), color=p.PAPER, scale_factor=1.09
            ),
            instrument="piano",
        )
        self.play(host.blink())
        self.play(
            host.disappear(),
            Unwrite(takeaway),
            Uncreate(rule),
            FadeOut(row[0], row[1], row[3], row[4]),
            run_time=1.3,
        )


class OneFretUp(MusicScene):
    """Show the two spellings of the new tonic before the B-flat overlay."""

    def construct(self):
        scale = Scale("A", "minor_pentatonic")
        raised = scale.transpose(Interval("m2"))
        wheel = CircleOfFifths(radius=2.85).move_to(3.66 * LEFT)
        glow = (
            RadialGlow(radius=4.4, opacity=0.135, color=p.BLUE)
            .move_to(wheel)
            .set_z_index(-2)
        )
        title = words("Up one fret", 51).move_to([3.25, 2.95, 0])
        viewers = VGroup(
            ClefCreature(p.CLEF, height=1.89), ClefCreature(p.SAGE, height=1.59)
        )
        viewers.arrange(RIGHT, buff=0.6, aligned_edge=DOWN).move_to([3.25, -2.16, 0])
        for viewer in viewers:
            viewer.look_at(wheel)

        def row(notes, y, color):
            return VGroup(
                *(
                    words(n.replace("b", "♭"), 37, color).move_to(
                        [3.25 + 1.24 * (i - 2), y, 0]
                    )
                    for i, n in enumerate(notes)
                )
            )

        a = row(scale.notes, 1.66, p.PAPER)
        b = row(raised.notes, -0.13, p.BLUE)
        arrows = VGroup(
            *(
                Arrow(
                    x.get_bottom() + 0.1 * DOWN,
                    y.get_top() + 0.1 * UP,
                    buff=0.06,
                    color=p.SLATE,
                    stroke_width=2.2,
                    max_tip_length_to_length_ratio=0.21,
                )
                for x, y in zip(a, b, strict=True)
            )
        )
        name = words("A minor", 37, p.BRASS).move_to(wheel)
        raised_name = words("B♭ minor", 37, p.BRASS).move_to(wheel)
        equivalent = words("A♯ = B♭", 31, p.MUTED).next_to(raised_name, DOWN, buff=0.3)
        self.play(
            FadeIn(glow),
            FadeIn(wheel, scale=0.88),
            Write(title),
            LaggedStart(*(v.appear() for v in viewers), lag_ratio=0.15),
            run_time=1.55,
        )
        self.play(
            Write(name),
            Write(a),
            wheel.sectors_for(scale).animate.set_fill(p.DEEP_BLUE),
            run_time=1.05,
        )

        def sound(pattern, letters):
            phrase = MusicTimeline.from_notes(pattern.midi_notes(3), bpm=132)
            self.perform(
                phrase,
                *(
                    phrase.cue(Indicate(letter, color=p.BRASS), start=i)
                    for i, letter in enumerate(letters)
                ),
            )

        sound(scale, a)
        self.play(TraceLines(arrows), viewers[0].blink(), run_time=0.82)
        self.play(
            ChangeCaption(name, raised_name),
            Write(b),
            *(
                w.animate.set_fill(
                    p.DEEP_BLUE if key in raised.pitch_classes else p.BOARD
                )
                for w, key in zip(
                    wheel.sectors, [(7 * i) % 12 for i in range(12)], strict=True
                )
            ),
            run_time=1.27,
        )
        self.play(
            Write(equivalent),
            *(v.animate.look_at(b[0]) for v in viewers),
            run_time=0.84,
        )
        sound(raised, b)
        self.play(viewers[1].blink())
        self.wait(0.55)
        self.play(
            FadeOut(wheel, raised_name, equivalent, glow),
            LaggedStart(*(v.disappear() for v in viewers), lag_ratio=0.15),
            FadeOut(a, arrows, b),
            Unwrite(title),
            run_time=1.16,
        )
