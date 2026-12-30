"""Startup: command line, logging and the Qt application."""

import argparse
import logging
import sys
from pathlib import Path

from PySide6.QtCore import QLockFile, QStandardPaths
from PySide6.QtWidgets import QApplication

from desktop_plants.desktop import Desktop


def main() -> None:
    parser = argparse.ArgumentParser(prog="desktop-plants")
    parser.add_argument("--data-dir", type=Path, help="where to keep the save and log")
    parser.add_argument("--speed", type=float, default=1.0, help="simulation speed (1 = real time)")
    parser.set_defaults(debug=False)
    if not getattr(sys, "frozen", False):  # the download for players doesn't have it
        parser.add_argument(
            "--debug", action="store_true", help="a separate garden with everything unlocked"
        )
    args = parser.parse_args()
    if args.speed <= 0:
        parser.error("--speed must be above 0")

    app = QApplication(sys.argv[:1])
    app.setApplicationName("Desktop Plants")
    app.setQuitOnLastWindowClosed(False)

    location = QStandardPaths.StandardLocation.AppDataLocation
    data_dir = args.data_dir or Path(QStandardPaths.writableLocation(location))
    if args.debug:
        data_dir /= "debug"  # never the real garden
    data_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=data_dir / "desktop-plants.log",
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    lock = QLockFile(str(data_dir / "running.lock"))
    if not lock.tryLock(100):
        sys.exit("Desktop Plants is already running.")

    save_path = data_dir / "garden.json"
    is_new = not save_path.exists()
    desktop = Desktop(save_path, args.speed, args.debug)
    desktop.enter()
    if desktop.debug and is_new:
        desktop.debug.start()
    desktop.welcome()
    app.aboutToQuit.connect(desktop.leave)
    sys.exit(app.exec())
