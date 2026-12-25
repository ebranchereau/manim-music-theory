"""One changing note, seen on guitar and piano. Run with Manim or as a module."""

from manim import *
from manim.music import palette as p


class OneNoteChanges(MusicScene):
    """Compare two triads, carrying shared notes between diagrams."""

    def __init__(
        self,
        *args,
        bpm=72,
        beats=3,
        show_dialogue=True,
        show_subtitles=True,
        export_subtitles=True,
        show_guides=True,
        host_color=p.BLUE,
        viewer_color=p.SAGE,
        root_color=p.BLUE,
        third_color=p.BRASS,
        fifth_color=p.SAGE,
        guitar="guitar",
        piano="piano",
        layout_config=None,
        camera_config=None,
        focus_config=None,
        transition_config=None,
        subtitle_config=None,
        bubble_config=None,
        board_config=None,
        keyboard_config=None,
        guide_config=None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.bpm, self.beats = bpm, beats
        self.show_dialogue, self.show_guides = show_dialogue, show_guides
        self.show_subtitles, self.export_subtitles = show_subtitles, export_subtitles
        self.host_color, self.viewer_color = host_color, viewer_color
        self.root_color, self.third_color, self.fifth_color = (
            root_color,
            third_color,
            fifth_color,
        )
        self.guitar, self.piano = guitar, piano
        self.layout_config = layout_config or {}
        self.camera_config = camera_config or {}
        self.focus_config = focus_config or {}
        self.transition_config = transition_config or {}
        self.subtitle_config = subtitle_config or {}
        self.bubble_config = bubble_config or {}
        self.board_config = board_config or {}
        self.keyboard_config = keyboard_config or {}
        self.guide_config = guide_config or {}

    def dialogue(self):
        layout = self.layout
        size = 2.9 if layout.portrait else 3.4
        host = ClefCreature(height=size, color=self.host_color).move_to(
            LEFT * layout.width * 0.34 + DOWN * 0.95
        )
        viewer = ClefCreature(height=size * 0.84, color=self.viewer_color).move_to(
            RIGHT * layout.width * 0.34 + DOWN * 1.08
        )
        host.look_at(viewer)
        viewer.express("curious").look_at(host)
        opts = {
            "max_width": layout.width * 0.63,
            "rise": 1.58 if layout.portrait else 0.78,
            "max_height": 2.65,
            "font_size": 34,
            **self.bubble_config,
        }
        question = viewer.think(
            "C major to C minor?",
            **{"stroke_color": self.viewer_color, **opts},
        )
        answer = host.say(
            "Move just one note.", **{"stroke_color": self.host_color, **opts}
        )
        self.play(LaggedStart(host.appear(), viewer.appear(), lag_ratio=0.18))
        self.play(question.appear(), viewer.scratch_head(scratches=2), run_time=2.5)
        self.play(question.dismiss(), host.blink(), run_time=0.56)
        self.play(
            answer.appear(),
            host.nod(cycles=1),
            viewer.animate.express("surprised"),
            run_time=1,
        )
        self.wait(0.95)
        self.play(answer.dismiss(), viewer.animate.express("smile"), run_time=0.56)
        self.play(LaggedStart(viewer.disappear(), host.disappear(), lag_ratio=0.14))

    def neck(self, third_fret):
        board = Fretboard(
            **{
                "first_fret": 2,
                "frets": 5,
                "length": 7.2 if self.layout.portrait else 10,
                "spacing": 0.73 if self.layout.portrait else 0.55,
                "uniform_frets": True,
                "numbers_below": True,
                "wood_opacity": 0,
                **self.board_config,
            }
        )
        board.wires.set_stroke(p.WIRE, width=2)
        board.strings.set_stroke(opacity=0.73)
        board.inlays.set_opacity(0.28)
        notes = (board.note(3, 5), board.note(2, third_fret), board.note(1, 3))
        for note, color in zip(
            notes, (self.root_color, self.third_color, self.fifth_color), strict=True
        ):
            board.markers.add(
                board.marker(note, color=color, label="Eb" if note.midi == 63 else None)
            )
        self.layout.arrange(board)
        return board, notes

    def guide(self, start, end):
        if not self.show_guides:
            return
        ring = Circle(
            **{
                "radius": 0.27,
                "color": self.third_color,
                "stroke_width": 3.4,
                **self.guide_config,
            }
        )
        ring.set_z_index(10).move_to(start)
        self.play(FadeIn(ring, scale=0.65), run_time=0.25)
        self.play(ring.animate.move_to(end), run_time=0.78)
        self.play(FadeOut(ring, scale=1.28), run_time=0.25)

    def listen(self, view, notes, caption, voice, *, beats=None):
        duration = beats or self.beats
        music = MusicTimeline(
            tuple(MusicEvent(note, 0, duration) for note in notes), bpm=self.bpm
        )
        script = Narration.from_beats(
            music, [(0, duration, caption)], speed=self.animation_speed
        )
        self.narrate(
            script,
            music=music,
            link=MusicLink(
                view, color=self.third_color, ring_color=p.PAPER, ring_scale=1.27
            ),
            instrument=voice,
            show_subtitles=self.show_subtitles,
            export_subtitles=self.export_subtitles,
            subtitle_config=self.layout.subtitles(
                **{"font_size": 32, **self.subtitle_config}
            ),
        )

    def construct(self):
        self.layout = layout = LessonLayout(
            **{
                "bottom": 1.3 if config.frame_height > config.frame_width else 0.35,
                **self.layout_config,
            }
        )
        shots = LessonCamera(self.camera, layout=layout, **self.camera_config)
        major, initial = self.neck(5)
        minor, final = self.neck(4)
        keys = PianoKeyboard(
            **{
                "start": "A3" if layout.portrait else "F3",
                "end": "C5" if layout.portrait else "D5",
                "key_height": 4.5 if layout.portrait else 2.25,
                "length": 11.8,
                "labels": {60: "C", 63: "E♭", 64: "E", 67: "G"},
                "label_size": 0.36,
                **self.keyboard_config,
            },
        )
        layout.arrange(keys)
        for label in keys.labels:
            if label.key_pitch == 63:
                label.set_stroke(p.BOARD, width=3, background=True)
        for n, color in [(60, self.root_color), (67, self.fifth_color)]:
            keys.key(n).set_fill(color)
        title = layout.header("One note changes the chord", font_size=43).fix_in_frame()
        line = Line(
            LEFT * layout.width / 2,
            RIGHT * layout.width / 2,
            color=p.SLATE,
            stroke_width=1.7,
        )
        line.move_to(
            layout.header_center + DOWN * (layout.header_height / 2 + 0.07)
        ).fix_in_frame()
        transition = {
            "colors": {
                "C": self.root_color,
                "E": self.third_color,
                "Eb": self.third_color,
                "G": self.fifth_color,
            },
            "radius": 0.245 if not layout.portrait else 0.28,
            "flats": True,
            "run_time": 2.05,
            **self.transition_config,
        }
        labels = VGroup()
        if layout.portrait:
            for name, color in zip(
                ("C", "E", "G"),
                (self.root_color, self.third_color, self.fifth_color),
                strict=True,
            ):
                glyph = Text(name, color=color, font_size=44)
                labels.add(
                    VGroup(Circle(radius=0.56, color=color, stroke_width=2), glyph)
                )
            labels.arrange(RIGHT, buff=0.6).move_to(
                layout.center + layout.height * 0.36 * UP
            )
            labels.add(
                Text("C major", font_size=44, color=p.PAPER).move_to(
                    layout.center + layout.height * 0.36 * DOWN
                )
            )
            labels.fix_in_frame()
        if self.show_dialogue:
            self.dialogue()
        self.play(
            Write(title),
            Create(line),
            FadeIn(major, shift=UP * 0.2),
            *([FadeIn(labels, shift=UP * 0.1)] if layout.portrait else []),
            run_time=1.6,
        )
        self.listen(major, initial, "C, E and G make C major.", self.guitar)
        self.play(DiagramTransition(major, keys, **transition))
        self.play(shots.focus(keys.key(60), keys.key(67), **self.focus_config))
        self.listen(keys, [64], "Listen to E, the major third.", self.piano)

        def key_label(pitch):
            return next(
                (label for label in keys.labels if label.key_pitch == pitch),
                keys.key(pitch),
            )

        self.guide(key_label(64), key_label(63))
        if layout.portrait:
            flat = (
                Text("E♭", color=self.third_color, font_size=44)
                .move_to(labels[1][1])
                .fix_in_frame()
            )
            name = (
                Text("C minor", font_size=44, color=p.PAPER)
                .move_to(labels[3])
                .fix_in_frame()
            )
            self.play(
                Transform(labels[1][1], flat), Transform(labels[3], name), run_time=0.74
            )
        self.listen(keys, [63], "Lower it one semitone to E♭.", self.piano)
        self.play(shots.wide())
        self.listen(
            keys.key(63), final, "C and G stay put. Now we have C minor.", self.piano
        )
        self.play(
            DiagramTransition(
                keys,
                minor,
                **{**transition, "path_arc": -transition.get("path_arc", 0.62)},
            )
        )
        self.guide(minor.position(initial[1]), minor.position(final[1]))
        self.listen(
            minor, final, "On the B string, move from fret 5 to fret 4.", self.guitar
        )
        self.play(FadeOut(minor, line, labels), Unwrite(title), run_time=1.28)
        if self.show_dialogue:
            host = ClefCreature(height=3.25, color=self.host_color).move_to(
                LEFT * min(2.6, layout.width * 0.3) + 0.87 * DOWN
            )
            host.express("delighted").look_at(UP * 2 + RIGHT)
            answer = host.say(
                "One fret. A new chord!",
                **{
                    "stroke_color": self.host_color,
                    "max_width": layout.width * 0.55,
                    "rise": 1.2 if layout.portrait else 0.6,
                    **self.bubble_config,
                },
            )
            self.play(host.appear())
            self.play(answer.appear(), host.wave(), run_time=2.3)
            self.wait(0.55)
            self.play(answer.dismiss())
            self.play(host.disappear())


if __name__ == "__main__":
    with tempconfig(lesson_config(portrait=True)):
        OneNoteChanges().render()
