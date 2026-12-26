# Electric guitar

`ElectricGuitar` shares its camera, fretting arm, strumming motion and diagram transition with [AcousticGuitar](ACOUSTIC_3D.md). Pick a chord or supply your own `ChordDiagram`. Both instruments use the same string numbers and fret positions.

## Render the examples

The [electric scenes](example_scenes/electric_guitar.py) use the existing lessons with different instruments. The teal double cutaway plays E minor and becomes a live fretboard. The red single cutaway has two humbuckers and a close-up of the fretting hand. Run either command from the repo root.

```sh
uv run --locked python -m manim --renderer=cairo -qm example_scenes/electric_guitar.py ElectricToDiagram
uv run --locked python -m manim --renderer=cairo -qm example_scenes/electric_guitar.py ElectricChanges
```

The guitar renders into a transparent ImageMobject using offscreen OpenGL 3.3. Use Manim's `-t` option for an overlay. Both previews and the synthesized guitar audio render locally.

## Use it in a scene

```python
from manim import *


class ElectricStudy(MusicScene):
    def construct(self):
        guitar = ElectricGuitar(
            player=True, chord="Em", pickups="HSS", selector=2,
            top="#246775", tremolo=True, drive=0.25,
        )
        row = ChordProgression(
            ["Em", "C", "Am", "Bm"], bpm=76, beats=2, roman_numerals=False
        ).to_edge(DOWN)
        self.play(FadeIn(guitar), FadeIn(row))
        self.perform(
            row, guitar=guitar,
            strum_config={"directions": ("down", "up"), "spread": 0.18},
            guitar_config={"transition": 0.55, "lift": 1.4},
        )
        self.play(FadeOut(row))
        board = Fretboard(first_fret=1, frets=7, spacing=0.55)
        self.play(guitar.to_fretboard(board, run_time=5))
        self.play(board.animate.set_fret_range(1, 15))
```

`MusicScene.perform(..., guitar=guitar)` drives both hands and selects the guitar's synthesized voice. Give it a chord diagram, progression or strummed guitar timeline. For an instrument-only shot, use `player=False` and pass `instrument=guitar.instrument` while playing an orbit. Pass `instrument=None` to mute the lead. You can also use `ElectricTone` directly with `render_audio` and `InstrumentTrack` without creating a graphics context.

## Customize the instrument

| Arguments | Effect |
| --- | --- |
| `body="double"`, `thickness=4.35` | Choose `"single"` or `"double"` cutaways and a body thickness of 3–6 cm. |
| `headstock="inline"`, `head_color=None` | Six inline tuners or three per side with `"split"`. The face matches the body unless you give a color. |
| `frets=22`, `inlays="dots"` | Choose 12–24 frets, with dots, `"blocks"` or `None`. |
| `top`, `sides`, `binding`, `fingerboard`, `strings`, `hardware`, `pickguard` | Set colors individually. Use `pickguard=None` for a bare top. |
| `pickups="HSS"`, `pickup_color`, `bridge_angle=-0.12` | Enter one to three coils or pairs from bridge to neck. H means humbucker and S means single coil. Angle is in radians from −0.24 to 0.24. |
| `selector=0` | Select one installed pickup, starting at zero. This sets the switch position and the response of the simulated pickup. |
| `knobs=3`, `knob_color`, `tremolo=False` | Show zero to three controls and an optional tremolo arm. These are visual hardware. For audible pitch changes use `PitchCurve` in the timeline. |
| `drive=0.38`, `sustain=2.4`, `tone=4300`, `volume=0.7` | Set amp saturation, fundamental decay time in seconds, low-pass cutoff in Hz and level before mix limiting. |

The audio model samples a plucked string at the selected pickup position. A humbucker averages two nearby positions. The amp processes the combined chord. This is a procedural approximation. No samples, plug-ins or external audio service are required.

For custom fingering, timing, camera, hand close-ups and overlay settings, use the [shared player controls](ACOUSTIC_3D.md#play-a-progression). In the examples use `guitar_config` on `ElectricToDiagram` or `player_config` on `ElectricChanges` to pass constructor options.
