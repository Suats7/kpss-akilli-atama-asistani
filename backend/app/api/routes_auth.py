from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import AuthResponse, CsrfResponse, LoginRequest, RegisterRequest, UserOut
from app.config import get_settings
from app.db.models import User
from app.db.session import get_db
from app.security.csrf import verify_csrf_protection
from app.security.deps import get_current_user, record_audit_event
from app.security.password import hash_password, needs_rehash, verify_password
from app.security.rate_limit import make_rate_limit_dependency
from app.security.tokens import (
    InvalidTokenError,
    RefreshTokenReuseError,
    clear_auth_cookies,
    create_access_token,
    create_refresh_token_record,
    generate_csrf_token,
    get_cookie_names,
    hash_client_identifier,
    revoke_refresh_token,
    rotate_refresh_token,
    set_auth_cookies,
    set_csrf_cookie,
)

router = APIRouter(prefix="/auth", tags=["Kimlik Doğrulama"])
auth_rate_limit = make_rate_limit_dependency("auth", limit=10, window_seconds=60)


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        created_at=user.created_at,
    )


@router.get("/csrf", response_model=CsrfResponse)
def issue_csrf_token(response: Response) -> CsrfResponse:
    token = generate_csrf_token()
    set_csrf_cookie(response, token)
    return CsrfResponse(csrf_token=token)


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(auth_rate_limit), Depends(verify_csrf_protection)],
)
def register_user(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    email_norm = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == email_norm))
    if existing is not None:
        record_audit_event(
            db,
            event_type="REGISTER_CONFLICT",
            request=request,
            status_code=status.HTTP_409_CONFLICT,
            detail="Kayıt sırasında mevcut e-posta denemesi.",
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu e-posta adresi ile kayıtlı bir hesap zaten mevcut.",
        )

    user = User(
        email=email_norm,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role="CANDIDATE",
        is_active=True,
    )
    db.add(user)
    db.flush()

    client_ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    access_token = create_access_token(user.id, user.role)
    refresh_raw, _ = create_refresh_token_record(
        db,
        user_id=user.id,
        ip_hash=hash_client_identifier(client_ip),
        ua_hash=hash_client_identifier(ua),
    )
    csrf_token = generate_csrf_token()
    db.commit()
    db.refresh(user)

    set_auth_cookies(
        response,
        access_token=access_token,
        refresh_token=refresh_raw,
        csrf_token=csrf_token,
    )
    record_audit_event(
        db,
        event_type="REGISTER_SUCCESS",
        request=request,
        user_id=user.id,
        status_code=status.HTTP_201_CREATED,
        detail="Yeni aday hesabı oluşturuldu.",
    )
    return AuthResponse(user=_user_out(user), csrf_token=csrf_token)


@router.post(
    "/login",
    response_model=AuthResponse,
    dependencies=[Depends(auth_rate_limit), Depends(verify_csrf_protection)],
)
def login_user(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    email_norm = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email_norm))

    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        record_audit_event(
            db,
            event_type="LOGIN_FAILED",
            request=request,
            user_id=user.id if user else None,
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Hatalı kimlik bilgileriyle giriş denemesi.",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-posta veya parola hatalı.",
        )

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    client_ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    access_token = create_access_token(user.id, user.role)
    refresh_raw, _ = create_refresh_token_record(
        db,
        user_id=user.id,
        ip_hash=hash_client_identifier(client_ip),
        ua_hash=hash_client_identifier(ua),
    )
    csrf_token = generate_csrf_token()
    db.commit()

    set_auth_cookies(
        response,
        access_token=access_token,
        refresh_token=refresh_raw,
        csrf_token=csrf_token,
    )
    record_audit_event(
        db,
        event_type="LOGIN_SUCCESS",
        request=request,
        user_id=user.id,
        status_code=status.HTTP_200_OK,
        detail="Başarılı kullanıcı girişi.",
    )
    return AuthResponse(user=_user_out(user), csrf_token=csrf_token)


@router.post(
    "/refresh",
    response_model=AuthResponse,
    dependencies=[Depends(verify_csrf_protection)],
)
def refresh_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    names = get_cookie_names(get_settings())
    raw_refresh = request.cookies.get(names["refresh"])
    if not raw_refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yenileme belirteci bulunamadı.",
        )

    client_ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    try:
        user, new_refresh, _ = rotate_refresh_token(
            db,
            raw_token=raw_refresh,
            ip_hash=hash_client_identifier(client_ip),
            ua_hash=hash_client_identifier(ua),
        )
    except RefreshTokenReuseError as exc:
        clear_auth_cookies(response)
        record_audit_event(
            db,
            event_type="REFRESH_TOKEN_REUSE_DETECTED",
            request=request,
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc
    except InvalidTokenError as exc:
        clear_auth_cookies(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    access_token = create_access_token(user.id, user.role)
    csrf_token = generate_csrf_token()
    set_auth_cookies(
        response,
        access_token=access_token,
        refresh_token=new_refresh,
        csrf_token=csrf_token,
    )
    return AuthResponse(user=_user_out(user), csrf_token=csrf_token)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf_protection)],
)
def logout_user(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> Response:
    names = get_cookie_names(get_settings())
    raw_refresh = request.cookies.get(names["refresh"])
    revoke_refresh_token(db, raw_refresh)
    clear_auth_cookies(response)
    response.headers["Clear-Site-Data"] = '"cookies", "storage", "cache"'
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    return _user_out(current_user)
