"""Offscreen 3D guitar for Cairo scenes, with a vector fretboard handoff."""

from __future__ import annotations

from dataclasses import astuple, dataclass, replace
from math import asin, atan, pi, sin

import numpy as np
from PIL import Image
from scipy.interpolate import PchipInterpolator

from manim import config
from manim.animation.animation import Animation
from manim.animation.composition import AnimationGroup
from manim.animation.fading import FadeIn
from manim.mobject.types.image_mobject import ImageMobject
from manim.utils.rate_functions import linear, smooth

from . import palette
from ._acoustic.grip import GripTrack, grip, travel, validate_motion
from ._acoustic.model import HOLE, string_y, wire
from .audio import Instrument
from .theory import GuitarNote


def _ease(t, start=0, end=1):
    u = min(1.0, max(0.0, (t - start) / (end - start)))
    return u * u * (3 - 2 * u)


@dataclass(frozen=True)
class _View:
    yaw: float
    tilt: float
    roll: float
    span: float
    target: tuple
    depth: float

    def __post_init__(self):
        if (
            len(self.target) != 3
            or not np.isfinite(
                [self.yaw, self.tilt, self.roll, self.span, *self.target, self.depth]
            ).all()
            or self.span <= 0
            or self.depth <= 0
        ):
            raise ValueError("Use finite camera values and positive span and depth")

    def toward(self, other, t):
        def mix(a, b):
            return a + (b - a) * t

        return _View(
            mix(self.yaw, other.yaw),
            mix(self.tilt, other.tilt),
            mix(self.roll, other.roll),
            self.span * (other.span / self.span) ** t,
            tuple(mix(a, b) for a, b in zip(self.target, other.target, strict=True)),
            1 / mix(1 / self.depth, 1 / other.depth),
        )


def _angle(string):
    # The pick rotates about (-42, 18), passing (-18, 0) at rest.
    return atan(18 / 24) + asin((string_y(string, HOLE) - 18) / 30)


def _strokes(music, swing):
    """Fit the pick's path through the six sounding onsets of each strum."""
    groups = {}
    for event in music.events:
        if event.note is None:
            continue
        if not isinstance(event.note, GuitarNote) or not event.stroke:
            raise ValueError("Use a guitar timeline with .strum() for the player")
        groups.setdefault(event.start, []).append(event)
    if not groups or not np.isfinite(swing) or swing < 0:
        raise ValueError("Use at least one stroke and a nonnegative follow-through")
    keys = {}
    previous = 0.0
    for events in groups.values():
        events.sort(key=lambda e: e.attack)
        sign = 1 if events[0].stroke == "down" else -1
        start = events[0].attack
        end = events[-1].attack
        stop = min(e.end for e in events)
        if start < previous or end >= stop:
            raise ValueError("Strum attacks must not overlap")
        first = _angle(events[0].note.string)
        last = _angle(events[-1].note.string)
        if start > previous:
            keys[max(previous, start - 0.25)] = first + sign * swing
        if end == start:
            # Even a simultaneous chord needs a short crossing.
            end = min(start + 0.11, stop)
            keys[start] = first
            keys[end] = last
        else:
            for e in events:
                keys[e.attack] = _angle(e.note.string)
        previous = min(end + 0.12, stop)
        keys[previous] = last - sign * swing
    times = sorted(keys)
    return PchipInterpolator(times, [keys[t] for t in times])


class Guitar3D(ImageMobject):
    """Transparent 3D viewport with a centimetre camera and angles in radians.

    Use a standard Cairo scene. The player starts on the supplied chord.
    A strummed MusicTimeline drives both arms with follow().
    """

    _max_frets = 20
    _electric = None
    instrument = Instrument.GUITAR

    def __init__(
        self,
        *,
        player=False,
        hand_view=False,
        chord="Em",
        fret_offset=0.45,
        finger_radius=0.47,
        finger_colors=None,
        capo=0,
        top="#253F4D",
        sides=palette.BOARD,
        fingerboard=palette.BOARD,
        binding=palette.BLUE,
        hardware=palette.BRASS,
        strings=palette.PAPER,
        pickguard=palette.BOARD,
        frets=20,
        skin="#C58562",
        hair="#30212B",
        shirt="#357881",
        trousers="#233049",
        yaw=None,
        tilt=None,
        roll=0.15,
        span=None,
        target=None,
        depth=240,
        light=(0.32, 0.68, 1.0),
        grain=0.0,
        samples=4,
        resolution=None,
        **kwargs,
    ):
        if type(frets) is not int or not 12 <= frets <= self._max_frets:
            raise ValueError(f"Choose 12 to {self._max_frets} frets for this body")
        if samples not in (0, 2, 4, 8):
            raise ValueError("Use 0, 2, 4 or 8 samples")
        if (
            len(light) != 3
            or not np.isfinite([*light, grain]).all()
            or not np.linalg.norm(light)
            or grain < 0
        ):
            raise ValueError("Supply a nonzero light direction and nonnegative grain")
        if not 0.11 <= fret_offset <= 0.89 or not 0.25 <= finger_radius <= 0.7:
            raise ValueError(
                "Use fret_offset in [.11,.89] and finger_radius in [.25,.7]"
            )
        if type(capo) is not int or not 0 <= capo < frets:
            raise ValueError("Capo must be on the rendered neck")
        self._grip_config = {
            "capo": capo,
            "frets": frets,
            "offset": fret_offset,
            "radius": finger_radius,
        }
        self._colors = tuple((int(i), c) for i, c in (finger_colors or {}).items())
        if any(i not in range(1, 5) for i, _ in self._colors):
            raise ValueError("Choose colors for fingers 1 through 4")
        self.fret_count = frets
        self._style = tuple(
            {
                "electric": self._electric,
                "top": top,
                "sides": sides,
                "fingerboard": fingerboard,
                "binding": binding,
                "hardware": hardware,
                "strings": strings,
                "pickguard": pickguard,
                "frets": frets,
            }.items()
        )
        self._player = (
            tuple(
                {
                    "skin": skin,
                    "hair": hair,
                    "shirt": shirt,
                    "trousers": trousers,
                }.items()
            )
            if player
            else None
        )
        self._hand_view = hand_view
        if hand_view:
            if not player:
                raise ValueError("Set player=True for the fretting hand view")
            resolution = resolution or (config.pixel_height, config.pixel_height)
            if resolution[0] != resolution[1]:
                raise ValueError("Use a square resolution for hand_view")
            span = 18 if span is None else span
            target = (0, -1.45, 0) if target is None else target
            tilt = -0.19 if tilt is None else tilt
            yaw = 0.06 if yaw is None else yaw
        self._light = tuple(light)
        self._grain = grain
        self._resolution = tuple(
            resolution or (config.pixel_width, config.pixel_height)
        )
        w, h = self._resolution
        if any(type(x) is not int or x < 1 for x in (w, h)):
            raise ValueError("Use positive integer pixel dimensions")
        self._samples = samples
        self._view = _View(
            (-0.1 if player else -0.27) if yaw is None else yaw,
            (-0.1 if player else -0.26) if tilt is None else tilt,
            roll,
            max(122, (96 if player else 68) * w / h) if span is None else span,
            ((-2, 11, 0) if player else (-1, -3, 0))
            if target is None
            else tuple(target),
            depth,
        )
        self._pose = (_angle(6), -0.21, 1.0)
        self._grip = self._chord_grip(chord) if player else None
        super().__init__(self._frame(self._view), **kwargs)
        self.scale_to_fit_width(
            0.54 * config.frame_height if hand_view else config.frame_width
        )

    def _frame(self, view, player_alpha=1.0, **options):
        from ._acoustic.render import renderer

        render = renderer(*self._resolution, self._samples)
        hand, nod, blink = self._pose

        if self._hand_view:
            x, y, z = view.target
            view = replace(view, target=(x + self._grip.palm, y, z))

        def draw(hide):
            return render.draw(
                self._style,
                self._player,
                astuple(view),
                light=self._light,
                grain=self._grain,
                grip=self._grip,
                lens=self._hand_view,
                radius=self._grip_config["radius"],
                colors=self._colors,
                hand=hand,
                nod=nod,
                blink=blink,
                hide_player=hide,
                **options,
            )

        if self._player and 0 < player_alpha < 1:
            return np.array(
                Image.blend(
                    Image.fromarray(draw(True)),
                    Image.fromarray(draw(False)),
                    player_alpha,
                )
            )
        return draw(player_alpha == 0)

    def _show(self, view, opacity=1.0, **options):
        pixels = self._frame(view, **options)
        self.orig_alpha_pixel_array = pixels[:, :, 3].copy()
        pixels[:, :, 3] = self.orig_alpha_pixel_array * opacity
        self.pixel_array = pixels

    def orbit(
        self,
        *,
        yaw=None,
        tilt=None,
        roll=None,
        span=None,
        target=None,
        depth=None,
        run_time=2.0,
        rate_func=smooth,
    ):
        """Animate the view, retaining omitted values at the start of playback."""
        camera = {
            "yaw": yaw,
            "tilt": tilt,
            "roll": roll,
            "span": span,
            "target": target,
            "depth": depth,
        }
        return _Orbit(
            self,
            {k: v for k, v in camera.items() if v is not None},
            run_time=run_time,
            rate_func=rate_func,
        )

    def _chord_grip(self, chord):
        from .chords import ChordDiagram

        if not self._player:
            raise ValueError("Set player=True to move the hand")
        chart = (
            chord
            if isinstance(chord, ChordDiagram)
            else ChordDiagram(chord, capo=self._grip_config["capo"])
        )
        return grip(
            chart.to_timeline().events, **{**self._grip_config, "capo": chart.capo}
        )

    def set_chord(self, chord):
        """Set a still pose from a chord name, Chord or ChordDiagram."""
        self._grip = self._chord_grip(chord)
        self._show(self._view)
        return self

    def change_chord(
        self, chord, *, lift=1.35, stagger=0.14, run_time=0.65, rate_func=linear
    ):
        """Move to a new shape without strumming, keeping shared fingers down."""
        return _ChangeGrip(
            self,
            self._chord_grip(chord),
            lift,
            stagger,
            run_time=run_time,
            rate_func=rate_func,
        )

    def follow(
        self,
        music,
        *,
        swing=0.065,
        nod=0.045,
        blink_beats=(2.6,),
        camera=None,
        transition=0.48,
        lift=1.35,
        stagger=0.14,
    ):
        """Play both hands. Transition is measured in beats, lift in cm."""
        if not self._player:
            raise ValueError(f"Use {type(self).__name__}(player=True) to follow strums")
        track = GripTrack(
            music,
            transition=transition,
            lift=lift,
            stagger=stagger,
            **self._grip_config,
        )
        return _Strum(self, music, swing, nod, tuple(blink_beats), camera or {}, track)

    def to_fretboard(
        self,
        board,
        *,
        run_time=4.2,
        dissolve=0.21,
        clockwise=False,
        sweep=0.32,
        rate_func=linear,
    ):
        """Fly to a six-string Fretboard, leaving it in the scene for playback."""
        if self._hand_view:
            raise ValueError("Use the full guitar view for to_fretboard()")
        if len(board.strings) != 6 or board.last_fret > self.fret_count:
            raise ValueError("Use six strings and a range inside the model's frets")
        if not np.allclose(board.strings[0].get_unit_vector(), [1.0, 0.0, 0.0]):
            raise ValueError("Use a horizontal fretboard with the nut on the left")
        if not 0 < dissolve < 0.5:
            raise ValueError("Dissolve must be between zero and half the transition")
        return AnimationGroup(
            _Unfold(self, board, dissolve, clockwise, sweep),
            FadeIn(board, rate_func=lambda t: _ease(t, 1 - dissolve, 1)),
            run_time=run_time,
            rate_func=rate_func,
        )


class AcousticGuitar(Guitar3D):
    """Hollow-body steel-string instrument with a round sound hole and rosette."""


class _Orbit(Animation):
    def __init__(self, guitar, camera, **kwargs):
        self.camera = camera
        super().__init__(guitar, **kwargs)

    def begin(self):
        self.start = self.mobject._view
        self.end = replace(self.start, **self.camera)
        super().begin()

    def interpolate_mobject(self, alpha):
        view = self.start.toward(self.end, self.rate_func(alpha))
        self.mobject._view = view
        self.mobject._show(view)


class _ChangeGrip(Animation):
    def __init__(self, guitar, target, lift, stagger, **kwargs):
        validate_motion(lift, stagger)
        self.target = target
        self.lift = lift
        self.stagger = stagger
        super().__init__(guitar, **kwargs)

    def interpolate_mobject(self, alpha):
        g = self.mobject
        g._grip = travel(
            self.starting_mobject._grip,
            self.target,
            self.rate_func(alpha),
            lift=self.lift,
            stagger=self.stagger,
        )
        g._show(g._view)


class _Strum(_Orbit):
    def __init__(self, guitar, music, swing, nod, blinks, camera, track):
        self.track = track
        self.music = music
        self.motion = _strokes(music, swing)
        self.nod = nod
        self.blinks = blinks
        super().__init__(guitar, camera, run_time=music.duration)

    def interpolate_mobject(self, alpha):
        beat = self.music.beat_at(alpha * self.music.duration)
        self.mobject._grip = self.track.at(beat)
        t = np.clip(beat, self.motion.x[0], self.motion.x[-1])
        blink = min([1.0, *[_ease(abs(beat - b), 0, 0.14) for b in self.blinks]])
        self.mobject._pose = (
            float(self.motion(t)),
            -0.21 - self.nod * sin(pi * beat),
            blink,
        )
        super().interpolate_mobject(alpha)


class _Unfold(Animation):
    def __init__(self, guitar, board, dissolve, clockwise, sweep):
        self.sweep = sweep
        self.board = board
        self.cut = 1 - dissolve
        self.direction = -1 if clockwise else 1
        super().__init__(guitar, remover=True, rate_func=linear)

    def begin(self):
        g, b = self.mobject, self.board
        start, end = b.strings[0].get_start(), b.strings[-1].get_end()
        self.pan = 2 * ((start + end) / 2 - g.get_center())[:2] / [g.width, g.height]
        lo, hi = wire(b.last_fret), wire(b.first_fret - 1)
        self.bounds = (lo, hi)
        self.start = g._view
        self.end = _View(
            0,
            0,
            b.strings[0].get_angle() + self.direction * pi,
            (hi - lo) * g.width / b.strings[0].get_length(),
            ((lo + hi) / 2, 0, 1.27),
            1e8,
        )
        self.height = g.height / np.linalg.norm(b.string_step())
        super().begin()

    def clean_up_from_scene(self, scene):
        super().clean_up_from_scene(scene)
        self.mobject.pixel_array = self.starting_mobject.pixel_array.copy()
        self.mobject.orig_alpha_pixel_array = (
            self.starting_mobject.orig_alpha_pixel_array.copy()
        )

    def interpolate_mobject(self, alpha):
        t = min(1.0, alpha / self.cut)
        g = self.mobject
        # The player leaves first. Keep the whole instrument in frame until
        # its body has faded, then turn the remaining playing surface.
        intro = 0.16 if g._player else 0.0
        stage = max(0.0, (t - intro) / (1 - intro))
        aspect = g.width / g.height
        whole = replace(
            self.start, span=max(122.0, 68 * aspect), target=(-1.0, -3.0, 0.0)
        )
        if g._player:
            whole = self.start.toward(whole, _ease(t, 0.13, 0.34))
        else:
            whole = self.start.toward(whole, _ease(stage, 0, 0.24))
        focus = _ease(stage, 0.20, 0.63)
        zoom = _ease(stage, 0.205, 1.0)
        view = whole.toward(self.end, zoom)
        roll = _ease(stage, 0.29, 0.985)
        arc = _ease(stage, 0.18, 0.52) * (1 - _ease(stage, 0.52, 0.9))
        # During the turn leave room above and below for the selected range.
        # Ease out of the turn before spreading the strings to diagram spacing.
        room = (self.bounds[1] - self.bounds[0] + 7.0) * aspect * 1.12
        turn = _ease(stage, 0.32, 0.55) * (1 - _ease(stage, 0.69, 0.97))
        view = replace(
            view,
            target=whole.toward(self.end, focus).target,
            span=view.span + turn * max(0.0, room - view.span),
            roll=whole.roll + (self.end.roll - whole.roll) * roll,
            yaw=view.yaw + self.sweep * arc,
            tilt=view.tilt - 0.45 * self.sweep * arc,
        )
        flat = _ease(stage, 0.68, 1.0)
        height = view.span / aspect
        g._show(
            view,
            opacity=1 - _ease(alpha, self.cut, 1),
            player_alpha=1 - _ease(t, 0, 0.16),
            flatten=flat,
            isolate=_ease(stage, 0.095 if g._player else 0.015, 0.275),
            trim=_ease(stage, 0.235, 0.63),
            bounds=self.bounds,
            vertical_span=height * (self.height / height) ** flat,
            pan=tuple(self.pan * _ease(stage, 0.76, 1)),
            even_frets=flat if self.board.uniform_frets else 0.0,
        )
