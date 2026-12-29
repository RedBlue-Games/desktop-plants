"""Pixel-art craft: rules a pixel artist applies by hand, as small helpers.

From the Pixel Joint tutorial and Lospec's outline articles (links in docs/design.md):
lines climb in steps of equal length, pixels live in clusters, outlines take a dark shade
of what they surround and are lighter on the side the light comes from.
"""

import math

Spot = tuple[int, int]
AROUND = ((1, 0), (0, 1), (-1, 0), (0, -1))
ALL_AROUND = (*AROUND, (1, 1), (-1, 1), (-1, -1), (1, -1))
# Slopes whose steps all have the same length: 1:0, 4:1, 3:1, 2:1, 1:1 and their mirrors
CLEAN = [math.degrees(math.atan2(a, b)) for a, b in ((0, 1), (1, 4), (1, 3), (1, 2), (1, 1))]
CLEAN += [90 - angle for angle in reversed(CLEAN[:-1])]


def clean_angle(degrees: float) -> float:
    """The closest angle at which a line doesn't look jagged."""
    size = min(CLEAN, key=lambda angle: abs(angle - abs(degrees)))
    return math.copysign(size, degrees)


def smooth(body: set[Spot]) -> set[Spot]:
    """Shave single-pixel bumps off an edge and fill single-pixel dents."""

    def near(spot: Spot, steps) -> int:
        return sum((spot[0] + dx, spot[1] + dy) in body for dx, dy in steps)

    edge = {(x + dx, y + dy) for x, y in body for dx, dy in AROUND} - body
    dents = {spot for spot in edge if near(spot, AROUND) >= 3}
    bumps = {spot for spot in body if near(spot, AROUND) == 1 and near(spot, ALL_AROUND) <= 3}
    return (body | dents) - bumps


def line(start: tuple[float, float], end: tuple[float, float]) -> list[Spot]:
    """A one-pixel line with even steps."""
    x0, y0, x1, y1 = round(start[0]), round(start[1]), round(end[0]), round(end[1])
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    return [
        (math.floor(x0 + (x1 - x0) * i / steps + 0.5), math.floor(y0 + (y1 - y0) * i / steps + 0.5))
        for i in range(steps + 1)
    ]


def outline(body: set[Spot], lit: str, dark: str) -> dict[Spot, str]:
    """A full outline that is lighter toward the light in the upper left."""
    found = {}
    for x, y in body:
        for dx, dy in AROUND:
            spot = (x + dx, y + dy)
            if spot not in body:
                shaded = dx > 0 or dy > 0
                found[spot] = dark if shaded or found.get(spot) == dark else lit
    return found


def join_clusters(pixels: dict[Spot, str], keep: frozenset[str] = frozenset()) -> None:
    """Recolor lone pixels to match their surroundings; alone they only read as noise."""
    changes = {}
    for (x, y), color in pixels.items():
        if color in keep:
            continue
        around = [pixels.get((x + dx, y + dy)) for dx, dy in ALL_AROUND]
        if color in around or None in around:
            continue
        sides = around[:4]
        changes[x, y] = max(sides, key=sides.count)
    pixels.update(changes)
