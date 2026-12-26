"""Translate guitar events into moving, string-accurate contact points."""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from itertools import groupby
from math import isfinite

from ..theory import GuitarNote
from .model import NUT, SCALE, string_y, wire


@dataclass(frozen=True)
class Pad:
    """Distal contact and the lower end of a possible barre, in centimetres."""

    x: float
    y: float
    z: float
    heel: float
    pressure: float = 1.0


@dataclass(frozen=True)
class Grip:
    palm: float
    pads: tuple[Pad, ...]  # thumb, index, middle, ring, little


def _assign(events, capo, frets):
    """Honor finger numbers first, then assign unlabelled stops in fret order."""
    fingers = {}
    pending = []
    strings = {}
    for e in events:
        if not isinstance(e.note, GuitarNote):
            raise ValueError("The player needs GuitarNote positions")
        s, f = e.note.string, e.note.fret
        if not capo <= f <= frets or s in strings:
            raise ValueError("Use one position per string, between capo and last fret")
        strings[s] = f
        if f == capo:
            continue
        if e.finger is None:
            pending.append((f, -s))
            continue
        fingers.setdefault(e.finger, []).append((s, f))
    if pending and not fingers:
        # Keep the stock diagram's finger numbers on unlabelled open chords.
        from ..chords import _OPEN

        for pattern, fingering in _OPEN.values():
            if strings == {
                6 - i: int(n) + capo for i, n in enumerate(pattern) if n != "x"
            }:
                for f, neg_s in pending:
                    fingers.setdefault(int(fingering[6 + neg_s]), []).append(
                        (-neg_s, f)
                    )
                pending = []
                break
    for f, neg_s in sorted(pending):
        s = -neg_s
        free = [i for i in range(1, 5) if i not in fingers]
        if free:
            fingers[free[0]] = [(s, f)]
        else:
            same = next(
                (i for i, stops in fingers.items() if i and stops[0][1] == f), None
            )
            if same is None:
                raise ValueError("Supply a playable voicing or explicit barre fingers")
            fingers[same].append((s, f))
    assigned = {}
    for i, stops in fingers.items():
        low, high = min(s for s, _ in stops), max(s for s, _ in stops)
        f = stops[0][1]
        if any(other != f for _, other in stops):
            raise ValueError("One finger cannot hold different frets")
        if any(strings.get(s, f) < f for s in range(low, high + 1)):
            raise ValueError("A barre would cover a lower or open note")
        if i == 0 and (low != high or low < 5):
            raise ValueError("Use the thumb on string 5 or 6")
        assigned[i] = (f, low, high)
    return assigned


def grip(events, *, capo, frets, offset, radius):
    stops = _assign(events, capo, frets)
    contacts = {}
    for i, (f, low, high) in stops.items():
        # Give each digit its own lane, even when other digits lift away.
        width = wire(f - 1) - wire(f)
        lane = 2.5 - i if i else 0
        fraction = max(0.11, min(0.89, offset + lane * min(0.235, 0.94 / width)))
        x = wire(f) + fraction * width
        z = 1.27 + 0.05 * (NUT - x) / SCALE + 0.044 + 0.006 * (high - 1) + radius
        contacts[i] = Pad(x, string_y(high, x), z, string_y(low, x))
    # Index nearest the nut, little finger nearest the body.
    base = (2.7, 2.85, 0.95, -0.95, -2.85)
    anchors = [pad.x - base[i] for i, pad in contacts.items()]
    palm = sum(anchors) / len(anchors) if anchors else wire(capo + 2)
    pads = []
    for i, dx in enumerate(base):
        rest_y = -3.85 if i else 2.85
        rest_z = 2.85 if i else -0.55
        pads.append(contacts.get(i, Pad(palm + dx, rest_y, rest_z, rest_y, 0.0)))
    return Grip(palm, tuple(pads))


def _smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def travel(a, b, t, *, lift, stagger):
    """Release, travel and settle. Keep common finger contacts planted."""
    if t <= 0 or a == b:
        return a
    if t >= 1:
        return b
    pads = []
    for i, (p, q) in enumerate(zip(a.pads, b.pads, strict=True)):
        if p == q:
            pads.append(p)
            continue
        phase = (t - max(i - 1, 0) * stagger / 3) / (1 - stagger)
        u = _smooth((phase - 0.1) / 0.8)
        arch = (
            lift
            * max(p.pressure, q.pressure)
            * _smooth(phase / 0.37)
            * _smooth((1 - phase) / 0.37)
        )
        pads.append(
            Pad(
                p.x + (q.x - p.x) * u,
                p.y + (q.y - p.y) * u,
                p.z + (q.z - p.z) * u + arch,
                p.heel + (q.heel - p.heel) * u,
                p.pressure + (q.pressure - p.pressure) * u,
            )
        )
    return Grip(a.palm + (b.palm - a.palm) * _smooth(t), tuple(pads))


def validate_motion(lift, stagger):
    if not isfinite(lift) or lift < 0 or not 0 <= stagger < 1:
        raise ValueError("Use nonnegative lift and a stagger in [0, 1)")


class GripTrack:
    """Seekable motion keyed to the same beats as MusicTimeline.strum."""

    def __init__(self, music, *, transition, lift, stagger, **config):
        validate_motion(lift, stagger)
        if not isfinite(transition) or transition <= 0:
            raise ValueError("Transition must be positive in beats")
        self.lift = lift
        self.stagger = stagger
        self.starts = []
        self.release = []
        self.poses = []
        previous_attack = 0.0
        for start, group in groupby(music.events, key=lambda e: e.start):
            notes = [e for e in group if e.note is not None]
            if not notes:
                continue
            self.starts.append(start)
            self.release.append(max(previous_attack, start - transition))
            self.poses.append(grip(notes, **config))
            previous_attack = max(e.attack for e in notes)
        if not self.poses:
            raise ValueError("A grip track needs guitar positions")

    def at(self, beat):
        k = bisect_right(self.starts, beat)
        if k == 0 or k == len(self.starts) or beat <= self.release[k]:
            return self.poses[max(0, k - 1)]
        t = (beat - self.release[k]) / (self.starts[k] - self.release[k])
        return travel(
            self.poses[k - 1], self.poses[k], t, lift=self.lift, stagger=self.stagger
        )
