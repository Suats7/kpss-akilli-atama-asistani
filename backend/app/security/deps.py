from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import SecurityAuditLog, User
from app.db.session import get_db
from app.security.tokens import (
    InvalidTokenError,
    decode_access_token,
    get_cookie_names,
    hash_client_identifier,
)


def record_audit_event(
    db: Session,
    *,
    event_type: str,
    request: Request,
    status_code: int,
    detail: str,
    user_id: str | None = None,
) -> None:
    """IP adresini hashleyerek PII içermeyen güvenlik denetim kaydı oluşturur."""
    client_host = request.client.host if request.client else None
    entry = SecurityAuditLog(
        event_type=event_type,
        user_id=user_id,
        ip_hash=hash_client_identifier(client_host),
        path=request.url.path[:255],
        status_code=status_code,
        detail=detail[:500],
    )
    db.add(entry)
    db.commit()


def get_optional_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User | None:
    names = get_cookie_names(get_settings())
    token = request.cookies.get(names["access"])
    if not token:
        return None
    try:
        payload = decode_access_token(token)
    except InvalidTokenError:
        return None
    user_id = str(payload.get("sub") or "")
    if not user_id:
        return None
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        return None
    return user


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    names = get_cookie_names(get_settings())
    token = request.cookies.get(names["access"])
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Kimlik doğrulaması gereklidir.",
        )
    try:
        payload = decode_access_token(token)
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Oturum süresi doldu veya geçersiz.",
        ) from exc

    user_id = str(payload.get("sub") or "")
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Kullanıcı bulunamadı veya pasif durumda.",
        )
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bu işlem için yönetici yetkisi gereklidir.",
        )
    return user
