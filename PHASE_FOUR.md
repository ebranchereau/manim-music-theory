# Guitar performance and score import

Render the [five-bar A minor pentatonic lesson](example_scenes/phase_four.py) with the project's Python environment.

```sh
python -m manim -qh example_scenes/phase_four.py PhaseFour
```

## A two-bar exercise

The first bar ends with a rest. The second begins with three evenly spaced attacks on one beat. The combination of a dotted eighth and a sixteenth takes one beat, too.

```python
from manim import *


class Practice(MusicScene):
    def construct(self):
        scale = Scale("A", "minor_pentatonic", box=1)
        a, c, d, e = scale.box_notes()[:4]
        phrase = MusicTimeline.from_notes(
            [a, c, d, e, None, e, d, c, a],
            beats=[1, 1, 0.75, 0.25, 1, 1/3, 1/3, 1/3, 3],
            bpm=72,
        )
        tab = phrase.to_tab(
            window_beats=5,
            cursor_anchor=0.4,
            picking=["down", "down", "down", "up", None, "down", "up", "down", "down"],
        ).shift(1.7 * UP)
        neck = Fretboard(first_fret=4, frets=6, length=12).set_pattern(scale)
        neck.shift(1.6 * DOWN)
        self.play(DrawTab(tab), FadeIn(neck))
        self.perform(
            phrase, board=neck, tab=tab, link=MusicLink(tab),
            click=True, cursor_config={"color": BLUE, "stroke_width": 3},
        )
        self.play(EraseTab(tab), FadeOut(neck))
```

## Timing and notation

Use one quarter note per beat in `MusicTimeline`. By default a bar has four beats. Use `beats_per_bar` and `beat_unit` to change the meter. Supply a `GuitarNote` for each position or `None` for silence. To play a chord, give the notes distinct strings and identical start times and durations using `MusicEvent`. The tab engraves one rhythmic voice per system. Write gaps as rests and keep independent voices on separate systems.

| Duration in beats | Notation |
| --- | --- |
| 0.25, 0.5, 1, 2, 4 | Sixteenth, eighth, quarter, half, whole |
| 0.75, 1.5, 3 | Dotted eighth, quarter, half |
| Three consecutive values of `1/3` starting on a beat | Eighth-note triplet |

For a tie, enter **one** long event. A two-beat note starting on beat 3 spans the bar line at beat 4. The tab prints both fret numbers and a tie, the sound attacks once and the highlight moves to the continuation. Two separate events at the same fret produce two attacks. Other multiples of a sixteenth are divided into tied values as needed.

`phrase.to_tab()` keeps the original measured layout for simple phrases. New rhythmic values, explicit rests, notes crossing bars or any rhythm-specific option select `RhythmTab`. Use `extended=True` or `RhythmTab(phrase, ...)` to select it explicitly. Both systems work with `DrawTab`, `EraseTab`, `MusicLink` and `MusicScene.perform`.

## Appearance and motion

Pass these arguments to `phrase.to_tab(...)`. A staff space is the distance between adjacent strings.

| Arguments and defaults | Effect |
| --- | --- |
| `window_beats=None` | Fit the whole phrase. Use a smaller positive beat count for a moving window with equal distances per beat. Reduce the count if two-digit frets are crowded. |
| `cursor_anchor=0.36` | Fraction of the usable width where the cursor settles as the notes move. Choose a value between 0 and 1. |
| `ease_beats=0.35`, `edge_fade=0.45` | Ease into and out of scrolling in beats. Fade marks at either edge in staff spaces. Set either value to zero to disable that effect. |
| `length=13`, `spacing=0.29` | Width and string spacing in scene units. Position, scale or rotate the tab as a group. |
| `show_header=True`, `first_measure=1`, `show_measure_numbers=True` | Control the TAB and 4/4 header and the bar numbers. |
| `ink=WHITE`, `rule=WHITE`, `paper=BLACK` | Fret numbers, strings and the masks behind the digits. Match the paper to the scene background. |
| `show_rhythm=True`, `beam_beats=None` | Toggle stems, beams, note dots and triplet numbers. Set groups of 0.5, 1, 1.5, 2 or 4 quarter notes. The default groups three eighths in compound eighth-note meters and one quarter elsewhere. `tab.set_rhythm_visible(False)` preserves the layout. |
| `stem_length=1.8`, `stem_width=1.85`, `beam_height=0.21` | Stem length and beam height in staff spaces. Stem width follows Manim stroke units. |
| `show_rests=True`, `show_ties=True`, `tie_height=0.48` | Toggle rests and ties separately. Set tie curvature in staff spaces. |
| `measure_color`, `rhythm_color`, `rest_color`, `tie_color` | Each defaults to the ink color. |
| `picking=None`, `show_picking=True` | Give one `"down"`, `"up"` or `None` per onset. Count a chord once, use `None` for rests and omit tied continuations. The squared arch indicates down and the V indicates up. |
| `pick_color`, `pick_size=0.84`, `pick_offset=0.98` | Pick marks default to the music palette's blue. Size and height above the top string use staff spaces. |

## Playing and seeking

- `self.perform(phrase, tab=tab, speed=0.75)` automatically scrolls the tab with the timeline's tempo map. Pass `show_cursor=False` to hide the playhead independently. Use `cursor_config` to style its color and stroke width.
- Use `tab.seek(6.5)` for a still. For a silent animated rewind, use `self.play(ScrollTab(tab, start=6.5, end=0, run_time=2))`. A standalone `ScrollTab` follows the tempo map unless you override its timing. During `perform` the scene supplies this animation.
- `tab.playhead(eighth)`, `tab.get_cursor(eighth)` and `RhythmTab.from_notes(..., durations=...)` retain the older `TabSystem` convention of **eighth notes**. For a custom cursor at quarter-note beat `b`, use `tab.seek(b)` and `cursor.move_to(tab.playhead(2 * b))`.

## Picking and fretting

[DropDStudy](example_scenes/phase_four_hands.py) includes the two hand diagrams, finger numbers on the neck and a moving tab. Render with `python -m manim -qh example_scenes/phase_four_hands.py DropDStudy`.

This smaller example uses a chord chart as the source for one downstroke. The chart takes frets, tuning and fingers from string 6 to string 1, so it uses `DROP_D[::-1]`. The board and notes use string 1 first.

```python
from manim import *


class Strum(MusicScene):
    def construct(self):
        chart = ChordDiagram(
            "Dm", positions="000231", fingers="000231", tuning=DROP_D[::-1]
        )
        phrase = chart.to_timeline(
            beats=3, bpm=60, beats_per_bar=6, beat_unit=8,
            direction="down", spread=0.25,
        )
        tab = phrase.to_tab(length=7).shift(1.7 * UP)
        hand = FingeringHand(height=2.65).move_to([-2, -1.55, 0])
        pick = PickingHand(hand_scale=1.5).move_to([2, -1.55, 0])
        pick.at_string(6)
        self.play(DrawTab(tab), FadeIn(hand, pick))
        self.perform(
            phrase, tab=tab, link=MusicLink(tab), hand=hand, picking_hand=pick,
            click=True, accents=(0, 3), click_volume=0.3,
        )
        self.play(EraseTab(tab), FadeOut(hand, pick))
```

### Hands and stroke controls

The picking diagram appears for multi-string strokes by default. In mixed passages pass it straight to `perform` so it can fade in at the first strum. Use `PickingHand(fade_beats=0.22)` to adjust the transition or `strums_only=False` to explicitly include single notes. Both diagrams are vector groups. Position, scale, rotate or fade them like other Manim objects. Use `self.play(hand.follow(phrase), pick.follow(phrase))` for silent animation. During `perform`, pass the diagrams directly.

| Control | Behavior |
| --- | --- |
| `MusicEvent(..., finger=2)` | Thumb is 0. Fingers 1 to 4 are index through little finger. Use `None` on an open string or for an unspecified finger. `MusicTimeline.from_notes(..., fingers=[...])` accepts one entry per event. |
| `phrase.strum(["down", "up", None], spread=0.15)` | Returns a new timeline. Use one direction per onset, including one entry for a whole chord. A single direction applies to all sounding groups. Use `None` for rests and simultaneous attacks. |
| `spread` | Time in quarter notes between the first and last string attacks. Must fit within the chord. Intermediate attacks follow string distance. All notes keep their written end time. |
| `MusicEvent(..., stroke="up", delay=0.05)` | Set a single attack by hand. The sound and highlight start at `event.attack`, while the tab uses `event.start`. Stroke marks alone do not stagger audio. |
| `FingeringHand(...)` | Set `height`, `mirror`, `labels`, `show_labels`, `pad_radius`, `attack` and `release`. Style with `ink`, `fill`, `stroke_width`, `pad_color`, `active_color`, `label_color` and `active_label_color`. Use `hand.set_fingers(1, 3)` for a still. |
| `PickingHand(...)` | Use `spacing`, `length`, `hand_scale`, `mirror`, `treble_on_top`, `strings`, `labels`, `show_labels`, `show_hand`, `ink`, `fill`, `stroke_width`, `pick_color` and `string_color`. Set `show_hand=False` for a moving pick alone. The default view places the bass string at the top so downstrokes travel downward. |
| `travel=0.23`, `lift=0.72`, `overshoot=0.38` | Travel controls the pick motion in quarter notes. Lift and overshoot are measured in string spaces. A timed strum follows its actual attacks. Use `pick.at_string(6)` to position it before playback. |
| `self.perform(..., marker_size=0.83)` | Scale active fretboard dots relative to string spacing. For open strings a slightly smaller dot leaves more room for nearby labels. |

### Alternate tunings and meter

- Use `Fretboard(tuning=DROP_D)`, `DADGAD`, `STANDARD_TUNING` or six sounding MIDI pitches in string order 1 through 6. Use `board.note(6, 0)` for the low open string. For a guitar timeline, `Fretboard(tuning=phrase.tuning)` matches the source.
- Scale boxes, chord voicings and complete note maps accept `tuning=`. A box keeps its sequence of pitches across strings. Some tunings require moving a box up an octave with `octave_shift=1` to avoid negative frets.
- `beats_per_bar=6, beat_unit=8` gives 6/8. The clock always counts quarters, so `phrase.bar_beats` is 3 and `phrase.pulse_beats` is 0.5. Denominators 2, 4, 8 and 16 are supported. Each timeline has one time signature.
- `Metronome(6, radius=0.075, spacing=0.21)` shows one light per eighth in 6/8. Set `inactive_color` and `active_color` independently. `click=True, accents=(0, 3)` accents pulses one and four. Indices start at zero.

### Additional instruments

Add a bass, piano, synth or guitar part to either `self.perform` or `render_audio`. Each part follows the lead tempo map and playback speed. Its start offset and duration must fit within the lead phrase. Existing `tracks=` still accepts recordings and voiceover.

```python
bass = MusicTimeline.from_notes([38, 45], beats=1.5)
part = InstrumentTrack(bass, instrument="bass", beat=0, volume=0.45)
self.perform(phrase, instrument="guitar", parts=[part], speed=0.85)
```

## Bring in a score

Install the optional readers with `uv sync --locked --extra scores --extra midi`. Include the extras on subsequent `uv run` commands when using these readers.

```python
guitar = MusicTimeline.from_guitar_pro("exercise.gp5", track=0, voice=0)
score = MusicTimeline.from_musicxml("exercise.mxl", part=0, staff=1, voice=1)
```

- **Guitar Pro** reads six-string GP3, GP4 and GP5 files. Track and voice indices start at zero. The reader uses track tuning, capo, fret positions, finger numbers, velocities, tempo changes and available stroke directions. GPX, modern GP archives, percussion and dead notes are outside this reader.
- **MusicXML** accepts partwise XML and compressed MXL. Choose a part by ID or zero-based index. Staff and voice default to 1. Explicit string and fret markings take precedence. Other pitched notes produce sounding MIDI using the score's transposition or a semitone override via `transpose=`. Use `score.with_fingering(positions)` to assign matching guitar positions before displaying MIDI notes on a neck.
- Both readers take `bpm=` to replace the entire tempo map, `tuning=` for six effective open pitches and `spread=` to stagger marked strokes. They read measures in written order, join matching ties and preserve rests. Repeats, ornament playback, bends and meter changes are outside the import scope. For multiple voices, read each separately and mix the additional parts with `InstrumentTrack`. Tab still requires complete bars and the supported rhythmic values.
