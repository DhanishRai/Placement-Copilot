import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from pymongo.errors import PyMongoError
from .database.session import DatabaseUnavailable, database_lifespan
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api.auth import router as auth_router
from .api.analysis import router as analysis_router
from .auth.limits import LoginLimiter
from .auth.security import AuthConfigurationError, token_settings
from .api.health import router
from .config import frontend_origins

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app):
    token_settings()
    async with database_lifespan(app):
        yield


def create_app() -> FastAPI:
    app = FastAPI(title="Career Co-Pilot API", lifespan=lifespan)
    app.include_router(router)
    app.include_router(auth_router)
    app.include_router(analysis_router)
    app.state.login_limiter = LoginLimiter()

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # FastAPI's default errors can echo input, including the entire JSON body.
        return JSONResponse({"detail": "Invalid request data"}, status_code=422)

    async def unavailable(request, exc):
        logger.error("Authentication service unavailable")
        return JSONResponse({"detail": "Service temporarily unavailable"}, status_code=503)

    for error in (DatabaseUnavailable, PyMongoError, AuthConfigurationError):
        app.add_exception_handler(error, unavailable)

    @app.middleware("http")
    async def log_request(request: Request, call_next):
        try:
            response = await call_next(request)
        except Exception:
            logger.error("Unhandled API error")
            response = JSONResponse({"detail": "Internal server error"}, status_code=500)
        logger.info("API response %d", response.status_code)
        return response

    app.add_middleware(CORSMiddleware, allow_origins=frontend_origins(), allow_methods=["GET", "POST", "PUT"],
                       allow_headers=["Authorization", "Content-Type"])
    return app


app = create_app()
