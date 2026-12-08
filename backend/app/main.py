import logging

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import academics, admin_academics, admin_users, announcements, auth, directory, documents, health
from app.auth.deps import get_current_user
from app.config import Settings, get_settings

logger = logging.getLogger("campus_connection")

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
CSRF_HEADER = "X-Requested-With"
CSRF_VALUE = "campus-connection"

# Sent on every response. The API only returns JSON and files, so it can use a
# CSP that allows nothing; the Swagger UI under /docs is excluded (dev only).
BASE_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
}
API_HEADERS = {"Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'"}


class ConfigurationError(RuntimeError):
    pass


def check_production_settings(settings: Settings) -> list[str]:
    """Problems that make a configuration unsafe for production."""
    problems = []
    if not settings.cookie_secure:
        problems.append("CC_COOKIE_SECURE must be true (serve the app over HTTPS).")
    if any(h in o for o in settings.cors_origin_list for h in ("localhost", "127.0.0.1")):
        problems.append("CC_CORS_ORIGINS must list your real site, not localhost.")
    return problems


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    production = settings.environment.lower() == "production"
    if production and (problems := check_production_settings(settings)):
        raise ConfigurationError("Unsafe production configuration:\n- " + "\n- ".join(problems))

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        # Interactive docs are a development convenience; don't publish them in production.
        docs_url=None if production else "/docs",
        redoc_url=None,
        openapi_url=None if production else "/openapi.json",
    )

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        # Log the details for developers; never send stack traces to the browser.
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse({"detail": "Something went wrong on the server. Please try again."}, status_code=500)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        for k, v in BASE_HEADERS.items():
            response.headers.setdefault(k, v)
        if request.url.path.startswith("/api/"):
            for k, v in API_HEADERS.items():
                response.headers.setdefault(k, v)
            # API responses contain personal data: don't let browsers or proxies cache them.
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.middleware("http")
    async def require_csrf_header(request: Request, call_next):
        # Session cookies are SameSite=Lax; additionally require a custom header on
        # state-changing requests. Browsers won't attach custom headers to
        # cross-site form posts, and CORS blocks them from untrusted origins.
        if request.method in UNSAFE_METHODS and request.url.path.startswith("/api/"):
            if request.headers.get(CSRF_HEADER) != CSRF_VALUE:
                return JSONResponse({"detail": "Missing or invalid request header."}, status_code=403)
        return await call_next(request)

    @app.middleware("http")
    async def reject_oversized_uploads(request: Request, call_next):
        # Refuse obviously oversized bodies before they're parsed. The storage
        # layer enforces the exact limit while streaming as a second line of defence.
        if request.method == "POST" and request.url.path == "/api/documents":
            limit = settings.max_upload_mb * 1024 * 1024 + 64 * 1024  # allow for form fields
            length = request.headers.get("content-length")
            if length and length.isdigit() and int(length) > limit:
                return JSONResponse(
                    {"detail": f"The file is larger than the {settings.max_upload_mb} MB limit."}, status_code=413
                )
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", CSRF_HEADER],
    )

    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(admin_users.router, prefix="/api")
    app.include_router(admin_academics.router, prefix="/api")
    app.include_router(documents.router, prefix="/api")
    app.include_router(announcements.router, prefix="/api")
    app.include_router(directory.router, prefix="/api")
    app.include_router(directory.admin_router, prefix="/api")
    app.include_router(academics.router, prefix="/api", dependencies=[Depends(get_current_user)])
    return app


app = create_app()
