from pathlib import Path

from fastapi import APIRouter

from app.core.config import get_settings

router = APIRouter(tags=["health"])


def health_payload() -> dict[str, object]:
    settings = get_settings()
    return {
        "service": "vision-service",
        "status": "healthy",
        "model_loaded": False,
        "model_available": Path(settings.model_path).is_file(),
        "version": "0.1.0",
    }


@router.get("/", name="root")
async def root() -> dict[str, object]:
    return health_payload()


@router.get("/health", name="health")
async def health() -> dict[str, object]:
    return health_payload()
