from __future__ import annotations

import hmac

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import get_settings
from app.security.tokens import get_cookie_names

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
ALLOWED_FETCH_SITES = frozenset({"same-origin", "same-site", "none"})
PUBLIC_ANON_EXEMPT_PATHS = frozenset(
    {
        "/api/v1/auth/login",
        "/api/v1/auth/register",
        "/api/v1/matching/simulate",
        "/api/v1/matching/insights",
        "/api/v1/analyzer/inspect-custom",
        "/api/v1/analyzer/inspect-osym-table",
    }
)


class FetchMetadataMiddleware(BaseHTTPMiddleware):
    """Sec-Fetch-* başlıklarını doğrulayarak cross-site API isteklerini auth öncesi reddeder."""

    async def dispatch(self, request: Request, call_next):
        site = request.headers.get("sec-fetch-site")
        mode = request.headers.get("sec-fetch-mode")
        dest = request.headers.get("sec-fetch-dest")

        if site is not None:
            site_l = site.lower()
            if site_l not in ALLOWED_FETCH_SITES:
                is_safe_nav = (
                    site_l == "cross-site"
                    and (mode or "").lower() == "navigate"
                    and request.method == "GET"
                    and (dest or "").lower() not in {"object", "embed"}
                )
                if not is_safe_nav:
                    response = JSONResponse(
                        status_code=status.HTTP_403_FORBIDDEN,
                        content={"detail": "Cross-site kaynak isteği Fetch Metadata politikası ile reddedildi."},
                    )
                    response.headers["Vary"] = "Sec-Fetch-Dest, Sec-Fetch-Mode, Sec-Fetch-Site"
                    return response

        response = await call_next(request)
        existing_vary = response.headers.get("Vary", "")
        vary_tokens = {v.strip() for v in existing_vary.split(",") if v.strip()}
        vary_tokens.update({"Sec-Fetch-Dest", "Sec-Fetch-Mode", "Sec-Fetch-Site"})
        response.headers["Vary"] = ", ".join(sorted(vary_tokens))
        return response


def verify_csrf_protection(request: Request) -> None:
    """Durum değiştiren isteklerde double-submit CSRF token doğrulaması yapar."""
    if request.method in SAFE_METHODS:
        return

    settings = get_settings()
    names = get_cookie_names(settings)

    cookie_csrf = request.cookies.get(names["csrf"])
    has_session_cookie = bool(
        request.cookies.get(names["access"]) or request.cookies.get(names["refresh"])
    )
    header_csrf = request.headers.get("x-csrf-token")

    path = request.url.path
    is_public_anon_route = path in PUBLIC_ANON_EXEMPT_PATHS or path.endswith("/explain")

    # Kimliği doğrulanmış oturumlarda veya CSRF çerezi mevcutsa X-CSRF-Token zorunludur
    if has_session_cookie or cookie_csrf is not None or not is_public_anon_route:
        if not cookie_csrf or not header_csrf:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF doğrulama belirteci eksik.",
            )
        if not hmac.compare_digest(cookie_csrf, header_csrf):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF doğrulama belirteci geçersiz.",
            )
