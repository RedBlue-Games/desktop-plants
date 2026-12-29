# Design

The plants are the stars. The garden shares the desktop with you, never demands attention, and never punishes absence.

## Rules

- As realistic as possible: shapes, growth and care follow real plants, with sources in [botany.md](botany.md). Every species shows its Latin name.
- Growth comes from elapsed real time, including while the game is closed. Watering only fills the soil.
- Growth is a little faster than nature: a healthy Pothos shows its first change after a day and is lush in about 18 days. Other species scale from that.
- Neglected plants pause and wilt. They never die, and they recover after watering.
- Do things with tools in the garden, and look things up in the book. No system-style menus or dialogs, except the tray menu.
- No coins, streaks, daily rewards or energy. Progress is knowledge, collection and decoration.
- Propagation is the signature mechanic: cut, root in water, pot, and remember the parent.

## Technical decisions

| Decision | Why |
| --- | --- |
| Python and PySide6 | Keeps the prototype's approach. Qt redraws only on change, so an idle garden uses almost no CPU, unlike a game engine's render loop. |
| One small window per object | Clicks pass through empty space to the desktop. |
| Simulation never imports Qt | It can be tested without waiting or opening windows. |
| Fixed 10-minute simulation steps | Offline catch-up gives the same result as running continuously. |
| Plants drawn in code, leaf by leaf | Each plant is unique, grows continuously, and can later lose exactly the leaf you cut. |
| JSON save, versioned and replaced atomically | A garden is small. Move to SQLite only if histories outgrow this. |

## Roadmap

1. **Foundation (done):** several plants, shelf, tray, saving, offline growth, moisture and health.
2. **Realistic plants (done):** Pothos, Monstera and Spider Plant, drawn leaf by leaf.
3. **Propagation (done):** pruning, cuttings in glasses, visible roots, potting, parent links.
4. **Comfortable all day (done, needs playtesting):** size, lock, layer, start with Windows, Windows build.
5. **Garden book (done):** family tree, journals, species notes. Pot colors.
6. **Furniture and own look (done):** shelves, tables, stands, hanging planter, a window that follows the time of day, game-styled menus.
7. **More species and sound (done):** Snake Plant, Basil, *Echeveria*, synthesized sounds.
8. **Tools and book (done):** tools replace menus, a pixel-art book holds everything else, watering animation, backgrounds.
9. **One world (done):** one scale and palette for everything, rooms with floors, large floor plants, pot shapes, a potting bench, tools that stand anywhere.
10. **Pacing and balance** from playtests, ongoing.
11. **Public release** with a download (next).

Later ideas: seasons, flowering, visitors, photo mode, sharing, terrariums, bonsai.

## Art direction

Larger pixel art with individually recognizable stems and leaves, so pruning can target them. Integer scaling only.

- **One scale:** 2 art pixels are 1 cm. Measure the real object before drawing it.
- **One palette:** [Apollo](https://lospec.com/palette-list/apollo) by AdamCYounis. `palette.py` maps every color to the nearest palette color. Never paint around it. Only contact shadows are see-through.
- **Plants stand out:** rooms use pale, low-contrast colors and no saturated greens. Everything is seen straight from the front and lit from the upper left.
- **Nothing floats in a room:** pots, tools and standing furniture drop to the floor. On the player's own wallpaper, things stay where they are put.
