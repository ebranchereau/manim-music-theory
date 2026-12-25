# Phase 7 · Play-along lessons

[MissingNote](example_scenes/phase_seven.py) is a two-bar A minor pentatonic exercise. The learner hears the full phrase, tries the missing fret while the metronome continues, then sees the answer as the guitar plays it again. The exercise leaves time for a response. [ListenAndCheck](example_scenes/phase_seven_feedback.py) adds an interval quiz and offline feedback from an audio file. Neither scene opens the microphone.

## Render the exercise

```sh
uv run --locked python -m manim -qh example_scenes/phase_seven.py MissingNote
```

For a vertical video, run this from the repository root in Python. Use `lesson_config(transparent=True)` to export a MOV with alpha.

```python
from example_scenes.phase_seven import MissingNote
from manim import lesson_config, tempconfig

with tempconfig(lesson_config(portrait=True, short_edge=1080, fps=60)):
    MissingNote(
        bpm=72,
        attempts=2,
        count_in=1,
        show_host=True,
        tab_config={"show_rhythm": False},
        practice_config={"instrument": "piano", "click_volume": 0.18},
    ).render()
```

To change the phrase, pass a `MusicTimeline` as `music`. It supplies its own tempo. Use a complete bar or bars of guitar positions ending on one note. Set `title`, `pattern`, `board_config` and `answer` to fit the new phrase. The default answer uses the last note's pitch, string and fret. Set `pattern=None` for an unmarked neck. The four strings in `prompts` cover the count-in, demonstration, response and replay.

## Add practice to an existing scene

```python
from manim import *


class Echo(MusicScene):
    def construct(self):
        music = MusicTimeline.from_notes(
            [GuitarNote(3, 5), GuitarNote(3, 7), GuitarNote(2, 5), GuitarNote(1, 5)],
            bpm=80,
        )
        board = Fretboard(first_fret=4, frets=6, length=11).shift(DOWN)
        tab = music.to_tab(length=11, spacing=0.25).shift(1.75 * UP)
        clock = Metronome().to_edge(UP)
        self.play(DrawTab(tab), FadeIn(board, clock))

        loop = PracticeLoop(
            music,
            rounds=(
                PracticeRound("Listen", hidden_beats=None),
                PracticeRound("Your turn", lead=False, repeats=2),
                PracticeRound("Together", click=False),
            ),
            count_in=1,
            speeds=(0.75, 1),
        )
        self.practice(loop, board=board, tab=tab, metronome=clock)
        self.play(EraseTab(tab), FadeOut(board, clock))
```

- `speeds=(0.75, 1)` gives the full sequence at 60 and 80 bpm. Each multiplier scales the entire tempo map. `practice(speed=...)` overrides the scene's animation speed and multiplies the speeds in the loop. Recorded tracks keep their original playback rate.
- `count_in` counts whole bars before each speed, using the initial tempo and meter. Set it to zero to start immediately. `count_label` and `count_click` customize the count-in. `click`, `lead` and `repeats` apply independently to each round.
- `lead=False` mutes the exercise instrument while the backing parts, recordings, click and guides can continue. For complete silence turn off the click and omit backing parts and recordings.
- `hidden_beats=(3,)` withholds the active markers and linked highlights for all notes starting on the fourth quarter-note beat. Use `None` to withhold every highlight or `()` to show all of them. The printed tab and static scale map remain visible. Use a question to hide printed digits.
- Pass existing `perform` options directly, including `link`, `hand`, `marker_size`, `marker_color`, `marker_text_color`, `show_cursor`, `cursor_config`, `parts`, `tracks`, `temperament` and `analyzers`. The count-in uses the metronome, prompt and optional click.
- Set `show_prompts=False` to omit the on-screen text. Set `export_subtitles=True` to write the prompts as SRT. Use `subtitle_config=layout.subtitles(...)` with a `LessonLayout` to place the prompts.

## Reveal an answer on a beat

Replace the loop in the previous example and create the question **before** drawing the tab.

```python
question = TabQuestion(tab, beats=(3,), symbol="?", color=GOLD).hide()
self.play(DrawTab(tab), FadeIn(board, clock))

check = PracticeRound("Check the last fret")
loop = PracticeLoop(music, rounds=(
    PracticeRound("Listen", hidden_beats=question.beats),
    PracticeRound("Your turn", lead=False, hidden_beats=question.beats),
    check,
))

def cues(step):
    if step.instruction is check:
        yield step.music.cue(question.reveal(), start=3, beats=0.5)

self.practice(loop, cues=cues, board=board, tab=tab, metronome=clock)
```

`TabQuestion` works on a `TabSystem` or `RhythmTab`. Each onset selects every string in a chord and any tied continuation. Use `scale` and `text_config` for the symbol, and pass normal animation arguments to `reveal()` and `conceal()`. Use `music.to_tab(window_beats=4)` for a moving window. The symbols follow the same edge fades and positions as the digits, including after a rewind. On a scrolling tab reuse the question with `conceal()` to ask about the same digits again.

`cues` is called once per pass, including the count-in. Return or yield fresh Manim animations. The `PracticePass` supplies `music`, `guide`, `instruction`, `count_in`, `speed`, one-based `repetition` and planned `start`, `end` and `duration` in seconds. Use `loop.passes(speed=...)` to preview the schedule. Each pass is an ordinary Manim play, so rendered boundaries can round to the next video frame.

## Ask an ear-training question

```python
from manim import *


class HearTheChord(MusicScene):
    def construct(self):
        question = EarQuestion.chord(
            "Am", options=("A", "Am", "Adim"), octave=3, beats=3, bpm=72
        ).shuffled(seed=8)
        choices = AnswerChoices(question, width=2.5, gap=0.7).shift(1.4 * DOWN)
        keys = PianoKeyboard("F3", "F4", labels="notes").shift(UP)
        self.play(FadeIn(keys), FadeIn(choices))
        self.practice(
            question.loop(listens=2, attempts=1, explanation="A minor contains A, C and E."),
            cues=choices.cues,
            link=MusicLink(keys),
            instrument="piano",
            export_subtitles=True,
        )
        self.play(FadeOut(keys, choices))
```

- `EarQuestion.interval("A3", "m3", options=("M3", "m3", "P5"))` plays A then C. Use `descending=True` to go down or `together=True` to sound both notes at once. Set `beats` per note. The starting pitch accepts an octave name, MIDI number or guitar position. The interval accepts an `Interval`, its name or a semitone count. A `label` callable can supply different wording.
- `EarQuestion.chord` accepts chord symbols and `Chord` objects, including inversions. Use `arpeggiate=True` to spread the notes across the requested total number of beats. Set `options` to the possible answers and include the actual chord.
- For a custom phrase, use `EarQuestion(music, answer, choices, prompt)`. This preserves guitar positions for fretboard playback. The interval and chord factories produce concert MIDI pitches. Use `question.music.with_fingering(...)` to assign positions if you want to show them on a fretboard.
- `question.loop()` returns a regular `PracticeLoop`. Set `think`, `explanation`, `listens`, `attempts`, `count_in`, `speeds` and `click`. Each thinking turn lasts one phrase. The prompt and answer can be exported as subtitles. Avoid putting a completed tab on screen before the solution.
- `AnswerChoices` accepts `vertical`, `gap`, `width`, `text_config`, `font_size`, `accent`, `muted`, `color`, `rule_color`, `rule_width`, `active_width` and `rule_gap`. For manual timing, play `choices.reveal()` and `choices.conceal()` directly. In a custom cue generator, use `yield from choices.cues(step, beats=0.75)` before yielding a character gesture.

## Review a recording

Use a dry, single-note guitar or voice recording with distinct attacks. Start the recording at the first beat or pass `offset` in seconds to skip leading audio. The following example expects A3, C4, D4 and E4 played as quarter notes at 72 bpm.

```python
from manim import *


class Review(MusicScene):
    def construct(self):
        positions = [GuitarNote(s, f) for s, f in ((4, 7), (3, 5), (3, 7), (2, 5))]
        music = MusicTimeline.from_notes(positions, bpm=72)
        take = PracticeTake.from_audio(
            music, "take.wav", offset=0, pitch_tolerance=15, timing_tolerance_ms=65
        )
        plot = TakePlot(take, span=60, show_timing=True)
        tab = music.to_tab()
        LessonLayout(header_height=0, subtitle_height=0).arrange(tab, plot, stack=True)
        self.play(DrawTab(tab), FadeIn(plot.axes))
        self.review_take(take, plot=plot, tab=tab, plot_config={"fade": 0.18})
        self.wait()
        self.play(EraseTab(tab), FadeOut(plot))
```

The analyzer accepts a file path or a mono floating-point or signed PCM array with `sample_rate`. It trims to the expected phrase and pads a short clip with silence. For a response from a practice loop, choose the relevant `step` from `loop.passes(speed=...)` and pass it to `PracticeTake.from_pass(step, source)`. Set `whole_loop=True` for a continuous recording starting with the count-in. That uses the planned pass time. Adjust `offset` for extra lead-in. Only include the isolated performance in the recording.

- Each `NoteResult` in `take.results` includes the reference event, expected time, detected onset, signed `timing_ms` and `cents`, and the independent flags `on_time` and `in_tune`. Positive values are late or sharp. `take.accuracy` is the fraction of target notes passing both checks. Extra notes are not separately scored.
- Timing uses the score tempo map, each note’s attack delay and `speed`. Adjust `onset_radius`, `hop` and `settle` in seconds, `rise` for attack contrast and `gate` for the minimum signal level. The default attack search extends 0.2 seconds to either side and stops at adjacent note midpoints.
- Pitch uses the existing tuner and reports the median error of up to `measurements` windows. Adjust `window` in seconds, `reference_hz`, `temperament`, `search` in cents, `confidence` and `min_fundamental`. The reference follows cents offsets and pitch curves. The default search covers 350 cents in either direction. A missing attack or uncertain pitch gives `None` for that measurement. Noisy rooms, overlapping notes, soft legato and fast bends can give unreliable estimates.
- `TakePlot` is a regular `VGroup`. Set `length`, `height`, `span`, `labels`, `names`, `show_timing`, `show_values`, colors and text styling. `pitch_format` and `timing_format` accept a result and return text. The dot position is limited to the displayed range while the label keeps the full value. Add the whole plot for a still or just `plot.axes` before an animated review.
- `review_take` plays the exact analyzed clip. Use `gain`, `play_audio=False` or an optional reference `instrument`. Waveform and spectrum analyzers follow the recording. The tab, fretboard, linked diagrams and click follow the target score. Set speed during analysis so replay preserves the recording's pitch and duration.

## Render both chapters

```sh
uv run --locked python -m manim -qh example_scenes/phase_seven_feedback.py ListenAndCheck
```

The included demonstration synthesizes a late C and sharp D with the existing guitar instrument, then measures the audio. To review a file in portrait format, run this from the repository root in Python.

```python
from example_scenes.phase_seven_feedback import ListenAndCheck
from manim import lesson_config, tempconfig

with tempconfig(lesson_config(portrait=True, fps=60)):
    ListenAndCheck(
        show_quiz=False,
        take_path="take.wav",
        analysis_config={"pitch_tolerance": 20, "timing_tolerance_ms": 80},
        plot_config={"span": 80},
        replay_reference=True,
    ).render()
```

Supply `phrase` with guitar positions for a different exercise. Match the fret range with `board_config`. Set `question`, `loop_config`, `choices_config`, `keys_config`, `wave_config`, `host_config`, `layout_config`, `practice_config` and `playback_config` to direct the lesson. Use `summary=lambda take: f"{take.accuracy:.0%} correct"` for a custom closing line. Set `show_review=False` to render only the quiz.
