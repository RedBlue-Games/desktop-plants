"""Startup: command line, logging and the Qt application."""

import argparse
import logging
import sys
from pathlib import Path

from PySide6.QtCore import QLockFile, QStandardPaths
from PySide6.QtWidgets import QApplication

from desktop_plants import palette
from desktop_plants.desktop import Desktop


def main() -> None:
    parser = argparse.ArgumentParser(prog="desktop-plants")
    parser.add_argument("--data-dir", type=Path, help="where to keep the save and log")
    parser.add_argument("--speed", type=float, default=1.0, help="simulation speed (1 = real time)")
    parser.add_argument("--palette", choices=palette.PALETTES, help="try other colors")
    args = parser.parse_args()
    if args.palette:
        palette.use(args.palette)
    if args.speed <= 0:
        parser.error("--speed must be above 0")

    app = QApplication(sys.argv[:1])
    app.setApplicationName("Desktop Plants")
    app.setQuitOnLastWindowClosed(False)

    location = QStandardPaths.StandardLocation.AppDataLocation
    data_dir = args.data_dir or Path(QStandardPaths.writableLocation(location))
    data_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=data_dir / "desktop-plants.log",
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    lock = QLockFile(str(data_dir / "running.lock"))
    if not lock.tryLock(100):
        sys.exit("Desktop Plants is already running.")

    desktop = Desktop(data_dir / "garden.json", args.speed)
    desktop.enter()
    app.aboutToQuit.connect(desktop.leave)
    sys.exit(app.exec())
