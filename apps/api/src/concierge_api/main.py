"""FastAPI application entrypoint."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from concierge_api.config import get_settings
from concierge_api.db.pool import close_db_pool, init_db_pool
from concierge_api.routes.admin import router as admin_router
from concierge_api.routes.concierge import router as concierge_router
from concierge_api.routes.payments import router as payments_router
from concierge_api.routes.whatsapp import router as whatsapp_router


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize and cleanly close the PostgreSQL connection pool."""
    await init_db_pool()
    try:
        yield
    finally:
        await close_db_pool()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title="SA Hotel & Lodge AI Concierge API",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(admin_router)
    app.include_router(concierge_router)
    app.include_router(payments_router)
    app.include_router(whatsapp_router)

    @app.get("/health", tags=["system"])
    async def health() -> dict[str, str]:
        return {"status": "ok", "service": "concierge-api"}

    return app


app = create_app()
