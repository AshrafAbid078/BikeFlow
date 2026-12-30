"""FastAPI app, lifespan and bounded request handling."""

import logging
from collections import Counter, deque
from collections.abc import Callable
from contextlib import asynccontextmanager
from math import ceil
from time import monotonic

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.engine import URL
from starlette.exceptions import HTTPException

from backend.app import schemas as s
from backend.app.config import Settings, database_url
from backend.app.db import Database, engine_for
from backend.app.errors import ApiError, ErrorEnvelope
from backend.app.replay import Replay
from backend.app.routes import database_for, no_query, router

LOG = logging.getLogger("uvicorn.error.bikeflow.api")
RATE_PERIOD = 60
RATE_ATTEMPTS = 30


class ForecastLimit:
    def __init__(self, clock: Callable[[], float] = monotonic):
        self.clock = clock
        self.attempts: deque[tuple[float, str]] = deque()
        self.counts: Counter[str] = Counter()

    def charge(self, host: str) -> None:
        now = self.clock()
        while self.attempts and self.attempts[0][0] <= now - RATE_PERIOD:
            _, expired_host = self.attempts.popleft()
            self.counts[expired_host] -= 1
            if not self.counts[expired_host]:
                del self.counts[expired_host]
        if self.counts[host] >= RATE_ATTEMPTS:
            first = next(timestamp for timestamp, ip in self.attempts if ip == host)
            raise ApiError(
                "RATE_LIMITED", retry_after=max(1, ceil(first + RATE_PERIOD - now))
            )
        self.attempts.append((now, host))
        self.counts[host] += 1


def error_response(error: ApiError, *, status: int | None = None) -> JSONResponse:
    return JSONResponse(
        error.body.model_dump(),
        status_code=status or error.status,
        headers=error.headers,
    )


def create_app(
    settings: Settings | None = None, *, clock: Callable[[], float] = monotonic
) -> FastAPI:
    try:
        settings = settings if settings is not None else Settings.from_environment()
    except ValueError:
        LOG.error("bikeflow_check check=configuration result=invalid")

    @asynccontextmanager
    async def lifespan(instance: FastAPI):
        instance.state.settings = settings
        instance.state.replay = None
        instance.state.database = None
        engine = None
        if settings is not None:
            try:
                instance.state.replay = Replay.load(settings.artifacts, settings.data)
            except Exception as error:  # noqa: BLE001 - Third-party loaders must not take down liveness.
                LOG.error(
                    "bikeflow_check check=serving_bundle result=failed kind=%s",
                    type(error).__name__,
                )
            if instance.state.replay is not None:
                replay = instance.state.replay
                try:
                    url = (
                        settings.database
                        if isinstance(settings.database, URL)
                        else database_url(settings.database)
                    )
                    engine = engine_for(url)
                    instance.state.database = Database(
                        engine, replay.manifest, replay.reports.metrics
                    )
                    with instance.state.database.session(probe=True):
                        pass
                except ApiError as error:
                    # Keep the database object so readiness can recover after a transient outage.
                    LOG.warning(
                        "bikeflow_check check=startup_readiness result=%s", error.code
                    )
                except Exception as error:  # noqa: BLE001 - Keep liveness on configuration and driver failures.
                    LOG.error(
                        "bikeflow_check check=database_setup result=failed kind=%s",
                        type(error).__name__,
                    )
        try:
            yield
        finally:
            if engine is not None:
                engine.dispose()

    app = FastAPI(
        title="BikeFlow historical replay",
        version="1.0",
        lifespan=lifespan,
        redirect_slashes=False,
    )
    limiter = ForecastLimit(clock)

    @app.exception_handler(ApiError)
    async def api_error(_request: Request, error: ApiError) -> JSONResponse:
        return error_response(error)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(
        _request: Request, _error: RequestValidationError
    ) -> JSONResponse:
        return error_response(ApiError("INVALID_REQUEST"))

    @app.exception_handler(HTTPException)
    async def http_error(_request: Request, error: HTTPException) -> JSONResponse:
        response = error_response(
            ApiError("NOT_FOUND" if error.status_code == 404 else "INVALID_REQUEST"),
            status=error.status_code,
        )
        if error.headers and (
            allow := error.headers.get("Allow", error.headers.get("allow"))
        ):
            response.headers["Allow"] = allow
        return response

    @app.middleware("http")
    async def request_policy(request: Request, call_next):
        try:
            if request.method == "POST" and request.url.path == "/api/v1/forecasts":
                limiter.charge(request.client.host if request.client else "unknown")
            if len(request.scope["query_string"]) > 4096:
                raise ApiError("INVALID_REQUEST")
            keys = [key for key, _ in request.query_params.multi_items()]
            if len(keys) != len(set(keys)):
                raise ApiError("INVALID_REQUEST")
            response = await call_next(request)
        except ApiError as error:
            response = error_response(error)
        except Exception as error:  # noqa: BLE001 - Do not expose unexpected driver or application errors.
            LOG.error(
                "bikeflow_request result=internal_error kind=%s", type(error).__name__
            )
            response = error_response(ApiError("INTERNAL_ERROR"))
        response.headers["Cache-Control"] = "no-store"
        name = getattr(request.scope.get("route"), "name", "unmatched")
        LOG.info("bikeflow_request route=%s status=%d", name, response.status_code)
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.origins) if settings else [],
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        expose_headers=["Retry-After"],
    )

    @app.get("/health", dependencies=[Depends(no_query)])
    def health() -> s.Health:
        return s.Health()

    @app.get(
        "/ready",
        dependencies=[Depends(no_query)],
        responses={503: {"model": ErrorEnvelope}},
    )
    def ready(request: Request) -> s.Ready:
        with database_for(request).session(probe=True):
            return s.Ready()

    app.include_router(router)
    return app


app = create_app()
