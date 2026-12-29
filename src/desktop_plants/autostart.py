"""Start with Windows, through the current user's Run key."""

import sys
from pathlib import Path

NAME = "Desktop Plants"
KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
SUPPORTED = sys.platform == "win32"


def command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    return f'"{Path(sys.executable).with_name("pythonw.exe")}" -m desktop_plants'


def is_enabled() -> bool:
    if not SUPPORTED:
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as key:
            return winreg.QueryValueEx(key, NAME)[0] == command()
    except FileNotFoundError:
        return False


def set_enabled(enabled: bool) -> None:
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY) as key:
        if enabled:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, command())
        else:
            try:
                winreg.DeleteValue(key, NAME)
            except FileNotFoundError:
                pass
