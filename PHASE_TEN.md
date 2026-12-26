# Phase 10 · Seeing rhythm

The [ThreeAgainstTwo lesson](example_scenes/phase_ten.py) plays each part alone, then combines them at two speeds. Count six equal steps. Tap the upper part on **1, 3 and 5** and the lower part on **1 and 4**. At the start of the next cycle, both parts land on 1 again.

```sh
uv run --locked python -m manim -qh example_scenes/phase_ten.py ThreeAgainstTwo
uv run --locked python -m manim -qh example_scenes/phase_ten.py FourAgainstThree FiveAgainstFour SevenAgainstFive ThreeThreeTwo
```

| Scene | What to follow |
| --- | --- |
| `FourAgainstThree` | A square and triangle share 12 steps. The keyboard shows the two parts at two speeds. |
| `FiveAgainstFour` | The B string plays five E notes against four low A notes on the sixth string. Both are at fret 5. Try adding the five when the upper part drops out. |
| `SevenAgainstFive` | Each part has its own numbered dots. Listen to the pairs that almost coincide. |
| `ThreeThreeTwo` | In a separate grouping exercise, tap on steps 1, 4 and 7 over four quarter notes. The intervals between taps are unequal. |

## Put both views on the same clock

```python
from manim import *


class CountTogether(MusicScene):
    def construct(self):
        music = MusicTimeline.polyrhythm(3, 2, bpm=60, notes=(67, 48))
        wheel = music.to_rhythm_wheel(radius=1.8)
        grid = music.to_rhythm_grid(length=5.5)
        views = VGroup(wheel, grid).arrange(RIGHT, buff=1.2)
        self.play(FadeIn(views))
        for take in (music.solo(0), music.solo(1), music):
            self.perform(take, rhythm_views=(wheel, grid), instrument="piano")
        self.play(FadeOut(views))
```

Both views accept any `MusicTimeline`. One turn or one trip across the grid covers the whole phrase. Each dot marks an attack. Notes struck together within one voice share a dot. A delayed guitar strum keeps its individual string attacks. Rests take time without adding dots. Solo and hidden practice notes keep the reference pattern visible and suppress the corresponding flashes.

Pass `instrument=("piano", "bass")` for different sounds on voices 0 and 1. Each entry can be a built-in instrument or a `HarmonicTone`. The pair works with `perform`, `narrate`, `practice`, `InstrumentTrack` and `render_audio`. A single instrument still plays both parts. Set `instrument=None` to omit the generated lead.

Use the same `rhythm_views=(wheel, grid)` argument with `self.practice` and `self.narrate`. Add a [piano roll or score](PHASE_NINE.md) through `roll=` or `score=`, or use `link=MusicLink(keys, voice_colors=wheel.voice_colors)` for a two-part keyboard. The default 3 against 2 pattern fits the grand staff in 3/4. The diagrams also handle timings outside the durations supported by the score engraver.

## Change the music

| Argument to `MusicTimeline.polyrhythm` | Effect |
| --- | --- |
| `upper`, `lower` | Choose two positive pulse counts. Each part spans the same bar. Voice 0 uses the outer ring and upper row. Voice 1 uses the inner ring and lower row. |
| `notes`, `velocities` | Give one MIDI pitch or `GuitarNote` per voice, then two levels from 0 to 1. |
| `gate` | Set the sounding fraction of each interval. The default 1 holds the note until the next attack. A shorter gate fills the remaining time with a rest. |
| `beats_per_bar`, `beat_unit` | Choose a meter, defaulting to 3/4. For 6/8 use 6 and 8. |
| `bpm`, `tempo_changes` | Set the quarter-note tempo and optional pairs of beat and new tempo. |

## Customize the diagrams

Use either `RhythmWheel(music, ...)` or `music.to_rhythm_wheel(...)`. The same convention applies to `RhythmGrid`. Both are Manim `VGroup` objects. Move, scale and rotate them before playback. The groups `lanes`, `ticks`, `labels`, `dots`, `flashes` and `cursor` are accessible for individual animations.

| Options | Effect |
| --- | --- |
| `steps`, `labels` | Set the number of equal divisions. Supply `False` to hide labels or a sequence such as `("1", "&", "2", "&", "3", "&")`. When omitted, the view looks for a common subdivision up to 48 steps and falls back to the meter numerator for irregular timing. Dot positions always use actual attacks. |
| `voice_colors`, `dot_radius`, `flash_color`, `flash_scale`, `flash_width`, `decay` | Style each voice and its pulse. Decay is measured in quarter notes. |
| `show_cursor`, `cursor_color`, `cursor_width` | Style the moving pointer or playhead. |
| `line_color`, `line_width`, `show_ticks`, `tick_width`, `tick_length` | Style rings, rows and subdivision marks. Tick length is relative to the outer radius on the wheel and in scene units on the grid. |
| `label_color`, `font_size`, `text_config` | Set count typography and extra Manim `Text` arguments. |
| Wheel only · `radius`, `inner_ratio`, `rotation`, `clockwise`, `label_radius` | Set geometry and direction. Rotation is in radians from the top. Label radius is a multiple of the outer radius. |
| Wheel only · `connect`, `connection_width`, `polygon_opacity` | Connect attacks within each voice. Two pulses form a line and three form a triangle. |
| Grid only · `length`, `row_gap`, `label_gap`, `cursor_padding` | Set width and spacing in scene units. |
| `number_hits`, `number_size`, `number_color`, `number_config` | Count hits separately inside each voice's dots. Size is relative to dot radius. Hide the subdivision numbers with `labels=False`, or use `None` for individual entries in a label sequence. |
| Grid only · `bounce_height`, `ball_radius`, `ball_color` | Set a positive height in scene units to bounce a marker between successive attacks. Leave enough room with `row_gap` and `label_gap`. The default height of 0 keeps the grid flat. |
| Grid only · `show_arcs`, `arc_width`, `arc_opacity` | Style or hide the paths while the markers keep moving. Each path uses a parabola in beat time. The final hop reaches the right boundary only for a part that starts with a hit. |

Preview a frame with `wheel.seek(1.5)`, inspect a solo with `wheel.seek(0, timeline=music.solo(1))` or clear highlights with `wheel.seek(None)`. Animate a silent rewind with `self.play(wheel.follow(start=music.beats, end=0))`. The two endpoints are quarter-note beats. Use `perform` for synchronized sound.

## Render a different ratio

```python
from example_scenes.phase_ten import ThreeAgainstTwo
from manim import lesson_config, tempconfig

with tempconfig(lesson_config(portrait=True, fps=60)):
    ThreeAgainstTwo(
        upper=4, lower=3, bpm=64,
        music_config={"beats_per_bar": 4, "gate": 0.6},
        wheel_config={"inner_ratio": 0.58, "font_size": 22},
        grid_config={"dot_radius": 0.085},
        keyboard_config={"labels": "C"},
        performance_config={"instrument": "guitar"},
        passes=((0, "Count four.", 0.9), (1, "Now three.", 0.9),
                (None, "Play both together.", 1)),
    ).render()
```

Each pass takes a solo voice or `None`, a caption and a speed multiplier. The scene uses `colors` across the diagrams, keyboard and solo captions. Customize `title`, `show_host`, `blink_passes` (zero-based), `show_keyboard`, `show_subtitles`, `export_subtitles`, `intro_time`, `draw_time`, `exit_time`, `view_weights`, `view_gap` and `keyboard_gap`. Additional dictionaries include `host_config`, `title_config`, `link_config`, `subtitle_config` and `layout_config`. When changing pitches, choose a keyboard range that includes both.

Use `PolyrhythmLesson(music=music, steps=8, title="Eight steps")` with an existing timeline. To add a fretboard, supply `GuitarNote` positions and set `show_fretboard=True`. Choose `board_config` and `marker_config` for the neck and its note markers. You can show the keyboard and fretboard together. The named lessons accept the same arguments. For example, `FiveAgainstFour(grid_config={"show_arcs": False}, instrument=("guitar", "piano"))` keeps the preset's bouncing markers.

## Write a pattern and add swing

Each `RhythmPattern` fills one bar. Use `X` for an accented hit, `x` for a normal hit and `.` for a silent step. Group lengths count steps from one hit to the next. The Euclidean constructor spreads a chosen number of hits as evenly as possible. These three expressions produce the same eight steps.

```python
from manim import *

pattern = RhythmPattern("X..x..x.")
assert pattern == RhythmPattern.from_groups(3, 3, 2)
assert pattern == RhythmPattern.euclidean(3, 8)

high = pattern.to_timeline(GuitarNote(2, 5), bpm=80, velocity=0.7, accent=1)
low = RhythmPattern("X.x.x.x.").to_timeline(GuitarNote(6, 5))
music = MusicTimeline.from_voices(high, low)
swung = music.swing(ratio=2 / 3, subdivision=0.5)
grid = swung.to_rhythm_grid(steps=12, row_gap=1, bounce_height=0.4, label_gap=0.8)
```

- `pattern.rotate(1)` shifts every hit and accent one step later, wrapping at the end. Use a negative integer to shift earlier. The original pattern stays unchanged.
- `to_timeline` takes `note`, `bars`, `velocity`, `accent`, `gate`, `bpm`, `beats_per_bar`, `beat_unit` and `tempo_changes`. Gate is the sounding fraction of a single step. The upper part supplies the tempo map when combining voices.
- `music.swing()` gives two thirds of each quarter note to the first eighth and one third to the second. Use `ratio=0.5` for straight time or `subdivision=0.25` for pairs of sixteenths. The operation preserves the tempo map, bar boundaries for whole pairs and the duration of a trailing incomplete pair. Rebuild the views from the new timeline so dots follow the shifted attacks.
- For conventional engraving, keep the straight timeline if your chosen swing or gate produces unsupported note durations. Use the swung timeline for sound, motion and practice.
