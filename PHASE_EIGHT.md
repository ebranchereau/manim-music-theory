# Phase 8 · Reading rhythm on the staff and tab

[ReadThePhrase](example_scenes/phase_eight.py) plays a two-bar A minor pentatonic exercise on guitar and then piano. The treble staff, guitar tab, fretboard, piano and metronome share one `MusicTimeline`. The two blue lines track the beat. Brass shows the current sound, including the final sustained A.

```sh
uv run --locked python -m manim -qh example_scenes/phase_eight.py ReadThePhrase
uv run --locked python -m manim -qh example_scenes/phase_eight.py ReadTwoVoices
```

## Write a score from a timeline

```python
from manim import *


class ReadAlong(MusicScene):
    def construct(self):
        music = MusicTimeline.from_notes(
            [GuitarNote(4, 7), GuitarNote(3, 5), GuitarNote(3, 7), GuitarNote(2, 5)],
            beats=(0.5, 0.5, 1, 2),
            bpm=80,
        )
        tab = music.to_tab(length=10, bar_padding=2.25, show_rhythm=False)
        score = music.to_score(tab=tab)
        score.shift(1.6 * UP)
        tab.shift(1.6 * DOWN)

        self.play(DrawScore(score), DrawTab(tab))
        self.perform(music, score=score, tab=tab, instrument="guitar")
        self.play(EraseScore(score), EraseTab(tab))
```

`music.to_score()` and `RhythmStaff(music)` create the same Manim object. Supply integer MIDI pitches for a concert-pitch staff. A `GuitarNote` is written one octave above its sounding pitch, so a guitar and piano can share playback while using different written octaves. Set `written_octaves=0` for concert pitch throughout, or `1` for a guitar part imported as sounding MIDI. The pitch attached to each head remains the sounding note.

Use `score, tab = music.to_score_tab(gap=0.3)` to stack both systems with aligned note positions. The helper reserves space for the clef, signature and meter. Move or scale the two views together with `VGroup(score, tab)`. For an existing tab, use `music.to_score(tab=tab)` and shift the result vertically. Set shared length, `bar_padding` and any extra `header_spaces` on the tab. Both padding values are measured in tab line spacings.

## Two voices on one staff

`ReadTwoVoices` plays a four-bar D major exercise. The white melody and blue bass have their own durations. The following shorter example uses the same technique.

```python
from manim import *


class TwoParts(MusicScene):
    def construct(self):
        melody = MusicTimeline.from_notes(
            [GuitarNote(1, 2), GuitarNote(1, 0), GuitarNote(2, 3), GuitarNote(2, 2)] * 2,
            bpm=80, tempo_changes=((4, 92),),
        )
        bass = MusicTimeline.from_notes([GuitarNote(4, 0), GuitarNote(5, 0)], beats=4)
        music = MusicTimeline.from_voices(melody, bass)
        colors = (WHITE, BLUE_B)
        score, tab = music.to_score_tab(
            key=Key("D"), window_beats=5, gap=0.4,
            score_config={"voice_colors": colors, "key_color": GOLD_B},
            tab_config={"voice_colors": colors, "cursor_anchor": 0.48},
        )
        VGroup(score, tab).center()
        self.play(DrawScore(score), DrawTab(tab))
        self.perform(music, score=score, tab=tab, instrument="guitar")
        self.play(EraseScore(score), EraseTab(tab))
```

- `MusicTimeline.from_voices(upper, lower)` takes the tempo map from the upper part. Use the same meter and total duration for both. Alternatively set `voice=0` or `voice=1` on individual `MusicEvent` objects. Use explicit rests to fill gaps in each part. A sustained note has one attack even when the other voice changes.
- `voice_colors` accepts one color per part in both views. The default `voice_stems=("up", "down")` separates the parts. Choose `"auto"` per voice to follow pitch instead. Set `rest_offset` and `voice_separation` in staff spaces to adjust rest height and the horizontal separation of neighboring heads. Animate either part through `score.voices[0]` and `score.voices[1]`.
- Guitar tab shows both parts. Overlapping notes must use different strings. For the optional rhythm under the tab, set `show_rhythm=True` and choose `rhythm_voice=0` or `1`. Playback follows both parts regardless of this setting.

## Choose a key

Pass `key="Eb"` for a major tonic or `key=Key("G", "minor")` for a minor key. Up to seven sharps or flats are supported. The signature sets the spelling of diatonic pitches and the accidental state at the start of each bar. Both voices share that state for each written octave. Explicit `spellings` take priority. A key changes notation only and leaves the sounding notes untouched.

Use `key_color`, `key_spacing` and `show_key` to style or hide the signature. Hiding it keeps its spelling rules. Omit `key` to print accidentals without a signature.

## Scroll or wrap

- `music.to_score(window_beats=6)` scrolls a standalone score. For a pair, use `music.to_score_tab(window_beats=6)`. Pass `cursor_anchor` (fraction of the movable width), `ease_beats` (quarter notes) and `edge_fade` (line spacings) directly for a standalone score or inside `tab_config` for a pair. The staff inherits the tab motion. Set a separate `edge_fade` in `score_config` if desired.
- `perform` advances the window even with hidden cursors. Use `score.seek(4)` and `tab.seek(4)` to inspect beat four. For silent rewind use `self.play(ScrollScore(score, start=music.beats, end=0), ScrollTab(tab, start=music.beats, end=0), run_time=1.5)`. The manual animations accept standard Manim timing arguments.
- For a fixed page, replace `window_beats` with `bars_per_line=2, line_gap=0.65`. The return values are indexable `ScoreRows` groups. Use the same draw, playback and erase calls. The cursor moves to each row while audio and highlights continue on one timeline. Breaks avoid sustained notes and rests, so a long tie may extend a row beyond the target bar count. Use `score[1].heads` for the second row or `score.heads` for the whole page.

## Engraving options

| Argument | Effect |
| --- | --- |
| `spacing`, `length`, `bar_padding` | Distance between staff lines, overall length and room before downbeats. Standalone defaults are 0.25, 12 and 2.25. An aligned staff defaults to 90% of the tab's line spacing. |
| `flats`, `spellings` | Prefer flat names or specify individual spellings by sounding MIDI pitch, such as `{63: "Eb"}`. Accidentals carry through a bar and reset at the next bar. |
| `beam_beats` | Size of a beam group in quarter-note beats. The default is 1, or 1.5 in compound eighth-note meters. |
| `stem_direction`, `stem_length`, `stem_width` | Use `"auto"`, `"up"` or `"down"`. Stem length is in line spacings and width uses Manim stroke units. |
| `beam_height`, `tie_height` | Beam thickness and tie curvature in line spacings. |
| `ink`, `line_color`, `line_width`, `clef_color`, `note_color`, `accidental_color` | Control the staff and its symbols separately. |
| `show_clef`, `show_meter`, `show_rests`, `show_ties`, `show_barlines` | Toggle individual notation layers. |

You can animate `score.heads`, `score.stems`, `score.beams`, `score.flags`, `score.accidentals`, `score.dots`, `score.rests`, `score.ties`, `score.ledgers` and `score.triplets` as ordinary groups. `score.symbols[i]` contains the marks belonging to one engraved column. A note tied across a bar has two heads but only one attack.

## Playback and practice

- Pass `score=score` to `self.perform`, `self.practice`, `self.review_take` or `self.narrate` with music. Add `board`, `tab`, `metronome` and `link=MusicLink(keys)` as usual. The original `TrebleStaff.note()` API remains available for individually placed notes.
- `score_color` controls the active head. Set it to `None` to disable automatic highlighting. If a custom `MusicLink` already contains the score, that link controls the highlight.
- `show_cursor` and `cursor_config` apply to both lines. Override one with `show_score_cursor=False` or `score_cursor_config={"color": TEAL, "stroke_width": 2}`. For manual animation `score.playhead(t)` and `score.get_cursor(t)` use eighth-note units like the tab. Timeline events and cues use quarter-note beats.
- Phase 7's `hidden_beats` suppresses active note highlights. Printed notes remain visible. For a listening quiz, introduce the staff on the answer pass.

## Customize the demonstration

Run from the repository root in Python. Use `lesson_config(transparent=True)` to export a MOV with alpha.

```python
from example_scenes.phase_eight import ReadThePhrase
from manim import lesson_config, tempconfig

with tempconfig(lesson_config(portrait=True, fps=60)):
    ReadThePhrase(
        bpm=66,
        passes=(("guitar", "Hold the final A for two beats."),),
        keys_config={"key_aspect": 0.24},
        board_config={"fret_aspect": 1.9},
        score_config={"beam_beats": 2},
        performance_config={"click": True, "click_volume": 0.15},
    ).render()
```

The example accepts a custom guitar `music` timeline, `title`, `passes`, `show_host`, `show_clock`, `show_guitar`, `show_piano`, `export_subtitles`, `accent`, `trace`, `staff_gap`, `instrument_gap` and `pause`. Use `title_config`, `host_config`, `metronome_config`, `tab_config`, `layout_config` and `subtitle_config` for individual components. Keep the exercise within the selected fret and key ranges.

For the second demonstration, pass `ReadTwoVoices(window_beats=5, bpm=68)` to change the reading speed and visible range. The fixed-page preview uses `ReadTwoVoices(bars_per_line=2, show_guitar=False, show_piano=False, tab_config={"length": 26, "show_measure_numbers": True}, line_gap=0.4)`. Both examples also accept `view_weights`, `view_gap`, `line_gap` and `rewind_time` for layout and repeated passes. When supplying your own `music`, set the title, captions, key and instrument ranges to match it.

## Current limits

Engraving supports one treble staff with one or two voices, a fixed meter and one key per phrase. Each voice needs complete bars with contiguous notes and explicit rests. Chord tones within a voice share an onset and duration. Whole through sixteenth values, dotted halves, quarters and eighths, complete eighth-note triplets and ties across bars are supported. Choose a scrolling window or fixed rows for each layout.
