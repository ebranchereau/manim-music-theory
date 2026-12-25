"""Run from the repo root with python -m scripts.music_showcase (requires mido).

Render missing scenes or pass --render-all to rebuild them. Use the existing
Studio takes when available. Output is a chaptered, self-contained 1080p60 MP4.
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from manim import MusicTimeline, Scale, render_audio

FPS = 60
RATE = 48000
STUDIO = Path("media/Studio")
OUTPUT = STUDIO / "ManimMusicShowcase.mp4"
WORK = Path("media/reel")
CHAPTERS = (
    ("Overture", "Finding A minor pentatonic"),
    ("PitchHelix", "Octaves in three dimensions"),
    ("PentatonicBoxes", "Five positions across the neck"),
    ("PentatonicPractice", "Play along at 60 and 90 bpm"),
    ("Touch", "Slides, bends, vibrato, hammer-ons and pull-offs"),
    ("ThreeVoicings", "A minor and its inversions"),
    ("OneFretUp", "Transposing on the circle of fifths"),
    ("LinkedViews", "B-flat minor in score, tab and scale degrees"),
    ("FourVoices", "One MIDI scale through four instruments"),
    ("Coda", "From pentatonic to A minor seventh"),
)
EXAMPLES = {
    "PitchHelix": "pitch_helix",
    "PentatonicBoxes": "scale_boxes",
    "LinkedViews": "scale_boxes",
    "PentatonicPractice": "beat_sync",
}


def source(scene, rebuild):
    module = EXAMPLES.get(scene, "music_showcase")
    transparent = scene == "LinkedViews"
    filename = scene + (".mov" if transparent else ".mp4")
    path = Path("media/videos") / module / "1080p60" / filename
    take = STUDIO / ("LinkedViews-Symbols.mov" if transparent else filename)
    if not rebuild and scene in EXAMPLES and take.is_file():
        return take
    if rebuild or not path.is_file():
        subprocess.run(
            [
                sys.executable,
                "-m",
                "manim",
                "-qh",
                "--disable_caching",
                *(["-t", "--format", "mov"] if transparent else []),
                f"example_scenes/{module}.py",
                scene,
            ],
            check=True,
        )
    return path


def soundtrack(scene, path, frames, has_sound):
    """Align score onsets to the original silent scenes, independent of AAC padding."""
    mix = np.zeros(frames * RATE // FPS)

    def play(offset, notes, bpm, voice="guitar", gain=1):
        timeline = MusicTimeline.from_notes(notes, bpm=bpm)
        pcm = render_audio(timeline, instrument=voice)
        start = round(offset * RATE)
        mix[start : start + len(pcm)] += gain * pcm.astype(float) / 32768

    if has_sound:
        raw = subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                str(path),
                "-vn",
                "-ar",
                str(RATE),
                "-ac",
                "1",
                "-f",
                "f32le",
                "pipe:1",
            ]
        )
        pcm = np.frombuffer(raw, dtype="<f4")
        mix[: len(pcm)] = pcm[: len(mix)]
    elif scene == "PitchHelix":
        scale = Scale("A", "minor_pentatonic")
        play(1.15, scale.midi_notes(2) + scale.midi_notes(3) + (69,), 120, "piano")
        play(7.43, (45, 57, 69), 95, "synth", 0.68)
    elif scene == "PentatonicBoxes":
        scale = Scale("A", "minor_pentatonic")
        # First octave in position one, then the low pitch of each new box.
        play(2.4, scale.box_notes(1)[:6], 100)
        play(6.56, [scale.box_notes(i)[0] for i in range(2, 6)], 60 / 0.68)
        play(10.82, scale.box_notes(5)[:6], 103)
        play(14.55, scale.box_notes(3)[:6][::-1], 103)
        play(18.5, scale.box_notes(1)[:11], 165)
    elif scene == "LinkedViews":
        play(2.35, Scale("Bb", "minor_pentatonic", box=1).box_notes(), 100)
    else:
        raise ValueError(f"No soundtrack for {scene}")
    # Match the active passages without boosting the quiet space between chapters.
    levels = np.sqrt(np.mean(mix.reshape(frames, -1) ** 2, axis=1))
    gain = min(
        0.83 / levels.max(),
        0.16 / np.percentile(levels, 92),
        0.88 / np.max(np.abs(mix)),
    )
    return np.int16(mix * gain * 32767)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render-all", action="store_true")
    args = parser.parse_args()
    start = time.monotonic()
    WORK.mkdir(exist_ok=True, parents=True)
    STUDIO.mkdir(exist_ok=True, parents=True)
    metadata = [";FFMETADATA1", "title=Manim Music • Five notes across the guitar"]
    audio = []
    offset = 0
    inputs, filters, labels = [], [], []
    for i, (scene, title) in enumerate(CHAPTERS):
        path = source(scene, args.render_all)
        streams = json.loads(
            subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)]
            )
        )["streams"]
        video = next(s for s in streams if s["codec_type"] == "video")
        assert (video["width"], video["height"], video["avg_frame_rate"]) == (
            1920,
            1080,
            "60/1",
        )
        frames = int(video["nb_frames"])
        audio.append(
            soundtrack(
                scene, path, frames, any(s["codec_type"] == "audio" for s in streams)
            )
        )
        print(f"{offset / FPS:7.2f}s  {scene}: {frames} frames", flush=True)
        metadata.extend(
            [
                "[CHAPTER]",
                "TIMEBASE=1/60",
                f"START={offset}",
                f"END={offset + frames}",
                f"title={title}",
            ]
        )
        offset += frames
        inputs.extend(["-threads", "2", "-i", str(path)])
        clip = f"[{i}:v]settb=1/60,setpts=N"
        if scene == "LinkedViews":
            # Use the actual transparent take over a slate field that fades to black.
            filters.append(clip + "[alpha]")
            clip = (
                f"color=c=0x101c23:s=1920x1080:r=60,trim=end_frame={frames},"
                f"fade=in:s=0:n=96,fade=out:s={frames - 72}:n=72[bg];"
                "[bg][alpha]overlay=shortest=1"
            )
        filters.append(clip + f",setsar=1,format=yuv420p[v{i}]")
        labels.append(f"[v{i}]")
    count = len(audio)
    filters.append("".join(labels) + f"concat=n={count}:v=1:a=0[v]")
    wavfile.write(WORK / "audio.wav", RATE, np.concatenate(audio))
    (WORK / "chapters.txt").write_text("\n".join(metadata) + "\n")
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            *inputs,
            "-i",
            str(WORK / "audio.wav"),
            "-f",
            "ffmetadata",
            "-i",
            str(WORK / "chapters.txt"),
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[v]",
            "-map",
            f"{count}:a",
            "-map_metadata",
            str(count + 1),
            "-map_chapters",
            str(count + 1),
            "-r",
            "60",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "15",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(OUTPUT),
        ],
        check=True,
    )
    print(
        f"{OUTPUT}: {offset} frames, {offset / FPS:.2f}s; build took {time.monotonic() - start:.2f}s"
    )


if __name__ == "__main__":
    main()
