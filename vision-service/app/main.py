import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.api.health import router as health_router
from app.core.config import get_settings

logger = logging.getLogger("vericlaim.vision")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    yield


app = FastAPI(
    title="VeriClaim Vision Service",
    version="0.1.0",
    description="Infrastructure API prepared for future vehicle damage inference.",
    lifespan=lifespan,
)
app.include_router(health_router)
