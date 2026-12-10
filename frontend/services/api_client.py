from typing import Any

import httpx

from config import BACKEND_URL, HTTP_TIMEOUT


def get_infrastructure_status() -> dict[str, Any]:
    try:
        with httpx.Client(timeout=HTTP_TIMEOUT) as client:
            backend_response = client.get(f"{BACKEND_URL}/health")
            backend_response.raise_for_status()
            vision_response = client.get(f"{BACKEND_URL}/health/vision")
            vision_response.raise_for_status()
            vision_status = vision_response.json().get("vision_service", {})
            return {
                "backend_available": True,
                "vision_available": vision_status.get("available", False),
                "model_available": vision_status.get("model_available", False),
                "error": None,
            }
    except (httpx.HTTPError, ValueError) as exc:
        return {
            "backend_available": False,
            "vision_available": False,
            "model_available": False,
            "error": str(exc) or exc.__class__.__name__,
        }
