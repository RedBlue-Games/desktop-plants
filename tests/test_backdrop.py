import pytest

from desktop_plants import backdrop


@pytest.mark.parametrize("name", backdrop.SCENES)
def test_scenes_cover_the_whole_screen(name, monkeypatch, tmp_path):
    shown = []
    monkeypatch.setattr(backdrop, "set_wallpaper", lambda path: not shown.append(path))
    assert backdrop.show(name, tmp_path, 1366, 768, 3, 40)
    image = backdrop.QImage(shown[0])
    assert (image.width(), image.height()) == (1366, 768)
    colors = {image.pixel(x, y) for x in range(0, 1366, 7) for y in range(0, 768, 7)}
    assert len(colors) >= 4
