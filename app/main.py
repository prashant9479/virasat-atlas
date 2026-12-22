"""Virasat Atlas application entry point."""
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import BASE_DIR, settings
from app.core.security_headers import security_headers
from app.db.init_db import init_db
from app.db.session import AsyncSessionLocal
from app.routes import archive, ask, auth, contributions as contribution_routes, graph as graph_routes, tiles as tile_routes, passport as passport_routes, story as story_routes, recognize as recognize_routes, entries, meta, ocr, search, sites, submissions as submission_routes, tag, trails, user, pipeline, landmarks
from app.services import entry_service, site_service
from app.services.search_index import rebuild_from_db
from app.utils.logger import get_logger

logger = get_logger("main")

VERSION = "1.0.0"
PREFIX = "/api/v1"
FRONTEND_DIR = BASE_DIR / "frontend"

Path(settings.MEDIA_DIR).mkdir(parents=True, exist_ok=True)
SECURITY_HEADERS = security_headers(FRONTEND_DIR, settings.APP_ENV == "production")
API_DOCS = ("/docs", "/redoc")      # FastAPI's own pages with inline scripts: every header except the CSP


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Create tables and build the search index before serving."""
    await init_db()
    async with AsyncSessionLocal() as db:
        try:
            await entry_service.import_disk_images(db)   # photos saved on disk by older versions
        except Exception as exc:
            await db.rollback()
            logger.error(f"entry_image_import_failed: {exc}", exc_info=exc)
        await rebuild_from_db(db)
        await site_service.get_meta(db, None)   # warm the first request a visitor makes
    logger.info("startup_complete")
    yield
    from app.db.session import engine

    await tile_routes.close()
    await engine.dispose()


app = FastAPI(
    title="Virasat Atlas API",
    description="Turns unstructured heritage field documentation into a searchable map of Gujarat.",
    version=VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)


def _error(status: int, code: str, message: str, detail: object = None) -> JSONResponse:
    """Build the one error envelope used by every endpoint."""
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message, "detail": detail}},
    )


@app.middleware("http")
async def request_middleware(request: Request, call_next):
    """Reject oversized bodies early, log each request and set safety headers."""
    length = request.headers.get("content-length")
    path = request.url.path
    # Reviewed 3D model imports have their own, larger limit.
    is_model = request.method == "POST" and path.startswith(f"{PREFIX}/landmarks/") and path.endswith("/model")
    limit_mb = settings.MAX_MODEL_MB if is_model else settings.MAX_UPLOAD_MB
    if length and length.isdigit() and int(length) > (limit_mb + 1) * 1024 * 1024:
        return _error(413, "PAYLOAD_TOO_LARGE", f"Upload limit is {limit_mb} MB")

    start = time.perf_counter()
    response = await call_next(request)
    for name, value in SECURITY_HEADERS.items():
        if not (name == "Content-Security-Policy" and path.startswith(API_DOCS)):
            response.headers[name] = value
    if request.url.path.endswith((".html", ".js", ".css")) or request.url.path == "/":
        response.headers["Cache-Control"] = "no-cache"
    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    logger.info(
        f"method={request.method} path={request.url.path} "
        f"status={response.status_code} duration_ms={duration_ms}"
    )
    return response


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    # Only these keys: raw pydantic errors can contain objects JSON cannot serialise.
    detail = [
        {"loc": list(e.get("loc", [])), "msg": e.get("msg", ""), "type": e.get("type", "")}
        for e in exc.errors()
    ]
    return _error(422, "VALIDATION_ERROR", "Request validation failed", detail)


@app.exception_handler(StarletteHTTPException)
async def http_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    codes = {
        400: "BAD_REQUEST", 401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND",
        409: "CONFLICT", 413: "PAYLOAD_TOO_LARGE", 415: "UNSUPPORTED_MEDIA_TYPE",
        422: "VALIDATION_ERROR", 429: "TOO_MANY_REQUESTS", 501: "NOT_IMPLEMENTED",
    }
    response = _error(exc.status_code, codes.get(exc.status_code, "HTTP_ERROR"), str(exc.detail))
    for name, value in (exc.headers or {}).items():
        response.headers[name] = value
    return response


@app.exception_handler(Exception)
async def unhandled_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.error(f"unhandled_exception: {exc}", exc_info=exc)
    return _error(500, "INTERNAL_ERROR", "An internal error occurred")


@app.get("/health", tags=["health"])
@app.get(f"{PREFIX}/health", tags=["health"])
async def health() -> dict:
    return {"status": "ok", "version": VERSION}


for module in (auth, user, sites, entries, tag, search, trails, ocr, meta, archive, pipeline, landmarks, ask, recognize_routes, graph_routes, contribution_routes, submission_routes, tile_routes, passport_routes, story_routes):
    app.include_router(module.router, prefix=PREFIX)
app.include_router(archive.public_router, prefix=PREFIX)

@app.get("/media/{name}", include_in_schema=False)
async def entry_photo(name: str) -> Response:
    """Field-entry photos live in the database. Files from older versions on disk are still served."""
    async with AsyncSessionLocal() as db:
        image = await entry_service.load_image(db, name)
    headers = {"Cache-Control": "public, max-age=86400"}
    if image is not None:
        return Response(image.data, media_type=image.content_type, headers=headers)
    media = Path(settings.MEDIA_DIR).resolve()
    path = (media / name).resolve()
    if path.parent == media and path.is_file():
        return FileResponse(path, headers=headers)
    raise StarletteHTTPException(status_code=404, detail="Not found")
# Must stay last: a mount at "/" would otherwise swallow the API routes.
if FRONTEND_DIR.is_dir():
    @app.get("/", include_in_schema=False)
    async def home() -> FileResponse:
        # The map and search come first. The walkable 3D pilot is one click away at /explore.html.
        return FileResponse(FRONTEND_DIR / "index.html")

    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
