# Desktop Plants

A cozy garden of houseplants that lives on your desktop and grows in real time. Water your plants, arrange them on a shelf, and leave them alone when you're busy: they wilt if forgotten, but never die.

**Status:** first playable version, in early testing.

| Golden Pothos | Monstera | Spider Plant |
| --- | --- | --- |
| ![Pothos](docs/art/pothos.png) | ![Monstera](docs/art/monstera.png) | ![Spider Plant](docs/art/spider.png) |
| **Snake Plant** | **Sweet Basil** | **Mexican Snowball** |
| ![Snake Plant](docs/art/snake.png) | ![Sweet Basil](docs/art/basil.png) | ![Mexican Snowball](docs/art/echeveria.png) |

Each picture shows growth over time, then thirst and pruning, then a cutting going from glass to pot.

![A room with plants and a cat](docs/art/scene.png)

## Play

The first Windows download will appear under [Releases](https://github.com/RedBlue-Games/desktop-plants/releases). Extract the zip and start `Desktop Plants.exe`; nothing needs installing.

To run it from source you need Windows and Python 3.11 or newer.

```powershell
python dev.py setup
python dev.py run
```

On the first start you choose your plants and furniture, and a short tutorial shows the rest. You can skip it, or show it again from the book's settings page.

- **Drag** plants, tools and furniture to move them. Pots and tools snap onto a surface close by.
- **Click a tool** to pick it up, then click a plant. Right-click, or click where it stood, to put it back.
  - The **watering can** waters.
  - The **shears** cut stems and runners at the red marks. The piece goes into a glass of water to root.
  - The **trowel** repots plants, pots rooted cuttings, and lifts out pups.
- **Potting** happens at a bench: choose a pot and color, scoop in soil, then set the plant in.
- **Click** a plant to see how it is doing.
- **Right-click** a plant or furniture to open its page in the **garden book**, or click the book itself. It holds your plants, the species, furniture, rooms and settings.
- **Quit** on the book's settings page or from the tray icon.

- **Points** come from healthy plants, watering that was needed and potting rooted cuttings. Spend them on any species, room or piece of furniture, in any order; the book shows every price. You never lose points, however long you are away.
- **Click a lamp** to switch it on or off.
- **Adopt a cat** on the book's cat page and choose its fur, markings, eyes and collar. It naps, climbs, grooms and plays on its own and needs no care. Click to pet it, drag to carry it. Cat furniture and a ball are in the catalog.

Rooms have their own windows, with sills for plants, and the light follows the time of day. After sunset your lamps light the room from wherever you put them. Curtains are optional, on the book's room page. Lamps, pictures and rugs move like any other furniture. They replace your Windows wallpaper while the game is open. You get your own back when you leave. A slideshow has to be turned on again in Windows settings.

## Develop

| Command | What it does |
| --- | --- |
| `python dev.py fast` | Run with one real second as one game hour |
| `python dev.py debug` | Try out everything: all unlocked, and a debug page in the book for time, light, points and the cat |
| `python dev.py check` | Lint, formatting and tests, as in CI |
| `python dev.py format` | Fix lint and formatting |
| `python dev.py build` | Make a standalone Windows app in `dist/` |

To release a version, set it in `pyproject.toml` and push a tag such as `v0.1.0`. GitHub builds the download and leaves it as a draft to publish.

Development runs keep their save in `.dev-data/`. Delete that folder to start over.

- `src/desktop_plants/botany.py`: how each species builds shoots and leaves, and what a cut does
- `src/desktop_plants/garden.py`: the simulation of water, health, growth and rooting, with no window code
- `src/desktop_plants/plant_art.py`: draws plants leaf by leaf. Preview with `tools/preview_art.py`
- `src/desktop_plants/craft.py`: pixel-art rules for clean lines, edges and outlines
- `src/desktop_plants/progress.py`: points and prices
- `src/desktop_plants/cat_art.py`: the cat's looks and poses
- `src/desktop_plants/cat_life.py`: what the cat does
- `src/desktop_plants/furniture.py`: furniture drawings and the surfaces plants stand on
- `src/desktop_plants/desktop.py`: windows, dragging, using tools and the tray
- `src/desktop_plants/tools.py`: tools and the watering animation
- `src/desktop_plants/potting.py`: the potting bench
- `src/desktop_plants/palette.py`: the one palette every sprite is drawn in
- `src/desktop_plants/pixelui.py`: the small pixel-art interface kit
- `src/desktop_plants/backdrop.py`: rooms
- `src/desktop_plants/outside.py`: what is seen through the windows
- `src/desktop_plants/theme.py`: the tray menu
- `src/desktop_plants/book.py`: the garden book
- `src/desktop_plants/tutorial.py`: the first steps for new players
- `src/desktop_plants/debug.py`: the debug page's shortcuts
- `src/desktop_plants/sounds.py`: short synthesized sounds
- `src/desktop_plants/save.py`: the save file
- `src/desktop_plants/data/species.json`: species and their care values

A new species needs an entry in `species.json`, a growth habit in `botany.py` and a drawing function in `plant_art.py`. Record its sources in [docs/botany.md](docs/botany.md).

- `prototype/`: the original prototype, kept for reference

See [docs/design.md](docs/design.md) for the design and roadmap.

## License

Code: [MIT](LICENSE). Art (`src/desktop_plants/assets/` and `prototype/app/assets/`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), credit "RedBlue Games".
