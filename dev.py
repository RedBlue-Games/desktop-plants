"""Developer commands. Needs only Python: `python dev.py setup`, then run / fast / check."""

import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
PY = VENV / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")

HELP = """usage: python dev.py <command>

  setup   create .venv and install everything
  run     start the game with a separate dev save (.dev-data)
  fast    same, but one real second is one game hour
  debug   everything unlocked, with a debug page in the book (.dev-data/debug)
  check   lint, formatting and tests (what CI runs)
  format  fix lint and formatting automatically
  build   make a standalone Windows app in dist/
"""


def py(*args: str) -> None:
    if not PY.exists():
        sys.exit("No .venv yet. Run: python dev.py setup")
    code = subprocess.call([str(PY), *args], cwd=ROOT)
    if code:
        sys.exit(code)


def main() -> None:
    command, extra = (sys.argv[1] if len(sys.argv) > 1 else "help"), sys.argv[2:]
    game = ["-m", "desktop_plants", "--data-dir", str(ROOT / ".dev-data")]
    if command == "setup":
        if not PY.exists():
            venv.create(VENV, with_pip=True)
        py("-m", "pip", "install", "-q", "-e", ".[dev]")
        print("Ready. Try: python dev.py fast")
    elif command == "run":
        py(*game, *extra)
    elif command == "fast":
        py(*game, "--speed", "3600", *extra)
    elif command == "debug":
        py(*game, "--debug", *extra)
    elif command == "check":
        py("-m", "ruff", "check", ".")
        py("-m", "ruff", "format", "--check", ".")
        py("-m", "pytest", "-q", *extra)
    elif command == "format":
        py("-m", "ruff", "check", "--fix", ".")
        py("-m", "ruff", "format", ".")
    elif command == "build":
        py("-m", "pip", "install", "-q", "-e", ".[build]")
        py("tools/build.py")
    else:
        print(HELP)


if __name__ == "__main__":
    main()
