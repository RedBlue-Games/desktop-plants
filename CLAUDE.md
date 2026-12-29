Read README.md for commands and layout, docs/design.md for design rules and roadmap.

- Run `python dev.py check` before calling work done.
- `garden.py` must stay free of Qt imports.
- When changing saved fields, bump `VERSION` in `save.py` and migrate old saves.
- Use `--data-dir` when testing so the player's real save is never touched.
