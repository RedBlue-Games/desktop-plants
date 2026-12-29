"""One fixed palette for the whole game. Drawing code names the color it would like, and
`color` answers with the closest one the palette has, so nothing can fall outside it."""

from functools import cache

from PySide6.QtGui import QColor, QImage, qRgba

# Apollo by AdamCYounis, https://lospec.com/palette-list/apollo
COLORS = (
    "172038 253a5e 3c5e8b 4f8fba 73bed3 a4dddb 19332d 25562e 468232 75a743 a8ca58 d0da91 "
    "4d2b32 7a4841 ad7757 c09473 d7b594 e7d5b3 341c27 602c2c 884b2b be772b de9e41 e8c170 "
    "241527 411d31 752438 a53030 cf573c da863e 1e1d39 402751 7a367b a23e8c c65197 df84a5 "
    "090a14 10141f 151d28 202e37 394a50 577277 819796 a8b5b2 c7cfcc ebede9"
).split()


def _lab(code: str) -> tuple[float, float, float]:
    """OKLab, where distance matches how different two colors look."""
    channels = [int(code[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    x = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    y = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    z = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (
        0.2104542553 * x + 0.7936177850 * y - 0.0040720468 * z,
        1.9779984951 * x - 2.4285922050 * y + 0.4505937099 * z,
        0.0259040371 * x + 0.7827717662 * y - 0.8086757660 * z,
    )


@cache
def color(wanted: str) -> QColor:
    light, a, b = _lab(wanted.lstrip("#"))

    def distance(code: str) -> float:
        other_light, other_a, other_b = _lab(code)
        # Hue shifts are more visible than small steps in lightness
        return (light - other_light) ** 2 + 2.2 * ((a - other_a) ** 2 + (b - other_b) ** 2)

    return QColor("#" + min(COLORS, key=distance))


@cache
def argb(wanted: str) -> int:
    return color(wanted).rgba()


def cast_shadow(image: QImage, y: int, left: int, right: int) -> None:
    """Ground an object: a soft shadow in the two rows under what touches row y - 1."""
    touching = [x for x in range(left, right + 1) if image.pixelColor(x, y - 1).alpha()]
    for x in {x + dx for x in touching for dx in (-1, 0, 1, 2)}:
        for row in (y, y + 1):
            if image.rect().contains(x, row) and not image.pixelColor(x, row).alpha():
                image.setPixel(x, row, qRgba(5, 6, 10, 90 if row == y else 45))
