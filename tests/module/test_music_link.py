"""Cross-diagram selection, string geometry and triad layout."""

import numpy as np
import pytest

from manim import (
    BLUE,
    DOWN,
    RIGHT,
    Chord,
    CircleOfFifths,
    Dot,
    Fretboard,
    GuitarNote,
    Interval,
    MusicEvent,
    MusicLink,
    MusicScene,
    MusicTimeline,
    Scale,
    StagedZoomFretboard,
    TrebleStaff,
    VGroup,
    ZoomFretboard,
    linear,
)


def test_voicings_sorted_by_bass_and_filtered_by_stretch():
    c = Chord("C")
    shapes = c.guitar_voicings(
        strings=(2, 1, 3), inversions=(2, 0, 1), first_fret=2, last_fret=14
    )
    assert [[n.fret for n in group] for group in shapes] == [
        [5, 5, 3],
        [9, 8, 8],
        [12, 13, 12],
    ]
    for i, shape in enumerate(shapes):
        assert tuple(n.midi for n in shape) == c.invert(i).midi_notes()
    assert (
        c.guitar_voicings(
            first_fret=2, last_fret=14, inversions=(0, 1, 2), max_stretch=1
        )
        == shapes[1:]
    )
    assert c.invert(1).guitar_voicings(last_fret=10) == (shapes[1],)
    assert c.invert(2).guitar_voicings(last_fret=1, max_stretch=0) == (
        (GuitarNote(3, 0), GuitarNote(2, 1), GuitarNote(1, 0)),
    )
    assert c.guitar_voicings(first_fret=12, last_fret=13) == ()
    for strings in [(1, 2), (3, 3, 2), (0, 1, 2)]:
        with pytest.raises(ValueError, match="string"):
            c.guitar_voicings(strings)
    seventh = Chord("G", "dominant7")
    for shape in seventh.guitar_voicings((1, 2, 4, 5)):
        assert tuple(n.midi % 12 for n in shape) == seventh.pitch_classes


@pytest.mark.parametrize(
    ("mode", "count"), [("position", 1), ("pitch", 2), ("pitch_class", 3)]
)
def test_pitch_matching_and_original_paints(mode, count):
    b = Fretboard(frets=12)
    pitches = [GuitarNote(1, 0), GuitarNote(2, 5), GuitarNote(4, 2)]
    group = VGroup(*(b.marker(n) for n in pitches))
    original = group.get_all_points().copy()
    link = MusicLink(group, match=mode, color=BLUE, ring_width=6, ring_scale=1.5)
    assert len(link.selection(pitches[0])) == count
    assert len(link.selection("Fb")) == 3
    rings = link.selection(Chord("C"))
    assert len(rings) == 3
    assert rings[0].stroke_width == 6
    assert rings[0].get_stroke_color() == BLUE
    assert rings[0].width == pytest.approx(group[0][0].width * 1.5)
    np.testing.assert_array_equal(group.get_all_points(), original)


def test_named_notes_exact_octave_and_custom_binding():
    wheel = CircleOfFifths()
    staff = TrebleStaff()
    glyph = staff.note(GuitarNote(2, 5), 0)
    label = Dot()
    link = MusicLink(wheel, glyph).bind(label, "Fb")
    assert len(link.selection(64)) == 3
    assert len(link.selection(76)) == 2
    assert len(link.selection("E")) == 3
    assert len(link.selection(Scale("C", "major"))) == 9
    anim = link.highlight("E", run_time=2)
    anim.begin()
    anim.interpolate(0.5)
    assert len(anim.mobject) == 3
    anim.finish()
    assert not len(anim.mobject)


def test_repeated_columns_and_cursor_layering():
    n = GuitarNote(3, 5)
    phrase = MusicTimeline.from_notes([n] * 4, bpm=60, tempo_changes=((2, 120),))
    tab = phrase.to_tab()
    staff = TrebleStaff()
    score = VGroup(*(staff.note(n, i) for i in range(4)))
    anim = MusicLink(tab, score).follow(phrase)
    assert anim.run_time == phrase.duration
    anim.begin()
    for i in [3, 0, 2, 1]:
        anim.interpolate(phrase.seconds_at(i + 0.25) / phrase.duration)
        assert len(anim.mobject) == 2
        for overlay in anim.mobject:
            assert overlay.music_column == i
            assert overlay.z_index < tab.get_cursor().z_index
    anim.finish()
    all_notes = MusicLink(tab, follow_columns=False).follow(phrase)
    all_notes.begin()
    all_notes.interpolate(0.1)
    assert len(all_notes.mobject) == 4
    all_notes.finish()


def test_linked_chords_rests_and_clean_scene(dry_run):
    music = MusicTimeline(
        (
            MusicEvent(60, 0),
            MusicEvent(64, 0),
            MusicEvent(None, 1),
            MusicEvent(67, 2, velocity=0),
        )
    )
    wheel = CircleOfFifths()
    link = MusicLink(wheel)
    anim = link.follow(music)
    anim.begin()
    for alpha, count in [(0.15, 2), (0.5, 0), (0.9, 0), (0.2, 2)]:
        anim.interpolate(alpha)
        assert len(anim.mobject) == count
    anim.finish()
    scene = MusicScene()
    scene.add(wheel)
    scene.perform(music, link=link, speed=0.5, instrument=None)
    assert scene.mobjects == [wheel]
    assert scene.time == pytest.approx(2 * music.duration)


@pytest.mark.parametrize("zoom_type", [ZoomFretboard, StagedZoomFretboard])
def test_shapes_and_rings_follow_zoom(zoom_type):
    board = Fretboard(first_fret=3, frets=6, uniform_frets=True).set_pattern(Chord("C"))
    notes = Chord("C").guitar_voicings(first_fret=3, last_fret=8)[0]
    outline = board.outline(notes, padding=0.2)
    interval = board.interval(
        notes[0], Interval("M3"), end_string=2, show_semitones=True
    )
    assert interval.end_note == notes[1]
    assert interval.label.text == "M3·4semitones"
    link = MusicLink(board).highlight(notes[0], rate_func=linear)
    zoom = zoom_type(board, 1, 16)
    zoom.begin()
    link.begin()
    for t in (0.2, 0.6, 0.92):
        zoom.interpolate(t)
        link.interpolate(t)
        outline.update(0)
        interval.update(0)
        np.testing.assert_allclose(
            link.mobject[0].get_center(), board.position(notes[0]), atol=1e-8
        )
        assert interval.arrow.get_x() == pytest.approx(board.position(notes[0])[0])
        assert outline.get_left()[0] < min(board.position(n)[0] for n in notes)
        assert outline.get_right()[0] > max(board.position(n)[0] for n in notes)
    link.finish()
    zoom.finish()
    for first, last, visible in [(11, 14, False), (1, 9, True)]:
        board.set_fret_range(first, last)
        outline.update(0)
        interval.update(0)
        assert bool(len(outline.points)) == visible
        assert bool(len(interval)) == visible


def test_outline_styles_and_static_annotations():
    board = Fretboard()
    positions = (GuitarNote(1, 1), GuitarNote(1, 3))
    shape = board.outline(positions, style="rings")
    assert len(shape.get_subpaths()) == 2
    polygon = board.outline(positions, style="polygon", follow=False)
    assert len(polygon.get_start_anchors()) == 4
    before = polygon.points.copy()
    board.shift(RIGHT)
    polygon.update(0)
    np.testing.assert_array_equal(polygon.points, before)
    arrow = board.interval(
        *positions, direction=DOWN, label="two frets", label_config={"color": BLUE}
    )
    assert arrow.label.get_y() < arrow.arrow.get_y()
    assert arrow.label.get_color() == BLUE
    with pytest.raises(ValueError, match="distinct"):
        board.interval(positions[0], positions[0])
    with pytest.raises(ValueError, match="positions"):
        board.outline([])
    with pytest.raises(ValueError, match="style|rings"):
        board.outline(positions, style="bad")


def test_custom_opacity_and_independent_colors():
    board = Fretboard()
    marker = board.marker(GuitarNote(3, 5))
    wheel = CircleOfFifths()
    badge = Dot()
    link = MusicLink(
        marker,
        wheel,
        ring_color=BLUE,
        sector_color=BLUE,
        sector_opacity=0.4,
        opacity=0.5,
    ).bind(badge, 60)
    rings, sector, custom = link.selection("C")
    assert rings.get_stroke_opacity() == pytest.approx(0.5)
    assert rings.get_stroke_color() == BLUE
    assert sector.get_fill_color() == BLUE
    assert sector.get_fill_opacity() == pytest.approx(0.2)
    assert custom.get_fill_opacity() == pytest.approx(0.5)
    assert len(link.selection("F#")) == 1
    assert len(link.selection(61)) == 1


@pytest.mark.parametrize(
    "option",
    [
        {"match": "tone"},
        {"attack": 0},
        {"release": float("inf")},
        {"ring_scale": -1},
        {"sector_opacity": 1.1},
        {"opacity": -1},
    ],
)
def test_bad_options(option):
    with pytest.raises(ValueError):
        MusicLink(**option)
