"""ZeroLeak unified local HTTP service (127.0.0.1 only, stdlib-first).

Owns isolated per-session Vault instances, a serialized inference lock for llama-server,
optional lazy llama-server (--no-webui) lifecycle with Windows Job Object cleanup,
and serves the local ZeroLeak web UI on `/`.

    python -m zeroleak.service --port 8765 --model-url http://127.0.0.1:8080
    python -m zeroleak.service --port 8765 --model models/zeroleak-run3-IQ3_M-imatrix.gguf
"""
from __future__ import annotations

import argparse
import ctypes
import http.cookies
import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

from .model import LlamaServerModel
from .pipeline import protect
from .vault import Vault, VaultExpired

DEFAULT_PORT = 8765
UI_PATH = Path(__file__).resolve().parent / "ui" / "index.html"
STATE_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".zeroleak") / "ZeroLeak"
TOKEN_FILE = STATE_DIR / "token"
PORT_FILE = STATE_DIR / "port"


def write_restricted_token(path: Path = TOKEN_FILE, token: str | None = None) -> str:
    """Write a random per-boot token under user-scoped state dir."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tok = token or secrets.token_urlsafe(32)
    path.write_text(tok, encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return tok


def _assign_windows_job_object(proc: subprocess.Popen) -> int | None:
    """Bind child llama-server to a Windows Job Object so it exits if Python is killed."""
    if os.name != "nt":
        return None
    try:
        kernel32 = ctypes.windll.kernel32
        job = kernel32.CreateJobObjectW(None, None)
        if not job:
            return None

        class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64),
                ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", ctypes.c_uint32),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", ctypes.c_uint32),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", ctypes.c_uint32),
                ("SchedulingClass", ctypes.c_uint32),
            ]

        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [(n, ctypes.c_uint64) for n in (
                "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                "ReadTransferCount", "WriteTransferCount", "OtherTransferCount",
            )]

        class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
                ("IoInfo", IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        ok = kernel32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
        if not ok:
            kernel32.CloseHandle(job)
            return None
        kernel32.AssignProcessToJobObject(job, int(proc._handle))
        return int(job)
    except Exception:
        return None


class LlamaManager:
    """Connects to an existing local llama-server or lazily spawns one with --no-webui."""

    def __init__(
        self,
        model_url: str = "http://127.0.0.1:8080",
        model_path: str | None = None,
        device: str | None = None,
        idle_seconds: float = 600.0,
        gpu_layers: int = 99,
    ):
        parsed = urllib.parse.urlparse(model_url)
        if parsed.hostname not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("model_url must be loopback-only")
        self.model_url = model_url.rstrip("/")
        self.port = parsed.port or 8080
        self.model_path = Path(model_path) if model_path else None
        self.device = device
        self.idle_seconds = idle_seconds
        self.gpu_layers = gpu_layers
        self._proc: subprocess.Popen | None = None
        self._job_handle: int | None = None
        self._api_key: str | None = None
        self._last_used = 0.0
        self._lock = threading.Lock()
        self.infer_lock = threading.Lock()

    def _ping(self, url: str) -> bool:
        try:
            with urllib.request.urlopen(f"{url}/health", timeout=1.0) as r:
                return json.loads(r.read()).get("status") == "ok"
        except Exception:
            return False

    def status(self) -> str:
        if self._ping(self.model_url):
            return "ready"
        if self._proc is not None and self._proc.poll() is None:
            return "starting"
        if self.model_path and self.model_path.exists() and shutil.which("llama-server"):
            return "offline_launchable"
        return "offline"

    def get_model(self) -> Callable[[str], list[dict]] | None:
        """Return a thread-safe LlamaServerModel callable if available, else None."""
        with self._lock:
            self._last_used = time.monotonic()
            if self._ping(self.model_url):
                return LlamaServerModel(self.model_url, token=self._api_key)
            if not (self.model_path and self.model_path.exists() and shutil.which("llama-server")):
                return None
            if self._proc is None or self._proc.poll() is not None:
                self._api_key = secrets.token_urlsafe(24)
                cmd = [
                    "llama-server",
                    "-m", str(self.model_path),
                    "--host", "127.0.0.1",
                    "--port", str(self.port),
                    "-c", "4096",
                    "-np", "1",
                    "-fa", "on",
                    "--no-webui",
                    "--api-key", self._api_key,
                    "-ngl", str(self.gpu_layers),
                ]
                if self.device:
                    cmd += ["--device", self.device]
                self._proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self._job_handle = _assign_windows_job_object(self._proc)
            deadline = time.monotonic() + 60.0
            while time.monotonic() < deadline:
                if self._proc.poll() is not None:
                    self._proc = None
                    return None
                if self._ping(self.model_url):
                    return LlamaServerModel(self.model_url, token=self._api_key)
                time.sleep(0.5)
            return None

    def maybe_idle_unload(self) -> None:
        with self._lock:
            if (
                self._proc is not None
                and self._proc.poll() is None
                and self.idle_seconds > 0
                and (time.monotonic() - self._last_used) > self.idle_seconds
            ):
                self.stop()

    def stop(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        self._proc = None
        if self._job_handle and os.name == "nt":
            try:
                ctypes.windll.kernel32.CloseHandle(self._job_handle)
            except Exception:
                pass
            self._job_handle = None


@dataclass
class SessionEntry:
    vault: Vault
    surface: str = "api"
    created: float = field(default_factory=time.time)
    last_used: float = field(default_factory=time.time)
    lock: threading.Lock = field(default_factory=threading.Lock)
    counts_by_type: dict[str, int] = field(default_factory=dict)


class SessionStore:
    """Thread-safe map of session_id -> isolated Vault. Never exposes raw values in metadata."""

    def __init__(self, ttl_seconds: float = 1800.0):
        self._ttl = ttl_seconds
        self._sessions: dict[str, SessionEntry] = {}
        self._lock = threading.Lock()

    def get_or_create(self, session_id: str | None, surface: str = "api") -> tuple[str, SessionEntry]:
        sid = (session_id or "").strip() or f"s-{secrets.token_hex(6)}"
        with self._lock:
            entry = self._sessions.get(sid)
            if entry is None:
                entry = SessionEntry(vault=Vault(ttl_seconds=self._ttl), surface=surface)
                self._sessions[sid] = entry
            entry.last_used = time.time()
            return sid, entry

    def get(self, session_id: str) -> SessionEntry | None:
        with self._lock:
            return self._sessions.get(session_id)

    def shred(self, session_id: str | None = None, shred_all: bool = False) -> int:
        with self._lock:
            if shred_all:
                n = len(self._sessions)
                for e in self._sessions.values():
                    e.vault.shred()
                self._sessions.clear()
                return n
            if session_id and session_id in self._sessions:
                self._sessions.pop(session_id).vault.shred()
                return 1
            return 0

    def metadata(self) -> list[dict]:
        with self._lock:
            now = time.time()
            return [
                {
                    "session_id": sid,
                    "surface": e.surface,
                    "age_seconds": round(now - e.created, 1),
                    "idle_seconds": round(now - e.last_used, 1),
                    "counts_by_type": dict(e.counts_by_type),
                }
                for sid, e in self._sessions.items()
            ]


def compute_protection_level(report: dict) -> str:
    if not report.get("model_used"):
        return "regex_only"
    warnings = report.get("warnings") or []
    if any("model failed" in w or "regex-only" in w for w in warnings):
        return "partial_regex_fallback"
    return "full"


class ZeroLeakApp:
    def __init__(
        self,
        token: str,
        llama: LlamaManager | None = None,
        store: SessionStore | None = None,
        allowed_extension_origins: set[str] | None = None,
    ):
        self.token = token
        self.llama = llama
        self.store = store or SessionStore()
        self.allowed_extension_origins = allowed_extension_origins or set()
        self._infer_lock = threading.Lock()


def make_handler(app: ZeroLeakApp, bound_port: int) -> type[BaseHTTPRequestHandler]:
    allowed_hosts = {f"127.0.0.1:{bound_port}", f"localhost:{bound_port}", f"[::1]:{bound_port}"}
    ui_origins = {f"http://127.0.0.1:{bound_port}", f"http://localhost:{bound_port}"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:  # never log request bodies or tokens
            pass

        def _check_host(self) -> bool:
            host = (self.headers.get("Host") or "").strip().lower()
            if host in allowed_hosts:
                return True
            self._send_json(403, {"error": "forbidden_host"})
            return False

        def _cors_origin(self) -> str | None:
            origin = (self.headers.get("Origin") or "").strip()
            if not origin:
                return None
            if origin in ui_origins or origin in app.allowed_extension_origins:
                return origin
            return "DENY"

        def _set_cors(self, origin: str | None) -> None:
            if origin and origin != "DENY":
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Vary", "Origin")

        def _send_json(self, code: int, payload: dict, origin: str | None = None) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self._set_cors(origin)
            self.end_headers()
            self.wfile.write(raw)

        def _authorized(self) -> bool:
            auth = self.headers.get("Authorization") or ""
            if auth.startswith("Bearer ") and secrets.compare_digest(auth[7:].strip(), app.token):
                return True
            cookie_hdr = self.headers.get("Cookie") or ""
            if cookie_hdr:
                c = http.cookies.SimpleCookie()
                try:
                    c.load(cookie_hdr)
                    m = c.get("zl_session")
                    if m and secrets.compare_digest(m.value, app.token):
                        return True
                except http.cookies.CookieError:
                    pass
            return False

        def _read_json(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            if length > 2_000_000:
                raise ValueError("payload too large")
            raw = self.rfile.read(length) if length else b"{}"
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("expected JSON object")
            return data

        def do_OPTIONS(self) -> None:
            if not self._check_host():
                return
            origin = self._cors_origin()
            if origin == "DENY":
                self._send_json(403, {"error": "forbidden_origin"})
                return
            self.send_response(204)
            self._set_cors(origin)
            self.end_headers()

        def do_GET(self) -> None:
            if not self._check_host():
                return
            origin = self._cors_origin()
            if origin == "DENY":
                self._send_json(403, {"error": "forbidden_origin"})
                return
            path = urllib.parse.urlparse(self.path).path
            if path in ("/", "/index.html"):
                html = UI_PATH.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.send_header("Cache-Control", "no-store")
                # Same-origin HttpOnly cookie authenticates the local web UI without exposing token in JS/URLs
                self.send_header("Set-Cookie", f"zl_session={app.token}; HttpOnly; SameSite=Strict; Path=/")
                self.end_headers()
                self.wfile.write(html)
                return
            if path == "/v1/health":
                model_state = app.llama.status() if app.llama else "regex_only"
                self._send_json(200, {
                    "status": "ok",
                    "model_state": model_state,
                    "protection_default": "full" if model_state == "ready" else "regex_only",
                    "sessions_count": len(app.store.metadata()),
                }, origin)
                return
            if path == "/v1/sessions":
                if not self._authorized():
                    self._send_json(401, {"error": "unauthorized"}, origin)
                    return
                self._send_json(200, {"sessions": app.store.metadata()}, origin)
                return
            self._send_json(404, {"error": "not_found"}, origin)

        def do_POST(self) -> None:
            if not self._check_host():
                return
            origin = self._cors_origin()
            if origin == "DENY":
                self._send_json(403, {"error": "forbidden_origin"})
                return
            if not self._authorized():
                self._send_json(401, {"error": "unauthorized"}, origin)
                return
            path = urllib.parse.urlparse(self.path).path
            try:
                body = self._read_json()
            except ValueError as e:
                self._send_json(400, {"error": str(e)}, origin)
                return

            if path == "/v1/protect":
                text = body.get("text")
                mode = body.get("mode", "BALANCED")
                surface = str(body.get("surface", "api"))[:32]
                if not isinstance(text, str):
                    self._send_json(400, {"error": "'text' must be a string"}, origin)
                    return
                sid, entry = app.store.get_or_create(body.get("session_id"), surface=surface)
                model = None
                if app.llama:
                    with app._infer_lock:
                        raw_model = app.llama.get_model()
                        if raw_model is not None:
                            def _locked_model(chunk: str, _m=raw_model) -> list[dict]:
                                return _m(chunk)
                            model = _locked_model
                        with entry.lock:
                            try:
                                res = protect(text, mode, model, entry.vault)
                            except (ValueError, VaultExpired) as e:
                                self._send_json(400, {"error": str(e)}, origin)
                                return
                            for t, c in res.report.get("counts_by_type", {}).items():
                                entry.counts_by_type[t] = entry.counts_by_type.get(t, 0) + c
                else:
                    with entry.lock:
                        try:
                            res = protect(text, mode, None, entry.vault)
                        except (ValueError, VaultExpired) as e:
                            self._send_json(400, {"error": str(e)}, origin)
                            return
                        for t, c in res.report.get("counts_by_type", {}).items():
                            entry.counts_by_type[t] = entry.counts_by_type.get(t, 0) + c
                level = compute_protection_level(res.report)
                self._send_json(200, {
                    "session_id": sid,
                    "masked": res.masked,
                    "protection_level": level,
                    "report": res.report,
                }, origin)
                return

            if path == "/v1/restore":
                sid = (body.get("session_id") or "").strip()
                text = body.get("text")
                if not isinstance(text, str) or not sid:
                    self._send_json(400, {"error": "'session_id' and 'text' are required"}, origin)
                    return
                entry = app.store.get(sid)
                if entry is None:
                    self._send_json(404, {"error": "session_not_found"}, origin)
                    return
                with entry.lock:
                    try:
                        r = entry.vault.restore(text)
                    except VaultExpired as e:
                        self._send_json(410, {"error": str(e)}, origin)
                        return
                self._send_json(200, {
                    "session_id": sid,
                    "restored_text": r.text,
                    "restored": r.restored,
                    "unknown_tokens": r.unknown_tokens,
                    "missing_tokens": r.missing_tokens,
                }, origin)
                return

            if path == "/v1/shred":
                n = app.store.shred(body.get("session_id"), shred_all=bool(body.get("all")))
                self._send_json(200, {"shredded": n}, origin)
                return

            self._send_json(404, {"error": "not_found"}, origin)

    return Handler


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="zeroleak.service")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--model-url", default="http://127.0.0.1:8080")
    ap.add_argument("--model", help="optional GGUF path to lazily launch llama-server --no-webui")
    ap.add_argument("--device", help="optional llama-server --device (e.g. Vulkan1)")
    ap.add_argument("--idle-seconds", type=float, default=600.0)
    ap.add_argument("--allow-extension-origin", action="append", default=[],
                    help="exact chrome-extension://<id> origin to allow via CORS")
    ap.add_argument("--regex-only", action="store_true", help="disable model calls completely")
    a = ap.parse_args(argv)

    token = secrets.token_urlsafe(32)
    llama = None if a.regex_only else LlamaManager(
        model_url=a.model_url,
        model_path=a.model,
        device=a.device,
        idle_seconds=a.idle_seconds,
    )
    app = ZeroLeakApp(token=token, llama=llama, allowed_extension_origins=set(a.allow_extension_origin))

    class _ExclusiveHTTPServer(ThreadingHTTPServer):
        allow_reuse_address = False

    try:
        srv = _ExclusiveHTTPServer(("127.0.0.1", a.port), make_handler(app, a.port))
    except OSError as exc:
        print(f"ZeroLeak service could not bind 127.0.0.1:{a.port} ({exc}). Stop the existing instance first.", file=sys.stderr)
        sys.exit(1)

    # Write token/port only after bind succeeds so a duplicate start never breaks the live service.
    write_restricted_token(TOKEN_FILE, token=token)
    PORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    PORT_FILE.write_text(str(a.port), encoding="utf-8")
    print(f"ZeroLeak service listening on http://127.0.0.1:{a.port}", flush=True)
    print(f"Token saved to {TOKEN_FILE}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if llama:
            llama.stop()
        srv.server_close()


if __name__ == "__main__":
    main()
