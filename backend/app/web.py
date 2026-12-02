"""Production web serving: security headers on every response, and the built frontend (frontend/dist)
served by this same server, so one address (localhost:8000) is the whole app behind the tunnel."""
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse

from .settings import PRODUCTION

FRONTEND_DIST = Path(
    os.environ.get("FRONTEND_DIST", Path(__file__).resolve().parent.parent.parent / "frontend" / "dist")
).resolve()

# Same rules as the meta tag in index.html, plus frame-ancestors, which only works as a real header
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "font-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; "
    "frame-ancestors 'none'"
)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",  # browsers must not guess file types
    "X-Frame-Options": "DENY",  # no showing the app inside another site's page (older browsers)
    # Email links carry one-time tokens in the address; don't pass the address on to other sites
    "Referrer-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}


def add_security_headers(app: FastAPI) -> None:
    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        # The /docs pages load scripts from a CDN, so the strict policy goes only on our own pages and the API
        if not request.url.path.startswith(("/docs", "/redoc")):
            response.headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        if PRODUCTION:
            # Only ever reach the site over HTTPS (Cloudflare provides it)
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        return response


def serve_frontend(app: FastAPI) -> None:
    """In production (or with SERVE_FRONTEND=1) this server also hands out the built pages."""
    if not PRODUCTION and os.environ.get("SERVE_FRONTEND", "0") != "1":
        return
    index = FRONTEND_DIST / "index.html"
    if not index.is_file():
        raise RuntimeError(f"Built frontend not found at {FRONTEND_DIST}. Run `npm run build` in frontend/ first.")

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")
        file = (FRONTEND_DIST / path).resolve()
        if path and file.is_file() and file.is_relative_to(FRONTEND_DIST):
            if path.startswith("assets/"):
                # Built file names change with their content, so browsers may keep them for a year
                return FileResponse(file, headers={"Cache-Control": "public, max-age=31536000, immutable"})
            return FileResponse(file)
        if path.startswith("assets/"):
            raise HTTPException(status_code=404, detail="Not Found")
        # Everything else is the app itself (it reads ?verify= and ?unsubscribe= links on its own)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
