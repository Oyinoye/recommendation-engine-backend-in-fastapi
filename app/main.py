from contextlib import asynccontextmanager

from datetime import datetime

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .database import close_database, initialize_database
from .logger import logger, serialize_error
from .metrics import http_requests_total, metrics_response
from .redis_client import close_redis, get_redis
from .routes.event_routes import router as event_router
from .routes.user_routes import router as user_router
from .services.pubsub_service import close_pubsub, initialize_pubsub


@asynccontextmanager
async def lifespan(app: FastAPI):
    await initialize_database()
    await get_redis()
    await initialize_pubsub()
    yield
    await close_pubsub()
    await close_redis()
    await close_database()


settings = get_settings()
app = FastAPI(lifespan=lifespan)

allowed_origins = [origin.strip() for origin in settings.FRONTEND_URL.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.NODE_ENV != "production" else allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    response = await call_next(request)
    http_requests_total.labels(method=request.method, path=request.url.path, status=response.status_code).inc()
    return response


@app.exception_handler(Exception)
async def general_exception_handler(_: Request, exc: Exception):
    logger.error("Unhandled error error=%s", serialize_error(exc))
    return JSONResponse(status_code=500, content={"error": "Internal server error"})


@app.exception_handler(HTTPException)
async def http_exception_handler(_: Request, exc: HTTPException):
    detail = exc.detail
    if isinstance(detail, dict):
        return JSONResponse(status_code=exc.status_code, content=detail)
    return JSONResponse(status_code=exc.status_code, content={"error": detail})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError):
    first = exc.errors()[0] if exc.errors() else {}
    message = first.get("msg", "Invalid body")
    return JSONResponse(status_code=400, content={"error": message})


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "segment-context-api",
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.get("/metrics")
async def metrics():
    return metrics_response()


app.include_router(event_router, prefix="/api/v1")
app.include_router(user_router, prefix="/api/v1/users")
app.include_router(event_router, prefix="/api")
app.include_router(user_router, prefix="/api/users")
