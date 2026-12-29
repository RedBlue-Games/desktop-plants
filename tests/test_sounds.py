import wave

import pytest

from desktop_plants import sounds


@pytest.mark.parametrize("name", sounds.SOUNDS)
def test_sounds_are_short_and_soft(name):
    with wave.open(sounds._file(name)) as clip:
        assert 0.1 < clip.getnframes() / clip.getframerate() < 1.5
        frames = memoryview(clip.readframes(clip.getnframes())).cast("h")
    assert 0 < max(map(abs, frames)) <= sounds.LOUDNESS * 32767
