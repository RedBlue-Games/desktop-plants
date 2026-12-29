# Desktop Plants

A cozy garden of houseplants that lives on your desktop and grows in real time. Water your plants, arrange them on a shelf, and leave them alone when you're busy: they wilt if forgotten, but never die.

**Status:** early development. The Pothos has its real look; the other species still use placeholder art.

## Run it

You need Windows and Python 3.11 or newer.

```powershell
python dev.py setup
python dev.py run
```

- **Drag** a plant or the shelf to move it. Plants dropped near the shelf snap onto it.
- **Right-click** a plant to water, rename or remove it.
- **Use the tray icon** to hide the garden, add plants or quit.

## Develop

| Command | What it does |
| --- | --- |
| `python dev.py fast` | Run with one real second as one game hour |
| `python dev.py check` | Lint, formatting and tests, as in CI |
| `python dev.py format` | Fix lint and formatting |

Development runs keep their save in `.dev-data/`. Delete that folder to start over.

- `src/desktop_plants/garden.py`: the simulation, with no window code
- `src/desktop_plants/desktop.py`: windows, dragging, menus and tray
- `src/desktop_plants/plant_art.py`: draws plants leaf by leaf, see [docs/botany.md](docs/botany.md)
- `src/desktop_plants/save.py`: the save file
- `src/desktop_plants/data/species.json`: species. Adding one needs no code, only sprites in `assets/plants/` or a drawer in `plant_art.py`
- `prototype/`: the original prototype, kept for reference

See [docs/design.md](docs/design.md) for the design and roadmap.

## License

Code: [MIT](LICENSE). Art (`src/desktop_plants/assets/` and `prototype/app/assets/`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), credit "RedBlue Games".
