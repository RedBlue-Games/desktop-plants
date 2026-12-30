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
LOUDNESS = 0.16
log = logging.getLogger(__name__)


def _hush(length: float, depth: float, seed: int) -> list[float]:
    """Noise with everything sharp filtered out. A smaller `depth` is darker."""
    rng, a, b, c, samples = random.Random(seed), 0.0, 0.0, 0.0, []
    for _ in range(int(RATE * length)):
        a += depth * (rng.uniform(-1, 1) - a)
        b += depth * (a - b)
        c += depth * (b - c)
        samples.append(c)
    loudest = max(abs(s) for s in samples)
    return [s / loudest for s in samples]


def _water() -> list[float]:
    """Water soaking into soil: a low murmur with soft, round drops."""
    length = 1.35
    samples = []
    for i, sample in enumerate(_hush(length, 0.09, 4)):
        t = i / RATE
        swell = math.sin(math.pi * t / length) ** 1.5
        samples.append(0.5 * sample * swell * (0.8 + 0.2 * math.sin(t * 23)))
    rng = random.Random(9)
    for _ in range(9):
        start, pitch = rng.uniform(0.15, 1.05), rng.uniform(260, 480)
        for i in range(int(RATE * 0.12)):
            t = i / RATE
            shape = math.sin(math.pi * min(1, t / 0.012) / 2) * math.exp(-t * 38)
            samples[int(start * RATE) + i] += (
                0.22 * math.sin(2 * math.pi * (pitch + 700 * t) * t) * shape
            )
    return samples


def _page() -> list[float]:
    samples = _hush(0.32, 0.28, 5)
    return [s * math.sin(math.pi * i / len(samples)) ** 2 for i, s in enumerate(samples)]


def _snip() -> list[float]:
    """Two quick, dull clicks of the blades."""
    samples = [0.0] * int(RATE * 0.2)
    for start, strength, seed in ((0.0, 0.5, 2), (0.08, 1.0, 3)):
        for i, sample in enumerate(_hush(0.06, 0.45, seed)):
            t = i / RATE
            ring = 0.3 * math.sin(2 * math.pi * 1250 * t)
            samples[int(start * RATE) + i] += strength * (sample + ring) * math.exp(-t * 95)
    return samples


def _purr() -> list[float]:
    """Soft puffs at about 25 a second, louder while breathing out."""
    length = 2.4
    samples = []
    for i, sample in enumerate(_hush(length, 0.07, 8)):
        t = i / RATE
        puff = max(0.0, math.sin(2 * math.pi * 25 * t)) ** 1.5
        breath = 0.65 + 0.35 * math.sin(2 * math.pi * t / 1.2)
        edges = min(1.0, t / 0.25, (length - t) / 0.4)
        samples.append(sample * puff * breath * edges)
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
    "page": _page,
    "purr": _purr,
    "switch": lambda: _knock(900, 120),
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
