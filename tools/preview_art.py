"""Render docs/art/<habit>.png: growth over time, thirst, then a cutting from glass to pot.

Run: .venv/Scripts/python tools/preview_art.py
"""

from pathlib import Path

from PySide6.QtGui import QColor, QImage, QPainter

from desktop_plants.garden import DAY, Garden
from desktop_plants.plant_art import draw, frame, look
from desktop_plants.species import all_species

SCALE = 2
TARGET = Path(__file__).parents[1] / "docs" / "art"


def grow(garden: Garden, days: float) -> None:
    """Grow with perfect care."""
    until = garden.simulated_until + days * DAY
    while garden.simulated_until < until - 1:
        for plant in garden.plants:
            plant.moisture = 0.7
        garden.advance(garden.simulated_until + DAY / 4)


def main() -> None:
    TARGET.mkdir(parents=True, exist_ok=True)
    for species in all_species().values():
        garden = Garden(0)
        plant = garden.add(species.id, 0)
        plant.id = species.id
        plant.shoots = ()
        plant.__post_init__()
        rows, now = [[], [], []], 0
        for day in (0, 5, 12, 25, 45) if species.growth_rate > 0.6 else (0, 15, 35, 70, 120):
            grow(garden, day - now)
            now = day
            rows[0].append(look(plant))
        for health in (0.75, 0.55, 0.25):
            plant.health, plant.moisture = health, 0.1
            rows[1].append(look(plant))
        plant.health, plant.moisture = 1.0, 0.7
        points = plant.cut_points()
        if not points:  # can't be propagated
            sheet(species.habit, rows[:2])
            continue
        cutting = garden.take_cutting(plant, *points[len(points) // 3], 0)
        rows[1].append(look(plant))
        grow(garden, 12 / species.growth_rate)
        rows[1].append(look(plant))

        cutting.root_days, cutting.growth_days = 0, 0
        for share in (0, 0.5, 1):
            cutting.root_days = share * species.root_days
            rows[2].append(look(cutting))
        if cutting.in_glass:
            cutting.move_to_pot(0)
        cutting.pot = "sage"
        for days in (0, 14):
            grow(garden, days)
            rows[2].append(look(cutting))

        sheet(species.habit, rows)


def sheet(habit: str, rows: list) -> None:
    w, h = frame(habit).width * SCALE, frame(habit).height * SCALE
    image = QImage(w * 5, h * len(rows), QImage.Format.Format_ARGB32)
    image.fill(QColor("#c7cfcc"))
    painter = QPainter(image)
    for r, row in enumerate(rows):
        for c, state in enumerate(row):
            painter.drawImage(c * w, r * h, draw(state).image.scaled(w, h))
    painter.end()
    image.save(str(TARGET / f"{habit}.png"))


main()
