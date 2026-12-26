"""A two-hand reading exercise using the same clock for sound, keys and score."""

from manim import *
from manim.music import palette as p


class HandsTogether(MusicScene):
    """Play the bass, the melody and both parts of a D minor exercise."""

    def __init__(
        self,
        *args,
        music=None,
        bpm=84,
        key=Key("D", "minor"),
        title="Two hands in D minor",
        passes=(
            (1, "Left hand alone. Hold each bass note for two beats."),
            (0, "Right hand alone. Listen for the pairs of eighth notes."),
            (None, "Together. Both hands land on D an octave apart."),
        ),
        colors=(p.BRASS, p.BLUE),
        show_host=True,
        show_clock=True,
        show_keyboard=True,
        show_roll=False,
        roll_config=None,
        lead_time=1.2,
        export_subtitles=True,
        score_config=None,
        keyboard_config=None,
        host_config=None,
        metronome_config=None,
        layout_config=None,
        title_config=None,
        subtitle_config=None,
        link_config=None,
        performance_config=None,
        view_weights=None,
        view_gap=0.38,
        entrance_time=1.6,
        draw_time=2.2,
        exit_time=1.55,
        pause=0.4,
        rewind_time=1.1,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        if music is None:
            right = MusicTimeline.from_notes(
                [62, 65, 69, 70, 69, 67, 65, 67, 64, 62],
                beats=[0.5, 0.5, 1, 0.5, 0.5, 1, 0.5, 0.5, 1, 2],
                bpm=bpm,
            )
            left = MusicTimeline.from_notes([50, 43, 45, 50], beats=2)
            music = MusicTimeline.from_voices(right, left)
        self.music = music
        self.title, self.key, self.passes = title, key, tuple(passes)
        self.colors = tuple(colors)
        if len(self.colors) != 2:
            raise ValueError("Choose one color for each hand")
        self.show_host, self.show_clock, self.show_keyboard = (
            show_host,
            show_clock,
            show_keyboard,
        )
        if show_roll and not show_keyboard:
            raise ValueError("Enable the keyboard to show a piano roll")
        self.show_roll, self.roll_options, self.lead_time = (
            show_roll,
            roll_config or {},
            lead_time,
        )
        self.export_subtitles = export_subtitles
        self.score_options = score_config or {}
        self.keyboard_options = keyboard_config or {}
        self.host_options = host_config or {}
        self.clock_options = metronome_config or {}
        self.layout_options = layout_config or {}
        self.title_options = title_config or {}
        self.subtitle_options = subtitle_config or {}
        self.link_options = link_config or {}
        self.performance = performance_config or {}
        self.weights, self.gap = view_weights, view_gap
        self.entrance_time, self.draw_time, self.exit_time = (
            entrance_time,
            draw_time,
            exit_time,
        )
        self.pause, self.rewind_time = pause, rewind_time

    def construct(self):
        music = self.music
        vertical = config.frame_height > config.frame_width
        layout = LessonLayout(
            **{
                "top": 0.55 if vertical else 0.2,
                "bottom": 0.58 if vertical else 0.2,
                "margin": 0.48 if vertical else 0.85,
                "header_height": 1.55 if vertical else 1.0,
                "subtitle_height": 1.12 if vertical else 0.68,
                "gap": 0.2,
                **self.layout_options,
            }
        )
        host = (
            ClefCreature(**{"height": 1.12, **self.host_options})
            if self.show_host
            else None
        )
        header = layout.header(
            self.title, host=host, **{"font_size": 42, **self.title_options}
        )
        title = header[-1]
        intro = [Write(title)]
        outro = [Unwrite(title)]
        if self.show_clock:
            clock = Metronome(
                music.beats_per_bar, **{"active_color": p.PAPER, **self.clock_options}
            )
            row = VGroup(header, clock).arrange(
                DOWN if vertical else RIGHT, buff=0.26 if vertical else 0.85
            )
            row.scale(
                min(1, layout.width / row.width, layout.header_height / row.height)
            ).move_to(layout.header_center)
            intro.append(FadeIn(clock))
            outro.append(FadeOut(clock))
        else:
            clock = None
        options = {
            "length": 8.4 if vertical else 14.5,
            "spacing": 0.32 if vertical else 0.3,
            "key": self.key,
            "staff_gap": 4.9 if vertical else 4.3,
            **self.score_options,
        }
        for part, color in zip(
            ("upper_config", "lower_config"), self.colors, strict=True
        ):
            options[part] = {"clef_color": color, **(options.get(part) or {})}
        if vertical and "bars_per_line" not in options:
            options.setdefault("window_beats", 4)
        score = music.to_grand_staff(**options)
        views = [score]
        reveal = [DrawScore(score)]
        roll = None
        if self.show_keyboard:
            keys = PianoKeyboard(
                **{
                    "start": "G2" if vertical else "F2",
                    "end": "B4" if vertical else "C5",
                    "labels": "notes",
                    "flats": True,
                    "show_black_labels": False,
                    "key_height": 2.1,
                    **self.keyboard_options,
                }
            )
            piano = keys
            if self.show_roll:
                roll = music.to_piano_roll(
                    keys, **{"voice_colors": self.colors, **self.roll_options}
                )
                roll.seek(-roll.window_beats)
                piano = VGroup(roll, keys)
            views.append(piano)
            reveal.append(FadeIn(piano, shift=UP * 0.15))
            outro.append(FadeOut(piano, shift=DOWN * 0.12))
        weights = self.weights or ((1.62, 1) if self.show_keyboard else (1,))
        layout.arrange(*views, stack=True, weights=weights, buff=self.gap)
        if host is not None:
            host.look_at(score.heads)
            intro.append(host.appear())
        self.play(*intro, run_time=self.entrance_time)
        self.play(LaggedStart(*reveal, lag_ratio=0.64), run_time=self.draw_time)
        linked = [score, keys] if self.show_keyboard else [score]
        link = MusicLink(*linked, **{"voice_colors": self.colors, **self.link_options})
        for i, instruction in enumerate(self.passes):
            voice, line, *rates = instruction
            if len(rates) > 1:
                raise ValueError("Supply hand, caption and an optional speed per pass")
            if i:
                reset = [host.blink()] if host is not None else []
                if score.scrolling and self.rewind_time:
                    reset.append(
                        ScrollScore(score, start=music.beats, end=0, rate_func=smooth)
                    )
                    self.play(*reset, run_time=self.rewind_time)
                elif reset:
                    self.play(*reset)
            take = music if voice is None else music.solo(voice)
            play = {
                "instrument": "piano",
                "roll": roll,
                "score": score,
                "metronome": clock,
                "link": link,
                "cursor_config": {"color": p.MUTED, "stroke_width": 2.4},
                **self.performance,
            }
            speed = self._speed(play.get("speed"))
            if rates:
                speed *= self._speed(rates[0])
                play["speed"] = speed
            if roll is not None and self.lead_time:
                self.play(
                    roll.follow(take, start=-roll.window_beats, end=0),
                    run_time=self.lead_time,
                    speed=speed,
                )
            actions = []
            if line:
                script = Narration.from_beats(
                    take, [(0, take.beats, line)], speed=speed
                )
                actions.append(
                    AnimatedSubtitles(
                        script,
                        **layout.subtitles(
                            **{
                                "font_size": 30,
                                "color": p.PAPER
                                if voice is None
                                else self.colors[voice],
                                **self.subtitle_options,
                            }
                        ),
                    )
                )
                if self.export_subtitles:
                    self.add_subcaption(line, duration=script.duration)
            self.perform(take, *actions, **play)
            if self.pause:
                self.wait(self.pause / speed)
        if host is not None:
            outro.append(host.disappear())
        self.play(EraseScore(score), *outro, run_time=self.exit_time)


class MirrorMotion(HandsTogether):
    """Match fingers on two hands moving in opposite directions."""

    def __init__(
        self,
        *args,
        music=None,
        bpm=72,
        key="C",
        title="Contrary motion",
        passes=(
            (None, "Start on two Cs. Watch the hands move apart.", 0.85),
            (None, "Now a little faster. Match the fingers on both hands.", 1.15),
        ),
        score_config=None,
        keyboard_config=None,
        roll_config=None,
        colors=(p.BRASS, p.BLUE),
        show_fingers=True,
        show_keyboard=True,
        show_roll=None,
        **kwargs,
    ):
        if music is None:
            rhythm = (0.5, 0.5, 1, 1, 1, 0.5, 0.5, 1, 2)
            fingers = (1, 2, 3, 4, 5, 4, 3, 2, 1)
            right = MusicTimeline.from_notes(
                [60, 62, 64, 65, 67, 65, 64, 62, 60],
                beats=rhythm,
                fingers=fingers,
                bpm=bpm,
            )
            left = MusicTimeline.from_notes(
                [48, 47, 45, 43, 41, 43, 45, 47, 48], beats=rhythm, fingers=fingers
            )
            music = MusicTimeline.from_voices(right, left)
        vertical = config.frame_height > config.frame_width
        if show_keyboard:
            kwargs.setdefault("view_weights", (1.12, 1) if vertical else (0.92, 1))
        kwargs.setdefault("view_gap", 0.30)
        score = dict(score_config or {})
        for part, color in zip(("upper_config", "lower_config"), colors, strict=True):
            score[part] = {"finger_color": color, **(score.get(part) or {})}
        super().__init__(
            *args,
            music=music,
            key=key,
            title=title,
            passes=passes,
            colors=colors,
            show_keyboard=show_keyboard,
            show_roll=show_keyboard if show_roll is None else show_roll,
            score_config={
                "length": 8.4 if vertical else 19.8,
                "show_fingers": show_fingers,
                "finger_size": 1.02,
                **score,
            },
            keyboard_config={
                "start": "E2" if vertical else "C2",
                "end": "A4" if vertical else "C5",
                "key_height": 1.68,
                **(keyboard_config or {}),
            },
            roll_config={
                "labels": "fingers" if show_fingers else None,
                "height": 3.55 if vertical else 1.52,
                "window_beats": 4 if vertical else 3,
                "label_size": 0.42,
                "label_config": {"weight": BOLD},
                **(roll_config or {}),
            },
            **kwargs,
        )
