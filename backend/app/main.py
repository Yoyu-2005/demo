import logging

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import adjuster, analytics, auth, claims, documents, estimate, health, policies
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging import RequestContextMiddleware, configure_logging

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    if len(settings.jwt_secret) < 32:
        logging.getLogger("app").warning("JWT_SECRET is shorter than 32 characters; use a random value.")
    app = FastAPI(title="ClaimClear API", version="0.1.0")

    # The last middleware added is the outermost, so CORS also wraps 500 responses.
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )
    register_error_handlers(app)

    api = APIRouter(prefix=API_PREFIX)
    for module in (health, auth, policies, estimate, claims, documents, adjuster, analytics):
        api.include_router(module.router)
    app.include_router(api)
    return app


app = create_app()
