"""Smoke tests for the health endpoint."""

from fastapi.testclient import TestClient

from concierge_api.main import app


def test_health_endpoint() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "concierge-api"}
