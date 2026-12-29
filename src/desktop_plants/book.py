"""The garden book: family tree, plant journals and species notes."""

import html
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout,
    QTabWidget,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QWidget,
)

from desktop_plants import plant_art
from desktop_plants.botany import HABITS
from desktop_plants.garden import Garden, Plant
from desktop_plants.plant_art import Look
from desktop_plants.species import Species, all_species
from desktop_plants.theme import Dialog


def date(timestamp: float) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(timestamp))


class GardenBook(Dialog):
    def __init__(self, garden: Garden):
        super().__init__("Garden book")
        self.garden = garden
        self.resize(720, 480)
        tabs = QTabWidget()
        tabs.addTab(self._plants_page(), "My plants")
        tabs.addTab(self._species_page(), "Species")
        self.body.addWidget(tabs)

    def _page(self, title: str, show) -> tuple[QWidget, QTreeWidget, QTextBrowser]:
        page, tree, text = QWidget(), QTreeWidget(), QTextBrowser()
        tree.setHeaderLabel(title)
        tree.setFont(self.font())
        tree.currentItemChanged.connect(lambda item: item and show(item, text))
        layout = QHBoxLayout(page)
        layout.addWidget(tree, 2)
        layout.addWidget(text, 3)
        return page, tree, text

    def _plants_page(self) -> QWidget:
        page, tree, _ = self._page("Family tree", self._show_plant)
        rows = {}
        for plant in self.garden.plants:
            rows[plant.id] = row = QTreeWidgetItem([plant.name])
            row.setData(0, Qt.ItemDataRole.UserRole, plant)
        for plant in self.garden.plants:
            if plant.parent_id in rows:
                rows[plant.parent_id].addChild(rows[plant.id])
            else:
                tree.addTopLevelItem(rows[plant.id])
        tree.expandAll()
        tree.setCurrentItem(tree.topLevelItem(0))
        return page

    def _species_page(self) -> QWidget:
        page, tree, _ = self._page("Species", self._show_species)
        for species in all_species().values():
            row = QTreeWidgetItem([species.name])
            row.setData(0, Qt.ItemDataRole.UserRole, species)
            tree.addTopLevelItem(row)
        tree.setCurrentItem(tree.topLevelItem(0))
        return page

    def _show_plant(self, item: QTreeWidgetItem, text: QTextBrowser) -> None:
        plant: Plant = item.data(0, Qt.ItemDataRole.UserRole)
        species = plant.species
        origin = "Started in this garden"
        if plant.parent_name:
            origin = f"Cutting of {html.escape(plant.parent_name)}, generation {plant.generation}"
        journal = "".join(
            f"<li>{date(when)}: {html.escape(what)}</li>" for when, what in reversed(plant.journal)
        )
        self._show(
            text,
            plant_art.look(plant),
            f"<h2>{html.escape(plant.name)}</h2>"
            f"<p>{species.name}, <i>{species.scientific_name}</i></p>"
            f"<p>{plant.status} · {plant.leaves} leaves · here since {date(plant.planted_at)}"
            f"<br>{origin}</p><h3>Journal</h3><ul>{journal}</ul>",
        )

    def _show_species(self, item: QTreeWidgetItem, text: QTextBrowser) -> None:
        species: Species = item.data(0, Qt.ItemDataRole.UserRole)
        sample = Plant(species.id, species.name, 0, id=species.id)
        days_dry = (1 - species.dry_below) / species.water_use_per_day
        rooting = f"Cuttings root in about {species.root_days:.0f} days."
        if HABITS[species.habit].offset_rooted:
            rooting = "Its pups come with roots and go straight into a pot."
        grown = sum(p.species_id == species.id for p in self.garden.plants)
        self._show(
            text,
            Look(species.habit, sample.shoots, 25),
            f"<h2>{species.name}</h2><p><i>{species.scientific_name}</i></p>"
            f"<p>{species.about}</p>"
            f"<p>A fully watered pot lasts about {days_dry:.0f} days. "
            f"{rooting}</p>"
            f"<p>In your garden: {grown}</p>",
        )

    def _show(self, text: QTextBrowser, state: Look, body: str) -> None:
        image = plant_art.draw(state).image
        picture = QPixmap.fromImage(image.scaled(image.size() * 2))
        text.document().addResource(2, "plant", picture)
        text.setHtml(f'<p align="center"><img src="plant"></p>{body}')
