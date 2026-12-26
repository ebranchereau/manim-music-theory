# Manim Music Theory

Animate music theory and guitar lessons in Python. This fork of [Manim Community Edition](https://github.com/ManimCommunity/manim) adds [`manim.music`](manim/music). In the first lesson, each color follows a note from the circle of fifths to the fretboard, treble staff and guitar tab.

![C, G, D and A light up one by one on the circle, neck, score and tab.](example_scenes/assets/fifths-on-guitar.gif)

## Render the lesson

Use [uv](https://docs.astral.sh/uv/) and [Manim's system dependencies](https://docs.manim.community/en/stable/installation.html). On macOS with Homebrew, `brew install uv cairo pango pkg-config` provides the prerequisites for this example. The music diagrams use Pango and vector paths, so you can skip LaTeX.

```sh
git clone https://github.com/ebranchereau/manim-music-theory.git
cd manim-music-theory
uv sync --locked
uv run --locked python -m manim -qm example_scenes/music_theory.py FifthsOnGuitar
```

Find the MP4 in `media/videos/music_theory/720p30/`. Use `-ql` for a quick draft or `-qh` for 1080p at 60 fps. Edit [the example scene](example_scenes/music_theory.py) to change the fingerings, colors and timing.

## Music project phases

| Phase | What you can make |
| --- | --- |
| [1 · Scales and fretboards](#scales-chords-and-fretboard-zoom) | Choose pentatonic boxes and animate horizontal fretboard zooms. |
| [2 · Playback and MIDI](#play-a-lesson-in-beats) | Keep sound, notes, finger positions and a metronome on one beat clock. |
| [3 · Harmony](PHASE_THREE.md) | Connect guitar shapes, piano keys, intervals, chords and voice leading. |
| [4 · Guitar performance](PHASE_FOUR.md) | Animate techniques, strumming and scrolling tab. Import scores and use alternate tunings. |
| [5 · Acoustics](PHASE_FIVE.md) | Show harmonics, vibrating strings, waveforms, pitch bends and tuning comparisons. |
| [6 · Lesson production](PHASE_SIX.md) | Direct the clef, camera and captions. Render landscape, portrait and transparent overlays. |
| [7 · Practice](PHASE_SEVEN.md) | Make play-alongs, ear training quizzes and feedback on recorded takes. |
| [8 · Staff and tab](PHASE_EIGHT.md) | Scroll notation and tab together with a shared cursor and independent voices. |
| [9 · Piano](PHASE_NINE.md) | Use bass clef, grand staff, two hands, finger numbers and a piano roll. |
| [10 · Rhythm](PHASE_TEN.md) | Compare polyrhythms with a wheel and bouncing count grid. Add accents, grouping and swing. |
| [11 · Drums and grooves](PHASE_ELEVEN.md) | Build up a backbeat with kick, snare and hi-hat, then play guitar over it. |

Render the [backbeat lesson](example_scenes/phase_eleven.py) with the following command.

```sh
uv run --locked python -m manim -qh example_scenes/phase_eleven.py BuildTheBeat
```

## 3D acoustic and electric guitars

[Animate an acoustic guitar](ACOUSTIC_3D.md) with an optional player who changes chords and strums in time. The `AcousticChanges` example pairs numbered diagrams with a close-up of the fretting hand. Show the whole guitar, then turn its neck into a live `Fretboard`. The [acoustic examples](example_scenes/acoustic_guitar.py) use a Cairo scene with an offscreen OpenGL 3.3 context.

[Build an electric guitar](ELECTRIC_3D.md) with one or two cutaways, configurable pickups and a matching synthesized voice. The [electric lessons](example_scenes/electric_guitar.py) use the same chord charts, player, hand close-up and fretboard transition.

## Diagram proportions

Short ranges use a compact initial width. `Fretboard(frets=5, spacing=0.45, fret_aspect=2.1)` gives each fret an average width of 2.1 string gaps. `PianoKeyboard("F3", "E4", key_height=2.45, key_aspect=0.26)` gives each white key a width of 26% of its height. Automatic lengths top out at 9.6 and 9.8 scene units respectively. Pass `length` for an exact width or use Manim’s `.scale()` to resize the whole diagram. Zoom animations keep their existing frame.

## Typography

This fork loads [CMU Serif](https://ctan.org/pkg/cm-unicode) automatically for `Text`, `MarkupText`, `Paragraph` and music labels. Regular, italic, bold and bold italic are [bundled with the package](manim/mobject/text/fonts/cmu) under the SIL Open Font License. No system font installation is needed. Use `Text("Example", font="Monospace")` to override the default for one label. Code blocks retain their monospace font, and TeX uses its own template.

CMU Serif uses the bundled Manim Accidentals face for ♭, ♯ and ♮ in text, notation and diagrams. Write `Text("B♭ minor")` or `Text("F♯ major")` directly. The [glyph source](scripts/build_accidentals.py) is included for editing.

## A minor pentatonic

![Bebas Neue on the left and CMU Serif on the right, showing the five notes on a chromatic circle](example_scenes/assets/pentatonic-fonts.png)

The [A minor lesson](example_scenes/a_minor.py) turns seven notes into five, moves them onto frets 4–9 and follows the tab with synthesized guitar audio. Render either version from the repository root.

```sh
uv run --locked python -m manim -qh example_scenes/a_minor.py AMinorPentatonic
uv run --locked python -m manim -qh example_scenes/a_minor.py BebasPentatonic
```

The default scene uses CMU Serif, the text family in [3Blue1Brown’s video configuration](https://github.com/3b1b/videos/blob/master/custom_config.yml). The previous `CMUPentatonic` command still works. For the condensed version, choose `BebasPentatonic` with [Bebas Neue](manim/mobject/text/fonts/bebas).

## Scales, chords and fretboard zoom

Render the [five-box walkthrough or the linked score and tab](example_scenes/scale_boxes.py) from the project root.

```sh
uv run --locked python -m manim -qh example_scenes/scale_boxes.py PentatonicBoxes
uv run --locked python -m manim -qh example_scenes/scale_boxes.py StagedFretZoom
uv run --locked python -m manim -qh -t --format mov example_scenes/scale_boxes.py LinkedViews
```

```python
from manim import *


class AcrossTheNeck(Scene):
    def construct(self):
        scale = Scale("A", "minor_pentatonic", box=1)
        board = Fretboard(first_fret=4, frets=6, length=12, uniform_frets=True)
        board.set_pattern(scale)
        self.play(FadeIn(board))
        self.play(board.animate.set_fret_range(1, 18), run_time=2.5)
        self.play(board.animate.set_pattern(scale, box=[1, 2, 3, 4, 5]))
        self.play(board.animate.set_fret_range(13, 18), run_time=2)
        self.play(board.animate.set_pattern(scale, box=5, labels="degrees"))
```

**Box numbering.** Major and minor pentatonic box 1 start on the low-E tonic. Each next box starts one scale step higher. Each shape has two positions per string in standard tuning. For A minor, box 1 covers frets 5–8 and box 5 covers 14–17. Use `scale.box_notes(5, octave_shift=-1)` to get that fifth shape at frets 2–5. Shared positions appear once when combining boxes. Omit the box on a fresh scale to map all matching fretted notes in view. For chords, the map shows all available chord tones.

**Zoom and pan.** Fret endpoints are inclusive. Change both endpoints to pan, widen the range to zoom out, or narrow it to zoom in. String spacing and the frame stay fixed. Markers and numbers shrink uniformly only where space gets tight. Realistic spacing is the default. Use separate plays for pattern changes and range changes. Multiple keyframes can run alongside other animations.

```python
self.play(Succession(
    ZoomFretboard(board, 1, 18, run_time=2.5),
    ZoomFretboard(board, 8, 13, run_time=2),
    ZoomFretboard(board, 4, 9, run_time=1.5),
))
```

**Reveal one fret at a time.** Use `StagedZoomFretboard` to narrow the current section first, then extend the strings one fret per side until they fill the original width. Zooming in reverses the sequence. Each side stops independently at its target. The two ranges must be nested. For a pan, use `ZoomFretboard`.

```python
board = Fretboard(first_fret=8, frets=6, length=12, uniform_frets=True)
board.set_pattern(Scale("A", "minor_pentatonic"))
self.add(board)
self.play(StagedZoomFretboard(board, 3, 18, run_time=4.2))
self.play(StagedZoomFretboard(board, 8, 13, run_time=4.2))
```

`zoom_fraction=0.4` reserves 40% of the duration for resizing and the remaining 60% for individual frets. String spacing stays constant during both phases.

`board.markers` contains the current pattern. For a separate finger animated with `Slide`, `Bend` or `Vibrato`, attach it with `board.add(finger)` or pass `markers=finger` to either zoom animation. A group of fingers also works. Use `board.set_pattern(None)` to clear the pattern.

**Shared theory objects.** Use ASCII or Unicode accidentals. Transposing returns a new object. Use a named interval when the target spelling matters.

```python
key = Key("C", "minor")
key.relative                     # Key("Eb", "major")
key.chord(2, seventh=True).notes # ("D", "F", "Ab", "C")
Chord("C", "major7").invert(1).midi_notes()  # (64, 67, 71, 72)
Interval("P5").above("Bb")       # "F"
scale = Scale("A", "minor_pentatonic", box=1)
scale.transpose(3).notes         # ("C", "Eb", "F", "G", "Bb")
scale.degrees                    # ("1", "b3", "4", "5", "b7")
tab = TabSystem.from_notes(scale.box_notes(), show_rhythm=False)
staff = TrebleStaff(columns=5)
staff.add(staff.notes_for(scale, octave=3))
wheel = CircleOfFifths()
wheel.sectors_for(scale).set_fill(BLUE_D)
```

`Scale.formulas` and `Chord.formulas` list the available names and degree formulas. Minor keys use natural minor for diatonic chords. Melodic minor uses the ascending form. `midi_notes(octave=4)` starts with the root in the specified octave before applying any inversion. `TabSystem.from_notes` defaults to quarter notes and accepts explicit `durations` in eighths that fill complete 4/4 bars.

## Play a lesson in beats

[PentatonicPractice](example_scenes/beat_sync.py) plays a scale up at 60 bpm and back down at 90 bpm. The soundtrack, tempo caption, staged zoom, metronome, tab cursor and finger positions follow the same timeline.

```sh
uv run --locked python -m manim -qh example_scenes/beat_sync.py PentatonicPractice
```

```python
from manim import *


class Practice(MusicScene):
    def construct(self):
        notes = Scale("A", "minor_pentatonic", box=1).box_notes()[:6]
        phrase = MusicTimeline.from_notes(
            notes + notes[::-1],
            beats=[0.5, 0.5, 0.5, 0.5, 1, 1] * 2,
            bpm=60,
            tempo_changes=((4, 90),),
        )
        board = Fretboard(first_fret=4, frets=6, length=12).shift(1.6 * DOWN)
        tab = phrase.to_tab().shift(1.5 * UP)
        clock = Metronome().to_edge(UP)
        self.play(DrawTab(tab), FadeIn(board, clock))
        self.perform(phrase, board=board, tab=tab, metronome=clock, click=True)
```

One beat is a quarter note. Beat zero starts at the current scene time. `MusicScene.bpm` defaults to 90 for `play_beats`, `wait_beats`, raw notes, scales and chords. An explicit timeline supplies its own tempo map. `speed=0.5` on `perform` overrides `animation_speed` and doubles the duration of both generated audio and visuals without changing pitch.

- Use `MusicEvent(note, start, beats, velocity)` for overlapping notes. Supply a `GuitarNote`, a sounding MIDI pitch or `None` for a rest. Velocity runs from 0 to 1. `phrase.to_tab()` handles contiguous fretted or open positions in complete bars of a fixed meter, including simultaneous notes of equal length on different strings. The original layout handles eighths, quarters and halves. Rests, ties across bar lines and smaller subdivisions automatically select `RhythmTab`.
- Pass `phrase.cue(host.blink(), start=2, beats=0.5)` as a positional animation after `phrase` in `self.perform`. Use `phrase.seconds_at(beat)` and `phrase.beat_at(seconds)` to convert between time and beats.
- Choose `instrument="guitar"`, `"piano"`, `"bass"`, `"synth"` or `None` for no synthesized notes. The audible click and visual metronome are independent. `render_audio(phrase)` returns mono 48 kHz int16 samples.
- To use your own recordings, pass `tracks=[AudioTrack("take.wav"), Voiceover("intro.wav", beat=2)]` to `perform`. The start of each file follows the tempo map. Recorded speech and instruments play at their original speed. Voiceover lowers earlier tracks by 9 dB while it plays. Adjust `gain` and `duck` in dB. Leave enough scene time after playback for longer recordings.
- For optional MIDI input, install with `uv sync --locked --extra midi` and keep `--extra midi` on subsequent `uv run` commands. `MusicTimeline.from_midi("take.mid")` reads type 0 or 1 files, note timing, velocities and tempo changes. Pass a zero-based `channel` to isolate a part. The default skips percussion channel 9. Use `phrase.with_fingering(positions)` to assign a matching guitar position to each note before engraving tab. MIDI pedal, pitch bends, program changes and meter changes are outside this first version.

## Give the viewer a turn

[MissingNote](example_scenes/phase_seven.py) plays a two-bar A minor pentatonic exercise, leaves space for the viewer to answer and reveals the last fret on the replay. Use `self.practice(PracticeLoop(phrase, speeds=(0.75, 1)), board=board, tab=tab, metronome=clock)` in a `MusicScene` to practice at two speeds. [Phase 7](PHASE_SEVEN.md) covers custom rounds, count-ins, visual hints, animated tab questions and portrait rendering.

```sh
uv run --locked python -m manim -qh example_scenes/phase_seven.py MissingNote
```

## Train the ear and review a take

[ListenAndCheck](example_scenes/phase_seven_feedback.py) plays an interval, waits for an answer, and shows the notes on the keyboard. It then compares a four-note guitar exercise with a simulated take. Use `PracticeTake.from_audio(phrase, "take.wav")` for your own isolated recording. The [Phase 7 guide](PHASE_SEVEN.md#ask-an-ear-training-question) covers chord questions, scoring tolerances and synchronized feedback.

```sh
uv run --locked python -m manim -qh example_scenes/phase_seven_feedback.py ListenAndCheck
```

## Read a score and guitar tab together

[ReadThePhrase](example_scenes/phase_eight.py) follows the same A minor pentatonic phrase on a treble staff, guitar tab, fretboard and piano. [ReadTwoVoices](example_scenes/phase_eight.py) adds independent melody and bass parts in D major. Use `score, tab = music.to_score_tab(key="D", window_beats=6)` for a moving window or `bars_per_line=2` for a fixed page. Pass both views to `self.perform(music, score=score, tab=tab)`. The [Phase 8 guide](PHASE_EIGHT.md) covers key signatures, line breaks, timing and styling.

```sh
uv run --locked python -m manim -qh example_scenes/phase_eight.py ReadThePhrase
uv run --locked python -m manim -qh example_scenes/phase_eight.py ReadTwoVoices
```

## Play two piano parts

[HandsTogether](example_scenes/phase_nine.py) plays each hand separately and then both together. Use `music = MusicTimeline.from_voices(right, left)`, `score = music.to_grand_staff()` and `self.perform(music, score=score, instrument="piano")`. For a single bass part use `left.to_score(clef="bass")`. The [Phase 9 guide](PHASE_NINE.md) covers hand colors, solo playback, layout and scrolling.

[MirrorMotion](example_scenes/phase_nine.py) starts both thumbs on C, then moves the hands apart and back together at two speeds. The [piano roll](PHASE_NINE.md#add-a-piano-roll) follows the keyboard through zooms. Show finger numbers on the score, falling notes or both. Use `MusicTimeline.from_piano_musicxml(path)` to read two staves or `music.split_hands("C4")` to divide one part by pitch.

```sh
uv run --locked python -m manim -qh example_scenes/phase_nine.py HandsTogether
uv run --locked python -m manim -qh example_scenes/phase_nine.py MirrorMotion
```

## Compare two rhythms

The [rhythm lessons](example_scenes/phase_ten.py) pair a wheel and bouncing markers with a keyboard or fretboard. Use `MusicTimeline.polyrhythm(3, 2)` for even pulses or `RhythmPattern.from_groups(3, 3, 2).to_timeline(64)` for unequal groups. Turn any phrase into diagrams with `music.to_rhythm_wheel()` and `music.to_rhythm_grid(bounce_height=0.4)`. The [Phase 10 guide](PHASE_TEN.md) covers custom counts, swing, accents and separate instruments.

```sh
uv run --locked python -m manim -qh example_scenes/phase_ten.py ThreeAgainstTwo
uv run --locked python -m manim -qh example_scenes/phase_ten.py FourAgainstThree FiveAgainstFour SevenAgainstFive ThreeThreeTwo
```

## Produce a captioned lesson

The [octave scene](example_scenes/phase_six.py) adapts one lesson to landscape and portrait. [Phase 6](PHASE_SIX.md) explains how to time visuals to recordings, beats or SRT captions, reuse the layout and export a transparent overlay.

```sh
uv run --locked python -m example_scenes.phase_six
```

[One note changes the chord](example_scenes/phase_six_direction.py) demonstrates clef expressions, speech and thought bubbles, camera moves and transitions that carry notes from fretboard to piano. See the [camera and dialogue examples](PHASE_SIX.md#direct-a-lesson-with-two-instruments) for arguments and usage.

```sh
uv run --locked python -m manim -qh example_scenes/phase_six_direction.py OneNoteChanges
uv run --locked python -m example_scenes.phase_six_direction
```

## Show how a string vibrates

[OneString](example_scenes/phase_five.py) plays the first three harmonics of the open A string individually and together. The waveform and spectrum use the synthesized samples. The final diagram shows where to touch the string above fret 12. See the [Phase 5 guide](PHASE_FIVE.md) for tone, motion, graph and fretboard controls.

```sh
uv run --locked python -m manim -qh example_scenes/phase_five.py OneString
```

## Hear pitch changes and compare tunings

[Three short lessons](example_scenes/phase_five_tuning.py) show how to drive the audio with a fretboard gesture, tune a fretted note against an open string and compare equal temperament with just intonation on a keyboard. The [Phase 5 guide](PHASE_FIVE.md#play-a-fretboard-gesture) covers the arguments for pitch curves, temperament, the pitch meter, the level graph and the phase dial.

```sh
uv run --locked python -m manim -qh example_scenes/phase_five_tuning.py HearTheBend TuneByEar PureThird
```

## Animate both hands

[DropDStudy](example_scenes/phase_four_hands.py) builds a D minor chord in 6/8 from individual notes and alternates downstrokes and upstrokes. The strings sound in the order the pick crosses them. [Phase 4](PHASE_FOUR.md) covers independent hand diagrams, alternate tunings, additional instruments and score import.

```sh
uv run --locked python -m manim -qh example_scenes/phase_four_hands.py DropDStudy
```

For score import, include `--extra scores` with `uv run`. Read a local file with `MusicTimeline.from_guitar_pro("lesson.gp5", track=0)` or `MusicTimeline.from_musicxml("lesson.mxl", part=0)`. Pass the result to the same `perform` and `to_tab` methods.

## Scroll a rhythm tab

The [Phase 4 guide](PHASE_FOUR.md) covers pick directions, dotted notes, rests, triplets, ties and the scrolling window. The [example lesson](example_scenes/phase_four.py) plays five bars of A minor pentatonic with a metronome and a linked fretboard.

```sh
uv run --locked python -m manim -qh example_scenes/phase_four.py PhaseFour
```

For an existing guitar timeline, use `tab = phrase.to_tab(window_beats=8, cursor_anchor=0.38)`. Call `self.play(DrawTab(tab))` and then `self.perform(phrase, tab=tab, link=MusicLink(tab))`. The tempo map controls the scrolling automatically.

## Link guitar shapes, notation and harmony

See the [Phase 3 guide](PHASE_THREE.md) for all arguments and the [six-part lesson](example_scenes/phase_three.py) for chord charts, CAGED, voice leading, piano, modes and harmonic geometry.

[LinkedTriads](example_scenes/linked_triads.py) plays three C major voicings on the top three strings. A single timeline drives the sound, circle of fifths, staff, tab and fretboard.

```sh
uv run --locked python -m manim -qh example_scenes/linked_triads.py LinkedTriads
```

```python
from manim import *


class FindTheThird(MusicScene):
    def construct(self):
        chord = Chord("C")
        shapes = chord.guitar_voicings(
            strings=(1, 2, 3), inversions=(0, 1, 2),
            first_fret=2, last_fret=14, max_stretch=3,
        )
        board = Fretboard(first_fret=2, frets=13, length=11,
                          numbers_below=True, wood_opacity=0).shift(1.7 * DOWN)
        for shape in shapes:
            board.add(*(board.marker(note, color=BLUE_B) for note in shape))
        wheel = CircleOfFifths(radius=1.35).move_to(4.5 * LEFT + 2 * UP)
        phrase = MusicTimeline.from_notes((*shapes[0], shapes[0][0]), bpm=80)
        tab = phrase.to_tab(length=7, spacing=0.24).move_to(2 * RIGHT + 2 * UP)
        outline = board.outline(shapes[0], color=TEAL_B, padding=0.2)
        link = MusicLink(board, wheel, tab, match="position", ring_width=4)

        self.play(FadeIn(board, wheel), DrawTab(tab))
        self.play(Create(outline))
        self.perform(phrase, link=link, tab=tab, instrument="guitar")
        self.play(link.highlight("E"), run_time=2)
        self.play(FadeOut(outline), EraseTab(tab))
        arrow = board.interval(GuitarNote(1, 8), "M3", label="Major third",
                               show_semitones=True, color=GOLD_B)
        self.play(FadeIn(arrow))
        self.wait()
```

### Choose what follows the sound

- Pass existing fret markers, a board containing markers, a circle, engraved tab or a group of staff notes to `MusicLink`. A staff's `note()` returns a separate glyph, so pass those glyphs or add them to the staff. Use `link.bind(label, "C")` for a custom object. An optional zero-based `column` limits it to one onset.
- `match="position"` compares the string and fret when both sides have fingerings. `"pitch"` matches sounding MIDI pitches across strings. `"pitch_class"` also matches other octaves. Named notes and circle sectors always match by pitch class, including enharmonic equivalents. A staff note created from a guitar position links at sounding pitch even though it is written an octave higher.
- `self.perform(phrase, link=link, tab=tab)` adds synchronized highlights and a moving cursor. Add `board=board` for the separate filled playback dot. `follow_columns=True` selects the current tab and score column for repeated pitches. Simultaneous events share a column. Set it to `False` for an unordered pitch map.
- Choose `color`, `opacity`, `ring_color`, `ring_scale`, `ring_width`, `sector_color`, `sector_opacity`, and the `attack` and `release` in beats. Use `link.follow(phrase)` for a silent animation, `link.highlight(chord)` for a temporary pulse, or `link.selection("C", "E")` for a static, independently editable VGroup.

### Choose the guitar geometry

- `Chord.guitar_voicings()` returns shapes ordered by bass pitch, each with one note per selected string, bass to treble. Supply one distinct string per chord tone. By default it uses the chord's current inversion. Fret limits are inclusive, and `max_stretch` ignores open strings. A search can return no shapes.
- `board.outline(notes, style="smooth")` wraps the visible positions in a rounded convex outline. Other styles are `"polygon"` and `"rings"`. Set `padding` in string spacings and use regular Manim stroke and fill options.
- `board.interval(start, end)` accepts another position, an interval like `"m3"`, or a semitone count from 0 to 12. For an interval, the default destination is on the same string. Use `end_string` to change it. Set `label=""` to omit the name, or customize `show_semitones`, `direction`, `buff`, `label_buff`, `font_size`, `arrow_config` and `label_config`.
- Add annotations to the scene alongside the board. Both zoom styles update their geometry automatically. Set `follow=False` for a snapshot you can transform separately.

## Reuse the motion in any scene

```python
from manim import *


class Shapes(Scene):
    animation_speed = 0.8

    def construct(self):
        title = Text("One circle").to_edge(UP)
        next_title = Text("One square").move_to(title)
        circle = Circle().shift(LEFT * 2)
        square = Square().shift(RIGHT * 2)
        self.play(SweepIn(circle), Write(title))
        self.play(
            ChangeCaption(title, next_title),
            TransferAlongArcs((circle, square, PI / 3)),
        )
        self.play(SweepOut(square), Unwrite(next_title), speed=1.0)
```

The default speed is `1.0`. Set `animation_speed` on any scene, or override it for one call with `self.play(..., speed=0.5)`. A two-second animation takes four seconds at half speed. Groups keep their internal timing proportions. Standalone `self.wait()` calls retain their duration. Existing audio files play at their original speed.

The pentatonic scenes use `animation_speed = 0.8` for a 40 BPM demonstration. Set it to `1.0` for 50 BPM. The lesson generates the plucks from the actual animation times and updates the tempo marking automatically.

- `SweepIn` and `SweepOut` combine a curved path, scaling and opacity. Set `shift`, `scale` or `path_arc` to change the movement.
- `ChangeCaption(old, new)` lifts the old text away and writes the new text in its chosen position.
- `TraceLines(lines)` draws paths in sequence. Use `erase=True` to retract them in reverse.
- `TransferAlongArcs` takes one or more `(source, target, angle)` tuples and replaces each source with its target. Angles are in radians.

For guitar scenes, `Fretboard(first_fret=4, frets=6)` shows frets 4–9 and keeps the original fret numbers. Animate a tab inside `construct()` with the following calls. The cursor stays above the digits and takes time in eighth notes.

```python
tab = TabSystem([2, 2, 2, 2])
for column, fret in enumerate((5, 8, 8, 5)):
    tab.add_fret(GuitarNote(6, fret), column)
self.play(DrawTab(tab))
cursor = tab.get_cursor()
self.play(GrowFromCenter(cursor))
self.play(MoveTabCursor(cursor, tab, 0, 8), run_time=4)
self.play(Uncreate(cursor), EraseTab(tab))
```

## Choose the lighting

Add `--lighting` to any scene for a soft blue center and a vignette. Use `--no-lighting` to switch it off, including on scenes that enable it by default. The light stays in place when the camera moves. Fixed captions stay above it, and transparent renders skip the layer to preserve alpha.

```sh
uv run --locked python -m manim -qh --lighting example_scenes/blues_study.py BluesStudy
uv run --locked python -m manim -qh --no-lighting example_scenes/blues_study.py BluesStudy
```

By default the effect is off. To enable it for a project, put `scene_lighting = True` under `[CLI]` in `manim.cfg`. Without a project or command-line override, a scene can set its own default.

```python
from manim import *


class Lesson(Scene):
    lighting = True

    def construct(self):
        title = Text("Perfect fifths").to_edge(UP).fix_in_frame()
        self.add(CircleOfFifths(), title)
        self.wait()
        self.lighting = False
        self.wait()
```

For manual control, add `SceneLighting(center_opacity=0.16, edge_opacity=0.32)` to an unlit scene, or position `RadialGlow` and `Vignette` separately. The [music palette](manim/music/palette.py) uses muted blue for motion and brass for the active note. Standard Manim color constants are unchanged.

## Play along on guitar

![A full-step bend in the four-bar A minor pentatonic exercise](example_scenes/assets/blues-study.png)

[BluesStudy](example_scenes/blues_study.py) plays an original four-bar exercise at 75 BPM, then at 50 BPM. The same events drive the tab, finger positions and synthesized audio. Choose `BluesStudyNoRhythm` to hide stems, flags and beams without moving any notes. Set `note_glow = True` on a subclass to add a separate halo to the moving marker.

```sh
uv run --locked python -m manim -qh -s example_scenes/blues_study.py StudyTab
uv run --locked python -m manim -qh -t --format mov example_scenes/guitar_overlay.py GuitarOverlay
uv run --locked python -m manim -qm --lighting example_scenes/pentatonic.py Pentatonic
```

[TabSystem](manim/music/tab.py) takes durations in eighth notes. For a measure of 4/4, try `TabSystem([1, 1, 2, 4], show_rhythm=False)`. Use `tab.add_fret(GuitarNote(3, 5), 0)` to place a note and `tab.set_rhythm_visible(True)` to restore the rhythm marks.

[The guitar overlays](example_scenes/guitar_overlay.py) demonstrate `Slide`, `Bend`, `Vibrato`, `HammerOn` and `PullOff`. Choose `TriadOverlay` for closed C major triads on the top three strings.

## Animate the clef

![The middle curl reaches up to scratch the clef’s head](example_scenes/assets/clef-reaction.gif)

All music objects and animations are available from `manim` in this fork. Existing `manim.music` imports still work. Save this example as `reaction.py` and run `uv run --locked python -m manim -qm reaction.py Reaction`.

```python
from manim import *


class Reaction(Scene):
    def construct(self):
        teacher = ClefCreature().shift(3.5 * LEFT)
        wheel = CircleOfFifths().shift(3 * RIGHT)
        self.play(teacher.appear(run_time=2.4), FadeIn(wheel))
        self.play(teacher.animate.look_at(wheel.label("G")).puzzled())
        self.play(ScratchHead(teacher, scratches=3), ClefBlink(teacher))
        self.play(RaiseTail(teacher), wheel.sector("G").animate.set_fill(TEAL))
        self.play(LowerTail(teacher), teacher.blink())
        self.play(teacher.animate.smile())
        self.wait()
        self.play(teacher.disappear(run_time=1.9), FadeOut(wheel))
```

`Create(teacher)` and `Uncreate(teacher)` use the same animations as `teacher.appear()` and `teacher.disappear()`. The stroke starts inside the spiral, sweeps over the loop and curls up into the tail. On exit the eyes close and the stroke retraces its path. You can draw the same teacher again with its last expression and gaze.

- Set `run_time` in seconds (2.2 in, 1.85 out) and `rate_func` for easing.
- Adjust the roundness of the pen with `tip=0.55`. Use `highlight=None` for solid ink or set the highlight color, `highlight_opacity=0.72` and `trail=0.10`. The trail length is a fraction of the full path.
- `face_start=0.70` opens the eyes once 70% of the stroke is drawn. `eye_lag=0.12` offsets the second eye by 12% of the remaining reveal. Set it to zero to open both together.

Render the [standalone entrance and exit](example_scenes/clef_cast.py) on transparency with `uv run --locked python -m manim -qh -t --format mov example_scenes/clef_cast.py ClefEntrance`.

The middle curl scratches while the lower tail remains independently movable. `ScratchHead(teacher)` and `teacher.scratch_head()` create the same animation. The other shortcuts are `blink()`, `raise_tail()` and `lower_tail()`. Each accepts Manim animation options such as `run_time` and `rate_func`. Use `ClefBlink` for the eyes. Manim’s existing `Blink` keeps its original behavior.

Render [the presenter and viewers](example_scenes/clef_cast.py) with `uv run --locked python -m manim -qm example_scenes/clef_cast.py ClefCast`. For a transparent overlay use `uv run --locked python -m manim -qh -t --format mov example_scenes/clef_cast.py ClefReaction`. The [design studies](example_scenes/clef_studies.py) include the original variations and the selected `AMiddleScratch` scene.

## Build a scene

One `GuitarNote` stores a string, fret and tuning. In the default tuning string 1 is high E and string 6 is low E. Fret 0 means an open string. Use `board.note(string, fret)` to inherit a fretboard’s tuning. In standard tuning, the third fret of string 5 sounds C3 and is written C4.

```python
from manim import DOWN, UP, FadeIn, Fretboard, GuitarNote, Scene, Tablature, TrebleStaff


class FindC(Scene):
    def construct(self):
        c = GuitarNote(string=5, fret=3)
        neck = Fretboard().shift(2 * UP)
        staff = TrebleStaff(columns=1).shift(0.65 * DOWN)
        tab = Tablature(columns=1).shift(2.6 * DOWN)
        self.add(neck, staff, tab)
        self.play(
            FadeIn(neck.marker(c)),
            FadeIn(staff.note(c, 0)),
            FadeIn(tab.note(c, 0)),
        )
        self.wait()
```

Save this as `find_c.py` and run `uv run --locked python -m manim -ql find_c.py FindC`.

| Object | How to use it |
| --- | --- |
| [`CircleOfFifths`](manim/music/circle.py) | Animate a wedge with `wheel.sector("G").animate.set_fill(color)`. Access its text with `wheel.label("G")`. Both accept MIDI numbers and enharmonic names such as F♯ and G♭. |
| [`Fretboard`](manim/music/guitar.py) | Choose the number of visible frets. Use `neck.position(c)` for a point or `neck.marker(c)` for a labeled dot. |
| [`Tablature`](manim/music/notation.py) | `tab.note(c, column)` puts the fret number on its string. Columns start at zero. |
| [`TrebleStaff`](manim/music/notation.py) | `staff.note(written_midi, column)` draws a quarter note with ledger lines and an explicit accidental when needed. Pass a `GuitarNote` for automatic octave transposition or an integer for written MIDI pitch. Use `flats=True` to prefer flats. |

Place and scale each diagram before making its markers. The returned markers are independent Manim objects, so you can animate them separately or add them to the diagram to move them together.

The fretboard supports six-string tunings. The treble staff supports individual quarter notes and measured rhythmic systems. Run the [music tests](tests/module/test_music.py) with `uv run --locked --extra midi --extra scores python -m pytest -q -o addopts= tests/module/test_music*.py tests/module/test_fret_zoom.py tests/module/test_clef_creature.py tests/module/test_tab_system.py tests/module/test_guitar_techniques.py tests/module/test_lighting_layers.py`.

<details>
<summary>Original Manim Community README, installation and licenses</summary>

<p align="center">
    <a href="https://www.manim.community/"><img src="https://raw.githubusercontent.com/ManimCommunity/manim/main/logo/cropped.png" alt="Manim Community logo"></a>
    <br />
    <br />
    <a href="https://pypi.org/project/manim/"><img src="https://img.shields.io/pypi/v/manim.svg?style=flat&logo=pypi" alt="PyPI Latest Release"></a>
    <a href="https://hub.docker.com/r/manimcommunity/manim"><img src="https://img.shields.io/docker/v/manimcommunity/manim?color=%23099cec&label=docker%20image&logo=docker" alt="Docker image"> </a>
    <a href="https://mybinder.org/v2/gh/ManimCommunity/jupyter_examples/HEAD?filepath=basic_example_scenes.ipynb"><img src="https://mybinder.org/badge_logo.svg" alt="Launch Binder"></a>
    <a href="http://choosealicense.com/licenses/mit/"><img src="https://img.shields.io/badge/license-MIT-red.svg?style=flat" alt="MIT License"></a>
    <a href="https://www.reddit.com/r/manim/"><img src="https://img.shields.io/reddit/subreddit-subscribers/manim.svg?color=orange&label=reddit&logo=reddit" alt="Reddit" href=></a>
    <a href="https://twitter.com/manimcommunity/"><img src="https://img.shields.io/twitter/url/https/twitter.com/cloudposse.svg?style=social&label=Follow%20%40manimcommunity" alt="Twitter">
    <a href="https://manim.community/discord/"><img src="https://img.shields.io/discord/581738731934056449.svg?label=discord&color=yellow&logo=discord" alt="Discord"></a>
    <a href="https://docs.manim.community/"><img src="https://readthedocs.org/projects/manimce/badge/?version=latest" alt="Documentation Status"></a>
    <img src="https://github.com/ManimCommunity/manim/workflows/CI/badge.svg" alt="CI">
    <br />
    <br />
    <i>An animation engine for explanatory math videos</i>
</p>
<hr />

Manim is an animation engine for explanatory math videos. It's used to create precise animations programmatically, as demonstrated in the videos of [3Blue1Brown](https://www.3blue1brown.com/).

> [!NOTE]
> The community edition of Manim (ManimCE) is a version maintained and developed by the community. It was forked from 3b1b/manim, a tool originally created and open-sourced by Grant Sanderson, also creator of the 3Blue1Brown educational math videos. While Grant Sanderson continues to maintain his own repository, we recommend this version for its continued development, improved features, enhanced documentation, and more active community-driven maintenance. If you would like to study how Grant makes his videos, head over to his repository ([3b1b/manim](https://github.com/3b1b/manim)).

## Table of Contents:

- [Installation](#installation)
- [Usage](#usage)
- [Documentation](#documentation)
- [Docker](#docker)
- [Help with Manim](#help-with-manim)
- [Contributing](#contributing)
- [License](#license)

## Installation

> [!CAUTION]
> These instructions are for the community version _only_. Trying to use these instructions to install [3b1b/manim](https://github.com/3b1b/manim) or instructions there to install this version will cause problems. Read [this](https://docs.manim.community/en/stable/faq/installation.html#why-are-there-different-versions-of-manim) and decide which version you wish to install, then only follow the instructions for your desired version.

Manim requires a few dependencies that must be installed prior to using it. If you
want to try it out first before installing it locally, you can do so
[in our online Jupyter environment](https://try.manim.community/).

For local installation, please visit the [Documentation](https://docs.manim.community/en/stable/installation.html)
and follow the appropriate instructions for your operating system.

## Usage

Manim is an extremely versatile package. The following is an example `Scene` you can construct:

```python
from manim import *


class SquareToCircle(Scene):
    def construct(self):
        circle = Circle()
        square = Square()
        square.flip(RIGHT)
        square.rotate(-3 * TAU / 8)
        circle.set_fill(PINK, opacity=0.5)

        self.play(Create(square))
        self.play(Transform(square, circle))
        self.play(FadeOut(square))
```

In order to view the output of this scene, save the code in a file called `example.py`. Then, run the following in a terminal window:

```sh
manim -p -ql example.py SquareToCircle
```

You should see your native video player program pop up and play a simple scene in which a square is transformed into a circle. You may find some more simple examples within this
[GitHub repository](example_scenes). You can also visit the [official gallery](https://docs.manim.community/en/stable/examples.html) for more advanced examples.

Manim also ships with a `%%manim` IPython magic which allows to use it conveniently in JupyterLab (as well as classic Jupyter) notebooks. See the
[corresponding documentation](https://docs.manim.community/en/stable/reference/manim.utils.ipython_magic.ManimMagic.html) for some guidance and
[try it out online](https://mybinder.org/v2/gh/ManimCommunity/jupyter_examples/HEAD?filepath=basic_example_scenes.ipynb).

## Command line arguments

The general usage of Manim is as follows:

![manim-illustration](https://raw.githubusercontent.com/ManimCommunity/manim/main/docs/source/_static/command.png)

The `-p` flag in the command above is for previewing, meaning the video file will automatically open when it is done rendering. The `-ql` flag is for a faster rendering at a lower quality.

Some other useful flags include:

- `-s` to skip to the end and just show the final frame.
- `-n <number>` to skip ahead to the `n`'th animation of a scene.
- `-f` show the file in the file browser.

For a thorough list of command line arguments, visit the [documentation](https://docs.manim.community/en/stable/guides/configuration.html).

## Documentation

Documentation is in progress at [ReadTheDocs](https://docs.manim.community/).

## Docker

The community also maintains a docker image (`manimcommunity/manim`), which can be found [on DockerHub](https://hub.docker.com/r/manimcommunity/manim).
Instructions on how to install and use it can be found in our [documentation](https://docs.manim.community/en/stable/installation/docker.html).

## Help with Manim

If you need help installing or using Manim, feel free to reach out to our [Discord
Server](https://www.manim.community/discord/) or [Reddit Community](https://www.reddit.com/r/manim). If you would like to submit a bug report or feature request, please open an issue.

## Contributing

Contributions to Manim are always welcome. In particular, there is a dire need for tests and documentation. For contribution guidelines, please see the [documentation](https://docs.manim.community/en/stable/contributing.html).

However, please note that Manim is currently undergoing a major refactor. In general,
contributions implementing new features will not be accepted in this period.
The contribution guide may become outdated quickly; we highly recommend joining our
[Discord server](https://www.manim.community/discord/) to discuss any potential
contributions and keep up to date with the latest developments.

Most developers on the project use `uv` for management. You'll want to have uv installed and available in your environment.
Learn more about `uv` at its [documentation](https://docs.astral.sh/uv/) and find out how to install manim with uv at the [manim dev-installation guide](https://docs.manim.community/en/latest/contributing/development.html) in the manim documentation.

## How to Cite Manim

We acknowledge the importance of good software to support research, and we note
that research becomes more valuable when it is communicated effectively. To
demonstrate the value of Manim, we ask that you cite Manim in your work.
Currently, the best way to cite Manim is to go to our
[repository page](https://github.com/ManimCommunity/manim) (if you aren't already) and
click the "cite this repository" button on the right sidebar. This will generate
a citation in your preferred format, and will also integrate well with citation managers.

## Code of Conduct

Our full code of conduct, and how we enforce it, can be read on [our website](https://docs.manim.community/en/stable/conduct.html).

## License

The software is double-licensed under the MIT license, with copyright by 3blue1brown LLC (see LICENSE), and copyright by Manim Community Developers (see LICENSE.community).

</details>
