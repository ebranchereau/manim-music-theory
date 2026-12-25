"""Integration across hand motion, score readers, setup, tab and sound."""

from zipfile import ZipFile

import numpy as np
import pytest

from manim import (
    DADGAD,
    DROP_D,
    LIGHT_PINK,
    ChordDiagram,
    FingeringHand,
    Fretboard,
    GuitarNote,
    InstrumentTrack,
    Metronome,
    MusicEvent,
    MusicLink,
    MusicScene,
    MusicTimeline,
    PickingHand,
    Scale,
    Slide,
    render_audio,
)
from manim.music.performance import _FollowMusic
from manim.scene.audio_mixer import SAMPLE_RATE


def chord():
    return ChordDiagram("Dm", positions="000231", tuning=DROP_D[::-1], fingers="000231")


def test_drop_d_integrates_chart_board_zoom_boxes_and_slide():
    board = Fretboard(tuning=DROP_D)
    assert board.note(6, 0).midi == 38
    assert board.labels[-1].text == "D"
    assert len(chord().fret_markers(board)) == 6
    scale = Scale("A", "minor_pentatonic", box=1)
    assert scale.box_notes(tuning=DROP_D)[0] == board.note(6, 7)
    board.set_pattern(scale).set_fret_range(1, 12)
    assert {m.note for m in board.markers} == set(scale.box_notes(tuning=DROP_D))
    marker = board.marker(board.note(6, 5))
    motion = Slide(board, marker, 7)
    motion.begin()
    motion.finish()
    assert marker.note == board.note(6, 7)
    assert marker.note.name == "A"
    with pytest.raises(ValueError, match="tuning"):
        board.marker(GuitarNote(6, 2))
    with pytest.raises(ValueError):
        Fretboard(tuning=(40, 45))


@pytest.mark.parametrize(
    ("n", "d", "count"),
    [
        (2, 4, 8),
        (3, 4, 12),
        (5, 8, 10),
        (6, 8, 12),
        (7, 8, 14),
        (3, 2, 24),
        (5, 16, 10),
    ],
)
def test_meters_keep_quarter_clock_and_bar_positions(n, d, count):
    timeline = MusicTimeline.from_notes(
        [GuitarNote(1, 1)] * count,
        beats=0.5 if d != 16 else 0.25,
        beats_per_bar=n,
        beat_unit=d,
        bpm=60,
    )
    tab = timeline.to_tab(window_beats=timeline.bar_beats)
    assert len(tab.barlines) == 2
    assert timeline.duration == 2 * n * 4 / d
    assert timeline.pulse_beats == 4 / d
    tab.seek(timeline.beats)
    np.testing.assert_allclose(
        tab.playhead(2 * timeline.beats), tab.end_bar.get_center(), atol=1e-8
    )
    if (n, d) == (6, 8):
        assert len(tab.beams) == 4
        click = render_audio(timeline, click=True, instrument=None, accents=(0, 3))
        nonzero = np.flatnonzero(click)
        hits = nonzero[np.r_[True, np.diff(nonzero) > 1000]]
        np.testing.assert_array_equal(hits, 1 + np.arange(12) * SAMPLE_RATE // 2)
        follow = _FollowMusic(timeline, None, tab, Metronome(n))
        follow.interpolate(0.27)
        assert follow.lights[3].get_fill_opacity() > 0.7


def test_strumming_follows_string_distance_and_keeps_written_chord():
    shape = chord()
    simultaneous = shape.to_timeline(beats=3, beats_per_bar=6, beat_unit=8)
    down = simultaneous.strum("down", spread=0.5)
    up = simultaneous.strum("up", spread=0.5)
    assert down.beats == 3
    assert down.to_tab().columns == 1
    assert len(down.to_tab().picking) == 1
    assert up.picking == ("up",)
    assert [e.delay for e in down.events] == pytest.approx([0, 0.1, 0.2, 0.3, 0.4, 0.5])
    assert [e.delay for e in up.events] == pytest.approx([0.5, 0.4, 0.3, 0.2, 0.1, 0])
    assert len(list(up._active_notes(0.15))) == 2
    assert all(e.delay == 0 for e in simultaneous.events)
    assert not np.array_equal(render_audio(up), render_audio(down))
    with pytest.raises(ValueError):
        simultaneous.strum(spread=3)
    with pytest.raises(ValueError):
        simultaneous.strum("sideways")
    with pytest.raises(ValueError):
        simultaneous.strum(["up", "down"])


@pytest.mark.parametrize("mirror", [False, True])
def test_pick_contact_and_finger_levels_after_transforms(mirror):
    timeline = chord().to_timeline(
        beats=2, bpm=60, direction="down", spread=0.5, tempo_changes=((0.26, 90),)
    )
    pick = PickingHand(mirror=mirror, treble_on_top=mirror).scale(0.7).rotate(0.15)
    hand = FingeringHand(mirror=mirror, active_color=LIGHT_PINK)
    strokes = pick.follow(timeline)
    fingers = hand.follow(timeline)
    for i in [3, 0, 5, 4, 1]:
        strokes.interpolate(timeline.seconds_at(i * 0.1) / timeline.duration)
        np.testing.assert_allclose(
            pick.pick.get_start(), pick.strings[i].get_center(), atol=1e-8
        )
    fingers.interpolate(0.55)
    assert [p.get_color() == LIGHT_PINK for p in hand.pads] == [
        False,
        True,
        True,
        True,
        False,
    ]
    fingers.interpolate(1)
    assert not any(p.get_color() == LIGHT_PINK for p in hand.pads)


def test_instrument_parts_follow_master_tempo_and_speed():
    lead = MusicTimeline.from_notes([None] * 4, bpm=60, tempo_changes=((2, 120),))
    bass = MusicTimeline.from_notes([38, 45], bpm=30)
    mix = render_audio(
        lead, instrument=None, parts=[InstrumentTrack(bass, beat=2)], speed=2
    )
    assert len(mix) == SAMPLE_RATE * 1.5
    assert not mix[:SAMPLE_RATE].any()
    assert mix[SAMPLE_RATE:].any()
    with pytest.raises(ValueError):
        render_audio(lead, parts=[InstrumentTrack(bass, beat=3)])


def test_hand_performance_with_scrolling_tempo_and_rest(dry_run):
    board = Fretboard(tuning=DADGAD)
    notes = [board.note(6, 2), None, board.note(3, 3)]
    phrase = MusicTimeline.from_notes(
        notes, fingers=[1, None, 2], beats_per_bar=3, tempo_changes=((1, 90),), bpm=60
    ).strum(["down", None, "up"])
    tab = phrase.to_tab(window_beats=2)
    pick = PickingHand(show_hand=False, show_labels=False)
    hand = FingeringHand(show_labels=False)
    scene = MusicScene()
    scene.add(board, tab, pick, hand)
    scene.perform(
        phrase,
        tab=tab,
        hand=hand,
        picking_hand=pick,
        board=board,
        instrument=None,
        link=MusicLink(tab),
        speed=2,
    )
    assert scene.time == pytest.approx(phrase.duration / 2, abs=0.05)
    assert tab._beat == pytest.approx(3)


@pytest.mark.parametrize("suffix", ["gp3", "gp4", "gp5"])
def test_guitar_pro_roundtrip(tmp_path, suffix):
    gp = pytest.importorskip("guitarpro")
    g = gp.models
    song = g.Song()
    song.tempo = 86
    track = song.tracks[0]
    track.strings[-1].value = 38
    measure = track.measures[0]
    measure.timeSignature.numerator = 3
    v = measure.voices[0]
    for i in range(3):
        beat = g.Beat(v, status=g.BeatStatus.normal if i != 1 else g.BeatStatus.rest)
        if i != 1:
            beat.notes = [
                g.Note(beat, type=g.NoteType.normal, string=s, value=2) for s in (6, 5)
            ]
        v.beats.append(beat)
    path = tmp_path / f"example.{suffix}"
    gp.write(song, str(path))
    phrase = MusicTimeline.from_guitar_pro(path)
    assert phrase.beats_per_bar == 3
    assert phrase.bpm == 86
    # Simultaneous tones can be serialized in either string order.
    assert phrase.tuning == DROP_D
    assert {(e.start, e.midi) for e in phrase.events} == {
        (0, 40),
        (0, 47),
        (1, None),
        (2, 40),
        (2, 47),
    }
    assert len(phrase.to_tab().numbers) == 4
    with pytest.raises(ValueError):
        MusicTimeline.from_guitar_pro(path, track=1)


@pytest.mark.parametrize("container", [False, True])
def test_musicxml_ties_chords_tuning_tempo_and_staff(tmp_path, container):
    pytest.importorskip("defusedxml")
    data = """<score-partwise xmlns="http://www.musicxml.org/ns/musicxml"><part id="P1"><measure number="1">
    <attributes><divisions>2</divisions><time><beats>3</beats><beat-type>4</beat-type></time>
    <staff-details><staff-tuning line="1"><tuning-step>D</tuning-step><tuning-octave>2</tuning-octave></staff-tuning></staff-details>
    </attributes><direction><sound tempo="80"/></direction>
    <note><duration>2</duration><notations><technical><string>6</string><fret>0</fret><down-bow/></technical></notations></note>
    <note><chord/><duration>2</duration><notations><technical><string>5</string><fret>0</fret></technical></notations></note>
    <note><rest/><duration>2</duration></note>
    <note><duration>2</duration><tie type="start"/><notations><technical><string>4</string><fret>2</fret><fingering>2</fingering></technical></notations></note>
    <backup><duration>6</duration></backup>
    <note><pitch><step>A</step><octave>4</octave></pitch><duration>6</duration><staff>2</staff></note></measure>
    <measure number="2"><direction><sound tempo="100"/></direction>
    <note><duration>2</duration><tie type="stop"/><notations><technical><string>4</string><fret>2</fret></technical></notations></note>
    <note><rest/><duration>4</duration></note></measure></part></score-partwise>"""
    path = tmp_path / ("piece.mxl" if container else "piece.musicxml")
    if container:
        with ZipFile(path, "w") as archive:
            archive.writestr(
                "META-INF/container.xml",
                '<container><rootfiles><rootfile full-path="part.xml"/></rootfiles></container>',
            )
            archive.writestr("part.xml", data)
    else:
        path.write_text(data)
    phrase = MusicTimeline.from_musicxml(path, part="P1", spread=0.14)
    assert phrase.beats == 6
    assert phrase.bar_beats == 3
    assert phrase.bpm == 80
    assert phrase.tempo_changes == ((3, 100),)
    assert [e.midi for e in phrase.events] == [38, 45, None, 52, None]
    assert phrase.events[1].delay == pytest.approx(0.14)
    assert phrase.events[3].beats == 2
    assert phrase.events[3].finger == 2
    assert len(phrase.to_tab().ties) == 1
    upper = MusicTimeline.from_musicxml(path, staff=2, transpose=-12, bpm=72)
    assert upper.beats == 6
    assert upper.events[0].midi == 57
    assert upper.bpm == 72
    assert not upper.tempo_changes


def test_picking_diagram_defaults_to_strums_and_rewinds():
    phrase = MusicTimeline(
        (
            MusicEvent(GuitarNote(6, 5), 0),
            MusicEvent(GuitarNote(4, 2), 1),
            MusicEvent(GuitarNote(5, 3), 1),
            MusicEvent(GuitarNote(2, 1), 2),
        )
    ).strum()
    pick = PickingHand()
    animation = pick.follow(phrase)
    for t, visible in [(0.1, 0), (0.45, 1), (0.9, 0), (0.4, 1), (0, 0)]:
        animation.interpolate(t)
        assert pick.pick.get_fill_opacity() == visible
        assert pick.strings[0].get_stroke_opacity() == pytest.approx(0.74 * visible)
    single = PickingHand(strums_only=False)
    single.follow(phrase).interpolate(0)
    assert single.pick.get_fill_opacity() == 1
