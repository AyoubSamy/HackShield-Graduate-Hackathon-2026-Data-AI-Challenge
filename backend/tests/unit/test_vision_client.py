from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi.testclient import TestClient

from app.clients.vision_client import VisionServiceClient
from app.core.config import Settings
from app.main import app


def test_vision_health_reports_degraded_when_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(
        VisionServiceClient,
        "get_health",
        AsyncMock(return_value={"available": False, "status": "unavailable", "error": "offline"}),
    )
    response = TestClient(app).get("/health/vision")
    assert response.status_code == 200
    assert response.json()["status"] == "degraded"
    assert response.json()["vision_service"]["available"] is False


@pytest.mark.asyncio
async def test_vision_client_handles_http_errors(monkeypatch) -> None:
    import app.clients.vision_client as vision_client_module

    class OfflineClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, _url):
            raise httpx.ConnectError("offline")

    monkeypatch.setattr(vision_client_module, "get_settings", lambda: Settings())
    monkeypatch.setattr(vision_client_module.httpx, "AsyncClient", lambda **_kwargs: OfflineClient())
    result = await VisionServiceClient().get_health()
    assert result["available"] is False
    assert result["status"] == "unavailable"
