# From acoustic guitar to fretboard

The [example scenes](example_scenes/acoustic_guitar.py) include a chord progression and two E minor studies. `AcousticChanges` shows the player, a magnified view of the fretting hand and matching chord charts. `AcousticToDiagram` opens with the entire instrument in view. `PlayAcoustic` opens on a seated guitarist, with downstrokes and upstrokes timed to the synthesized audio. Both end with a playable Manim fretboard.

Run a scene from the repository root.

```sh
uv run --locked python -m manim --renderer=cairo -qm example_scenes/acoustic_guitar.py AcousticChanges
uv run --locked python -m manim --renderer=cairo -qm example_scenes/acoustic_guitar.py AcousticToDiagram
uv run --locked python -m manim --renderer=cairo -qm example_scenes/acoustic_guitar.py PlayAcoustic
```

Use Cairo for the scene. The guitar creates its own offscreen OpenGL 3.3 context using ModernGL. The normal project dependencies include the geometry and graphics libraries. The graphics driver must support a standalone context. Linux hosts can also use EGL. The guitar is an RGBA ImageMobject, so you can layer text over it and render transparent footage with Manim's `-t` option. Its geometry, lighting, depth and shadows are rendered again for each animated pose.

## Framing and finish

The default finish pairs a matte blue soundboard with the diagram’s dark fingerboard, ivory strings and brass accents. The body and headstock fade together while the instrument is still in view. The camera follows the neck as the unused frets fade at the ends. Only the selected range turns into the diagram.

For the full instrument, use the default framing and animate the angles. A smaller `span` or a custom `target` lets you crop the shot deliberately. To add wood texture, try `AcousticGuitar(top="#B8804F", sides="#663A2B", grain=0.65)`.

## Direct a shot

```python
from manim import *


class NeckStudy(MusicScene):
    def construct(self):
        guitar = AcousticGuitar(pickguard=None, yaw=-0.42)
        board = Fretboard(first_fret=5, frets=7, spacing=0.54).shift(0.5 * DOWN)
        self.play(FadeIn(guitar))
        self.play(guitar.orbit(yaw=0.25, tilt=0.22, run_time=2.5))
        self.play(guitar.to_fretboard(board, run_time=5, clockwise=True))
        self.perform([board.note(6, 5), board.note(6, 8)], board=board)
        self.play(board.animate.set_fret_range(1, 12))
```

Position the target board before calling `to_fretboard`. The animation removes the 3D viewport and leaves that same board in the scene. Use a horizontal, six-string board with high E on top and a range inside the model. Both physical spacing and `uniform_frets=True` work. Keep the diagram inside the viewport if you resize the guitar.

| Control | What it changes |
| --- | --- |
| `top`, `sides`, `fingerboard`, `binding`, `hardware`, `strings`, `pickguard` | Material colors. Set `pickguard=None` to remove it. |
| `frets`, `grain`, `light` | Fret count from 12 to 20, wood texture strength and a nonzero light direction. |
| `yaw`, `tilt`, `roll` | Radians around the model's Y, X and Z axes. Pass to the constructor or `orbit`. |
| `target`, `span`, `depth` | Aim point in centimetres, visible width at that point and camera distance. The sound hole is at `(-17.9, 0, 0)`. The nut is at `(32.4, 0, 1.27)`. |
| `resolution`, `samples` | Pixel dimensions, defaulting to the scene dimensions, and multisampling of 0, 2, 4 or 8 subject to driver support. |
| `to_fretboard(..., sweep=0.32, dissolve=0.21, clockwise=False)` | Extra camera yaw in radians, fraction of time devoted to the final fade and direction of the turn. Use `run_time` and `rate_func` to adjust pacing. |

## Play a progression

```python
from manim import *


class StrumStudy(MusicScene):
    def construct(self):
        row = ChordProgression(
            ["Em", "C", "Am", "Bm"], bpm=76, beats=2, roman_numerals=False
        ).to_edge(DOWN)
        guitar = AcousticGuitar(player=True, chord="Em").scale(0.82).shift(UP * 0.4)
        self.play(FadeIn(guitar), FadeIn(row))
        self.perform(
            row, guitar=guitar,
            strum_config={"directions": ("down", "up"), "spread": 0.2},
            guitar_config={"transition": 0.6, "lift": 1.4, "stagger": 0.12},
        )
        self.play(guitar.change_chord("C", run_time=0.8))
        self.play(FadeOut(guitar), FadeOut(row))
```

Set `chord` to the opening shape. Each later shape starts moving before its beat, after the previous stroke has reached its last string. Identical contacts stay planted. Use `set_chord("D")` for a still pose or `self.play(guitar.change_chord("D"))` to animate a change between performances. Each method also accepts a `ChordDiagram`.

### Custom shapes and timing

```python
charts = [
    ChordDiagram("C", positions="x32010", fingers="032010"),
    ChordDiagram("Am", positions="x02210", fingers="002310"),
]
row = ChordProgression(["C", "Am"], beats=[3, 2], bpm=78)
music = row.to_guitar_timeline(diagrams=charts, directions=("down", "up"))
```

Pass the result to `self.perform(music, guitar=guitar, board=board)` with a visible board, or use `guitar.follow(music)` as an ordinary animation. The timeline carries the exact pitches, strings, frets, finger numbers, strum delays and tempo changes. A single chart works with `self.perform(chart, guitar=guitar, strum_config={"direction": "down"})`. Use `instrument=None` for silent footage.

Chart positions run from low E to high E. Use `x` for muted, `0` for open and a six-element tuple for double-digit frets. Fingers 1–4 are index through little finger. Repeating a finger at one fret forms a barre. For the thumb, use `T` on a bass string. For a capo, give the player and diagrams the same `capo` value. The renderer accounts for the fret offset but does not draw the clamp.

The hand is a stylized model. Use explicit finger numbers for unusual voicings. With unlabelled positions it recognizes stock open shapes and assigns remaining fingers in fret order. It does not solve all physical reach or collision constraints.

| Argument | Effect |
| --- | --- |
| `AcousticGuitar(player=True, chord="Em")` | Adds the player and sets the opening grip. `skin`, `shirt`, `hair` and `trousers` set colors. |
| `finger_colors={1: GOLD, 2: BLUE}` | Marks active fingertips. Pass the same mapping to the diagrams. The default has no markers. |
| `finger_radius=0.47`, `fret_offset=0.45` | Pad radius in centimetres and contact bias within each fret space. |
| `hand_view=True` | Circular camera that follows the wrist. Use a square resolution. `span` sets the field width and the X component of `target` offsets from the palm. |
| `transition=0.48`, `lift=1.35`, `stagger=0.14` | Change duration in beats, release height in centimetres and fraction of the change used to offset the fingers. Pass these to `follow` or inside `guitar_config` in `perform`. |
| `swing`, `nod`, `blink_beats`, `camera` | Follow-through and head motion in radians, blink times in beats and the final camera settings. |
| `directions`, `spread` | Repeated stroke pattern per chord and the beat interval between first and last string attacks. |

To adapt the full example, pass `chords`, `bpm`, `beats`, `colors`, `directions`, `spread` or custom `diagrams` to `AcousticChanges`. Use `show_lens=False` for a single camera. The scene accepts `player_config`, `lens_config`, `progression_config`, `diagram_config`, `follow_config` and `performance_config` for the individual components.
