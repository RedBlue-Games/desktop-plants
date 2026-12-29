# Desktop Plants

A cozy garden of houseplants that lives on your desktop and grows in real time. Water your plants, arrange them on a shelf, and leave them alone when you're busy: they wilt if forgotten, but never die.

**Status:** first playable version, in early testing.

| Golden Pothos | Monstera | Spider Plant |
| --- | --- | --- |
| ![Pothos](docs/art/pothos.png) | ![Monstera](docs/art/monstera.png) | ![Spider Plant](docs/art/spider.png) |
| **Snake Plant** | **Sweet Basil** | **Mexican Snowball** |
| ![Snake Plant](docs/art/snake.png) | ![Sweet Basil](docs/art/basil.png) | ![Mexican Snowball](docs/art/echeveria.png) |

Each picture shows growth over time, then thirst and pruning, then a cutting going from glass to pot.

## Run it

You need Windows and Python 3.11 or newer.

```powershell
python dev.py setup
python dev.py run
```

- **Drag** plants, furniture and the tool rack to move them. A plant dropped near a surface snaps onto it.
- **Take a tool** from the rack, then click a plant. Right-click, or click the rack, to hang it back.
  - The **watering can** waters.
  - The **shears** cut stems and runners at the marks. The piece goes into a glass of water to root.
  - The **trowel** moves rooted cuttings into pots, and lifts out the pups of Snake Plants and Mexican Snowballs.
- **Click** a plant to see how it is doing.
- **Right-click** a plant or furniture to open its page in the **garden book**, which also hangs on the rack. The book holds your plants, the species, furniture, backgrounds and settings.
- **Quit** on the book's settings page or from the tray icon.

Backgrounds replace your Windows wallpaper until you choose "My own wallpaper" on the book's Room page. That brings back a picture or plain color. A slideshow has to be turned on again in Windows settings.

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
- `src/desktop_plants/furniture.py`: furniture drawings and the surfaces plants stand on
- `src/desktop_plants/desktop.py`: windows, dragging, using tools and the tray
- `src/desktop_plants/tools.py`: tools, their rack and the watering animation
- `src/desktop_plants/pixelui.py`: the small pixel-art interface kit
- `src/desktop_plants/backdrop.py`: backgrounds
- `src/desktop_plants/theme.py`: the tray menu
- `src/desktop_plants/book.py`: the garden book
- `src/desktop_plants/sounds.py`: short synthesized sounds
- `src/desktop_plants/save.py`: the save file
- `src/desktop_plants/data/species.json`: species and their care values

A new species needs an entry in `species.json`, a growth habit in `botany.py` and a drawing function in `plant_art.py`. Record its sources in [docs/botany.md](docs/botany.md).

- `prototype/`: the original prototype, kept for reference

See [docs/design.md](docs/design.md) for the design and roadmap.

## License

Code: [MIT](LICENSE). Art (`src/desktop_plants/assets/` and `prototype/app/assets/`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), credit "RedBlue Games".
