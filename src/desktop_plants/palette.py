"""One fixed palette for the whole game. Drawing code names the color it would like, and
`color` answers with the closest one the palette has, so nothing can fall outside it."""

from functools import cache

from PySide6.QtGui import QColor, QImage, qRgba

# From lospec.com/palette-list
PALETTES = {
    "resurrect": (  # Resurrect 64 by Kerrie Lake
        "2e222f 3e3546 625565 966c6c ab947a 694f62 7f708a 9babb2 c7dcd0 ffffff 6e2727 b33831 "
        "ea4f36 f57d4a ae2334 e83b3b fb6b1d f79617 f9c22b 7a3045 9e4539 cd683d e6904e fbb954 "
        "4c3e24 676633 a2a947 d5e04b fbff86 165a4c 239063 1ebc73 91db69 cddf6c 313638 374e4a "
        "547e64 92a984 b2ba90 0b5e65 0b8a8f 0eaf9b 30e1b9 8ff8e2 323353 484a77 4d65b4 4d9be6 "
        "8fd3ff 45293f 6b3e75 905ea9 a884f3 eaaded 753c54 a24b6f cf657f ed8099 831c5d c32454 "
        "f04f78 f68181 fca790 fdcbb0"
    ),
    "aap": (  # AAP-64 by Adigun A. Polack
        "060608 141013 3b1725 73172d b4202a df3e23 fa6a0a f9a31b ffd541 fffc40 d6f264 9cdb43 "
        "59c135 14a02e 1a7a3e 24523b 122020 143464 285cc4 249fde 20d6c7 a6fcdb ffffff fef3c0 "
        "fad6b8 f5a097 e86a73 bc4a9b 793a80 403353 242234 221c1a 322b28 71413b bb7547 dba463 "
        "f4d29c dae0ea b3b9d1 8b93af 6d758d 4a5462 333941 422433 5b3138 8e5252 ba756a e9b5a3 "
        "e3e6ff b9bffb 849be4 588dbe 477d85 23674e 328464 5daf8d 92dcba cdf7e2 e4d2aa c7b08b "
        "a08662 796755 5a4e44 423934"
    ),
    "apollo": (  # Apollo by AdamCYounis
        "172038 253a5e 3c5e8b 4f8fba 73bed3 a4dddb 19332d 25562e 468232 75a743 a8ca58 d0da91 "
        "4d2b32 7a4841 ad7757 c09473 d7b594 e7d5b3 341c27 602c2c 884b2b be772b de9e41 e8c170 "
        "241527 411d31 752438 a53030 cf573c da863e 1e1d39 402751 7a367b a23e8c c65197 df84a5 "
        "090a14 10141f 151d28 202e37 394a50 577277 819796 a8b5b2 c7cfcc ebede9"
    ),
    "lospec500": (  # Lospec500 by the Lospec community
        "10121c 2c1e31 6b2643 ac2847 ec273f 94493a de5d3a e98537 f3a833 4d3533 6e4c30 a26d3f "
        "ce9248 dab163 e8d282 f7f3b7 1e4044 006554 26854c 5ab552 9de64e 008b8b 62a477 a6cb96 "
        "d3eed3 3e3b65 3859b3 3388de 36c5f4 6dead6 5e5b8c 8c78a5 b0a7b8 deceed 9a4d76 c878af "
        "cc99ff fa6e79 ffa2ac ffd1d5 f6e8e0 ffffff"
    ),
}
_active = "apollo"


def use(name: str) -> None:
    """Switch palettes, before anything is drawn."""
    global _active
    _active = name
    color.cache_clear()
    argb.cache_clear()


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

    return QColor("#" + min(PALETTES[_active].split(), key=distance))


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
