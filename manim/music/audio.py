"""Render beat-timed notes into a single sound for Manim's scene mixer."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from math import ceil, isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

from manim._config import config
from manim.constants import TAU
from manim.scene.audio_mixer import SAMPLE_RATE

from .theory import GuitarNote
from .timing import MusicTimeline, _positive
from .tuning import PitchCurve, Temperament, _cycles, _max_ratio, pitch_frequency


@dataclass(frozen=True)
class AudioTrack:
    """An existing recording. Start at a beat and apply gains in decibels."""

    path: str | Path
    beat: float = 0
    gain: float = 0
    duck: float | None = None

    def __post_init__(self) -> None:
        if (
            not isfinite(self.beat)
            or not isfinite(self.gain)
            or (self.duck is not None and not isfinite(self.duck))
        ):
            raise ValueError("Recording offsets and gains must be finite")


@dataclass(frozen=True)
class Voiceover(AudioTrack):
    """Lower earlier tracks under the recorded narration by default."""

    duck: float | None = -9


def _pluck(midi, t, rng, offset=0.0, accent=0.0):
    """The lesson guitar. Offset in semitones can vary continuously during a note."""
    frequency = 440 * 2 ** ((midi + offset - 69) / 12)
    phase = TAU * np.cumsum(np.broadcast_to(frequency, t.shape)) / SAMPLE_RATE
    wave = np.zeros_like(t)
    highest = np.max(frequency)
    for partial in range(1, 21):
        # Pluck position, pickup response, and quicker decay of upper partials.
        if partial * highest >= SAMPLE_RATE / 2:
            break
        weight = np.sin(0.61 * partial) * np.sin(0.92 * partial) / partial**1.25
        wave += (
            weight
            * np.sin(partial * phase + 0.06 * partial)
            * (np.exp(-(0.83 + partial * 0.27) * t) + accent)
        )
    wave += 0.05 * rng.normal(size=len(t)) * np.exp(-95 * t)
    attack = 1 - np.exp(-850 * t)
    release = np.minimum(1, (t[-1] - t) / 0.045)
    return np.tanh(2.2 * wave) * attack * release


def _room(audio: np.ndarray, cutoff: float) -> np.ndarray:
    """The small-room reflection pattern shared by the guitar lessons."""
    audio = sosfilt(butter(3, cutoff, fs=SAMPLE_RATE, output="sos"), audio)
    dry = audio.copy()
    for delay, gain in [(0.037, 0.11), (0.079, 0.08), (0.147, 0.06), (0.245, 0.04)]:
        n = round(delay * SAMPLE_RATE)
        audio[n:] += gain * dry[:-n]
    return audio


class Instrument(StrEnum):
    """Built-in procedural voices. All play sounding MIDI pitch."""

    GUITAR = "guitar"
    PIANO = "piano"
    BASS = "bass"
    SYNTH = "synth"

    def _tone(
        self, midi: int, samples: int, rng: np.random.Generator, *, cents=0
    ) -> np.ndarray:
        t = np.arange(samples) / SAMPLE_RATE
        if self is Instrument.GUITAR:
            offset = (
                cents.at(t * SAMPLE_RATE / samples)
                if isinstance(cents, PitchCurve)
                else cents
            )
            return _pluck(midi, t, rng, offset=offset / 100)
        frequency = 440 * 2 ** ((midi - 69) / 12)
        phase = TAU * _cycles(cents, frequency, t, samples / SAMPLE_RATE)
        highest = frequency * _max_ratio(cents)
        if self is Instrument.PIANO:
            weights = (1, 0.52, 0.33, 0.15, 0.13, 0.06, 0.04)
            decay, attack, stretch = 1.38, 620, 0.00016
        elif self is Instrument.BASS:
            weights = (1, 0.36, 0.19, 0.09)
            decay, attack, stretch = 2.0, 410, 0.0
        else:
            weights = (1, 0.12, 0.17, 0.04, 0.05)
            decay, attack, stretch = 0.32, 140, 0.0
        tone = np.zeros_like(t)
        for k, weight in enumerate(weights, 1):
            partial = k * (1 + stretch * (k * k - 1))
            if partial * highest >= SAMPLE_RATE / 2:
                break
            tone += (
                weight
                * np.sin(partial * phase)
                * np.exp(-decay * (1 + 0.32 * (k - 1)) * t)
            )
        return (
            0.7 * tone * (1 - np.exp(-attack * t)) * np.minimum(1, (t[-1] - t) / 0.055)
        )


@dataclass(frozen=True)
class ElectricTone:
    """Plucked steel string sampled at a magnetic pickup, through a soft clipper.

    Position is a fraction of scale length measured from the bridge. Sustain
    is the fundamental decay time in seconds. Tone is the cabinet cutoff in Hz.
    """

    position: float = 0.19
    humbucker: bool = False
    drive: float = 0.38
    sustain: float = 2.4
    tone: float = 4300
    volume: float = 0.7

    def __post_init__(self):
        if not 0 < self.position < 0.5 or not 0 < self.tone < SAMPLE_RATE / 2:
            raise ValueError("Check pickup position and tone cutoff in Hz")
        _positive(self.sustain, "Sustain")
        if any(not isfinite(x) or x < 0 for x in (self.drive, self.volume)):
            raise ValueError("Drive and volume must be nonnegative and finite")

    def _tone(self, midi, samples, rng, *, cents=0):
        t = np.arange(samples) / SAMPLE_RATE
        f = pitch_frequency(midi)
        phase = TAU * _cycles(cents, f, t, samples / SAMPLE_RATE)
        highest = f * _max_ratio(cents)
        wave = np.zeros_like(t)
        for k in range(1, 31):
            if k * highest >= SAMPLE_RATE / 2:
                break
            # A second adjacent coil averages out some higher partials.
            pickup = np.sin(np.pi * k * self.position)
            if self.humbucker:
                pickup *= np.cos(np.pi * k * 0.0125)
            amplitude = pickup * np.sin(0.71 * k) / k**1.15
            wave += (
                amplitude
                * np.sin(k * phase)
                * np.exp(-t * (1 / self.sustain + 0.11 * (k - 1)))
            )
        wave += 0.023 * rng.normal(size=samples) * np.exp(-175 * t)
        onset = 1 - np.exp(-925 * t)
        return onset * np.minimum(1, (t[-1] - t) / 0.052) * wave

    def amplify(self, layer):
        # Apply the amp once to the complete chord so simultaneous notes interact.
        gain = 1 + 3 * self.drive
        return _room(np.tanh(gain * layer) * self.volume, self.tone)


@dataclass(frozen=True)
class HarmonicTone:
    """An additive voice. Weights start with the fundamental, then 2f, 3f, ..."""

    weights: tuple[float, ...] = (1,)
    reference_hz: float = 440
    attack: float = 0.025
    release: float = 0.09
    decay: float = 0
    volume: float = 0.6

    def __post_init__(self):
        weights = tuple(self.weights)
        if not any(weights) or not all(isfinite(w) for w in weights):
            raise ValueError(
                "Provide finite harmonic weights with at least one nonzero entry"
            )
        object.__setattr__(self, "weights", weights)
        _positive(self.reference_hz, "Reference frequency")
        if any(
            not isfinite(v) or v < 0
            for v in (self.attack, self.release, self.decay, self.volume)
        ):
            raise ValueError(
                "Envelope and volume values must be finite and nonnegative"
            )

    @classmethod
    def harmonic(cls, number: int, **kwargs) -> HarmonicTone:
        """Isolate a single one-based harmonic."""
        if type(number) is not int or number < 1:
            raise ValueError("Harmonic number must be a positive integer")
        return cls((0,) * (number - 1) + (1,), **kwargs)

    def partials(self, note: int | GuitarNote, *, cents: float | PitchCurve = 0):
        """Yield baseline partials that stay below Nyquist through the bend."""
        fundamental = pitch_frequency(note, reference_hz=self.reference_hz)
        highest = fundamental * _max_ratio(cents)
        for k, weight in enumerate(self.weights, 1):
            if weight and k * highest < SAMPLE_RATE / 2:
                yield k, k * fundamental, weight

    def envelope(self, seconds, duration):
        level = np.exp(-self.decay * seconds)
        if self.attack:
            level *= np.clip(seconds / self.attack, 0, 1)
        if self.release:
            level *= np.clip((duration - seconds) / self.release, 0, 1)
        return level

    def _tone(self, midi, samples, rng, *, cents=0):
        t = np.arange(samples) / SAMPLE_RATE
        sound = np.zeros_like(t)
        f = pitch_frequency(midi, reference_hz=self.reference_hz)
        phase = TAU * _cycles(cents, f, t, samples / SAMPLE_RATE)
        for k, _, weight in self.partials(midi, cents=cents):
            sound += weight * np.sin(k * phase)
        return (
            self.volume * sound * self.envelope(t, t[-1]) / sum(map(abs, self.weights))
        )


@dataclass(frozen=True)
class DrumKit:
    """Procedural kick, snare and closed hi-hat. Decays are in seconds."""

    kick_hz: float = 54
    kick_decay: float = 0.125
    kick_sweep: float = 105
    snare_hz: float = 188
    snare_decay: float = 0.067
    snare_noise: float = 0.36
    hat_decay: float = 0.032
    hat_cutoff: float = 6700

    def __post_init__(self):
        for value in (self.kick_decay, self.snare_decay, self.hat_decay):
            _positive(value, "Drum decay")
        for value in (self.kick_hz, self.snare_hz, self.hat_cutoff):
            if not 0 < value < SAMPLE_RATE / 2:
                raise ValueError("Choose drum frequencies below half the sample rate")
        if (
            not 0 <= self.kick_sweep < SAMPLE_RATE / 2 - self.kick_hz
            or not 0 <= self.snare_noise <= 1
        ):
            raise ValueError("Choose a valid kick sweep and snare noise amount")

    def _tone(self, midi, samples, rng, *, cents=0):
        t = np.arange(samples) / SAMPLE_RATE
        noise = rng.standard_normal(samples)
        if midi == 36:
            # Integrate the falling pitch so the oscillator stays continuous.
            phase = TAU * (
                self.kick_hz * t + self.kick_sweep * 0.018 * (1 - np.exp(-t / 0.018))
            )
            sound = 0.94 * np.sin(phase) * np.exp(
                -t / self.kick_decay
            ) + 0.09 * noise * np.exp(-t / 0.004)
        elif midi == 38:
            wire = sosfilt(
                butter(2, 1450, "highpass", fs=SAMPLE_RATE, output="sos"), noise
            )
            body = np.sin(TAU * self.snare_hz * t) * np.exp(-t / 0.048)
            sound = 0.58 * body + self.snare_noise * wire * np.exp(
                -t / self.snare_decay
            )
        elif midi == 42:
            metal = sosfilt(
                butter(3, self.hat_cutoff, "highpass", fs=SAMPLE_RATE, output="sos"),
                noise,
            )
            sound = 0.29 * metal * np.exp(-t / self.hat_decay)
        else:
            raise ValueError("DrumKit expects kick (36), snare (38) or closed hat (42)")
        return (
            np.tanh(sound)
            * np.minimum(1, t / 0.0007)
            * np.minimum(1, (t[-1] - t) / 0.008)
        )


_Tone = Instrument | HarmonicTone | ElectricTone | DrumKit | str
InstrumentSpec = _Tone | tuple[_Tone, _Tone]


def _voice(instrument):
    return (
        instrument
        if isinstance(instrument, (HarmonicTone, ElectricTone, DrumKit))
        else Instrument(instrument)
    )


def _instruments(spec):
    if isinstance(spec, tuple):
        if len(spec) != 2:
            raise ValueError("Supply one instrument or an upper and lower pair")
        return tuple(_voice(item) for item in spec)
    return _voice(spec)


@dataclass(frozen=True)
class InstrumentTrack:
    """Another instrumental part, on the lead timeline's tempo map."""

    music: MusicTimeline
    instrument: InstrumentSpec = Instrument.BASS
    beat: float = 0
    volume: float = 0.6

    def __post_init__(self):
        if (
            not isfinite(self.volume)
            or self.volume < 0
            or not isfinite(self.beat)
            or self.beat < 0
        ):
            raise ValueError("Track volume and offset must be finite and nonnegative")
        object.__setattr__(self, "instrument", _instruments(self.instrument))


def render_audio(
    timeline: MusicTimeline,
    *,
    instrument: InstrumentSpec | None = Instrument.GUITAR,
    click: bool = False,
    parts: Iterable[InstrumentTrack] = (),
    temperament: Temperament | None = None,
    click_volume: float = 0.4,
    accents: Iterable[int] = (0,),
    speed: float = 1,
) -> np.ndarray:
    """Mix mono 48 kHz PCM. An instrument pair assigns a sound to each voice."""
    _positive(speed, "Speed")
    voice = _instruments(instrument) if instrument is not None else None

    def sample(beat: float) -> int:
        return round(timeline.seconds_at(beat) * SAMPLE_RATE / speed)

    audio = np.zeros(sample(timeline.beats))
    if not len(audio):
        raise ValueError("Performance is shorter than one audio sample")
    rng = np.random.default_rng(42)

    def mix(music, voice, offset, volume):
        if isinstance(voice, tuple):
            for index in sorted({event.voice for event in music.events}):
                mix(music.solo(index), voice[index], offset, volume)
            return
        if music.beats + offset > timeline.beats + 1e-8:
            raise ValueError("Each backing part must fit the lead timeline")
        if temperament is not None and not isinstance(voice, DrumKit):
            music = music.retune(temperament)
        layer = np.zeros_like(audio)
        for event in music.events:
            if event.midi is None or not event.velocity:
                continue
            segment = layer[sample(event.attack + offset) : sample(event.end + offset)]
            if len(segment):
                segment += event.velocity * voice._tone(
                    event.midi, len(segment), rng, cents=event.cents
                )
        if voice is Instrument.GUITAR:
            layer = _room(layer, 4800)
        elif isinstance(voice, ElectricTone):
            layer = voice.amplify(layer)
        audio[:] += layer * volume

    if voice is not None:
        mix(timeline, voice, 0, 1)
    for part in parts:
        mix(part.music, part.instrument, part.beat, part.volume)
    if click:
        accents = set(accents)
        if (
            not isfinite(click_volume)
            or click_volume < 0
            or any(
                type(i) is not int or not 0 <= i < timeline.beats_per_bar
                for i in accents
            )
        ):
            raise ValueError(
                "Use a nonnegative click volume and zero-based accents inside each bar"
            )
        for beat in range(ceil(timeline.beats / timeline.pulse_beats - 1e-10)):
            start = sample(beat * timeline.pulse_beats)
            segment = audio[start : start + round(0.07 * SAMPLE_RATE)]
            t = np.arange(len(segment)) / SAMPLE_RATE
            frequency = 1250 if beat % timeline.beats_per_bar in accents else 880
            segment += (
                click_volume
                * np.sin(TAU * frequency * t)
                * np.exp(-75 * t)
                * np.minimum(1, (0.07 - t) / 0.01)
            )
    # Limit summed chords without boosting quiet notes or silent rests.
    return np.int16(audio * (26500 / max(1.0, np.max(np.abs(audio)))))


def _audio_path(samples: np.ndarray) -> Path:
    # Manim decodes at movie assembly. A later performance must never replace
    # a previous soundtrack, even when both scenes use the same media folder.
    folder = Path(config.media_dir).resolve() / "music"
    folder.mkdir(parents=True, exist_ok=True)
    name = hashlib.sha256(samples.tobytes()).hexdigest()
    path = folder / f"{name}.wav"
    if not path.exists():
        with NamedTemporaryFile(dir=folder, delete=False) as tmp:
            wavfile.write(tmp, SAMPLE_RATE, samples)
        Path(tmp.name).replace(path)
    return path
