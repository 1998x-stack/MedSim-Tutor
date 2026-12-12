"""UI is disabled by default and blocks remote clients when enabled."""

from fastapi.testclient import TestClient

from medsim.config import Settings
from medsim.main import create_app


def test_explorer_disabled():
    with TestClient(create_app(Settings(explorer_enabled=False))) as client:
        assert client.get("/explorer").status_code == 404


def test_explorer_remote_denied():
    with TestClient(create_app(Settings(explorer_enabled=True))) as client:
        assert client.get("/explorer").status_code == 403
        assert client.get("/explorer/api/courses").status_code == 403


def test_local_ui_shell():
    with TestClient(create_app(Settings(explorer_enabled=True)),
                    client=("127.0.0.1", 50000), base_url="http://127.0.0.1") as client:
        result = client.get("/explorer")
        assert result.status_code == 200
        assert "Knowledge Explorer" in result.text
        assert "frame-ancestors 'none'" in result.headers["Content-Security-Policy"]


def test_nonlocal_host_denied():
    with TestClient(create_app(Settings(explorer_enabled=True)),
                    client=("127.0.0.1", 50000), base_url="http://untrusted.example") as client:
        assert client.get("/explorer").status_code == 403
