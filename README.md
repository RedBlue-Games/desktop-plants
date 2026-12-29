# Desktop Plants

A cozy garden of houseplants that lives on your desktop and grows in real time. Water your plants, arrange them on a shelf, and leave them alone when you're busy: they wilt if forgotten, but never die.

**Status:** first playable version, in early testing.

| Golden Pothos | Monstera | Spider Plant |
| --- | --- | --- |
| ![Pothos](docs/art/pothos.png) | ![Monstera](docs/art/monstera.png) | ![Spider Plant](docs/art/spider.png) |

Each picture shows growth over time, then thirst and pruning, then a cutting going from glass to pot.

## Run it

You need Windows and Python 3.11 or newer.

```powershell
python dev.py setup
python dev.py run
```

- **Drag** a plant or the shelf to move it. Plants dropped near the shelf snap onto it.
- **Right-click** a plant to water it, prune it, change its pot, rename or remove it.
- **Take a cutting:** choose "Prune and take cutting", then click one of the round markers. Click anywhere else on the plant to cancel. The piece goes into a glass of water. Once its roots have grown, right-click it and choose "Move to a pot".
- **Right-click the shelf or the tray icon** for the garden book, new plants, size, lock, start with Windows and quit.

## Develop

| Command | What it does |
| --- | --- |
| `python dev.py fast` | Run with one real second as one game hour |
| `python dev.py check` | Lint, formatting and tests, as in CI |
| `python dev.py format` | Fix lint and formatting |
| `python dev.py build` | Make a standalone Windows app in `dist/` |

Development runs keep their save in `.dev-data/`. Delete that folder to start over.

- `src/desktop_plants/botany.py`: how each species builds shoots and leaves, and what a cut does
- `src/desktop_plants/garden.py`: the simulation of water, health, growth and rooting, with no window code
- `src/desktop_plants/plant_art.py`: draws plants leaf by leaf. Preview with `tools/preview_art.py`
- `src/desktop_plants/desktop.py`: windows, dragging, menus and tray
- `src/desktop_plants/book.py`: the garden book
- `src/desktop_plants/save.py`: the save file
- `src/desktop_plants/data/species.json`: species and their care values

A new species needs an entry in `species.json`, a growth habit in `botany.py` and a drawing function in `plant_art.py`. Record its sources in [docs/botany.md](docs/botany.md).

- `prototype/`: the original prototype, kept for reference

See [docs/design.md](docs/design.md) for the design and roadmap.

## License

Code: [MIT](LICENSE). Art (`src/desktop_plants/assets/` and `prototype/app/assets/`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), credit "RedBlue Games".
