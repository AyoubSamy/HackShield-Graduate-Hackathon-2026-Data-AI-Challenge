import httpx

from app.core.config import get_settings


class VisionServiceClient:
    """Small HTTPX client for the vision service health endpoint."""

    async def get_health(self) -> dict[str, object]:
        settings = get_settings()
        url = f"{settings.vision_service_url.rstrip('/')}/health"
        try:
            async with httpx.AsyncClient(timeout=settings.http_timeout) as client:
                response = await client.get(url)
                response.raise_for_status()
                payload = response.json()
                if not isinstance(payload, dict):
                    raise ValueError("Vision health response must be a JSON object")
                return {"available": True, **payload}
        except (httpx.HTTPError, ValueError) as exc:
            return {
                "available": False,
                "status": "unavailable",
                "error": str(exc) or exc.__class__.__name__,
            }
