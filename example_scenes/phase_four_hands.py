"""Render with python -m manim -qh example_scenes/phase_four_hands.py DropDStudy."""

from manim import *
from manim.music import palette as p


class DropDStudy(MusicScene):
    """Build a D minor chord in drop D, then hear both strum directions."""

    bpm = 56
    spread = 0.22
    window_beats = 6
    show_rhythm = True
    click = True
    instrument = "guitar"

    def construct(self):
        board = Fretboard(
            frets=4,
            tuning=DROP_D,
            length=6.2,
            spacing=0.42,
            numbers_below=True,
            wood_opacity=0,
            uniform_frets=True,
        )
        board.wires.set_stroke(p.WIRE, width=2)
        board.strings.set_stroke(opacity=0.68)
        board.inlays.set_opacity(0)
        board.move_to([-3.12, -1.88, 0])
        shape = [
            (board.note(s, f), finger)
            for s, f, finger in [
                (6, 0, None),
                (5, 0, None),
                (4, 0, None),
                (3, 2, 2),
                (2, 3, 3),
                (1, 1, 1),
            ]
        ]
        for note, finger in shape:
            if finger:
                marker = board.marker(
                    note, label=str(finger), color=p.BOARD, text_color=p.PAPER
                )
                marker[0].set_stroke(p.BLUE, width=2)
                board.markers.add(marker)
        events = []
        strokes = []

        def play_beat(start, positions, duration, stroke):
            strokes.append(stroke)
            for i in positions:
                note, finger = shape[i]
                events.append(
                    MusicEvent(note, start, duration, finger=finger, velocity=0.85)
                )

        for i in range(6):
            play_beat(i / 2, [i], 0.5, "down")
        for i in range(6):
            play_beat(3 + i / 2, [5 - i], 0.5, "up")
        for bar, directions in enumerate(
            [("down", "down"), ("up", "up"), ("down", "up")], 2
        ):
            for j, stroke in enumerate(directions):
                play_beat(bar * 3 + 1.5 * j, range(6), 1.5, stroke)
        play_beat(15, range(6), 3, "down")
        phrase = MusicTimeline(
            events, bpm=self.bpm, beats_per_bar=6, beat_unit=8
        ).strum(strokes, spread=self.spread)
        tab = phrase.to_tab(
            window_beats=self.window_beats,
            length=12.5,
            spacing=0.255,
            cursor_anchor=0.39,
            show_rhythm=self.show_rhythm,
            ink=p.PAPER,
            measure_color=p.MUTED,
            rule=p.WIRE,
            pick_color=p.BLUE,
        ).move_to(1.63 * UP)
        hand = FingeringHand(height=2.57).move_to([1.66, -1.83, 0])
        pick = PickingHand(spacing=0.35, length=2.54, hand_scale=1.64).move_to(
            [4.94, -1.96, 0]
        )
        pick.at_string(6)
        chart = (
            ChordDiagram(
                "Dm", positions="000231", fingers="000231", tuning=DROP_D[::-1]
            )
            .scale_to_fit_height(2.58)
            .move_to([4.94, -1.83, 0])
        )
        legends = VGroup(
            *(
                Text(s, font_size=24, color=p.MUTED).move_to([x, -3.60, 0])
                for s, x in [
                    ("Drop D tuning", -3.12),
                    ("Fretting hand", 1.66),
                    ("D minor", 4.94),
                ]
            )
        )
        title = Text("D minor in 6/8", font_size=40, color=p.PAPER).move_to(
            [-3.88, 3.38, 0]
        )
        host = ClefCreature(height=1.02).next_to(title, LEFT, buff=0.33).look_at(tab)
        clock = Metronome(6).move_to([2.68, 3.36, 0])
        tempo = Text(f"{self.bpm} bpm", font_size=29, color=p.BRASS).move_to(
            [5.29, 3.36, 0]
        )
        lines = [
            (0, "Play from the low D to the high F."),
            (2.54, "Reverse the order, one string at a time."),
            (5.46, "Strum down from the bass strings."),
            (8.46, "Strum up from the treble strings."),
            (11.46, "Alternate down and up."),
            (14.46, "Let all six strings ring together."),
        ]
        captions = [
            Text(line, font_size=29, color=p.BRASS).move_to(0.034 * UP)
            for _, line in lines
        ]
        cues = [
            phrase.cue(
                ChangeCaption(captions[i - 1], captions[i], group=Group()),
                start=lines[i][0],
                beats=0.48,
            )
            for i in range(1, len(lines))
        ]
        strumming = Text("Strumming", font_size=24, color=p.MUTED).move_to(legends[-1])
        cues.extend(
            [
                phrase.cue(FadeOut(chart), start=5.28, beats=0.45),
                phrase.cue(
                    ChangeCaption(legends[-1], strumming, group=Group()),
                    start=5.38,
                    beats=0.56,
                ),
            ]
        )
        self.play(host.appear(), Write(title), FadeIn(clock, tempo), run_time=1.25)
        self.play(
            DrawTab(tab),
            FadeIn(board, shift=0.15 * UP),
            FadeIn(hand, chart, shift=0.16 * UP),
            run_time=1.8,
        )
        self.play(host.blink(), Write(captions[0]), FadeIn(legends), run_time=1.1)
        self.perform(
            phrase,
            *cues,
            tab=tab,
            hand=hand,
            marker_size=0.83,
            picking_hand=pick,
            board=board,
            link=MusicLink(tab),
            metronome=clock,
            click=self.click,
            click_volume=0.32,
            accents=(0, 3),
            instrument=self.instrument,
        )
        self.wait(0.7)
        self.play(
            EraseTab(tab),
            FadeOut(
                board,
                clock,
                tempo,
                legends[0],
                legends[1],
                strumming,
                hand,
                pick,
                captions[-1],
            ),
            Unwrite(title),
            host.disappear(),
            run_time=1.5,
        )
