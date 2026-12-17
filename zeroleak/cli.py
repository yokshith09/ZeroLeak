"""python -m zeroleak.cli protect [--mode M] [--model-url URL] < in.txt   (masked text -> stdout, report -> stderr)
   python -m zeroleak.cli demo [--mode M] [--model-url URL]                 (protect, then paste the AI reply, then restore)"""
import argparse
import json
import sys

from .model import LlamaServerModel
from .pipeline import protect
from .vault import Vault


def _read_block(prompt: str) -> str:
    print(prompt + " (finish with an empty line, then Ctrl+Z+Enter on Windows / Ctrl+D elsewhere)", file=sys.stderr)
    return sys.stdin.read()


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="zeroleak")
    ap.add_argument("command", choices=["protect", "demo"])
    ap.add_argument("--mode", default="BALANCED", choices=["STRICT", "BALANCED", "DEVELOPER"])
    ap.add_argument("--model-url", help="local llama-server, e.g. http://127.0.0.1:8080 (omit = regex-only)")
    ap.add_argument("--token", help="llama-server bearer token")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    model = LlamaServerModel(a.model_url, a.token) if a.model_url else None
    vault = Vault()

    text = sys.stdin.read() if a.command == "protect" else _read_block("Paste text to protect")
    res = protect(text, a.mode, model, vault)
    print(res.masked)
    print(json.dumps(res.report, indent=2), file=sys.stderr)
    if a.command == "demo":
        r = vault.restore(_read_block("\nPaste the AI reply to restore"))
        print("\n--- restored ---\n" + r.text)
        print(json.dumps({"restored": r.restored, "unknown_tokens": r.unknown_tokens,
                          "missing_tokens": r.missing_tokens}, indent=2), file=sys.stderr)
        vault.shred()


if __name__ == "__main__":
    main()
