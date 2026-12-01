from __future__ import annotations

from email.message import EmailMessage
import re
import smtplib
import ssl

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import NotificationChannelPreference, NotificationDeliveryLog, User
from app.security.sanitizer import validate_safe_external_link

_TELEGRAM_TOKEN_RE = re.compile(r"bot\d+:[A-Za-z0-9_-]+")


def mask_email(addr: str | None) -> str:
    if not addr or "@" not in addr:
        return "***"
    local, domain = addr.split("@", 1)
    if len(local) <= 2:
        prefix = local[0] if local else "*"
        return f"{prefix}***@{domain}"
    return f"{local[:2]}***@{domain}"


def mask_chat_id(chat_id: str | None) -> str:
    if not chat_id:
        return "tg:***"
    cleaned = chat_id.strip()
    if len(cleaned) <= 3:
        return "tg:***"
    return f"tg:***{cleaned[-3:]}"


def redact_secret(text: str, *secrets_to_hide: str | None) -> str:
    out = _TELEGRAM_TOKEN_RE.sub("bot[REDACTED]", text)
    for sec in secrets_to_hide:
        if sec and len(sec) >= 4:
            out = out.replace(sec, "[REDACTED]")
    return out


def get_or_create_channel_pref(db: Session, user: User) -> NotificationChannelPreference:
    pref = db.scalar(
        select(NotificationChannelPreference).where(
            NotificationChannelPreference.user_id == user.id
        )
    )
    if pref is not None:
        return pref

    pref = NotificationChannelPreference(
        user_id=user.id,
        in_app_enabled=True,
        email_enabled=False,
        email_address=None,
        telegram_enabled=False,
        telegram_chat_id=None,
        deadline_reminder_days=3,
        min_match_score_to_notify=60,
    )
    db.add(pref)
    db.flush()
    return pref


def send_smtp_email(*, to_email: str, subject: str, body: str) -> tuple[str, str]:
    settings = get_settings()
    if not settings.smtp_host:
        return "SKIPPED_NOT_CONFIGURED", "Sunucuda SMTP yapılandırılmadı."

    msg = EmailMessage()
    msg["From"] = settings.smtp_from_email or settings.smtp_user or "noreply@kpss-asistan.local"
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body, subtype="plain", charset="utf-8")

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as client:
            if settings.smtp_use_tls:
                client.starttls(context=ssl.create_default_context())
            if settings.smtp_user and settings.smtp_password:
                client.login(settings.smtp_user, settings.smtp_password)
            client.send_message(msg)
        return "SENT", "E-posta başarıyla gönderildi."
    except Exception as exc:
        err = redact_secret(str(exc), settings.smtp_password, settings.smtp_user)
        return "FAILED", err[:390]


def send_telegram_message(*, chat_id: str, text: str) -> tuple[str, str]:
    settings = get_settings()
    if not settings.telegram_bot_token:
        return "SKIPPED_NOT_CONFIGURED", "Sunucuda Telegram Bot Token yapılandırılmadı."

    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text[:3900],
        "disable_web_page_preview": True,
    }
    try:
        resp = httpx.post(url, json=payload, timeout=8.0)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("ok") is True:
                return "SENT", "Telegram bildirimi iletildi."
        detail = redact_secret(
            f"Telegram HTTP {resp.status_code}: {resp.text[:220]}",
            settings.telegram_bot_token,
        )
        return "FAILED", detail[:390]
    except Exception as exc:
        detail = redact_secret(str(exc), settings.telegram_bot_token)
        return "FAILED", detail[:390]


def dispatch_external_notification(
    db: Session,
    *,
    user: User,
    title: str,
    message: str,
    source_url: str | None = None,
    match_score: int | None = None,
) -> list[NotificationDeliveryLog]:
    """Kullanıcının aktif dış bildirim kanallarına (SMTP / Telegram) bildirim yollar ve maskeli log tutar."""
    pref = get_or_create_channel_pref(db, user)
    if match_score is not None and match_score < pref.min_match_score_to_notify:
        return []

    safe_link = validate_safe_external_link(source_url) if source_url else ""
    body_lines = [title, "", message]
    if safe_link:
        body_lines.extend(["", f"Resmî Kaynak: {safe_link}"])
    full_body = "\n".join(body_lines)

    logs: list[NotificationDeliveryLog] = []

    if pref.email_enabled:
        target_email = (pref.email_address or user.email).strip()
        status_str, detail = send_smtp_email(
            to_email=target_email,
            subject=f"[KPSS Asistan] {title[:180]}",
            body=full_body,
        )
        log = NotificationDeliveryLog(
            user_id=user.id,
            channel="EMAIL",
            status=status_str,
            recipient_masked=mask_email(target_email),
            subject=title[:240],
            detail=detail[:400],
        )
        db.add(log)
        logs.append(log)

    if pref.telegram_enabled and pref.telegram_chat_id:
        chat_id = pref.telegram_chat_id.strip()
        status_str, detail = send_telegram_message(chat_id=chat_id, text=full_body)
        log = NotificationDeliveryLog(
            user_id=user.id,
            channel="TELEGRAM",
            status=status_str,
            recipient_masked=mask_chat_id(chat_id),
            subject=title[:240],
            detail=detail[:400],
        )
        db.add(log)
        logs.append(log)

    if logs:
        db.flush()
    return logs
