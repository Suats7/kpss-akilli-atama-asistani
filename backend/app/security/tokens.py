from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from fastapi import Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.base import utc_now
from app.db.models import RefreshToken, User


class InvalidTokenError(ValueError):
    """Geçersiz veya süresi dolmuş oturum belirteci."""


class RefreshTokenReuseError(InvalidTokenError):
    """İptal edilmiş refresh token tekrar kullanımı tespit edildi."""


def get_cookie_names(settings: Settings | None = None) -> dict[str, str]:
    cfg = settings or get_settings()
    prefix = "__Host-" if cfg.cookie_secure else ""
    return {
        "access": f"{prefix}kpss_access",
        "refresh": f"{prefix}kpss_refresh",
        "csrf": f"{prefix}kpss_csrf",
    }


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def hash_client_identifier(raw_value: str | None, settings: Settings | None = None) -> str | None:
    if not raw_value:
        return None
    cfg = settings or get_settings()
    payload = f"{cfg.jwt_secret_key}:{raw_value}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _ensure_aware_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def create_access_token(user_id: str, role: str, settings: Settings | None = None) -> str:
    cfg = settings or get_settings()
    now = utc_now()
    payload = {
        "sub": user_id,
        "role": role,
        "iss": cfg.jwt_issuer,
        "aud": cfg.jwt_audience,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=cfg.access_token_minutes)).timestamp()),
        "jti": str(uuid4()),
    }
    return jwt.encode(payload, cfg.jwt_secret_key, algorithm="HS256")


def decode_access_token(token: str, settings: Settings | None = None) -> dict[str, object]:
    cfg = settings or get_settings()
    try:
        payload = jwt.decode(
            token,
            cfg.jwt_secret_key,
            algorithms=["HS256"],
            audience=cfg.jwt_audience,
            issuer=cfg.jwt_issuer,
        )
        return dict(payload)
    except jwt.PyJWTError as exc:
        raise InvalidTokenError("Erişim belirteci doğrulanamadı veya süresi doldu.") from exc


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def create_refresh_token_record(
    db: Session,
    *,
    user_id: str,
    family_id: str | None = None,
    ip_hash: str | None = None,
    ua_hash: str | None = None,
    settings: Settings | None = None,
) -> tuple[str, RefreshToken]:
    cfg = settings or get_settings()
    raw_token = secrets.token_urlsafe(48)
    now = utc_now()
    record = RefreshToken(
        user_id=user_id,
        token_hash=hash_token(raw_token),
        family_id=family_id or str(uuid4()),
        expires_at=now + timedelta(days=cfg.refresh_token_days),
        revoked_at=None,
        ip_hash=ip_hash,
        user_agent_hash=ua_hash,
    )
    db.add(record)
    db.flush()
    return raw_token, record


def rotate_refresh_token(
    db: Session,
    *,
    raw_token: str,
    ip_hash: str | None = None,
    ua_hash: str | None = None,
    settings: Settings | None = None,
) -> tuple[User, str, RefreshToken]:
    token_hash = hash_token(raw_token)
    record = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if record is None:
        raise InvalidTokenError("Yenileme belirteci geçersiz.")

    now = utc_now()
    if record.revoked_at is not None:
        # Çalınmış token tekrar kullanımı: tüm oturum ailesini anında iptal et
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == record.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        db.commit()
        raise RefreshTokenReuseError(
            "Oturum yenileme belirtecinde şüpheli tekrar kullanım tespit edildi; oturum ailesi sonlandırıldı."
        )

    if _ensure_aware_utc(record.expires_at) <= now:
        record.revoked_at = now
        db.commit()
        raise InvalidTokenError("Oturum yenileme süresi dolmuştur.")

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        record.revoked_at = now
        db.commit()
        raise InvalidTokenError("Kullanıcı hesabı aktif değil.")

    record.revoked_at = now
    new_raw, new_record = create_refresh_token_record(
        db,
        user_id=user.id,
        family_id=record.family_id,
        ip_hash=ip_hash,
        ua_hash=ua_hash,
        settings=settings,
    )
    db.commit()
    return user, new_raw, new_record


def revoke_refresh_token(db: Session, raw_token: str | None) -> None:
    if not raw_token:
        return
    record = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_token)))
    if record is not None and record.revoked_at is None:
        record.revoked_at = utc_now()
        db.commit()


def set_auth_cookies(
    response: Response,
    *,
    access_token: str,
    refresh_token: str,
    csrf_token: str,
    settings: Settings | None = None,
) -> None:
    cfg = settings or get_settings()
    names = get_cookie_names(cfg)
    response.set_cookie(
        key=names["access"],
        value=access_token,
        max_age=cfg.access_token_minutes * 60,
        httponly=True,
        secure=cfg.cookie_secure,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        key=names["refresh"],
        value=refresh_token,
        max_age=cfg.refresh_token_days * 86400,
        httponly=True,
        secure=cfg.cookie_secure,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        key=names["csrf"],
        value=csrf_token,
        max_age=cfg.refresh_token_days * 86400,
        httponly=False,
        secure=cfg.cookie_secure,
        samesite="lax",
        path="/",
    )


def set_csrf_cookie(response: Response, csrf_token: str, settings: Settings | None = None) -> None:
    cfg = settings or get_settings()
    names = get_cookie_names(cfg)
    response.set_cookie(
        key=names["csrf"],
        value=csrf_token,
        max_age=cfg.refresh_token_days * 86400,
        httponly=False,
        secure=cfg.cookie_secure,
        samesite="lax",
        path="/",
    )


def clear_auth_cookies(response: Response, settings: Settings | None = None) -> None:
    cfg = settings or get_settings()
    names = get_cookie_names(cfg)
    for cookie_name in names.values():
        response.delete_cookie(
            key=cookie_name,
            path="/",
            secure=cfg.cookie_secure,
            samesite="lax",
        )
