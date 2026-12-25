"""One octave lesson in landscape, portrait or on a transparent background."""

from manim import *
from manim.music import palette as p


class OctaveLesson(MusicScene):
    """Supply a voice recording with three phrases or use the built-in beat cues."""

    bpm = 72
    beats = 4
    reference_hz = 440
    volume = 0.39
    colors = (p.BLUE, p.BRASS)
    voice = None
    show_subtitles = True
    export_subtitles = True
    show_host = True
    show_scan = True
    scan_config = {}
    layout_config = {}
    subtitle_config = {}
    board_config = {}
    wave_config = {}
    pause = 0.32

    def construct(self):
        layout = LessonLayout(
            **{
                "bottom": 1.35 if config.frame_height > config.frame_width else 0.35,
                **self.layout_config,
            }
        )
        low, high = GuitarNote(6, 5), GuitarNote(4, 7)
        hz = pitch_frequency(low, reference_hz=self.reference_hz)
        lines = [
            f"This A vibrates {hz:g} times a second.",
            "The higher A vibrates twice as fast.",
            "That doubling is an octave.",
        ]
        if self.voice is not None:
            script = Narration.from_voiceover(self.voice, lines, pause=self.pause)
        else:
            pulse = MusicTimeline.from_notes(
                [low, high, None], bpm=self.bpm, beats=self.beats
            )
            script = Narration.from_beats(
                pulse,
                [
                    (i * self.beats, (i + 1) * self.beats, text)
                    for i, text in enumerate(lines)
                ],
                speed=self.animation_speed,
            )
        music = script.to_timeline([low, high, (low, high)], bpm=self.bpm, gate=0.88)
        tone = HarmonicTone(
            reference_hz=self.reference_hz,
            volume=self.volume,
            attack=0.08,
            release=0.25,
            decay=0.16,
        )
        host = ClefCreature(height=1.1) if self.show_host else None
        header = layout.header("What makes an octave?", host=host, font_size=44)
        rule = Line(
            LEFT * layout.width / 2,
            RIGHT * layout.width / 2,
            stroke_width=1.6,
            color=p.SLATE,
        )
        rule.move_to(layout.header_center + DOWN * (layout.header_height / 2 + 0.07))
        board = Fretboard(
            **{
                "first_fret": 4,
                "frets": 5,
                "length": 7.5,
                "spacing": 0.55,
                "uniform_frets": True,
                "numbers_below": True,
                "wood_opacity": 0,
                **self.board_config,
            }
        )
        board.wires.set_stroke(p.WIRE, width=2)
        board.strings.set_stroke(opacity=0.68)
        board.inlays.set_opacity(0.35)
        rows = VGroup()
        for i, (note, color) in enumerate(zip((low, high), self.colors, strict=True)):
            board.markers.add(board.marker(note, color=color))
            wave = AudioWaveform(
                **{
                    "window": 2 / hz,
                    "length": 5.9,
                    "amplitude": 0.62,
                    "gain": 2.5,
                    "color": color,
                    "stroke_width": 3.5,
                    **self.wave_config,
                }
            )
            reference = MusicTimeline.from_notes([note], bpm=60)
            wave.seek(render_audio(reference, instrument=tone), 0.38)
            label = Text(f"A   ·   {hz * 2**i:g} Hz", font_size=28, color=color)
            rows.add(VGroup(label, wave).arrange(DOWN, buff=0.23))
        rows.arrange(DOWN, buff=0.53)
        layout.arrange(
            board, rows, weights=(1.2, 1) if not layout.portrait else (1, 1.25)
        )
        if host is not None:
            host.look_at(board)
        self.play(
            Write(header[-1]),
            Create(rule),
            *([host.appear()] if host is not None else []),
            run_time=1.45,
        )
        self.play(
            FadeIn(board, shift=UP * 0.16),
            FadeIn(*(row[1].axis for row in rows)),
            run_time=1.1,
        )
        cues = []
        for i, (label, wave) in enumerate(rows):
            line = script.captions[i]
            enter = AnimationGroup(Write(label), Create(wave.trace), lag_ratio=0.25)
            cues.append(
                script.cue(enter, i, duration=min(1.48, (line.end - line.start) * 0.63))
            )
        if host is not None:
            cues.append(
                script.cue(
                    host.blink(),
                    2,
                    duration=min(
                        0.27, script.captions[2].end - script.captions[2].start
                    ),
                )
            )
        if self.show_scan:
            scan = ScanWaveforms(*(row[1] for row in rows), **self.scan_config)
            cues.append(script.cue(scan, 2))
        self.narrate(
            script,
            *cues,
            music=music,
            instrument=tone,
            link=MusicLink(board, ring_color=p.PAPER, ring_width=3, ring_scale=1.27),
            show_subtitles=self.show_subtitles,
            export_subtitles=self.export_subtitles,
            subtitle_config=layout.subtitles(
                **{"color": p.PAPER, "font_size": 32, **self.subtitle_config}
            ),
        )
        self.play(
            FadeOut(board, rows, rule, shift=DOWN * 0.12),
            Unwrite(header[-1]),
            *([host.disappear()] if host is not None else []),
            run_time=1.35,
        )


def render_lesson(
    *,
    portrait=False,
    transparent=False,
    short_edge=1080,
    fps=60,
    voice=None,
    show_subtitles=True,
    export_subtitles=True,
    show_host=True,
    show_scan=True,
    subtitle_config=None,
    layout_config=None,
    board_config=None,
    wave_config=None,
    scan_config=None,
    bpm=72,
    beats=4,
    reference_hz=440,
    volume=0.39,
    colors=(p.BLUE, p.BRASS),
    pause=0.32,
    output_file=None,
):
    """Render without leaving permanent changes to the project's Manim configuration."""
    settings = lesson_config(
        portrait=portrait, transparent=transparent, short_edge=short_edge, fps=fps
    )
    name = (
        "OctaveLesson"
        + ("Vertical" if portrait else "Wide")
        + ("Overlay" if transparent else "")
    )
    with tempconfig(
        {
            **settings,
            "output_file": output_file or name,
            "progress_bar": "none",
            "disable_caching": True,
        }
    ):
        scene = OctaveLesson()
        scene.voice = voice
        scene.show_subtitles = show_subtitles
        scene.export_subtitles = export_subtitles
        scene.show_host = show_host
        scene.show_scan = show_scan
        scene.subtitle_config = subtitle_config or {}
        scene.layout_config = layout_config or {}
        scene.board_config = board_config or {}
        scene.wave_config = wave_config or {}
        scene.scan_config = scan_config or {}
        scene.bpm, scene.beats = bpm, beats
        scene.reference_hz, scene.volume = reference_hz, volume
        scene.colors, scene.pause = colors, pause
        scene.render()


if __name__ == "__main__":
    render_lesson()
    render_lesson(portrait=True)
