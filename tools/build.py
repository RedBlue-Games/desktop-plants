"""Build dist/Desktop Plants/ and a zip of it. Run through: python dev.py build"""

import shutil
import sys
from pathlib import Path

import PyInstaller.__main__
from PySide6.QtWidgets import QApplication

from desktop_plants.desktop import Desktop

ROOT = Path(__file__).parents[1]
NAME = "Desktop Plants"

app = QApplication([])
icon = ROOT / "build" / "icon.ico"
icon.parent.mkdir(exist_ok=True)
side = 256
if not Desktop._icon().pixmap(side, side).scaled(side, side).save(str(icon)):
    raise SystemExit("Could not write the icon")

PyInstaller.__main__.run(
    [
        str(ROOT / "src" / "desktop_plants" / "__main__.py"),
        f"--name={NAME}",
        "--windowed",
        "--noconfirm",
        "--log-level=WARN",
        f"--icon={icon}",
        "--collect-data=desktop_plants",
        f"--distpath={ROOT / 'dist'}",
        f"--workpath={ROOT / 'build'}",
        f"--specpath={ROOT / 'build'}",
    ]
)
dist = ROOT / "dist"
shutil.copy(ROOT / "LICENSE", dist / NAME / "LICENSE.txt")
shutil.copytree(ROOT / "tools" / "player", dist / NAME, dirs_exist_ok=True)
shutil.copy(Path(sys.base_prefix) / "LICENSE.txt", dist / NAME / "licenses" / "Python.txt")
archive = shutil.make_archive(str(dist / "desktop-plants-windows"), "zip", dist, NAME)
print(f"{archive}: {Path(archive).stat().st_size / 1e6:.0f} MB")
