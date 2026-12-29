"""Short, soft sounds, synthesized once per run. Silent where Windows sound is missing."""

import logging
import math
import random
import struct
import tempfile
import wave
from functools import cache
from pathlib import Path

try:
    import winsound
except ImportError:
    winsound = None

RATE = 22_050
LOUDNESS = 0.22
log = logging.getLogger(__name__)


def _water() -> list[float]:
    """A thin trickle with a few round drops."""
    rng, smooth, samples = random.Random(4), 0.0, []
    length = 1.1
    for i in range(int(RATE * length)):
        t = i / RATE
        smooth += 0.25 * (rng.uniform(-1, 1) - smooth)
        samples.append(smooth * 0.5 * math.sin(math.pi * t / length) ** 0.7)
    for _ in range(11):
        start, pitch = rng.uniform(0.05, 0.9), rng.uniform(500, 1100)
        for i in range(int(RATE * 0.06)):
            t = i / RATE
            tone = math.sin(2 * math.pi * (pitch + 5000 * t) * t) * math.exp(-t * 55)
            samples[int(start * RATE) + i] += 0.4 * tone
    return samples


def _snip() -> list[float]:
    rng, samples = random.Random(2), [0.0] * int(RATE * 0.16)
    for start, strength in ((0.0, 0.5), (0.07, 1.0)):
        last = 0.0
        for i in range(int(RATE * 0.05)):
            noise = rng.uniform(-1, 1)
            samples[int(start * RATE) + i] += (
                strength * (noise - last) * 0.5 * math.exp(-i / RATE * 130)
            )
            last = noise
    return samples


def _knock(pitch: float, fade: float) -> list[float]:
    """Something ceramic set down gently."""
    samples = []
    for i in range(int(RATE * 0.25)):
        t = i / RATE
        tone = sum(
            share * math.sin(2 * math.pi * pitch * ratio * t) * math.exp(-t * fade * ratio)
            for ratio, share in ((1, 0.7), (2.7, 0.25), (5.1, 0.1))
        )
        samples.append(tone * min(1.0, i / 40))
    return samples


SOUNDS = {
    "water": _water,
    "snip": _snip,
    "place": lambda: _knock(210, 32),
    "pot": lambda: _knock(330, 20),
}


@cache
def _file(name: str) -> str:
    samples = SOUNDS[name]()
    loudest = max(abs(s) for s in samples)
    folder = Path(tempfile.mkdtemp(prefix="desktop-plants-"))
    with wave.open(str(folder / f"{name}.wav"), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(
            b"".join(struct.pack("<h", int(s / loudest * LOUDNESS * 32767)) for s in samples)
        )
    return str(folder / f"{name}.wav")


def play(name: str) -> None:
    if not winsound:
        return
    try:
        winsound.PlaySound(
            _file(name), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
        )
    except (OSError, RuntimeError):
        log.warning("Could not play %s", name, exc_info=True)
