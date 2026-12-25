"""Ear training and a recorded performance review in one lesson."""

from dataclasses import replace

from manim import *
from manim.music import palette as p


class ListenAndCheck(MusicScene):
    """Provide take_path for a dry, isolated recording starting at the first beat."""

    def __init__(
        self,
        *args,
        question=None,
        take_path=None,
        phrase=None,
        bpm=72,
        instrument="guitar",
        show_host=True,
        show_quiz=True,
        show_review=True,
        export_subtitles=True,
        quiz_title="Two notes, one interval",
        review_title="Pitch and timing",
        explanation=None,
        review_prompt=None,
        reference_prompt="Listen to the reference.",
        summary=None,
        demo_delay=0.14,
        demo_cents=38,
        replay_reference=True,
        replay_prompt="Now hear the reference again.",
        hold=1.6,
        accent=p.BRASS,
        trace_color=p.BLUE,
        title_config=None,
        host_config=None,
        choices_config=None,
        keys_config=None,
        wave_config=None,
        layout_config=None,
        loop_config=None,
        practice_config=None,
        subtitle_config=None,
        analysis_config=None,
        plot_config=None,
        board_config=None,
        playback_config=None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.question = question or EarQuestion.interval(
            "A3", "m3", options=("M3", "m3", "P5"), beats=1.5, bpm=bpm
        )
        self.explanation = (
            explanation
            if explanation is not None or question
            else "A to C is a minor third. That’s three semitones."
        )
        self.take_path, self.phrase, self.bpm = take_path, phrase, bpm
        self.instrument, self.show_host = instrument, show_host
        self.show_quiz, self.show_review = show_quiz, show_review
        self.export_subtitles, self.hold = export_subtitles, hold
        self.quiz_title, self.review_title = quiz_title, review_title
        self.review_prompt, self.reference_prompt = review_prompt, reference_prompt
        self.summary, self.replay_reference = summary, replay_reference
        self.replay_prompt = replay_prompt
        self.demo_delay, self.demo_cents = demo_delay, demo_cents
        self.accent, self.trace_color = accent, trace_color
        self.title_config = title_config or {}
        self.host_config = host_config or {}
        self.choices_config = choices_config or {}
        self.keys_config = keys_config or {}
        self.wave_config = wave_config or {}
        self.layout_config = layout_config or {}
        self.loop_config = loop_config or {}
        self.practice_config = practice_config or {}
        self.subtitle_config = subtitle_config or {}
        self.analysis_config = analysis_config or {}
        self.plot_config = plot_config or {}
        self.board_config = board_config or {}
        self.playback_config = playback_config or {}

    def construct(self):
        portrait = config.frame_height > config.frame_width
        self.layout = LessonLayout(
            **{
                "margin": 0.55 if portrait else 0.8,
                "header_height": 1.28 if portrait else 1.12,
                "top": 0.8 if portrait else 0.25,
                "bottom": 0.85 if portrait else 0.25,
                "subtitle_height": 1.35 if portrait else 0.82,
                **self.layout_config,
            }
        )
        self.subtitles = self.layout.subtitles(
            **{"font_size": 31, **self.subtitle_config}
        )
        if self.show_quiz:
            self.quiz()
        if self.show_review:
            self.review()

    def heading(self, title, target):
        host = (
            ClefCreature(
                **{
                    "height": self.layout.header_height,
                    "mood": "curious",
                    **self.host_config,
                }
            )
            if self.show_host
            else None
        )
        header = self.layout.header(
            title, host=host, **{"font_size": 43, **self.title_config}
        )
        if host is not None:
            host.look_at(target)
        self.play(
            Write(header[-1]),
            *([host.appear()] if host is not None else []),
            run_time=1.8,
        )
        return header[-1], host

    def quiz(self):
        portrait = self.layout.portrait
        choices = AnswerChoices(
            self.question,
            **{
                "vertical": portrait,
                "width": 4 if portrait else 3.4,
                "gap": 0.4 if portrait else 0.6,
                "accent": self.accent,
                **self.choices_config,
            },
        )
        keys = PianoKeyboard(
            **{
                "start": "F3" if portrait else "C3",
                "end": "E4" if portrait else "B4",
                "key_height": 4.3 if portrait else 2.45,
                "labels": "notes",
                "show_black_labels": False,
                **self.keys_config,
            }
        )
        wave = AudioWaveform(
            **{
                "length": 8 if portrait else 11.4,
                "amplitude": 1.1 if portrait else 0.59,
                "gain": 1.3,
                "color": self.trace_color,
                **self.wave_config,
            }
        )
        self.layout.arrange(
            wave,
            keys,
            choices,
            stack=True,
            weights=(1, 1.55, 1.55) if portrait else (1, 2.1, 0.75),
            buff=0.44,
            enlarge=False,
        )
        heading, host = self.heading(self.quiz_title, choices)
        self.play(
            FadeIn(wave),
            FadeIn(keys, shift=UP * 0.18),
            LaggedStart(
                *(FadeIn(choice, shift=UP * 0.15) for choice in choices), lag_ratio=0.18
            ),
            run_time=1.3,
        )
        loop = self.question.loop(
            **{"explanation": self.explanation, **self.loop_config}
        )

        def cues(step):
            yield from choices.cues(step)
            if host is None or step.count_in:
                return
            if not step.instruction.lead:
                yield host.scratch_head(scratches=2)
            elif step.instruction.hidden_beats is None:
                yield step.music.cue(
                    host.blink(), start=0, beats=min(0.32, step.music.beats)
                )
            else:
                yield step.music.cue(
                    host.nod(cycles=1), start=0, beats=min(1, step.music.beats)
                )

        self.practice(
            loop,
            **{
                "cues": cues,
                "link": MusicLink(keys, color=self.accent),
                "analyzers": [wave],
                "subtitle_config": self.subtitles,
                "export_subtitles": self.export_subtitles,
                "instrument": self.instrument,
                **self.practice_config,
            },
        )
        self.wait(0.45)
        self.play(
            Unwrite(heading),
            FadeOut(choices, keys, wave, shift=DOWN * 0.16),
            *([host.disappear()] if host is not None else []),
            run_time=1.45,
        )

    def review(self):
        music = self.phrase or MusicTimeline.from_notes(
            [GuitarNote(s, f) for s, f in ((4, 7), (3, 5), (3, 7), (2, 5))],
            bpm=self.bpm,
        )
        options = {"speed": self.animation_speed, **self.analysis_config}
        source = self.take_path
        if source is None:
            # Use a known late attack and a sharp note to demonstrate real analysis.
            events = list(music.events)
            played = [i for i, e in enumerate(events) if e.note is not None]
            if len(played) >= 2:
                second = events[played[1]]
                events[played[1]] = replace(
                    second, delay=min(self.demo_delay, second.beats / 3)
                )
            if len(played) >= 3:
                events[played[2]] = replace(events[played[2]], cents=self.demo_cents)
            take_music = replace(music, events=tuple(events))
            source = render_audio(
                take_music, instrument=self.instrument, speed=options["speed"]
            )
        take = PracticeTake.from_audio(music, source, **options)
        portrait = self.layout.portrait
        board = Fretboard(
            **{
                "first_fret": 4 if portrait else 2,
                "frets": 5 if portrait else 9,
                "spacing": 0.72 if portrait else 0.45,
                "uniform_frets": True,
                "numbers_below": True,
                "tuning": music.tuning,
                "wood_opacity": 0,
                **self.board_config,
            }
        )
        board.wires.set_stroke(width=2)
        board.strings.set_stroke(opacity=0.7)
        board.inlays.set_opacity(0.3)
        for note in dict.fromkeys(e.note for e in music.events if e.note is not None):
            marker = board.marker(note, color=p.BOARD, text_color=p.PAPER)
            marker[0].set_stroke(self.trace_color, width=2)
            board.markers.add(marker)
        plot = TakePlot(
            take,
            **{
                "length": 8.6 if portrait else 14.4,
                "height": 3.55 if portrait else 2.0,
                "font_size": 30 if portrait else 34,
                "sharp": self.accent,
                **self.plot_config,
            },
        )
        self.layout.arrange(board, plot, stack=True, weights=(1, 1.15), buff=0.42)
        title, host = self.heading(self.review_title, plot)
        self.play(FadeIn(board, shift=0.15 * UP), FadeIn(plot.axes), run_time=1.2)
        self.perform(
            music,
            self.line(self.reference_prompt, take.duration),
            board=board,
            speed=take.speed,
            instrument=self.instrument,
            marker_color=self.accent,
        )
        self.wait(0.35)
        prompt = self.review_prompt or (
            "Here’s your take."
            if self.take_path is not None
            else "Listen for a late note and a sharp note."
        )
        self.review_take(
            take,
            self.line(prompt, take.duration),
            plot=plot,
            **{"board": board, "marker_color": self.accent, **self.playback_config},
        )
        score = sum(r.passed for r in take.results)
        text = (
            self.summary(take)
            if self.summary
            else f"{score} of {len(take.results)} notes were in tune and on time."
        )
        if self.summary is None and self.take_path is None and len(take.results) >= 3:
            second, third = take.results[1:3]
            if (
                second.timing_ms is not None
                and second.timing_ms > 0
                and third.cents is not None
                and third.cents > 0
            ):
                separator = "\n" if portrait else " "
                text = (
                    f"{second.event.note.name} was {round(second.timing_ms)} ms late."
                    f"{separator}{third.event.note.name} was {round(third.cents)} cents sharp."
                )
        self.play(
            self.line(text, self.hold + 1),
            *([host.nod(cycles=1)] if host is not None else []),
            run_time=self.hold + 1,
            speed=1,
        )
        if self.replay_reference:
            self.perform(
                music,
                self.line(self.replay_prompt, take.duration),
                board=board,
                speed=take.speed,
                instrument=self.instrument,
                marker_color=self.trace_color,
            )
        self.play(
            FadeOut(board, plot),
            Unwrite(title),
            *([host.disappear()] if host is not None else []),
            run_time=1.5,
        )

    def line(self, text, seconds):
        if self.export_subtitles:
            self.add_subcaption(text, duration=seconds)
        script = Narration((CaptionCue(0, seconds, text),))
        return AnimatedSubtitles(script, **self.subtitles)
