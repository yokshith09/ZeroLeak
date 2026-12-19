"""Install or remove the per-user Windows Explorer right-click menu ("Mask with ZeroLeak").

Uses HKCU (no Administrator privileges required).

    python scripts/install_windows_menu.py
    python scripts/install_windows_menu.py --uninstall
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

EXTS = [".txt", ".log", ".md", ".env", ".csv", ".json", ".yaml", ".yml"]
VERB_NAME = "ZeroLeakMask"
LABEL = "Mask with ZeroLeak"


def _menu_key(ext: str) -> str:
    return rf"Software\Classes\SystemFileAssociations\{ext}\shell\{VERB_NAME}"


def install(mode: str = "BALANCED") -> None:
    if os.name != "nt":
        raise RuntimeError("Windows registry installer only runs on Windows")
    import winreg

    script = (Path(__file__).resolve().parent / "explorer_protect.py").resolve()
    cmd = f'"{sys.executable}" "{script}" --mode {mode} "%1"'
    for ext in EXTS:
        key_path = _menu_key(ext)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, LABEL)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{key_path}\command") as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, cmd)
    print(f"Installed '{LABEL}' for {', '.join(EXTS)} (HKCU, mode={mode}).")


def uninstall() -> None:
    if os.name != "nt":
        raise RuntimeError("Windows registry installer only runs on Windows")
    import winreg

    for ext in EXTS:
        base = _menu_key(ext)
        for path in (rf"{base}\command", base):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
            except FileNotFoundError:
                pass
    print(f"Removed '{LABEL}' from HKCU.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="BALANCED", choices=["STRICT", "BALANCED", "DEVELOPER"])
    ap.add_argument("--uninstall", action="store_true")
    a = ap.parse_args()
    uninstall() if a.uninstall else install(a.mode)


if __name__ == "__main__":
    main()
