# Design

The plants are the stars. The garden shares the desktop with you, never demands attention, and never punishes absence.

## Rules

- As realistic as possible: shapes, growth and care follow real plants, with sources in [botany.md](botany.md). Every species shows its Latin name.
- Growth comes from elapsed real time, including while the game is closed. Watering only fills the soil.
- Growth is a little faster than nature: a healthy Pothos shows its first change after a day and matures in about 18 days. Other species scale from that.
- Neglected plants pause and wilt. They never die, and they recover after watering.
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
2. **Realistic plants (in progress):** Pothos done, drawn leaf by leaf with wilting and wet soil. Monstera and Spider Plant next.
3. **Propagation:** prune, cutting in a glass, visible roots, potting, parent links. Completes the first playable version.
4. **Comfortable all day:** start with Windows, hide for fullscreen apps, click-through, focus mode, settings, Windows build.
5. **Content:** more species, pots and furniture, encyclopedia, family tree, journal, sound.

Later ideas: seasons, flowering, visitors, photo mode, sharing, terrariums, bonsai.

## Art direction

Larger pixel art with individually recognizable stems and leaves, so pruning can target them. Integer scaling only.
