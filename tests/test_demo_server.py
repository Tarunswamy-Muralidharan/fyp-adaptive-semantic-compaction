"""HTTP-level checks for the demonstration server's static, eval and upload endpoints."""

from __future__ import annotations

import http.client
import json
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

DEMO_DIR = Path(__file__).resolve().parents[1] / "demo"
if str(DEMO_DIR) not in sys.path:
    sys.path.insert(0, str(DEMO_DIR))  # server.py imports compare and patterns from demo/

from demo import server


@pytest.fixture(scope="module")
def client():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    host = f"localhost:{httpd.server_port}"

    def request(method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", httpd.server_port, timeout=15)
        hdrs = {"Host": host, **(headers or {})}
        conn.request(method, path, body=body, headers=hdrs)
        response = conn.getresponse()
        raw = response.read()
        status = response.status
        conn.close()
        return status, raw

    try:
        yield request
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def test_static_pages_and_eval_api(client):
    for path in ("/", "/codebase", "/index.html", "/chat", "/detail", "/acon"):
        status, raw = client("GET", path)
        assert status == 200 and b"<html" in raw.lower()
    for path in ("/api/meta", "/api/status", "/api/files?task=T22", "/api/prompt?task=T22",
                 "/api/questions?task=T22", "/api/frame?i=0"):
        status, raw = client("GET", path)
        assert status == 200
        json.loads(raw)


@pytest.mark.parametrize("path,status", [
    ("/api/files?task=NOPE", 404),
    ("/api/extract?task=NOPE", 404),
    ("/view?task=NOPE", 404),
    ("/api/file?task=NOPE&path=x", 200),
    ("/api/prompt?task=NOPE", 200),
    ("/api/questions?task=NOPE", 200),
    ("/api/frame?i=abc", 200),
])
def test_unknown_task_and_bad_query_never_drop_connection(client, path, status):
    got, raw = client("GET", path)
    assert got == status
    assert isinstance(json.loads(raw), dict)


@pytest.mark.parametrize("body,status", [
    ("not json", 400),
    ("[]", 400),
    ('{"task":"NOPE","policy":"C4"}', 400),
    ('{"task":"T22","policy":"NOPE"}', 400),
    ('{"task":"T24Q","policy":"C3","mode":"scripted"}', 400),
])
def test_start_rejects_invalid_requests(client, body, status):
    got, raw = client("POST", "/api/start", body.encode(), {"Content-Type": "application/json"})
    assert got == status
    assert "error" in json.loads(raw)


def test_codebase_host_check_and_unknown_upload(client):
    payload = b"--t\r\nContent-Disposition: form-data; name=\"files\"; filename=\"a.txt\"\r\n\r\nhi\n\r\n--t--\r\n"
    ctype = "multipart/form-data; boundary=t"
    for headers in ({"Host": "evil.com"}, {"Origin": "http://evil.com"}):
        got, raw = client("POST", "/api/codebase", payload, {"Content-Type": ctype, **headers})
        assert got == 403 and "error" in json.loads(raw)
    ident = "a" * 32
    assert client("GET", f"/api/codebase/{ident}")[0] == 404
    assert client("DELETE", f"/api/codebase/{ident}")[0] == 404
    assert client("POST", f"/api/codebase/{ident}/ask", b'{"question":"hi"}',
                  {"Content-Type": "application/json"})[0] == 404
