"""Render with python -m manim -qh example_scenes/phase_seven.py MissingNote."""

from manim import *
from manim.music import palette as p


class MissingNote(MusicScene):
    """A two-bar listening exercise. Only the replay shows the last fret."""

    def __init__(
        self,
        *args,
        bpm=80,
        music=None,
        pattern=Scale("A", "minor_pentatonic", box=1),
        title="A minor pentatonic",
        answer=None,
        count_in=1,
        attempts=1,
        prompts=(
            "Can you find the last note?",
            "Listen for the last note.",
            "Your turn. Fill in the missing fret.",
            "Play along and check your answer.",
        ),
        show_host=True,
        accent=p.BRASS,
        guide_color=p.BLUE,
        title_config=None,
        host_config=None,
        board_config=None,
        tab_config=None,
        layout_config=None,
        question_config=None,
        metronome_config=None,
        practice_config=None,
        subtitle_config=None,
        reveal_beats=0.55,
        hold=1.6,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.music = music or MusicTimeline.from_notes(
            [
                GuitarNote(s, f)
                for s, f in (
                    (3, 5),
                    (3, 7),
                    (2, 5),
                    (2, 8),
                    (2, 5),
                    (3, 7),
                    (3, 5),
                    (3, 7),
                    (2, 5),
                    (2, 8),
                    (1, 5),
                )
            ],
            beats=(0.5, 0.5, 1, 1, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 2),
            bpm=bpm,
        )
        self.pattern, self.title, self.answer = pattern, title, answer
        self.count_in, self.attempts, self.prompts = count_in, attempts, prompts
        self.show_host, self.accent, self.guide_color = show_host, accent, guide_color
        self.title_config = title_config or {}
        self.host_config = host_config or {}
        self.board_config = board_config or {}
        self.tab_config = tab_config or {}
        self.layout_config = layout_config or {}
        self.question_config = question_config or {}
        self.metronome_config = metronome_config or {}
        self.practice_config = practice_config or {}
        self.subtitle_config = subtitle_config or {}
        self.reveal_beats, self.hold = reveal_beats, hold

    def construct(self):
        music = self.music
        played = [e for e in music.events if e.note is not None]
        if not played or not all(isinstance(e.note, GuitarNote) for e in played):
            raise ValueError("Provide a phrase with guitar positions")
        final = played[-1]
        if len(played) > 1 and played[-2].start == final.start:
            raise ValueError("End this exercise on a single note")
        portrait = config.frame_height > config.frame_width
        note = final.note
        hidden = (final.start,)
        ready, listen, respond, check = self.prompts
        replay = PracticeRound(check)
        loop = PracticeLoop(
            music,
            rounds=(
                PracticeRound(listen, hidden_beats=hidden),
                PracticeRound(
                    respond, lead=False, repeats=self.attempts, hidden_beats=hidden
                ),
                replay,
            ),
            count_label=ready,
            count_in=self.count_in,
        )
        layout = LessonLayout(
            **{
                "margin": 0.43 if portrait else 0.68,
                "top": 0.72 if portrait else 0.18,
                "header_height": 2.45 if portrait else 1.12,
                "bottom": 0.9 if portrait else 0.21,
                "subtitle_height": 1.25 if portrait else 0.68,
                "gap": 0.23,
                **self.layout_config,
            }
        )
        host = (
            ClefCreature(**{"height": 1.07, "mood": "curious", **self.host_config})
            if self.show_host
            else None
        )
        header = layout.header(
            self.title, host=host, **{"font_size": 40, **self.title_config}
        )
        clock = Metronome(
            music.beats_per_bar,
            **{"active_color": self.accent, **self.metronome_config},
        )
        tempo = Text(
            f"{music.bpm * self._speed(self.practice_config.get('speed')):g} bpm",
            font_size=29,
            color=self.accent,
        )
        time = VGroup(clock, tempo).arrange(RIGHT, buff=0.46)
        if layout.portrait:
            VGroup(header, time).arrange(DOWN, buff=0.3).move_to(layout.header_center)
        else:
            width = layout.width - time.width - 0.5
            if header.width > width:
                header.scale_to_fit_width(width)
            header.move_to(
                layout.header_center + LEFT * (layout.width - header.width) / 2
            )
            time.move_to(layout.header_center + RIGHT * (layout.width - time.width) / 2)
        rule = Line(LEFT, RIGHT, stroke_width=1.55, color=p.SLATE).scale_to_fit_width(
            layout.width
        )
        rule.move_to(layout.header_center + DOWN * (layout.header_height / 2 + 0.06))
        tab = music.to_tab(
            **{
                "length": 8.5 if portrait else 12.6,
                "spacing": 0.38 if portrait else 0.29,
                "ink": p.PAPER,
                **self.tab_config,
            }
        )
        tab.lines.set_stroke(opacity=0.68)
        tab.measure_numbers.set_color(p.MUTED)
        board = Fretboard(
            **{
                "first_fret": 4 if portrait else 2,
                "frets": 6 if portrait else 10,
                "spacing": 0.64 if portrait else 0.46,
                "numbers_below": True,
                "uniform_frets": True,
                "wood_opacity": 0,
                "tuning": note.tuning,
                **self.board_config,
            }
        ).set_pattern(self.pattern)
        board.wires.set_stroke(p.WIRE, width=2)
        board.strings.set_stroke(opacity=0.7)
        board.inlays.set_opacity(0.23)
        for marker in board.markers:
            marker[0].set_fill(p.BOARD).set_stroke(self.guide_color, width=2.2)
            marker[1].set_color(p.PAPER)
        layout.arrange(tab, board, stack=True, weights=(0.84, 1), buff=0.34)
        question = TabQuestion(
            tab,
            hidden,
            **{
                "color": self.accent,
                "text_config": {"weight": BOLD},
                **self.question_config,
            },
        ).hide()
        if host is not None:
            host.look_at(question.numbers)
        self.play(
            *([host.appear()] if host is not None else []),
            Write(header[-1]),
            Create(rule),
            FadeIn(time),
            run_time=1.85,
        )
        self.play(DrawTab(tab), FadeIn(board, shift=UP * 0.16), run_time=1.6)

        def cues(step):
            if step.instruction is replay:
                yield music.cue(
                    question.reveal(),
                    start=final.start,
                    beats=min(final.beats, self.reveal_beats),
                )
                if host is not None:
                    yield music.cue(
                        host.nod(cycles=1), start=final.start, beats=min(1, final.beats)
                    )
            elif host is not None:
                if step.count_in:
                    yield host.scratch_head(scratches=2)
                else:
                    yield music.cue(host.blink(), start=0, beats=min(0.32, music.beats))

        subtitles = layout.subtitles(
            **{"color": p.PAPER, "font_size": 32, **self.subtitle_config}
        )
        self.practice(
            loop,
            **{
                "board": board,
                "tab": tab,
                "metronome": clock,
                "cues": cues,
                "click_volume": 0.17,
                "marker_color": self.accent,
                "subtitle_config": subtitles,
                "export_subtitles": True,
                "cursor_config": {"color": self.accent, "stroke_width": 3.1},
                **self.practice_config,
            },
        )
        string = (
            "the high E string"
            if note.string == 1 and note.tuning[0] == 64
            else f"string {note.string}"
        )
        answer = self.answer or f"{note.name} on {string}, fret {note.fret}."
        caption = Text(answer, font_size=34, color=self.accent).move_to(
            layout.subtitle_center
        )
        if caption.width > layout.width:
            caption.scale_to_fit_width(layout.width)
        marker = board.marker(note, color=self.accent)
        if self.practice_config.get("export_subtitles", True):
            self.add_subcaption(
                answer, duration=(self.hold + 0.8) / self.animation_speed
            )
        self.play(
            Write(caption),
            GrowFromCenter(marker),
            *([host.animate.smile().look_at(marker)] if host is not None else []),
            run_time=0.8,
        )
        if self.hold:
            self.wait(self.hold / self.animation_speed)
        self.play(
            EraseTab(tab),
            FadeOut(board, marker, time, caption),
            Uncreate(rule),
            Unwrite(header[-1]),
            *([host.disappear()] if host is not None else []),
            run_time=1.65,
        )
