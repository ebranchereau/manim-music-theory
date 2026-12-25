# Phase 5 · Harmonics, pitch and tuning

Render [OneString](example_scenes/phase_five.py) with the project's Python environment.

```sh
python -m manim -qh example_scenes/phase_five.py OneString
```

The example isolates 110, 220 and 330 Hz, plays them together, then shows the octave harmonic on a guitar. Change the scene attributes `note`, `weights`, `colors`, `bpm`, `beats`, `slowdown`, `show_nodes`, `guide_opacity`, `volume` and `show_guitar`. Use a tuple of three weights for the three-mode comparison.

## Connect a string and both plots

```python
from manim import *


class Octave(MusicScene):
    def construct(self):
        note = GuitarNote(5, 0)
        phrase = MusicTimeline.from_notes([note], beats=4, bpm=72)
        tone = HarmonicTone.harmonic(2, attack=0.08, release=0.15)
        string = VibratingString(
            tone, length=11, amplitude=0.9, slowdown=120, guide_opacity=0.3
        ).shift(1.7 * UP)
        wave = AudioWaveform(window=2 / pitch_frequency(note), gain=1.6)
        spectrum = FrequencySpectrum(max_hz=440, ticks=(110, 220, 330), gain=1.6)
        VGroup(wave, spectrum).arrange(RIGHT, buff=0.7).shift(1.5 * DOWN)
        self.play(FadeIn(string, wave, spectrum))
        self.perform(phrase, instrument=tone, string=string, analyzers=(wave, spectrum))
        self.play(FadeOut(string, wave, spectrum))
```

Use the same tone for the string and the instrument to align the visible modes with the sound. All three displays are Manim vector groups. Position, rotate and scale them before playback. Pass existing `tab`, `board`, `link` and `metronome` arguments to the same call as needed.

## Choose a sound

- `pitch_frequency(note, reference_hz=440)` accepts sounding MIDI or a `GuitarNote` in any supported tuning. The reference is A4.
- `HarmonicTone.harmonic(3)` isolates the third multiple of the fundamental. `HarmonicTone((1, 0.6, 0.3))` mixes three multiples. Signed weights set relative amplitudes. Zero skips a partial. Frequencies at or above half the sample rate are omitted.
- Set `reference_hz`, `volume`, `attack` and `release` in the tone constructor. Attack and release are in seconds. `decay` is the exponential decay rate per second. The same tone works with `render_audio` and `InstrumentTrack`.
- `speed` changes the performance duration while preserving pitch. `slowdown` affects only the visible string oscillation. The string models an ideal fixed-end string. It accepts a single non-overlapping voice with rests. Chords and backing parts can still be displayed by the audio plots.

## Adjust the displays

| Object | Settings |
| --- | --- |
| All three | `length`, `amplitude`, `resolution`, `color`, `stroke_width`, `show_axis`, `axis_color`, `axis_width` |
| `VibratingString` | `slowdown`, `guide_opacity`, `show_nodes`, `show_ends`, `node_radius`, `node_color`, `end_color`. Use `set_phase(cycles, strength=1)` for a still. Cycles count periods of the fundamental. `self.play(string.follow(phrase))` animates silently. |
| `AudioWaveform` | `window` in seconds, `gain`, `trigger=True` to align the waveform at a rising zero crossing. Turn the trigger off for a scrolling history. |
| `FrequencySpectrum` | `window` in seconds, `gain`, `min_hz`, `max_hz`, `decibels`, `floor_db`, `ticks` in Hz, `show_labels`, `label_color`, `label_size`, `show_guides`, `guide_color`, `fill_opacity`. Read `peak_hz` for the strongest visible FFT bin, which may be an overtone. |

The plots use the generated mono mix including backing instruments and any click. Set `click=False` to leave the metronome out of the spectrum. Separate recordings and voiceover added through `tracks=` enter the scene mixer later.

For an existing mono sample array, call `wave.seek(samples, 0.75, sample_rate=48000)` to inspect a time in seconds. Use `self.play(spectrum.follow(samples, sample_rate=48000, fade_out=0.06))` for a silent visualization. Arrays can use signed integer PCM or normalized floating point. A longer spectrum window separates nearby frequencies at the cost of slower response.

## Locate a harmonic on a guitar

```python
board = Fretboard(frets=16, length=12)
nodes = board.harmonic_nodes(5, 2, color=YELLOW, radius=0.4)
self.play(FadeIn(board, nodes))
self.play(board.animate.set_fret_range(8, 15), run_time=2)
```

The first argument selects the string and the second selects the harmonic. Its internal nodes divide the vibrating length into equal sections. The markers project those points onto the visible frets, including fractional positions. The octave marker lies on the twelfth fret wire. To start from a fretted note, pass `fret=`. Set `radius` in string spacings and choose `color`, `stroke_width` and `fill_opacity`. Keep the group separate from the board to follow zooms, or use `follow=False` for a snapshot.

## Play a fretboard gesture

The [three tuning scenes](example_scenes/phase_five_tuning.py) use the existing music clock, transitions and sound mixer. Render any one by name.

```sh
python -m manim -qh example_scenes/phase_five_tuning.py HearTheBend
python -m manim -qh example_scenes/phase_five_tuning.py TuneByEar
python -m manim -qh example_scenes/phase_five_tuning.py PureThird
```

```python
from manim import *


class BendStudy(MusicScene):
    def construct(self):
        board = Fretboard(frets=7, length=11, wood_opacity=0).shift(DOWN)
        note = board.note(3, 2)
        dot = board.marker(note).set_z_index(3)
        meter = PitchMeter(note, span=250, search=300, window=0.055).shift(2 * UP)
        self.play(FadeIn(board, dot, meter))

        bend = Bend(board, dot, semitones=2)
        phrase = MusicTimeline.from_notes(
            [note], beats=3, bpm=72, cents=bend.pitch_curve()
        )
        self.perform(phrase, bend, instrument="guitar", analyzers=(meter,))
        self.play(FadeOut(board, dot, meter))
```

Call `pitch_curve(resolution=120)` **before** playing each gesture. It samples the animation's rate function in equal time steps. The example gives the gesture the entire duration of one sounding note. For a gesture inside a longer phrase, use `phrase.cue(gesture, start=event.attack, beats=event.end - event.attack)`. Leave out `board=` when the gesture already moves a marker on that board. You can still supply `tab=`, `link=` and `metronome=`.

- `Slide(board, dot, to_fret=5)` covers 100 cents per fret. `HammerOn` and `PullOff` switch at the finger landing, approximated over one sampling interval. These gestures change the pitch of one sustained voice without a second pluck.
- `Bend(board, dot, semitones=2, direction=-1)` raises the pitch by 200 cents and returns. Either direction raises pitch.
- `Vibrato(board, dot, cycles=7, peak_cents=32, depth=0.16)` changes pitch by up to 32 cents in either direction. The visible travel is 16% of one string spacing. For fast vibrato, increase the curve resolution to give each cycle at least 16 segments.
- `instrument=` works with guitar, piano, bass, synth and `HarmonicTone`. Omit `cents=` to keep the original steady pitch. Use `instrument=None` for silent graphics.

## Compare two notes

```python
from manim import *


class TuneTwoStrings(MusicScene):
    def construct(self):
        high = cents_between(110, 112)
        glide = PitchCurve(((0, high), (0.4, high), (0.8, 0), (1, 0)))
        duet = MusicTimeline(
            (
                MusicEvent(GuitarNote(5, 0), 0, 8),
                MusicEvent(GuitarNote(6, 5), 0, 8, cents=glide),
            ),
            bpm=60,
        )
        dial = PhaseDial(radius=1.2)
        level = BeatEnvelope(history=2, window=4 / 110, grid_seconds=0.5)
        VGroup(dial, level).arrange(RIGHT, buff=0.9)
        self.play(FadeIn(dial, level))
        self.perform(
            duet, instrument=HarmonicTone(volume=0.45),
            phase_dial=dial, analyzers=(level,),
        )
        self.play(FadeOut(dial, level))
```

A positive cent offset raises the pitch. One equal-tempered semitone is 100 cents. `MusicEvent(..., cents=...)` accepts a number or a `PitchCurve`. The curve runs from 0 to 1 over the sounding duration after the attack delay. Between keyframes the pitch changes linearly in cents with continuous phase. Build your own with `PitchCurve.sample(function, resolution=120)`, where the function maps progress to cents. Read the result with `curve.at(0.5)`.

Use `MusicTimeline.from_notes(notes, cents=...)` for a shared offset or pass one offset per entry, including zero for each rest. Timing, fingering and printed frets stay the same. `speed=` changes the time taken by the performance and its curves. The pitch stays fixed at the same fraction of each note.

| Display | What it shows | Arguments |
| --- | --- | --- |
| `PitchMeter(note)` | A single voice compared to a known MIDI or guitar note. Read `frequency_hz` and `cents`, or supply a value with `set_frequency(hz)`. Silence clears the pointer. | `reference_hz`, `target_cents`, `span` on either side of zero, even `divisions`, `tolerance`, `window` in seconds, `search` in cents, RMS `gate`, `confidence`, `min_fundamental`, `length`, `tick_height`, `needle_size`, `stroke_width`, `show_labels`, `label_size`, `label_color`, `color`, `in_tune_color`, `axis_color` |
| `BeatEnvelope()` | Recent audio level, with the newest sample at the right. Read `level` for short-term RMS times √2 before display gain. | Trace dimensions and styling above plus `history`, `window`, `gain`, `mirror`, `fill_opacity`, `grid_seconds` or `None`, `grid_color`, `grid_opacity`, `show_dot`, `dot_radius`, `dot_color` |
| `PhaseDial()` | The second pitch relative to the first in cycles. One complete turn corresponds to one beat between steady tones. Use `set_phase(0.5)` for opposite phases. | `partials=(1, 1)`, `radius`, `dot_radius`, `ticks`, `show_ticks`, `show_reference`, `reference_color`, `moving_color`, `ring_color`, `reference_width`, `moving_width`, `ring_width` |

The meter and envelope accept the same `seek` and `follow` sample arrays as the spectrum. For the meter, isolate one note and turn off backing parts and clicks. Its search range must cover the visible span. Readings outside the span clamp to the nearest end. Use a window long enough for at least three periods of the lowest candidate pitch. A shorter window responds faster to vibrato.

The dial follows the **written events**. Supply pairs with the same start, attack and end, separated by optional rests. Each pair starts in phase. Choose `HarmonicTone` for exact harmonic alignment. Plucked strings, stretched piano partials and room reflections can change the audible result. Use `dial.follow(duet, reference_hz=440, speed=1)` for a silent animation.

## Compare temperaments on the same keys

```python
third = MusicTimeline((MusicEvent(45, 0, 4), MusicEvent(49, 0, 4)), bpm=60)
just = Temperament.just("A")
pure = pitch_frequency(49, temperament=just)  # 137.5 Hz
gap = beat_frequency(110, pure, partials=(5, 4))  # 0 Hz
tone = HarmonicTone((1, 0, 0, 0.7, 0.7), volume=0.48)
samples = render_audio(third, instrument=tone, temperament=just)
spectrum = FrequencySpectrum(min_hz=540, max_hz=560, window=0.96, gain=4)
spectrum.seek(samples, 2)
```

Pass `temperament=` to `self.perform` or `render_audio` to tune the lead and generated backing parts together. For independent tunings, call `third.retune(just)` on just the desired timeline and omit the global argument. Corrections add to any existing offsets. Applying the same tuning twice doubles the correction.

- `Temperament()` gives twelve-tone equal temperament, the default. `Temperament.just("A")` uses one five-limit scale with a 5:4 major third. `Temperament.pythagorean("A")` builds pitches from pure fifths.
- `Temperament(root="A", ratios=...)` accepts 12 strictly increasing ratios from 1 up to, but excluding, 2. The root keeps its equal-tempered frequency. Each pitch class receives one correction across all octaves, so enharmonic names share a value. Read the correction with `just.offset("C#")`.
- On the keyboard, A2 stays at 110 Hz. Lowering C♯3 by about 13.69 cents brings its fourth harmonic to 550 Hz, matching the fifth harmonic of A2. Set `PhaseDial(partials=(5, 4))` to compare those two harmonics.

The example scenes expose their lesson settings as class attributes. Adjust `bpm` and the beat lengths for pacing. In `HearTheBend` change the string, fret, semitones, vibrato depth, cycles, instrument or meter window. In `TuneByEar` choose a positive `sharp_hz`, then set `hold`, `slide`, `sustain`, `history` and `show_guide`. In `PureThird` change `reference_hz`, `weights`, `window`, `bandwidth` or `show_guides`. Keep the fourth and fifth partials audible for the comparison.
