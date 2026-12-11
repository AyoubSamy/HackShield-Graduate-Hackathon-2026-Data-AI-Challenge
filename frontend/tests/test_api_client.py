import httpx

from services import api_client


def test_frontend_handles_backend_unavailability(monkeypatch) -> None:
    class OfflineClient:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def get(self, _url):
            raise httpx.ConnectError("backend offline")

    monkeypatch.setattr(api_client.httpx, "Client", lambda **_kwargs: OfflineClient())
    status = api_client.get_infrastructure_status()
    assert status["backend_available"] is False
    assert "backend offline" in status["error"]
    assert status["vision_available"] is False


def test_frontend_reads_vision_status_through_backend(monkeypatch) -> None:
    class Response:
        def __init__(self, payload):
            self.payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self.payload

    class OnlineClient:
        def __init__(self):
            self.urls = []

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def get(self, url):
            self.urls.append(url)
            if url.endswith("/health/vision"):
                return Response({"vision_service": {"available": True, "model_available": False}})
            return Response({"status": "healthy"})

    client = OnlineClient()
    monkeypatch.setattr(api_client.httpx, "Client", lambda **_kwargs: client)
    status = api_client.get_infrastructure_status()
    assert status["backend_available"] is True
    assert status["vision_available"] is True
    assert status["model_available"] is False
    assert all("backend" in url for url in client.urls)
