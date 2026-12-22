from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

import pytest

from uptime_lite.cli import main


@pytest.mark.integration
def test_check_local_http_endpoint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Keep urllib on loopback even when a proxy is configured on the host.
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    requests: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            requests.append(self.path)
            self.send_response_only(200)
            self.send_header("Content-Length", "0")
            self.end_headers()

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        config = tmp_path / "checks.yaml"
        config.write_text(
            "checks:\n"
            "  - name: local\n"
            "    type: http\n"
            f"    target: http://127.0.0.1:{server.server_port}/health\n"
            "    expected_status: [200]\n",
            encoding="utf-8",
        )
        db = tmp_path / "uptime.db"
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            status = main(["check", "-c", str(config), "-d", str(db), "--no-alerts"])
        finally:
            server.shutdown()
            thread.join()

    assert status == 0
    assert requests == ["/health"]
