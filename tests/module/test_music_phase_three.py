"""Public behavior of the Phase 3 objects, including real Scene.play cleanup."""

from itertools import product

import numpy as np
import pytest

from manim import (
    BLUE,
    CAGED,
    RIGHT,
    ChangeChord,
    Chord,
    ChordDiagram,
    ChordProgression,
    ChromaticCircle,
    CircleOfFifths,
    DrawChord,
    Fretboard,
    GuitarNote,
    Key,
    MusicComparison,
    MusicLink,
    MusicScene,
    PianoKeyboard,
    Scale,
    StagedZoomFretboard,
    Tonnetz,
    TransformScale,
    VoiceLeading,
    ZoomKeyboard,
    linear,
    there_and_back,
)


def play(animation):
    animation.begin()
    animation.interpolate(0.5)
    animation.finish()


@pytest.mark.parametrize(
    "symbol", ["C", "Dm", "F#", "Bb", "Am7", "Em", "F#m", "Dm7", "Amaj7", "C7", "G7"]
)
def test_charts_have_chord_tones(symbol):
    chart = ChordDiagram(symbol, labels="degrees")
    # The common x32310 C7 grip omits the fifth and doubles the third.
    expected = {0, 4, 10} if symbol == "C7" else set(chart.chord.pitch_classes)
    assert expected == {note.midi % 12 for note in chart.sounding}
    assert Chord.parse(symbol).symbol == symbol
    assert len(chart.grid) == 11
    assert len(chart.by_string) == 6
    assert len(MusicLink(chart).selection(chart.chord)) == len(chart.sounding)


def test_tuning_barres_capo_and_handedness():
    diagram = ChordDiagram("F", finger_colors={1: BLUE})
    assert diagram.positions == (1, 3, 3, 2, 1, 1)
    assert len(diagram.barres) == 1
    assert diagram.by_string[1][0].get_color() == BLUE
    left = ChordDiagram("F", left_handed=True)
    assert left.by_string[1].get_x() < left.by_string[6].get_x()
    capo = ChordDiagram("D", capo=2, shape="C")
    assert capo.positions == (None, 3, 2, 0, 1, 0)
    assert {n.midi % 12 for n in capo.sounding} == set(Chord("D").pitch_classes)
    drop_d = ChordDiagram("D", positions="000232", tuning=(38, 45, 50, 55, 59, 64))
    assert drop_d.sounding == (38, 45, 50, 57, 62, 66)
    with pytest.raises(ValueError):
        drop_d.fret_markers(Fretboard())
    with pytest.raises(ValueError):
        ChordDiagram("Am", positions="xx")
    with pytest.raises(ValueError):
        ChordDiagram("F", barres=[(1, 7, 1)])
    with pytest.raises(ValueError):
        ChordDiagram("G", positions=(0, 1, 2, 3, 4, 10))


def test_draw_change_and_project(dry_run):
    scene = MusicScene()
    am = ChordDiagram("Am").shift(RIGHT)
    c = ChordDiagram("C")
    held = am.by_string[4][0].get_center().copy()
    scene.play(DrawChord(am))
    scene.play(ChangeChord(am, c))
    np.testing.assert_allclose(c.by_string[4][0].get_center(), held)
    assert c in scene.mobjects
    assert am not in scene.mobjects
    b = Fretboard()
    scene.add(b)
    animation = c.to_fretboard(b)
    scene.play(animation)
    assert animation.target_mobject in scene.mobjects
    for m in animation.target_mobject:
        np.testing.assert_allclose(m.get_center(), b.position(m.note), atol=1e-8)


@pytest.mark.parametrize("root", ["C", "F#", "Bb", "G"])
def test_caged_coverage_and_zoom(root):
    b = Fretboard(16)
    group = CAGED(b, root, labels="degrees")
    assert list(group.positions) == list("CAGED")
    assert len(group.markers) == len(
        {n for row in group.positions.values() for n in row}
    )
    for row in group.positions.values():
        assert {n.midi % 12 for n in row} == set(Chord(root).pitch_classes)
    zoom = StagedZoomFretboard(b, 4, 9)
    zoom.begin()
    for alpha in (0.3, 0.9, 1):
        zoom.interpolate(alpha)
        group.update()
        for marker in group.markers:
            if marker[0].fill_opacity:
                np.testing.assert_allclose(
                    marker.get_center(), b._point(marker.note), atol=1e-8
                )
    zoom.finish()
    assert len(CAGED(b, root, shapes=("C", "A"), show_markers=False).outlines) == 2


def test_progression_and_global_minimum():
    p = ChordProgression(
        ["C", "Am", "F", "G"],
        beats=(2, 1, 1, 4),
        bpm=60,
        tempo_changes=((4, 120),),
        tension=(0.1, 0.2, 0.4, 0.9),
    )
    assert p.numerals == ("I", "vi", "IV", "V")
    assert p.timeline.duration == 6
    assert p.starts == (0, 2, 3, 4)
    assert ChordProgression(["Dm7", "G7", "Cmaj7"]).numerals == ("ii7", "V7", "Imaj7")
    assert ChordProgression(["Am", "Bdim", "E"], key=Key("A", "minor")).numerals == (
        "i",
        "ii°",
        "–",
    )
    moves = VoiceLeading(Fretboard(14), p)
    options = [
        c.guitar_voicings(first_fret=1, last_fret=14, inversions=(0, 1, 2))
        for c in p.chords
    ]

    def cost(path):
        return sum(
            abs(x.fret - y.fret)
            for a, b in zip(path, path[1:], strict=False)
            for x, y in zip(a, b, strict=True)
        )

    assert cost(moves.voicings) == min(map(cost, product(*options)))
    assert moves.timeline.duration == p.timeline.duration
    anim = p.follow()
    anim.begin()
    for t, i in ((0.1, 0), (0.4, 1), (0.83, 3)):
        anim.interpolate(t)
        assert len(anim.mobject) == 1
        np.testing.assert_allclose(
            anim.mobject[0].get_center(), p.symbols[i].get_center()
        )
    anim.finish()


def test_voice_leading_motion_and_tab():
    board = Fretboard(7, first_fret=2)
    motion = VoiceLeading(board, ["C", "Am", "F", "G"], show_distances=True)
    assert motion.timeline.to_tab().onsets == (0, 4, 8, 12, 16)
    motion.begin()
    for i, shape in enumerate(motion.voicings):
        motion.interpolate(i / 4)
        for marker, n in zip(motion.markers, shape, strict=True):
            np.testing.assert_allclose(
                marker.get_center(), board.position(n), atol=1e-8
            )
            assert marker.note == n
    motion.finish()
    with pytest.raises(ValueError, match="voicing"):
        VoiceLeading(Fretboard(1), ["C", "F"])


def test_keyboard_geometry_link_and_range():
    k = PianoKeyboard(
        "C4", "C5", length=8, key_height=2, black_width=0.6, labels="octaves"
    )
    assert len(k.keys) == 13
    assert k.key("C4") == k.key(GuitarNote(3, 5))
    assert k.key("Db4") == k.key("C#4")
    assert k.key("C#4").width == pytest.approx(0.6)
    assert k.key("C4").get_x() < k.key("D4").get_x()
    assert k.key("F4").get_x() - k.key("E4").get_x() == pytest.approx(1)
    assert len(MusicLink(k).selection("C")) == 2
    assert len(MusicLink(k).selection(60)) == 1
    key = k.key(64)
    k.shift(RIGHT).scale(0.8)
    frame = k._frame.get_all_points().copy()
    zoom = k.animate(rate_func=linear).set_range("A2", "C6").build()
    assert isinstance(zoom, ZoomKeyboard)
    play(zoom)
    np.testing.assert_allclose(k._frame.get_all_points(), frame)
    assert k.key(64) is key
    play(ZoomKeyboard(k, 60, 72, rate_func=there_and_back))
    assert (k.start, k.end) == (45, 84)
    anim = k.press("C#4")
    anim.begin()
    anim.interpolate(0.5)
    assert len(anim.mobject) == 1
    anim.finish()
    with pytest.raises(ValueError):
        PianoKeyboard("Db3", "F5")


def test_custom_scale_and_parallel_modes():
    scale = Scale.from_degrees("D", ["1", "b3", "4", "5", "b7"], name="five")
    assert scale.notes == ("D", "F", "G", "A", "C")
    assert scale.transpose(2).notes == ("E", "G", "A", "B", "D")
    assert "five" not in Scale.formulas
    with pytest.raises(ValueError):
        Scale.from_degrees("D", ["1", "4", "3"])
    a, d = Scale("A", "minor"), Scale("A", "dorian")
    positions = a.three_per_string(GuitarNote(6, 5))
    assert len(positions) == 18
    assert [n.string for n in positions] == [
        s for s in range(6, 0, -1) for _ in range(3)
    ]
    compare = MusicComparison(a, d)
    assert len(compare.common) == 6
    assert len(compare.differences) == 2
    relative = MusicComparison(a, Scale("C", "major"))
    assert not relative.differences
    board = Fretboard(6, first_fret=4).set_pattern(a)
    fixed = next(m for m in board.markers if m.note.name == "A")
    transform = TransformScale(board, a, d)
    play(transform)
    assert fixed in board.markers
    assert board.pattern == d
    assert {m.note.name for m in board.markers} == set(d.notes)
    play(TransformScale(board, a, rate_func=there_and_back))
    assert board.pattern == d


def test_wheel_and_geometry():
    wheel = CircleOfFifths(
        relative_minors=True,
        key_signatures=True,
        roman_numerals=True,
        diatonic_chords=True,
        modes=True,
    )
    assert wheel.ring_values[0][0] == "Am"
    assert wheel.ring_values[1][1] == "1♯"
    assert wheel.ring_values[2][1] == "V"
    assert len(wheel.progression_path(["C", "F", "G", "C"])) == 3
    play(wheel.rotate_to("G"))
    assert wheel.label("G").get_y() == max(t.get_y() for t in wheel.labels)
    chromatic = ChromaticCircle(start="F#").shift(RIGHT)
    for symbol in ("Caug", "Bdim7"):
        points = chromatic.polygon(Chord.parse(symbol)).get_vertices()
        edges = np.linalg.norm(points - np.roll(points, 1, axis=0), axis=1)
        np.testing.assert_allclose(edges, edges[0])
    t = Tonnetz()
    face = t.triangle("C")
    before = face.get_vertices().copy()
    play(t.transition_to(face, "Am"))
    assert np.isclose(before, face.get_vertices()).all(axis=1).sum() == 2
    with pytest.raises(ValueError):
        t.triangle("C7")


def test_perform_shortcuts_and_live_geometry(dry_run):
    scene = MusicScene()
    board = Fretboard(7, first_fret=2)
    row = ChordProgression(["C", "Am"], beats=1, bpm=60)
    chart = ChordDiagram("C")
    diagrams = row.diagrams(height=1.5)
    assert len(diagrams) == 2
    for diagram, symbol in zip(diagrams, row.symbols, strict=True):
        assert diagram.get_x() == pytest.approx(symbol.get_x())
    scene.add(board, row, chart)
    scene.perform(row, instrument=None, speed=2)
    assert scene.time == pytest.approx(1)
    scene.perform(chart, instrument=None)
    motion = VoiceLeading(board, row)
    scene.perform(
        motion, StagedZoomFretboard(board, 1, 14), row.follow(), instrument=None
    )
    for n, m in zip(motion.voicings[-1], motion.markers, strict=True):
        np.testing.assert_allclose(m.get_center(), board.position(n), atol=1e-8)


def test_polyhedron_projection_and_fifths_order(dry_run):
    circle = ChromaticCircle(clockwise=False, start="A")
    _, dots = circle.helix(start=57, octaves=2, rise=1.5, pattern=Scale("A", "minor"))
    assert len(dots) == 25
    for i, dot in enumerate(dots):
        np.testing.assert_allclose(
            dot.get_center()[:2], circle.point(57 + i)[:2], atol=1e-7
        )
        assert dot.music_note == 57 + i
    scene = MusicScene()
    wheel = CircleOfFifths(relative_minors=True)
    scene.add(wheel)
    anim = wheel.unroll(start="G")
    scene.play(anim)
    row = sorted(anim.target_mobject, key=lambda x: x.get_x())
    assert [n.music_note for n in row[:4]] == ["G", "D", "A", "E"]


def test_pitch_class_transpose_and_sustain():
    keys = PianoKeyboard("C4", "B4")
    link = MusicLink(keys)
    anim = link.transpose(Chord("C"), 2, rate_func=linear)
    anim.begin()
    for t, expected in [(0.2, {60, 64, 67}), (0.8, {62, 66, 69})]:
        anim.interpolate(t)
        assert {k.music_note for k in anim.mobject} == expected
    anim.finish()
    assert len(anim.mobject) == 0
    play(keys.press("C4", "E4", sustain=0.7))
    play(link.show_chord("Cmaj7"))


def test_comparison_of_tunings_and_fingerings():
    tuning = MusicComparison.sequences(
        [40, 45, 50, 55, 59, 64], [38, 45, 50, 55, 59, 64]
    )
    assert tuning.differences == {0}
    assert tuning.rows[1][0].music_note == 38
    assert tuning.rows[1][-1].music_column == 5
    a, b = [GuitarNote(1, 0)], [GuitarNote(2, 5)]
    assert MusicComparison.sequences(a, b, match="pitch").common == {0}
    assert MusicComparison.sequences(a, b, match="position").differences == {0}
