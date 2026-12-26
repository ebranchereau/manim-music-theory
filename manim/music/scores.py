"""Small score adapters. Return ordinary MusicTimeline objects, with no renderer state."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from math import isclose
from pathlib import Path
from zipfile import ZipFile

from .theory import STANDARD_TUNING, GuitarNote, _tuning
from .timing import MusicEvent, MusicTimeline


class _Part:
    """Collect a selected part in quarter-note units and join written ties."""

    def __init__(self, bpm):
        self.tempos = {0: bpm}
        self.meter = None
        self.events = []
        self.latest = {}

    def time(self, meter):
        if self.meter is not None and self.meter != meter:
            raise ValueError("Select music with one fixed time signature")
        self.meter = meter

    def add(self, event, tied=False):
        if tied:
            i = self.latest.get(event.note)
            if i is None or not isclose(self.events[i].end, event.start, abs_tol=1e-8):
                raise ValueError("Tie continuation needs a matching previous note")
            self.events[i] = replace(
                self.events[i], beats=self.events[i].beats + event.beats
            )
        else:
            self.latest[event.note] = len(self.events)
            self.events.append(event)

    def finish(self, bpm, spread, length):
        if not self.events:
            raise ValueError("No events in the selected part or voice")
        events = []
        end = 0
        for e in sorted(self.events, key=lambda e: e.start):
            if e.start > end + 1e-8:
                events.append(MusicEvent(None, end, e.start - end))
            events.append(e)
            end = max(end, e.end)
        if length > end + 1e-8:
            events.append(MusicEvent(None, end, length - end))
        n, d = self.meter or (4, 4)
        tempo = self.tempos.pop(0)
        changes = tuple(sorted(self.tempos.items())) if bpm is None else ()
        phrase = MusicTimeline(
            events,
            bpm=tempo if bpm is None else bpm,
            tempo_changes=changes,
            beats_per_bar=n,
            beat_unit=d,
        )
        return phrase if spread is None else phrase.strum(phrase.picking, spread=spread)


def _xml(path):
    try:
        from defusedxml import ElementTree as ET
    except ImportError as exc:
        raise ImportError("MusicXML requires the scores extra") from exc

    def parse(data):
        root = ET.fromstring(data)
        for tag in root.iter():
            tag.tag = tag.tag.split("}")[-1]
        return root

    if Path(path).suffix.lower() != ".mxl":
        return parse(Path(path).read_bytes())
    # Read only the advertised score in memory. Never unpack arbitrary paths.
    with ZipFile(path) as archive:

        def read(name):
            if archive.getinfo(name).file_size > 32 * 1024 * 1024:
                raise ValueError("Compressed MusicXML entry exceeds 32 MiB")
            return parse(archive.read(name))

        descriptor = read("META-INF/container.xml").find(".//rootfile")
        if descriptor is None:
            raise ValueError("Missing MusicXML rootfile")
        return read(descriptor.attrib["full-path"])


def _pitch(element, prefix=""):
    letter = element.findtext(prefix + "step")
    octave = int(element.findtext(prefix + "octave"))
    alter = Fraction(element.findtext(prefix + "alter", "0"))
    if alter.denominator != 1:
        raise ValueError("Microtonal accidentals are unsupported")
    return (
        12 * (octave + 1)
        + {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[letter]
        + int(alter)
    )


def _xml_note(node, tuning, transpose):
    if node.find("rest") is not None:
        return None, None, None
    technical = node.find("notations/technical")
    finger = None
    stroke = None
    if technical is not None:
        fingering = technical.findtext("fingering")
        if fingering in ("1", "2", "3", "4", "T"):
            finger = 0 if fingering == "T" else int(fingering)
        for direction in ("down", "up"):
            if technical.find(direction + "-bow") is not None:
                stroke = direction
        string = technical.findtext("string")
        fret = technical.findtext("fret")
        if string is not None and fret is not None:
            return GuitarNote(int(string), int(fret), tuning), finger, stroke
    pitch = node.find("pitch")
    if pitch is None:
        raise ValueError("Choose a pitched MusicXML part")
    if technical is not None and technical.findtext("fingering") == "5":
        finger = 5
    return _pitch(pitch) + transpose, finger, None


def read_musicxml(
    path,
    *,
    part=0,
    voice=1,
    staff=1,
    bpm=None,
    tuning=None,
    transpose=None,
    spread=None,
):
    """Read one part, staff and voice of a partwise score."""
    root = _xml(path)
    if root.tag != "score-partwise":
        raise ValueError("Use score-partwise MusicXML")
    parts = root.findall("part")
    if type(part) is int and 0 <= part < len(parts):
        selected = parts[part]
    else:
        selected = next((p for p in parts if p.get("id") == part), None)
    if selected is None:
        raise ValueError("Unknown MusicXML part")
    if voice is None:
        candidates = {
            n.findtext("voice", "1")
            for n in selected.findall("measure/note")
            if n.findtext("staff", "1") == str(staff) and n.find("grace") is None
        }
        if len(candidates) != 1:
            raise ValueError(
                f"Choose one voice for staff {staff} from {sorted(candidates)}"
            )
        voice = candidates.pop()
    score = _Part(120)
    base = Fraction()
    divisions = 1
    meter = (4, 4)
    shift = 0
    pitches = list(STANDARD_TUNING)
    capo = 0
    explicit = _tuning(tuning) if tuning is not None else None
    for measure in selected.findall("measure"):
        cursor = previous = extent = Fraction()
        for item in measure:
            if item.tag == "attributes":
                divisions = int(item.findtext("divisions", str(divisions)))
                if divisions <= 0:
                    raise ValueError("Divisions must be positive")
                time = item.find("time")
                if time is not None:
                    meter = int(time.findtext("beats")), int(time.findtext("beat-type"))
                trans = item.find("transpose")
                if trans is not None:
                    shift = int(trans.findtext("chromatic", "0")) + 12 * int(
                        trans.findtext("octave-change", "0")
                    )
                for details in item.findall("staff-details"):
                    if details.get("number", "1") != str(staff):
                        continue
                    capo = int(details.findtext("capo", "0"))
                    for string in details.findall("staff-tuning"):
                        line = int(string.get("line"))
                        if not 1 <= line <= 6:
                            raise ValueError("Use six-string tab")
                        pitches[6 - line] = _pitch(string, "tuning-")
            elif item.tag in ("direction", "sound"):
                sound = item if item.tag == "sound" else item.find("sound")
                tempo = None
                if sound is not None and sound.get("tempo"):
                    tempo = float(sound.get("tempo"))
                elif (
                    mark := item.find("direction-type/metronome")
                ) is not None and mark.findtext("per-minute"):
                    unit = {
                        "whole": 4,
                        "half": 2,
                        "quarter": 1,
                        "eighth": 0.5,
                        "16th": 0.25,
                    }[mark.findtext("beat-unit")]
                    tempo = (
                        float(mark.findtext("per-minute"))
                        * unit
                        * (2 - 2 ** (-len(mark.findall("beat-unit-dot"))))
                    )
                if tempo is not None:
                    offset = Fraction(item.findtext("offset", "0")) / divisions
                    score.tempos[float(base + cursor + offset)] = tempo
            elif item.tag in ("backup", "forward"):
                cursor += (
                    Fraction(item.findtext("duration"))
                    / divisions
                    * (1 if item.tag == "forward" else -1)
                )
                extent = max(extent, cursor)
            elif item.tag == "note" and item.find("grace") is None:
                duration = Fraction(item.findtext("duration")) / divisions
                if item.find("chord") is None:
                    previous = cursor
                    cursor += duration
                extent = max(extent, previous + duration)
                if item.findtext("voice", "1") != str(voice) or item.findtext(
                    "staff", "1"
                ) != str(staff):
                    continue
                note, finger, stroke = _xml_note(
                    item,
                    explicit or tuple(p + capo for p in pitches),
                    shift if transpose is None else transpose,
                )
                tied = any(
                    t.get("type") in ("stop", "continue")
                    for t in item.findall("tie") + item.findall("notations/tied")
                )
                score.add(
                    MusicEvent(
                        note,
                        float(base + previous),
                        float(duration),
                        finger=finger,
                        stroke=stroke,
                    ),
                    tied,
                )
        score.time(meter)
        base += extent or Fraction(4 * meter[0], meter[1])
    return score.finish(bpm, spread, float(base))


def read_guitar_pro(path, *, track=0, voice=0, bpm=None, tuning=None, spread=None):
    """Import six-string GP3, GP4 or GP5, following the written measure order."""
    try:
        import guitarpro
    except ImportError as exc:
        raise ImportError("Guitar Pro requires the scores extra") from exc
    if Path(path).suffix.lower() not in (".gp3", ".gp4", ".gp5"):
        raise ValueError("Use a GP3, GP4 or GP5 file")
    song = guitarpro.parse(str(path))
    if (
        type(track) is not int
        or not 0 <= track < len(song.tracks)
        or type(voice) is not int
        or voice not in (0, 1)
    ):
        raise ValueError("Choose a zero-based track and voice 0 or 1")
    part = song.tracks[track]
    if part.isPercussionTrack or len(part.strings) != 6:
        raise ValueError("Choose a six-string guitar track")
    pitches = _tuning(
        tuning if tuning is not None else [s.value + part.offset for s in part.strings]
    )
    score = _Part(song.tempo)
    tick = guitarpro.models.Duration.quarterTime
    base = 0
    for measure in part.measures:
        signature = measure.timeSignature
        score.time((signature.numerator, signature.denominator.value))
        beats = measure.voices[voice].beats
        if not beats:
            score.add(MusicEvent(None, base / tick, measure.length / tick))
        for beat in beats:
            if beat.status.name == "empty":
                continue
            start = (base + beat.startInMeasure) / tick
            duration = beat.duration.time / tick
            change = beat.effect.mixTableChange
            if change and change.tempo:
                score.tempos[start] = change.tempo.value
            if beat.status.name == "rest" or not beat.notes:
                score.add(MusicEvent(None, start, duration))
                continue
            stroke = next(
                (
                    d.name
                    for d in (beat.effect.stroke.direction, beat.effect.pickStroke)
                    if d.name != "none"
                ),
                None,
            )
            for note in beat.notes:
                if note.type.name == "dead":
                    raise ValueError("Dead notes require manual percussion mapping")
                pos = GuitarNote(note.string, note.value, pitches)
                finger = note.effect.leftHandFinger.value
                score.add(
                    MusicEvent(
                        pos,
                        start,
                        duration,
                        note.velocity / 127,
                        finger=finger if 0 <= finger <= 4 else None,
                        stroke=stroke,
                    ),
                    note.type.name == "tie",
                )
        base += measure.length
    return score.finish(bpm, spread, base / tick)
