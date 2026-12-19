"""Integration tests for ZeroLeak local service, session isolation, auth, UI, and Explorer file client."""
import json
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.explorer_protect import protect_file  # noqa: E402
from zeroleak.service import ZeroLeakApp, make_handler  # noqa: E402


def _start_test_server(token: str = "test-secret-token"):
    app = ZeroLeakApp(token=token, llama=None, allowed_extension_origins={"chrome-extension://abcdefghijklmnop"})
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(app, 0))
    port = srv.server_address[1]
    # Rebind handler with exact assigned port for strict Host validation
    srv.RequestHandlerClass = make_handler(app, port)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, f"http://127.0.0.1:{port}", token


def _req(url: str, method: str = "GET", body: dict | None = None, headers: dict | None = None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.headers, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read().decode("utf-8")


def test_health_and_ui_cookie():
    srv, base, token = _start_test_server()
    try:
        code, _hdrs, raw = _req(f"{base}/v1/health")
        assert code == 200
        h = json.loads(raw)
        assert h["status"] == "ok" and h["protection_default"] == "regex_only"

        code, hdrs, html = _req(f"{base}/")
        assert code == 200 and "ZeroLeak" in html
        cookie = hdrs.get("Set-Cookie", "")
        assert "HttpOnly" in cookie and "SameSite=Strict" in cookie and token in cookie
    finally:
        srv.shutdown()
        srv.server_close()


def test_auth_and_host_origin_checks():
    srv, base, token = _start_test_server()
    try:
        code, _, _ = _req(f"{base}/v1/protect", "POST", {"text": "hi"}, {"Content-Type": "application/json"})
        assert code == 401

        code, _, _ = _req(f"{base}/v1/health", headers={"Host": "evil.example"})
        assert code == 403

        code, _, _ = _req(f"{base}/v1/health", headers={"Origin": "https://evil.example"})
        assert code == 403

        code, hdrs, _ = _req(f"{base}/v1/health", headers={"Origin": "chrome-extension://abcdefghijklmnop"})
        assert code == 200
        assert hdrs.get("Access-Control-Allow-Origin") == "chrome-extension://abcdefghijklmnop"
    finally:
        srv.shutdown()
        srv.server_close()


def test_session_isolation_roundtrip_and_no_raw_values_in_metadata():
    srv, base, token = _start_test_server()
    auth = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    try:
        secret_a = "alice.demo@kaveri-labs.in"
        secret_b = "bob.demo@kaveri-labs.in"
        code, _, raw_a = _req(f"{base}/v1/protect", "POST",
                              {"text": f"Email {secret_a}", "mode": "BALANCED", "session_id": "tab-1", "surface": "ext"}, auth)
        assert code == 200
        da = json.loads(raw_a)
        assert da["protection_level"] == "regex_only"
        assert secret_a not in da["masked"] and "«EMAIL_1»" in da["masked"]

        code, _, raw_b = _req(f"{base}/v1/protect", "POST",
                              {"text": f"Email {secret_b}", "mode": "BALANCED", "session_id": "tab-2", "surface": "ext"}, auth)
        assert code == 200
        db = json.loads(raw_b)
        assert secret_b not in db["masked"] and "«EMAIL_1»" in db["masked"]

        # Metadata never leaks raw values (CLAUDE.md rule #4)
        code, _, raw_s = _req(f"{base}/v1/sessions", headers={"Authorization": f"Bearer {token}"})
        assert code == 200
        assert secret_a not in raw_s and secret_b not in raw_s

        # Shredding tab-1 must leave tab-2 intact
        code, _, _ = _req(f"{base}/v1/shred", "POST", {"session_id": "tab-1"}, auth)
        assert code == 200

        code, _, _ = _req(f"{base}/v1/restore", "POST", {"session_id": "tab-1", "text": "Reply «EMAIL_1»"}, auth)
        assert code == 404

        code, _, raw_r = _req(f"{base}/v1/restore", "POST", {"session_id": "tab-2", "text": "Reply «EMAIL_1»"}, auth)
        assert code == 200
        dr = json.loads(raw_r)
        assert dr["restored"] == 1 and secret_b in dr["restored_text"]
    finally:
        srv.shutdown()
        srv.server_close()


def test_explorer_protect_writes_masked_copy(tmp_path: Path, monkeypatch):
    import scripts.explorer_protect as ep

    def _offline(_text: str, _mode: str) -> dict:
        raise OSError("service down for unit test")

    monkeypatch.setattr(ep, "call_service", _offline)
    src = tmp_path / "notes.txt"
    orig = "Contact ravi@kaveri-labs.in or +91 98765 43210."
    src.write_text(orig, encoding="utf-8")
    out, resp = protect_file(src, mode="BALANCED", allow_fallback=True)
    assert out == tmp_path / "notes.masked.txt"
    assert src.read_text(encoding="utf-8") == orig  # original untouched
    masked = out.read_text(encoding="utf-8")
    assert "ravi@kaveri-labs.in" not in masked and "«EMAIL_1»" in masked
    assert resp["protection_level"] == "regex_only"
