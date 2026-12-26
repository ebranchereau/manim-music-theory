# Phase 9 · Piano and bass notation

[HandsTogether](example_scenes/phase_nine.py) plays a short D minor exercise three times. The lower part plays first in blue, the upper part follows in gold, then the two hands play together. The score remains in place throughout. Both rows of notation, the keys and the sound follow the same tempo map.

```sh
uv run --locked python -m manim -qh example_scenes/phase_nine.py HandsTogether
```

## Write a piano exercise

```python
from manim import *


class TwoHands(MusicScene):
    def construct(self):
        right = MusicTimeline.from_notes([62, 65, 69, 67, 62], beats=[0.5, 0.5, 1, 1, 1], bpm=78)
        left = MusicTimeline.from_notes([50, 45], beats=2)
        music = MusicTimeline.from_voices(right, left)
        score = music.to_grand_staff(key=Key("D", "minor"), staff_gap=4.5)
        keys = PianoKeyboard("G2", "C5", labels="notes", show_black_labels=False)
        VGroup(score, keys).arrange(DOWN, buff=0.55)
        link = MusicLink(score, keys, voice_colors=(GOLD, BLUE))

        self.play(DrawScore(score), FadeIn(keys))
        for take in (music.solo(1), music.solo(0), music):
            self.perform(take, score=score, link=link, instrument="piano")
        self.play(EraseScore(score), FadeOut(keys))
```

Voice 0 is the upper part, voice 1 the lower. Write a complete timeline for each hand, using explicit rests and equal total lengths. Each hand can play chords. The right-hand timeline supplies the tempo map, including changes. `solo(0)` or `solo(1)` returns a new timeline with the other voice muted. All events keep their original start beats, durations and column positions. Call `solo` on the original timeline for each pass.

The score and keyboard also work with `MusicScene.practice` and `MusicScene.narrate`. For practice, pass `PracticeLoop(music.solo(1))` to rehearse just the left hand. Use `instrument=None` to follow a recording without synthesizing notes.

## Engraving and playback arguments

| Argument | Use |
| --- | --- |
| `key`, `show_key`, `key_color`, `key_spacing` | Choose a shared key and style both signatures. Pass a major tonic or a `Key` object. |
| `spacing`, `length`, `bar_padding` | Set line spacing and staff length in scene units. Measure downbeat padding in staff spaces. |
| `clef_scale`, `clef_gap`, `meter_gap` | Scale the clefs around their G and F lines. The default scale is 1. Reserve 0.62 staff spaces after each clef and 0.48 extra spaces between the key signature and the meter. Adjust these on the grand staff to keep the rows aligned. |
| `staff_gap` | Distance between the inner lines of the two staves, in staff spaces. Increase it for ledger lines between the hands. |
| `show_brace`, `brace_config` | Show or hide the left brace. Pass standard Manim `Brace` options such as `buff`, `sharpness` or `color`. |
| `join_barlines`, `join_width`, `join_color` | Connect barlines across the gap. `show_barlines=False` hides the bars on both staves. |
| `voice_colors`, `voice_stems` | Set printed colors or stem directions in upper, lower order. Both staves default to automatic directions. |
| `upper_config`, `lower_config` | Set hand-specific engraving such as `clef`, `clef_color`, `spellings`, `beam_beats`, `stem_length`, `note_color` and `show_rests`. Shared key, width and motion options belong on the grand staff. |
| `window_beats`, `cursor_anchor`, `ease_beats`, `edge_fade` | Scroll both staves, keeping the brace and headers stationary. |
| `bars_per_line`, `line_gap` | Wrap fixed pages at a target number of bars. Choose either fixed pages or a scrolling window. |
| `MusicLink(..., voice_colors=(GOLD, BLUE))` | Color active notes and keys per hand. The printed score retains its original colors when notes end. |
| `self.perform(..., cursor_config=..., show_score_cursor=..., speed=...)` | Customize the shared cursor and playback speed. |

Use `score.upper`, `score.lower`, `score.heads`, `score.brace` and `score.joins` as ordinary Manim groups. On wrapped pages, index the system first, for example `score[1].lower`. For a scrolling system, call `score.seek(beat)` to inspect a position or `self.play(ScrollScore(score, start=music.beats, end=0), run_time=1.2)` to rewind. As in [Phase 8](PHASE_EIGHT.md), seek uses quarter-note beats and `playhead` uses eighth notes.

## Use the bass clef independently

The bass staff places key-signature signs one line below their treble positions, following the clef-specific ranges in the [LilyPond KeySignature reference](https://lilypond.org/doc/v2.26/Documentation/internals/keysignature).

- `BassStaff(columns=4)` offers the same `note` and `notes_for` methods as `TrebleStaff`. For example, `bass.note(53, 0)` writes F3 in column zero.
- `music.to_score(clef="bass", voice=1)` shows only the lower voice and keeps the original playback grid. Omit `voice` to print both voices on one staff.
- For guitar, `music.to_score_tab(score_config={"clef": "bass", "written_octaves": 0})` shows sounding pitches alongside the tab. Single staves retain the original guitar convention of writing one octave higher by default. A grand staff defaults to sounding pitches for both parts.

## Customize the lesson

```python
from example_scenes.phase_nine import HandsTogether
from manim import lesson_config, tempconfig

with tempconfig(lesson_config(portrait=True, fps=60)):
    HandsTogether(
        bpm=66,
        passes=((1, "Follow the bass."), (None, "Now add the melody.")),
        score_config={"window_beats": 4, "cursor_anchor": 0.44},
        keyboard_config={"labels": "C"},
        performance_config={"click": True, "click_volume": 0.18},
    ).render()
```

Supply your own `music`, `key`, `title`, `passes` and keyboard range together. Each pass is a voice number or `None` paired with a caption. Adjust `colors`, `show_host`, `show_clock`, `show_keyboard`, `export_subtitles`, `view_weights`, `view_gap`, `entrance_time`, `draw_time`, `exit_time`, `pause` and `rewind_time` directly. Additional options include `host_config`, `metronome_config`, `layout_config`, `title_config`, `subtitle_config` and `link_config`. Portrait scenes default to four visible beats. Set `score_config={"window_beats": None}` to show the full phrase.

## Add a piano roll

Run `uv run --locked python -m manim -qh example_scenes/phase_nine.py MirrorMotion` to see both thumbs start on C an octave apart. The hands move in opposite directions, using identical finger numbers. The second pass is faster.

```python
from manim import *


class RollingNotes(MusicScene):
    def construct(self):
        right = MusicTimeline.from_notes([60, 62, 64, 65], fingers=[1, 2, 3, 4], bpm=75)
        left = MusicTimeline.from_notes([48, 47, 45, 43], fingers=[1, 2, 3, 4])
        music = MusicTimeline.from_voices(right, left)
        keys = PianoKeyboard("F2", "A4", labels="notes", show_black_labels=False)
        colors = (GOLD, BLUE)
        roll = music.to_piano_roll(
            keys, labels="fingers", window_beats=3, height=1.5, voice_colors=colors
        )
        score = music.to_grand_staff(show_fingers=True, spacing=0.22)
        piano = VGroup(roll, keys)
        VGroup(score, piano).arrange(DOWN, buff=0.3).scale_to_fit_height(7)
        link = MusicLink(score, keys, voice_colors=colors)

        roll.seek(-3)
        self.play(DrawScore(score), FadeIn(piano))
        self.play(roll.follow(start=-3, end=0), run_time=1.2)
        self.perform(music, score=score, roll=roll, link=link, instrument="piano")
        self.play(EraseScore(score), FadeOut(piano))
```

Move, rotate or scale the roll and keys together. To zoom during playback, pass `keys.animate.set_range("G2", "G4")` as a positional animation after `music` in `self.perform`. The roll reads the current key positions on every frame. Without an explicit keyboard link, `perform` lights keys automatically. Set `highlight_roll_keys=False` to skip this automatic highlight.

Use `roll.seek(beat)` to preview a frame or `self.play(roll.follow(start=4, end=0))` to rewind. The clock follows tempo changes. Pass a solo timeline to `roll.follow(music.solo(1))` or `self.perform(music.solo(1), roll=roll, instrument="piano")` to show only the left hand.

| Argument | Use |
| --- | --- |
| `show_fingers`, `finger_side`, `finger_size`, `finger_gap`, `finger_color`, `finger_config` | On a score, place numbers above or below the staff. Size and gap use staff spaces. The default side is above the upper staff and below the lower one. Pass overrides through `upper_config` or `lower_config`. |
| `labels`, `flats`, `label_size`, `label_color`, `label_config` | On the roll, use `"notes"`, `"fingers"` or `None`. Labels travel with each bar and slip behind the keys while the note sustains. Supply piano fingers 1 through 5, starting at the thumb. Unassigned notes have no finger label. |
| `height`, `window_beats`, `note_gap`, `fade_beats` | Set roll height in scene units. Set the lookahead, gap between bars and entry fade in quarter notes. |
| `note_width`, `black_width`, `corner_radius`, `label_size` | Size bars, corners and text relative to a white key. |
| `voice_colors`, `opacity`, `active_opacity` | Set hand colors, upcoming note opacity and sounding note opacity. |
| `show_lanes`, `show_beats`, `subdivisions`, `grid_color`, `grid_width`, `grid_opacity` | Draw key lanes and horizontal pulse lines with optional subdivisions. |
| `show_strike`, `strike_color`, `strike_width` | Style the line where notes meet the keys. |

Both lesson scenes take `show_roll`, `roll_config` and `lead_time` in seconds at normal speed. Use a third value in a pass to multiply the scene speed, for example `passes=((1, "Left hand", 0.75), (None, "Together", 1.0))`. In `MirrorMotion`, `show_fingers=False` hides finger numbers on both views. Override `roll_config={"labels": "notes"}` to show pitches. Use `show_keyboard=False` for the score alone.

## Bring in both hands

- For a partwise MusicXML file, use `MusicTimeline.from_piano_musicxml(path, part=0, staves=(1, 2))`. Each staff can have its own voice number. If either has several voices, select one per staff with e.g. `voices=(1, 5)`. Technical fingering marks carry through. Set `bpm` or `transpose` to override the imported settings.
- For MIDI or another single timeline, use `music = source.split_hands("C4", pad_to_bar=True)`. Notes at or above C4 go to the upper staff. Lower notes go to the bass staff. This splits chords by pitch too. For crossing hands supply a rule such as `source.split_hands(assign=lambda event: int(event.midi < (60 if event.start < 4 else 55)))`. Return 0 for upper or 1 for lower.
- The split preserves note timing. It fills gaps independently for each hand by default. Use `fill_rests=False` for an unpadded roll. The score expects one rhythmic line per staff, allowing simultaneous chord tones of equal duration, one key and one meter. Quantize freely timed MIDI before engraving.
