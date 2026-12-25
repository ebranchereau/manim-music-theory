# Phase 3 · Guitar and harmony

Render [the six lessons](example_scenes/phase_three.py) or [the synchronized triads example](example_scenes/linked_triads.py) from the project root.

```sh
uv run --locked python -m manim -qh example_scenes/phase_three.py PhaseThree
uv run --locked python -m manim -qh example_scenes/linked_triads.py LinkedTriads
```

All examples use `from manim import *`. The diagrams are vector mobjects, so place and style them with ordinary Manim methods. Place the board before creating animations or annotations for it. Use `self.play` for visuals alone and `self.perform` in a `MusicScene` for synchronized sound. Use the usual `-t --format mov` for transparent renders.

To render only particular lessons, subclass the example and choose any combination of `open_shapes`, `caged`, `voice_leading`, `modes`, `geometry` and `lattice`.

```python
from example_scenes.phase_three import PhaseThree

class GuitarOnly(PhaseThree):
    chapters = ("open_shapes", "caged", "voice_leading")
```

## Try a progression

```python
from manim import *


class CommonTones(MusicScene):
    def construct(self):
        board = Fretboard(first_fret=2, frets=7, length=11,
                          numbers_below=True, wood_opacity=0).shift(1.75 * DOWN)
        keys = PianoKeyboard("G3", "C5", labels="C", key_height=1.5).shift(0.7 * UP)
        row = ChordProgression(
            ["C", "Am", "F", "G"], key="C", beats=[2, 2, 2, 2],
            bpm=80, roman_numerals=True, spacing=2.6,
        ).shift(2.7 * UP)
        voices = VoiceLeading(
            board, row, strings=(1, 2, 3), minimize_movement=True,
            colors=(GOLD_B, BLUE_B, TEAL_B), transition=0.3,
            trails=True, show_distances=True,
        )
        self.play(FadeIn(board, keys, row))
        self.play(FadeIn(voices.mobject))
        self.perform(voices, row.follow(), link=MusicLink(keys),
                     instrument="piano", speed=1)
        self.wait()
        self.play(FadeOut(board, keys, row, voices.mobject))
```

- `ChordProgression` accepts chord symbols or `Chord` objects. Choose the key with a major tonic such as `"C"` or a `Key("A", "minor")`. Automatic Roman numerals cover diatonic triads and sevenths. A dash marks a chord outside that model. Supply `numerals` for your own harmonic analysis.
- `functions`, `numerals`, `tension` and a list of `beats` each take one value per chord before repeats. Tension is a user-drawn curve from 0 to 1. Set `show_beats`, `arrows`, `repeats`, `tempo_changes`, `octave`, `font_size`, `text_config`, `color`, `analysis_color` or `arrow_color`. Use `row.diagrams(height=1.8, labels="notes")` for aligned charts. Change or substitute a chord by building a new row and using `ReplacementTransform(old, new)`.
- `self.perform(row)` plays its literal chord voicings and follows the symbols. `self.perform(voices, row.follow())` plays the actual fretted pitches instead. Use `voices.timeline.to_tab()` for durations supported by the current 4/4 tab engraver. The timeline also accepts the existing metronome, tempo changes, MIDI-compatible pitch data and recorded tracks.
- Voice leading assigns one pitch to each selected string. Use the same chord size throughout a passage. The default minimizes total absolute fret travel over the whole passage within `first_fret`, `last_fret`, `inversions` and `max_stretch`. With `minimize_movement=False` each chord uses its lowest eligible shape. Fretted positions start at 1 for voice leading. Inspect `voices.voicings` and `voices.movements` for positions and signed semitone changes.
- `transition` is the fraction of a chord spent moving into the next shape. Set `labels="degrees"`, `text_color`, `trail_width`, `distance_config` and `distance_offset` to change the display. Use `self.perform(voices, StagedZoomFretboard(board, 1, 14), row.follow())` for a simultaneous zoom.

## Chord charts and CAGED

```python
am = ChordDiagram("Am", labels="fingers", finger_colors={1: GOLD_B})
c = ChordDiagram("C", labels="notes")
self.play(DrawChord(am))
self.play(ChangeChord(am, c), run_time=1.5)
self.perform(c, link=MusicLink(c))
```

- `ChordDiagram` supports common open shapes and their movable equivalents. Use `shape="E"` for an E-form major chord. Use `positions` for other voicings. The open C7 grip `x32310` omits the fifth. The chord title describes the **sounding** harmony.
- Chart `positions`, `fingers` and `tuning` run from low E to high E. Use `None` or `"x"` for muted strings, 0 for an open string, and a tuple of integers for double-digit frets. Fret numbers are relative to `capo`. For example, `ChordDiagram("D", shape="C", capo=2)` sounds D major. Use `barres=[(1, 6, 1)]` for fret 1 across strings 6 through 1.
- Alternate tunings need explicit positions. Try `ChordDiagram("D", tuning=(38,45,50,55,59,64), positions="000232")`. The chart links by sounding MIDI. The horizontal fretboard, CAGED and automatic guitar voicings use standard six-string tuning.
- Customize `left_handed`, `first_fret`, `frets`, `spacing`, `fret_height`, `dot_radius`, `stroke_width`, `barre_width`, `nut_width`, `grid_color`, `color`, `root_color`, `text_color`, `ink`, `text_config` and `title`. Pick `labels="fingers"`, `"notes"`, `"degrees"` or `None`. Independently toggle `show_title`, `show_capo`, `show_fret`, `show_open`, `show_muted` and `show_strings`.
- Use `chart.by_string[3]` for an individual string, `chart.sounding` for its pitches and `chart.fret_markers(board)` to project the fingering. `self.play(chart.to_fretboard(board))` replaces a standard-tuning chart with those markers. The board must contain the selected frets.
- `ChangeChord` aligns the grids and matches by string. Pass `align_grid=False` to respect a separately positioned target.

```python
board = Fretboard(15, length=12, uniform_frets=True, numbers_below=True)
shapes = CAGED(board, "C", shapes=("C", "A", "G"), labels="degrees",
               colors=(BLUE_B, TEAL_B, PURPLE_B),
               outline_config={"padding": 0.18, "fill_opacity": 0.06})
self.play(FadeIn(board), FadeIn(shapes))
self.play(board.animate.set_fret_range(1, 10))
```

The five major forms use their lowest nonnegative offsets. Set `octave_shift=1` for the next octave. Shared positions are drawn once using the first selected shape's color. Change `show_roots`, `root_color`, `text_color`, `show_outlines`, `show_markers` or `follow`. Use `shapes.positions["A"]` for the actual fingering. Add a scale underneath with `board.set_pattern(...)` or isolate a single shape for an arpeggio.

## Keys, scales and comparisons

- `PianoKeyboard("C3", "C6", labels="octaves")` accepts inclusive white end keys. Use MIDI or scientific pitch names. `keyboard.key(60)`, `keyboard.key("C4")` and `keyboard.key(GuitarNote(3,5))` identify the same key. Set `labels` to `None`, `"notes"`, `"octaves"`, `"C"` or a MIDI-to-label dictionary.
- Set `length`, `key_height`, `black_width`, `black_height`, `stroke_width`, `white_color`, `black_color`, `line_color`, `label_color`, `black_label_color`, `label_size`, `flats`, `text_config`, `show_black_labels` and `press_color`. Try `self.play(keyboard.press("C4", "E4", "G4", sustain=0.6))` and `self.play(keyboard.animate.set_range("C4","C5"))`. Sustain sets the visual hold fraction. Audio length comes from the timeline.
- Use `MusicLink(keyboard, wheel, score, board)` with `perform` to follow the same notes. `link.show_chord("Dm7")` and `link.transpose(Chord("C"), 2)` animate temporary highlights. Transposition preserves the underlying diagrams.
- `Scale.from_degrees("D", ("1","b3","4","5","b7"), name="five")` makes a local formula. `Scale("A","minor").three_per_string(GuitarNote(6,5))` gives 18 positions. Pass `strings=3` for just three strings.
- With `board.set_pattern(Scale("A","minor"))`, play `TransformScale(board, Scale("A","dorian"), max_shift=1)`. Common markers stay put, nearby differences slide on the same string, and unmatched notes fade. Set `max_shift=0` for fades only.
- `MusicComparison(first, second)` compares chords or scales by pitch. Use `align="interval"` to line up tonics, `highlight="common"` or `"differences"`, `labels="degrees"`, `connect=False`, custom `titles`, `colors`, `neutral`, `title_color`, `spacing`, `row_gap` and `font_size`. For tunings, fingerings or two melodic lines, use `MusicComparison.sequences(first, second, match="pitch")` with MIDI or guitar positions. The two rows can follow different timelines through independent links.

## Harmonic geometry

- `CircleOfFifths(key="C", start="G", relative_minors=True, key_signatures=True, roman_numerals=True)` sets the analysis key and top label separately. Add `diatonic_chords` or `modes` as needed. Set `minor_color`, `signature_color`, `analysis_color` and `text_config`. Use `wheel.rotate_to("D")` to turn the diagram, `wheel.progression_path(["Dm","G7","C"])` for a separate arrow layer, or `wheel.unroll(start="F")` to replace it with a row of fifths.
- `ChromaticCircle(start="A", clockwise=False, flats=True)` has one semitone per step. Draw `circle.polygon(Chord("C","augmented"))` and rotate by `4 * circle.step` about `circle.rim.get_center()`. Change `radius`, `rotation`, `show_ticks`, `label_radius`, `dot_radius`, `labels` and the stroke, fill and label styles. In a `ThreeDScene`, use `ReplacementTransform(circle, circle.helix(start=57, octaves=2, rise=2.2))` before tilting the camera.
- `Tonnetz(rows=7, columns=11, center="C")` places fifths horizontally and major thirds diagonally. Add `face = lattice.triangle("C")` and play `lattice.transition_to(face, "Am")` to pivot around shared pitches. Faces represent major or minor triads. Set `spacing`, `flats`, `labels`, `font_size`, `dot_radius`, `dot_color`, `line_color`, `label_color`, `stroke_width` and `triangle_config`. Increase the lattice dimensions if a face lies beyond its edges.
