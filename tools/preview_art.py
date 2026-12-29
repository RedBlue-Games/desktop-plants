"""Render docs/art/pothos.png: two individuals over time, then thirst.

Run: .venv/Scripts/python tools/preview_art.py
"""

from pathlib import Path

from PySide6.QtGui import QColor, QImage, QPainter

from desktop_plants.plant_art import HEIGHT, WIDTH, Look, draw_pothos

SCALE = 2
rows = [[Look(name, day, 0, True) for day in (0, 4, 9, 18, 35)] for name in ("first", "second")] + [
    [Look("first", 18, wilt, False) for wilt in (0, 1, 2, 3)] + [Look("third", 18, 0, True)]
]

w, h = WIDTH * SCALE, HEIGHT * SCALE
sheet = QImage(w * 5, h * len(rows), QImage.Format.Format_ARGB32)
sheet.fill(QColor("#c9d6dc"))
painter = QPainter(sheet)
for r, row in enumerate(rows):
    for c, state in enumerate(row):
        painter.drawImage(c * w, r * h, draw_pothos(state).scaled(w, h))
painter.end()
target = Path(__file__).parents[1] / "docs" / "art" / "pothos.png"
target.parent.mkdir(parents=True, exist_ok=True)
sheet.save(str(target))
