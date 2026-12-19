"""Stage D client: Windows global hotkey utility for clipboard protect/restore.

Default hotkeys (no extra dependencies, uses Windows RegisterHotKey via ctypes):
  - Ctrl + Alt + M  -> mask clipboard text via local ZeroLeak service
  - Ctrl + Alt + R  -> restore placeholders in clipboard text

Note (edge case G5): Windows Clipboard History (Win+V) may retain unmasked text copied earlier.

    python scripts/hotkey_protect.py --mode BALANCED
    python scripts/hotkey_protect.py --action mask   # one-shot without daemon loop
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from zeroleak.service import DEFAULT_PORT, PORT_FILE, TOKEN_FILE  # noqa: E402

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
WM_HOTKEY = 0x0312
HOTKEY_MASK = 1
HOTKEY_RESTORE = 2
SESSION_ID = "hotkey-default"


def _get_clipboard() -> str:
    p = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; Get-Clipboard -Raw"],
        capture_output=True, text=True, encoding="utf-8",
    )
    return p.stdout or ""


def _set_clipboard(text: str) -> None:
    subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "[Console]::InputEncoding = [System.Text.Encoding]::UTF8; "
         "Set-Clipboard -Value ([Console]::In.ReadToEnd())"],
        input=text, text=True, encoding="utf-8", check=True,
    )


def _post(path: str, payload: dict) -> dict:
    port = int(PORT_FILE.read_text(encoding="utf-8").strip()) if PORT_FILE.exists() else DEFAULT_PORT
    token = TOKEN_FILE.read_text(encoding="utf-8").strip() if TOKEN_FILE.exists() else ""
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def _notify(msg: str, warn: bool = False) -> None:
    print(msg, file=sys.stderr if warn else sys.stdout, flush=True)
    if os.name == "nt":
        try:
            ctypes.windll.user32.MessageBoxW(0, msg, "ZeroLeak Hotkey", 0x30 if warn else 0x40)
        except Exception:
            pass


def run_action(action: str, mode: str) -> None:
    text = _get_clipboard()
    if not text.strip():
        _notify("Clipboard is empty.", warn=True)
        return
    if action == "mask":
        resp = _post("/v1/protect", {"text": text, "mode": mode, "session_id": SESSION_ID, "surface": "hotkey"})
        _set_clipboard(resp["masked"])
        level = resp.get("protection_level", "regex_only")
        n = resp.get("report", {}).get("masked", 0)
        warn = level != "full"
        _notify(
            f"Masked {n} item(s) on clipboard [{level}]."
            + (" REDUCED PROTECTION: rules only — names may be missed." if warn else ""),
            warn=warn,
        )
    else:
        resp = _post("/v1/restore", {"text": text, "session_id": SESSION_ID})
        _set_clipboard(resp["restored_text"])
        _notify(
            f"Restored {resp.get('restored', 0)} token(s). "
            f"Unknown: {len(resp.get('unknown_tokens', []))}, Missing: {len(resp.get('missing_tokens', []))}."
        )


def listen(mode: str) -> None:
    if os.name != "nt":
        raise RuntimeError("Global hotkey listener currently supports Windows only.")
    user32 = ctypes.windll.user32
    if not user32.RegisterHotKey(None, HOTKEY_MASK, MOD_CONTROL | MOD_ALT, ord("M")):
        raise RuntimeError("Failed to register Ctrl+Alt+M (already in use?).")
    if not user32.RegisterHotKey(None, HOTKEY_RESTORE, MOD_CONTROL | MOD_ALT, ord("R")):
        user32.UnregisterHotKey(None, HOTKEY_MASK)
        raise RuntimeError("Failed to register Ctrl+Alt+R (already in use?).")
    print(f"ZeroLeak hotkeys active (mode={mode}): Ctrl+Alt+M = Mask clipboard, Ctrl+Alt+R = Restore clipboard.", flush=True)
    msg = wt.MSG()
    try:
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
            if msg.message == WM_HOTKEY:
                try:
                    if msg.wParam == HOTKEY_MASK:
                        run_action("mask", mode)
                    elif msg.wParam == HOTKEY_RESTORE:
                        run_action("restore", mode)
                except Exception as exc:
                    _notify(f"ZeroLeak error: {exc}", warn=True)
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
    finally:
        user32.UnregisterHotKey(None, HOTKEY_MASK)
        user32.UnregisterHotKey(None, HOTKEY_RESTORE)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="BALANCED", choices=["STRICT", "BALANCED", "DEVELOPER"])
    ap.add_argument("--action", choices=["mask", "restore"], help="run once on current clipboard and exit")
    a = ap.parse_args()
    run_action(a.action, a.mode) if a.action else listen(a.mode)


if __name__ == "__main__":
    main()
