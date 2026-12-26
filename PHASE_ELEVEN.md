# Phase 11 · Drums and grooves

[BuildTheBeat](example_scenes/phase_eleven.py) starts with kick on 1 and 3. The snare adds the backbeat on 2 and 4. The closed hi-hat divides each beat into two. Once the parts are playing together, the fretboard takes the place of the drum drawings and the grid keeps counting.

```sh
uv run --locked python -m manim -qh example_scenes/phase_eleven.py BuildTheBeat
```

## Add a backing beat

```python
from manim import *


class GuitarAndDrums(MusicScene):
    def construct(self):
        groove = DrumGroove({
            "hat": RhythmPattern("XxXxXxXx"),
            "snare": ".X.X",
            "kick": "X.X.",
        }, levels={"hat": 0.65})
        a, e = GuitarNote(6, 5), GuitarNote(5, 7)
        lead = MusicTimeline.from_notes(
            [a, None, e, None] * 2, bpm=80, tempo_changes=((4, 100),)
        )
        board = Fretboard(frets=8)
        grid = groove.to_grid(colors={"kick": BLUE})
        views = VGroup(board, grid).arrange(DOWN, buff=0.6)
        self.play(FadeIn(views))
        self.perform(lead, board=board, groove=groove, drum_views=(grid,),
                     drum_kit=DrumKit(kick_hz=52), drum_volume=0.75)
        self.play(FadeOut(views))
```

Each row occupies the same bar. Give it a [RhythmPattern](PHASE_TEN.md#write-a-pattern-and-add-swing) or a string of accented hits (`X`), normal hits (`x`) and rests (`.`). A row of four steps and a row of eight steps can play together. The row order follows the input mapping.

The groove and lead must share a meter. The backing repeats through tempo changes, follows the lead's playback speed and ends at the lead's last beat, including a partial bar. The percussion stays independent of the two pitched voices, so both hands can still play on the piano.

| Playback choice | Arguments |
| --- | --- |
| Hear only drums | Use `instrument=None, groove=groove` with the lead timeline. |
| Leave a part for the viewer | Use `drum_parts=("kick", "hat")` and ask them to clap the snare. An empty tuple silences all drum parts. |
| Show silent drum cues | Pass `drum_views=(grid,)` without `groove`. Use `instrument=None` to silence the lead too. |
| Display the drums | Add `icons = DrumIcons(groove)` to the scene and pass `drum_views=(grid, icons)`. Build all views from the same groove. |
| Practice or narrate | Pass the same options to `self.practice` or `self.narrate`. Practice count-ins keep their own click. The groove continues during the learner's turn. |
| Mix audio separately | Use `render_audio(lead, parts=(groove.track(lead, volume=0.7),))`. Use either the backing track or the `groove` argument for a given part to avoid doubling it. |
| Make standalone percussion | Use `drums = groove.to_timeline(bpm=90, bars=4, only="kick")` then `render_audio(drums, instrument=DrumKit())`. The kit uses 36 for kick, 38 for snare and 42 for closed hi-hat. |

## Customize the sound and drawings

- **DrumGroove** accepts `patterns`, `beats_per_bar`, `beat_unit`, `velocity`, `accent`, `levels`, `swing` and `subdivision`. Levels are per-part multipliers from 0 to 1. Try `swing=2/3` for long and short eighths. The grid moves its offbeat marks with the sound.
- **DrumKit** synthesizes all three sounds locally. Set `kick_hz`, `kick_sweep`, `snare_hz` and `hat_cutoff` in Hz. Set `kick_decay`, `snare_decay` and `hat_decay` in seconds. Use `snare_noise` from 0 to 1 for the wire sound.
- **DrumGrid** accepts `length`, `row_gap`, `radius`, `steps`, `names`, `colors`, `show_names`, `show_counts`, `counts`, `font_size`, `text_config`, `label_gap`, `line_color`, `line_width`, `symbol_width`, `snare_fill`, `count_color`, `show_cursor`, `cursor_color`, `cursor_width`, `ring_scale`, `ring_width` and `decay`. Changing the number of grid lines leaves actual attack positions intact. Put `None` in the count sequence to skip an individual label.
- **DrumIcons** accepts `order`, `colors`, `hardware`, `width` for line weight, `gap`, `decay` and `strength`. Use `order=("hat", "snare")` to draw just those parts. Both views use quarter-note beats for visual decay.

Both views are Manim groups. Move, scale and rotate them like other diagrams. Call `grid.seek(1, only="snare")` to inspect beat 2, `grid.seek(None)` to clear the highlights or `self.play(grid.follow(lead))` to animate silently.

## Direct the example scene

```python
from example_scenes.phase_eleven import BuildTheBeat
from manim import lesson_config, tempconfig

with tempconfig(lesson_config(portrait=True, fps=60)):
    BuildTheBeat(
        title="Swing the eighths",
        bpm=76,
        groove_config={"swing": 2/3},
        kit_config={"hat_decay": 0.045},
        grid_config={"show_counts": True},
        passes=(("hat", "Listen to the long and short steps.", 1),
                (None, "Keep that spacing with all three parts.", 1)),
        show_guitar=False,
    ).render()
```

Use `passes` for the drum build and `guitar_passes` for the guitar section. Each entry takes the active parts, a caption and a speed multiplier. Supply a custom `groove` or `groove_config`. Supply `music` with guitar positions for a different lead and choose `board_config` to cover its frets. A supplied timeline controls its own tempo.

The scene also accepts `colors`, `show_host`, `show_subtitles`, `export_subtitles`, zero-based `blink_passes`, `icon_config`, `host_config`, `title_config`, `layout_config`, `subtitle_config`, `performance_config`, `view_weights`, `view_gap`, `intro_time`, `draw_time`, `switch_time` and `exit_time`.
