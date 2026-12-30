import os

import pytest
from fastapi.testclient import TestClient

from backend.cases.main import app as casesApp
from backend.screening.main import app as screeningApp


@pytest.mark.parametrize("app", [casesApp, screeningApp])
def testCorsPreflight(app):
    origin = next(value.strip() for value in os.environ.get("FRONTEND_ORIGIN", "http://localhost:5173").split(",") if value.strip())
    headers = {
        "Origin": origin,
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "Content-Type,X-Actor-Id",
    }
    client = TestClient(app)
    response = client.options("/health", headers=headers)
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    rejected = client.options("/health", headers={**headers, "Origin": "https://untrusted.invalid"})
    assert rejected.status_code == 400
    assert "access-control-allow-origin" not in rejected.headers
