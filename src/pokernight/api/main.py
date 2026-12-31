"""Serve the compiled React app and the same-origin session API."""

import hashlib
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg import Error as DatabaseError

from pokernight.sessions.ledger import Command

from . import store
from .analytics import analytics_routes
from .practice import practice_routes
from .reviews import review_routes

COOKIE = "pn_device"


def identity(request: Request) -> str:
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Open the lobby first to connect this device")
    return hashlib.sha256(token.encode()).hexdigest()


def create_app(database_url: str | None = None) -> FastAPI:
    url = database_url or os.environ.get("POKERNIGHT_DATABASE_URL", "")
    dist = Path(os.environ.get("POKERNIGHT_WEB_DIR", "web/dist"))
    secure_cookies = os.environ.get("POKERNIGHT_SECURE_COOKIES") == "1"

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if not url:
            raise RuntimeError("Set POKERNIGHT_DATABASE_URL before starting PokerNight")
        store.migrate(url)
        yield

    app = FastAPI(
        title="PokerNight",
        version="0.11.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @app.middleware("http")
    async def protect(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            if request.headers.get("x-pokernight") != "1":
                return JSONResponse({"detail": "Use the same-origin client"}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        return response

    @app.get("/healthz", include_in_schema=False)
    def health() -> Response:
        if not (dist / "index.html").is_file():
            return Response(status_code=503)
        try:
            with store.connect(url) as db:
                db.execute("SELECT 1 FROM poker_migrations LIMIT 1")
        except DatabaseError:
            return Response(status_code=503)
        return Response(status_code=200)

    @app.get("/api/tables")
    def lobby(request: Request, response: Response) -> list[store.TableInfo]:
        if not request.cookies.get(COOKIE):
            response.set_cookie(
                COOKIE,
                secrets.token_urlsafe(32),
                httponly=True,
                samesite="strict",
                secure=secure_cookies or request.url.scheme == "https",
                path="/api",
                max_age=31536000,
            )
            return []
        with store.connect(url) as db:
            return store.list_tables(db, identity(request))

    @app.post("/api/tables")
    def create(form: store.Create, request: Request) -> store.Snapshot:
        device = identity(request)
        with store.connect(url) as db:
            return store.snapshot(db, store.create(db, device, form), device)

    @app.post("/api/join")
    def join(form: store.Join, request: Request) -> store.Snapshot:
        device = identity(request)
        store.check_rate(url, request.client.host if request.client else "unknown")
        with store.connect(url) as db:
            return store.snapshot(db, store.join(db, device, form), device)

    @app.get("/api/tables/{sid}")
    def read(sid: UUID, request: Request) -> store.Snapshot:
        with store.connect(url) as db:
            return store.snapshot(db, sid, identity(request))

    @app.post("/api/tables/{sid}/events")
    def record(sid: UUID, form: Command, request: Request) -> store.Snapshot:
        device = identity(request)
        try:
            with store.connect(url) as db:
                store.command(db, sid, device, form)
                return store.snapshot(db, sid, device)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    app.include_router(analytics_routes(url, identity))
    app.include_router(practice_routes(url, identity))
    app.include_router(review_routes(url, identity))
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app


app = create_app()
