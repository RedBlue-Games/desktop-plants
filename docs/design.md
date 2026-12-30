# Design

The plants are the stars. The garden shares the desktop with you, never demands attention, and never punishes absence.

## Rules

- As realistic as possible: shapes, growth and care follow real plants, with sources in [botany.md](botany.md). Every species shows its Latin name.
- Growth comes from elapsed real time, including while the game is closed. Watering only fills the soil.
- Growth is a little faster than nature: a healthy Pothos shows its first change after a day and is lush in about 18 days. Other species scale from that.
- Neglected plants pause and wilt. They never die, and they recover after watering.
- Do things with tools in the garden, and look things up in the book. No system-style menus or dialogs, except the tray menu.
- A new garden is empty. The player spends the first 25 points on any plants and furniture, then a tutorial asks for one small task at a time, done with the real tools. It can always be skipped.
- Players choose what to unlock. Points come from healthy plants over time (up to four count), watering that was needed, and rooted cuttings. They buy any species, room or piece of furniture in any order, at different prices. Points are never lost, no day matters more than another, and whatever a player owns stays theirs. Prices are in `progress.py`; the most expensive thing should take about a week.
- The cat is company, not a chore: no hunger, no mess, and it never harms a plant. It chooses what to do at random and rests most of the time.
- No real money, streaks, daily rewards or energy.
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
6. **Furniture and own look (done):** shelves, tables, stands, hanging planter, game-styled menus.
7. **More species and sound (done):** Snake Plant, Basil, *Echeveria*, synthesized sounds.
8. **Tools and book (done):** tools replace menus, a pixel-art book holds everything else, watering animation, backgrounds.
9. **One world (done):** one scale and palette for everything, rooms with floors, large floor plants, pot shapes, a potting bench, tools that stand anywhere.
10. **Cozy (done, needs playtesting):** cleaner sprites, rooms with built-in windows and lamplight, a customizable cat with furniture and toys.
11. **One style (done, needs playtesting):** rooms, furniture and cat redrawn to match the plants, movable lamps and pictures, gentle progression.
12. **Pacing and balance** from playtests, ongoing.
13. **Public release** with a download (next).

Later ideas: seasons, flowering, visitors, photo mode, sharing, terrariums, bonsai.

## Art direction

Lessons from other pixel artists, with sources, are in the [art guide](art-guide.md).

Larger pixel art with individually recognizable stems and leaves, so pruning can target them. Integer scaling only.

- **One style: a storybook room, made the way the plants are.** Solid, rounded shapes in four tones, a dark outline in the object's own color, light from the upper left. Warm wood, wool, rope and paper; muted walls so that plants glow. Nothing cute for its own sake: no hearts, no pastels, no faces on objects.
- **Light makes it cozy:** `backdrop.py` paints with ramps and moves along them where light falls. By day the sun reaches the floor; after sunset the room is dim and the player's own lamps light it, wherever they stand or hang. Lamplight is one weak, smooth glow without rings or edges.
- **Windows look out on a place.** Village, town, lake or garden, painted from far to near with paler colors in the distance. The land stays the same all day; only the light changes. It never moves, so it doesn't draw the eye from the plants.
- **A room is only the building,** with curtains as an option. Everything else, including lamps, pictures and rugs, is furniture that can be moved.
- **Pictures in the book keep every pixel.** What doesn't fit at the page's size is drawn with the finer screen pixels, never by dropping pixels.
- **One scale:** 2 art pixels are 1 cm. Measure the real object before drawing it.
- **One palette:** [Apollo](https://lospec.com/palette-list/apollo) by AdamCYounis. `palette.py` maps every color to the nearest palette color. Never paint around it. Only contact shadows are see-through.
- **Clean lines:** `craft.py` holds the rules. Lines climb in even steps, single stray pixels join their neighbors, and outlines are a dark shade of what they surround, lighter toward the light. Thin leaves get a shadow below instead of an outline. Sources: the [Pixel Joint tutorial](https://gwern.net/doc/www/pixeljoint.com/ddfba8b00ecdc232df4936b61575ca99d5aba345.html) and Lospec on [colored outlines](https://lospec.com/articles/pixel-art-outlines-part-2-using-color).
- **One view outside:** windows belong to the room and share one sky, so there is one sun or moon. 
- **The cat** has a skeleton in `cat_art.py`, so any pose can blend into any other. It has real proportions and walks in a real cat's order: hind foot, then the front foot on the same side ([gait study](https://pmc.ncbi.nlm.nih.gov/articles/PMC4100729/)). Its furniture offers height, hiding places and play, as the [AAFP and ISFM guidelines](https://catvets.com/wp-content/uploads/2024/01/EnvironmentalNeedsGLS.pdf) advise.
- **Plants stand out:** rooms use muted, low-contrast walls and no greens; patterns are washed with the wall's own tone (`Scene.veil`) and views with haze (`outside.HAZE`). Everything is seen straight from the front and lit from the upper left.
- **Nothing floats in a room:** pots, tools and standing furniture drop to the floor. On the player's own wallpaper, things stay where they are put.
