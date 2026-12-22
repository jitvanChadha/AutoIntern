import io

import server


def _raw_response(body):
    h = server.Handler.__new__(server.Handler)
    h.request_version, h.requestline, h.command = "HTTP/1.1", "GET / HTTP/1.1", "GET"
    h.wfile = io.BytesIO()
    h._send(200, body)
    return h.wfile.getvalue().decode("latin-1")


def test_dashboard_cannot_be_framed_by_other_sites():
    head = _raw_response({"ok": 1}).split("\r\n\r\n")[0]
    assert "X-Frame-Options: DENY" in head
    assert "frame-ancestors 'none'" in head
