# Phase 6 · Producing music lessons

The [octave lesson](example_scenes/phase_six.py) demonstrates one scene in landscape, portrait and transparent formats. It draws two waveforms from generated samples, links their pitches to the fretboard and adds an animated caption for each sound. The default example needs no speech recording.

## Render the example

From the repository root, render both 1080p60 orientations, or use Manim directly to preview the landscape scene.

```sh
python -m example_scenes.phase_six
python -m manim -ql example_scenes/phase_six.py OctaveLesson
```

For a vertical overlay, run the following in Python. Preview the MOV over a background in your editor. The same call with `transparent=False` renders a viewable MP4. Manim writes the SRT file alongside the video.

```python
from example_scenes.phase_six import render_lesson

render_lesson(
    portrait=True,
    transparent=True,
    short_edge=1080,
    fps=60,
    show_host=False,
    show_subtitles=False,
    export_subtitles=True,
    layout_config={"top": 0.75, "bottom": 1.7},
    board_config={"uniform_frets": True},
    scan_config={"radius": 0.09},
    output_file="OctaveOverlay",
)
```

For any other scene, use `with tempconfig(lesson_config(portrait=True)):` around the creation and rendering of the scene. The preset sets both the pixel dimensions and the logical frame. `short_edge` is an even pixel count, `frame_size` is the short side in Manim units and `fps` is the frame rate. Defaults are 1080, 8 and 60. The context restores the project settings when it exits.

## Add a script to an existing performance

```python
from manim import *


class TwoNotes(MusicScene):
    def construct(self):
        layout = LessonLayout()
        board = Fretboard(first_fret=4, frets=5, wood_opacity=0)
        a, b = board.note(6, 5), board.note(4, 7)
        phrase = MusicTimeline.from_notes([a, b], beats=2, bpm=60)
        tab = phrase.to_tab()
        header = layout.header("Find the octave", host=ClefCreature(height=1))
        layout.arrange(tab, board, stack=True)
        self.play(FadeIn(header), DrawTab(tab), FadeIn(board))

        script = Narration.from_beats(
            phrase,
            [(0, 2, "Start on the fifth fret."), (2, 4, "Move up an octave.")],
            speed=self.animation_speed,
        )
        self.narrate(
            script,
            script.cue(header[0].blink(), 1, duration=0.25),
            music=phrase,
            board=board,
            tab=tab,
            link=MusicLink(tab),
            subtitle_config=layout.subtitles(font_size=32, rise=0.1),
        )
        self.play(FadeOut(header, board), EraseTab(tab))
```

Each beat entry contains a start beat, an **end beat** and the caption. The conversion follows all tempo changes. The script duration includes rests and uncaptained music. Pass `speed=` to `from_beats` when you want to speed up or slow down the entire lesson segment.

`self.narrate(script, *animations, music=phrase, ...)` fits the supplied timeline and animations to the script in one play. It forwards the usual `perform` controls for instruments, backing parts, tuning, tabs, links, metronomes, recorded tracks and audio displays. The script determines playback speed. Recorded files keep their duration. Omit `music` and the performance controls to narrate an ordinary Manim animation.

## Time the lesson to your voice

Record one isolated take with a short pause between phrases, and provide the words in order. With three lines the detector selects the two longest qualifying pauses. It uses energy in both channels. A supplied script is required. The detector cannot transcribe speech or separate a voice from backing music.

```python
voice = Voiceover("take.wav", gain=0, duck=-9)
script = Narration.from_voiceover(
    voice,
    ["Play the low A.", "Now the higher A.", "Hear them together."],
    pause=0.32,
    threshold_db=-32,
    padding=0.12,
    window=0.01,
)
low, high = GuitarNote(6, 5), GuitarNote(4, 7)
music = script.to_timeline([low, high, (low, high)], gate=0.85, velocity=0.7)
self.narrate(script, music=music, instrument=HarmonicTone(volume=0.35))
```

- `pause` sets the minimum silence between phrases in seconds. `threshold_db` sets the cutoff relative to the loudest analysis window. Increase it toward zero if room noise hides the gaps. `window` sets the analysis interval in seconds.
- `padding` adds time at each end of a phrase, stopping halfway across any gap. Supply fewer lines or use exact timings if there are too few pauses. Inspect `script.captions` to check the timing.
- A narration voice begins at beat zero. `gain` changes the recording level in dB. `duck` lowers earlier tracks in the mixer while the recording plays. Use `tracks=` for additional recordings with their own beat offsets.
- `script.to_timeline(...)` takes one entry per caption. Use a MIDI integer, a guitar position, a tuple for simultaneous notes or `None` for silence. `gate` is the audible fraction of each line. Intro, gaps and tail become rests. `bpm` sets the beat units without changing elapsed seconds. For engraved tabs, use beat-authored timing to keep durations on the notation grid.
- `script.cue(animation, index, offset=0, duration=None)` aligns a Manim animation with a zero-based caption. Offset and duration are in seconds. By default the animation ends when that line ends.

For exact timing, use `Narration.from_srt("take.srt", voice=voice)` or create a script directly with `Narration((CaptionCue(0.2, 2.4, "Play the low A."),), duration=3)`. Captions must be in order and cannot overlap. Omit the voice to use captions alone. Each script starts at the current scene time.

## Control the presentation

| Component | Options |
| --- | --- |
| `MusicScene.narrate` | `show_subtitles` animates the text in the video. `export_subtitles` writes Manim subcaptions to a separate SRT. Both default to true and can be changed independently. |
| `AnimatedSubtitles(script, ...)` | Use directly in a play or pass the settings through `subtitle_config`. Set `position`, `max_width`, `max_height`, `wrap`, `font_size`, `color`, `text_config`, `outline_color`, `outline_width`, `fade_in`, `fade_out`, `rise`, `fixed` and `z_index`. Fades use seconds. Fixed captions stay in place during camera moves. |
| `LessonLayout(...)` | Uses the current logical frame or explicit `width` and `height`. Reserve space with `margin`, `top`, `bottom`, `header_height`, `subtitle_height` and `gap`. Distances are in Manim units. |
| `layout.header(title, host=...)` | Pass a string or a prebuilt title. Adjust `font_size`, `color`, `text_config` and `buff`. Animate the returned group or its parts. |
| `layout.arrange(*views)` | Places and scales the original objects, preserving their aspect ratios. Portrait stacks them vertically. Override with `stack`, `weights`, `buff` and `enlarge`. Use `layout.subtitles(...)` for the reserved caption area. |
| `ScanWaveforms(*waves)` | Use equal time windows for the plots. The dots move by sample time across the curves. Adjust `radius`, `color`, `dot_config`, `start`, `end`, `fade_fraction` and ordinary animation arguments. |

The example also exposes `voice`, `pause`, `bpm`, `beats`, `reference_hz`, `volume`, `colors`, `show_host`, `show_scan`, `board_config`, `wave_config`, `scan_config`, `layout_config` and `subtitle_config`. If you change the visible frets, keep frets 5 and 7 in view.

## Direct a lesson with two instruments

[OneNoteChanges](example_scenes/phase_six_direction.py) turns C major into C minor by lowering E to E♭. The clefs ask and answer a question, the guitar markers move to a keyboard, and a close-up shows the half step. Portrait mode keeps a separate row of chord tones in the frame.

```sh
python -m manim -qh example_scenes/phase_six_direction.py OneNoteChanges
python -m example_scenes.phase_six_direction
```

The first command renders the landscape scene. The second runs the portrait preset. To adjust the example from Python, pass the desired options directly to the scene.

```python
from manim import *
from example_scenes.phase_six_direction import OneNoteChanges

with tempconfig(lesson_config(portrait=True, short_edge=720, fps=30)):
    OneNoteChanges(
        bpm=78,
        beats=3,
        show_dialogue=True,
        show_guides=True,
        camera_config={"run_time": 1.8},
        focus_config={"padding": 0.4},
        transition_config={"spread": 0.22, "path_arc": 0.5},
        bubble_config={"font_size": 30},
        subtitle_config={"fade_in": 0.24},
    ).render()
```

You can also pass `layout_config`, `guide_config`, `board_config`, `keyboard_config`, `show_subtitles`, `export_subtitles`, `host_color`, `viewer_color`, `root_color`, `third_color`, `fifth_color`, `guitar` and `piano`. The demonstration uses standard tuning, frets 3–5 and keys C4 through G4. Keep those notes in view when changing the diagrams.

### Give a clef a line

```python
from manim import *


class Question(MusicScene):
    def construct(self):
        host = ClefCreature(height=3, mood="curious").shift(3 * LEFT + DOWN)
        thought = host.think("Which note changes?", dots=3, side=RIGHT)
        self.play(host.appear())
        self.play(thought.appear(), host.scratch_head(scratches=2))
        self.play(thought.dismiss(), host.animate.express("delighted"))
        answer = host.say("E moves down to E♭.", side=RIGHT)
        self.play(answer.appear(), host.nod(cycles=1))
        self.play(host.wave(waves=2))
        self.play(answer.dismiss())
        self.play(host.disappear())
```

- Set `mood` on construction or animate `host.animate.express("focused", intensity=0.8)`. Choose `neutral`, `smile`, `puzzled`, `curious`, `focused`, `surprised` or `delighted`. Intensity runs from 0 to 1. The constructor also takes `color`, `eye_color`, `pupil_color`, `mouth_color` and `highlight_color`.
- `nod` and `shake` move the whole character. Adjust `cycles` and `amount`. `wave` bends the existing lower stroke. Set `waves`, `amplitude` and `reach`, the fraction of time spent lifting and again lowering the tail. Each gesture accepts `run_time` and `rate_func`. Sequence animations that control the same parts. The original `scratch_head` still uses the middle curl.
- `host.say(...)` and `host.think(...)` return ordinary vector groups. Use `SpeechBubble(speaker, content)` or `ThoughtBubble(speaker, content)` for a diagram or other speaker. Text supports explicit line breaks. A supplied vector object becomes part of the bubble and is scaled and positioned in place. Pass a copy to preserve the original.
- `side="auto"` chooses the side facing the center. Override with `LEFT` or `RIGHT`. Place the speaker first. Use `gap`, `rise`, `padding`, `max_width` and `max_height` to fit the body. The pointer or thought trail extends beyond the body. The bubble follows translations by default. Set `follow=False` for independent motion.
- Style the text with `font_size`, `text_color` and `text_config`. Style the outline and background with `stroke_color`, `stroke_width`, `fill_color` and `fill_opacity`. Speech supports `tail_width` and `corner_radius`. Thoughts support `dots` and `dot_radius`. The `appear` and `dismiss` animations accept `scale`, `shift`, `run_time` and ordinary fade arguments.

### Match pitches and move the camera

```python
from manim import *


class FollowC(MusicScene):
    def construct(self):
        layout = LessonLayout()
        shots = LessonCamera(self.camera, layout=layout, run_time=1.5)
        chord = ChordDiagram("C", labels="notes")
        keys = PianoKeyboard("C3", "G4", labels="notes")
        layout.arrange(chord)
        layout.arrange(keys)
        self.play(DrawChord(chord))
        self.play(DiagramTransition(chord, keys, notes="C", path_arc=0.5))
        self.play(shots.focus(keys.key(60), keys.key(67), padding=0.3))
        shots.mark("triad")
        self.play(keys.press(60, 64, 67))
        self.play(shots.close_up(keys.key(64), zoom=2.2))
        self.play(shots.pan_to(keys.key(63)))
        self.play(shots.recall("triad"))
        self.play(shots.wide())
```

`DiagramTransition` uses the note tags read by `MusicLink`. It matches repeated notes one-to-one with minimum total travel. The old view fades out and the new one remains available for highlighting, playing and zooming. Prepare the source and destination as distinct diagrams before constructing the transition. When there are no shared notes, it crossfades the diagrams.

| Option | Effect |
| --- | --- |
| `match="pitch"` | Match sounding MIDI pitches. Use `"pitch_class"` across octaves or `"position"` to require the same string and fret between guitar positions. Named notes always denote pitch classes. |
| `notes` | Limit the moving markers to selected names, MIDI notes, guitar positions, a chord or a scale. By default all shared pitches can travel. Use `carry=False` for a crossfade. |
| `path_arc`, `spread`, `fade_fraction`, `shift` | Control arc angle in radians, stagger as a fraction of duration, the fraction used by each diagram fade and the fade translation. Set `path_arc=0` for straight paths and `spread=0` to start together. |
| `radius`, `color`, `colors`, `z_index` | Size and layer the markers. A pitch-class mapping such as `colors={"C": BLUE, "Eb": GOLD}` overrides individual colors. |
| `show_labels`, `flats`, `text_color`, `text_config` | Control the lettering on the traveling notes. Set `flats=True` to display E♭ for MIDI 63. |
| `run_time`, `rate_func` | Control the transition like an ordinary Manim animation. It also works inside `script.cue` and `phrase.cue`. |

`LessonCamera` operates on the standard 2D frame. Construct it while the camera is in its opening position. `focus` fits multiple targets inside the layout's diagram area. `close_up` uses a fixed magnification relative to the opening shot. `pan_to` preserves the current magnification. Construct each move after positioning the targets. Set `offset` in screen units to shift the subject. Positive x places it farther right. `mark` saves a pose, `recall` returns to it, and `wide` returns to the opening frame. Pass animation options to the constructor or override them on a single move. Use `.fix_in_frame()` on persistent titles. Animated subtitles already stay fixed by default.
