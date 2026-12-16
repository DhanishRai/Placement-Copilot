import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api.health import router
from .config import frontend_origins

logger = logging.getLogger("uvicorn.error")


def create_app() -> FastAPI:
    app = FastAPI(title="Career Co-Pilot API")
    app.include_router(router)

    @app.middleware("http")
    async def log_request(request: Request, call_next):
        try:
            response = await call_next(request)
        except Exception:
            logger.error("Unhandled API error")
            response = JSONResponse({"detail": "Internal server error"}, status_code=500)
        logger.info("API response %d", response.status_code)
        return response

    app.add_middleware(CORSMiddleware, allow_origins=frontend_origins(), allow_methods=["GET"])
    return app


app = create_app()
