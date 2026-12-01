from __future__ import annotations

from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from starlette.requests import Request

from app.analyzer.osym_guide_importer import parse_osym_tabular_text
from app.db.models import Announcement, Notification, NotificationDeliveryLog, TrackedApplication, User
from app.db.seed import ensure_reference_data
from app.notifications.service import dispatch_tracked_deadline_reminders
from app.security.rate_limit import extract_client_ip


def test_notification_channels_crud_test_and_secret_redaction(
    client: TestClient,
    db_session: Session,
    monkeypatch,
) -> None:
    csrf0 = client.get("/api/v1/auth/csrf").json()["csrf_token"]
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "kanal_aday@example.com",
            "full_name": "Kanal Adayı",
            "password": "KanalGuvenli!2026",
        },
        headers={"X-CSRF-Token": csrf0},
    )
    assert reg.status_code == 201
    csrf = reg.json()["csrf_token"]

    # Başlangıç kanal tercihleri alınır
    get_res = client.get("/api/v1/notifications/channels")
    assert get_res.status_code == 200
    assert get_res.json()["pref"]["in_app_enabled"] is True

    # E-posta ve Telegram etkinleştirilir
    put_res = client.put(
        "/api/v1/notifications/channels",
        json={
            "in_app_enabled": True,
            "email_enabled": True,
            "email_address": "ozel_bildirim@example.com",
            "telegram_enabled": True,
            "telegram_chat_id": "987654321",
            "deadline_reminder_days": 5,
            "min_match_score_to_notify": 55,
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert put_res.status_code == 200
    assert put_res.json()["pref"]["telegram_chat_id_masked"] == "tg:***321"

    # Sunucuda SMTP/Telegram yokken test bildirimi SKIPPED_NOT_CONFIGURED ve maskeli log döner
    test_res = client.post("/api/v1/notifications/channels/test", headers={"X-CSRF-Token": csrf})
    assert test_res.status_code == 200
    logs = test_res.json()["recent_logs"]
    assert len(logs) == 2
    assert all(lg["status"] == "SKIPPED_NOT_CONFIGURED" for lg in logs)
    recipients = {lg["recipient_masked"] for lg in logs}
    assert "oz***@example.com" in recipients
    assert "tg:***321" in recipients

    # Mock SMTP + mock Telegram hata (token sızıntısı redakte edilmeli!)
    from app.notifications import dispatcher

    fake_secret = "999999:SUPER_SECRET_BOT_TOKEN"
    monkeypatch.setattr(
        dispatcher,
        "get_settings",
        lambda: SimpleNamespace(
            smtp_host="smtp.example.com",
            smtp_port=587,
            smtp_user="mailer@example.com",
            smtp_password="smtp-secret-password",
            smtp_from_email="noreply@example.com",
            smtp_use_tls=True,
            telegram_bot_token=fake_secret,
        ),
    )

    class _FakeSmtp:
        def __init__(self, *_a, **_kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def starttls(self, **_kw):
            return None

        def login(self, *_a):
            return None

        def send_message(self, _msg):
            return None

    monkeypatch.setattr(dispatcher.smtplib, "SMTP", _FakeSmtp)
    monkeypatch.setattr(
        dispatcher.httpx,
        "post",
        lambda *_a, **_kw: (_ for _ in ()).throw(
            RuntimeError(f"Connection failed for https://api.telegram.org/bot{fake_secret}/sendMessage")
        ),
    )

    test_res2 = client.post("/api/v1/notifications/channels/test", headers={"X-CSRF-Token": csrf})
    assert test_res2.status_code == 200
    logs2 = test_res2.json()["recent_logs"]
    tg_failed = next(lg for lg in logs2 if lg["channel"] == "TELEGRAM" and lg["status"] == "FAILED")
    email_sent = next(lg for lg in logs2 if lg["channel"] == "EMAIL" and lg["status"] == "SENT")
    assert email_sent["status"] == "SENT"
    assert "SUPER_SECRET_BOT_TOKEN" not in tg_failed["detail"]
    assert "bot[REDACTED]" in tg_failed["detail"]


def test_deadline_reminders_idempotent_without_unique_collision(
    client: TestClient,
    db_session: Session,
) -> None:
    # Tercih edilecek aktif bir ilanın bitiş tarihini 2 gün sonrasına ayarla
    from datetime import timedelta
    from app.db.base import utc_now

    ann = db_session.scalar(select(Announcement).where(Announcement.is_demo.is_(True)).limit(1))
    assert ann is not None
    ann.application_end = utc_now() + timedelta(days=2)
    pos = ann.positions[0]
    db_session.commit()

    csrf0 = client.get("/api/v1/auth/csrf").json()["csrf_token"]
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "hatirlatma@example.com",
            "full_name": "Hatırlatma Aday",
            "password": "Hatirlatma!2026",
        },
        headers={"X-CSRF-Token": csrf0},
    )
    assert reg.status_code == 201
    csrf = reg.json()["csrf_token"]

    user = db_session.scalar(select(User).where(User.email == "hatirlatma@example.com"))
    assert user is not None

    # Aynı ilan+kadro için zaten eşleştirme bildirimi varken bile hatırlatma çakışmamalı
    db_session.add(
        Notification(
            user_id=user.id,
            announcement_id=ann.id,
            position_id=pos.id,
            title="Mevcut Eşleşme Bildirimi",
            message="Test eşleşme bildirimi",
            is_read=False,
        )
    )
    db_session.commit()

    add_res = client.post(
        "/api/v1/applications",
        json={"position_id": pos.id, "priority_rank": 1},
        headers={"X-CSRF-Token": csrf},
    )
    assert add_res.status_code == 200

    first_count = dispatch_tracked_deadline_reminders(db_session)
    assert first_count == 1
    second_count = dispatch_tracked_deadline_reminders(db_session)
    assert second_count == 0


def test_osym_table_inspector_and_admin_guide_importer(
    client: TestClient,
    db_session: Session,
) -> None:
    sample_table = (
        "Kadro Kodu;Kurum Adı;Kadro Unvanı;Şehir;Kontenjan;Öğrenim Düzeyi;Puan Türü;Nitelik Kodları;Taban Puan\n"
        "3010101;TEİAŞ Genel Müdürlüğü;Mühendis (Elektrik-Elektronik);Ankara;6;Lisans;P3;4611;81,40\n"
        "3010102;Tapu ve Kadastro;Bilgisayar İşletmeni;İstanbul;12;Ön Lisans;P93;3249, 6225;78,50\n"
    )
    rows, warnings = parse_osym_tabular_text(sample_table)
    assert len(rows) == 2
    assert rows[0].historical_cutoff_score == 81.4
    assert "4611" in rows[0].required_grad_codes

    before_ann_count = int(db_session.scalar(select(func.count(Announcement.id))) or 0)

    inspect_res = client.post(
        "/api/v1/analyzer/inspect-osym-table",
        json={
            "table_text": sample_table,
            "guide_period": "KPSS 2026/1 Merkezi Yerleştirme",
            "profile": {
                "kpss_score": 85.0,
                "kpss_year": 2026,
                "education_level": "LISANS",
                "diploma_type": "Lisans Diploması",
                "department_name": "Elektrik-Elektronik Mühendisliği",
                "score_type": "P3",
                "birth_year": 1998,
            },
        },
    )
    assert inspect_res.status_code == 200
    inspect_data = inspect_res.json()
    assert inspect_data["total_rows"] == 2
    assert inspect_data["eligible_count"] == 1
    assert "KULLANICI YÜKLEMESİ" in inspect_data["source_notice"]
    assert int(db_session.scalar(select(func.count(Announcement.id))) or 0) == before_ann_count

    # Normal aday admin ucuna erişememeli (403)
    csrf0 = client.get("/api/v1/auth/csrf").json()["csrf_token"]
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "norm_import@example.com",
            "full_name": "Normal Aday",
            "password": "NormalImport!2026",
        },
        headers={"X-CSRF-Token": csrf0},
    )
    csrf_user = reg.json()["csrf_token"]

    forbid = client.post(
        "/api/v1/sources/import-osym-guide",
        json={
            "guide_title": "KPSS 2026/1 Tercih Kılavuzu",
            "guide_period": "KPSS 2026/1",
            "official_source_url": "https://www.osym.gov.tr/2026-kilavuz",
            "application_start": "2026-12-01T09:00:00Z",
            "application_end": "2026-12-15T17:00:00Z",
            "table_text": sample_table,
        },
        headers={"X-CSRF-Token": csrf_user},
    )
    assert forbid.status_code == 403

    # Admin yetkisiyle içe aktarım
    ensure_reference_data(db_session)
    admin = db_session.scalar(select(User).where(User.email == "norm_import@example.com"))
    assert admin is not None
    admin.role = "ADMIN"
    db_session.commit()

    # SSRF / güvensiz URL reddedilmeli
    bad_url = client.post(
        "/api/v1/sources/import-osym-guide",
        json={
            "guide_title": "KPSS 2026/1 Tercih Kılavuzu",
            "guide_period": "KPSS 2026/1",
            "official_source_url": "https://evil.example.com/kilavuz.csv",
            "application_start": "2026-12-01T09:00:00Z",
            "application_end": "2026-12-15T17:00:00Z",
            "table_text": sample_table,
        },
        headers={"X-CSRF-Token": csrf_user},
    )
    assert bad_url.status_code == 400

    ok_import = client.post(
        "/api/v1/sources/import-osym-guide",
        json={
            "guide_title": "KPSS 2026/1 Tercih Kılavuzu",
            "guide_period": "KPSS 2026/1",
            "official_source_url": "https://www.osym.gov.tr/TR,99999/kpss-2026-1.html",
            "application_start": "2026-12-01T09:00:00Z",
            "application_end": "2026-12-15T17:00:00Z",
            "table_text": sample_table,
        },
        headers={"X-CSRF-Token": csrf_user},
    )
    assert ok_import.status_code == 200
    assert ok_import.json()["imported_positions"] == 2
    assert int(db_session.scalar(select(func.count(Announcement.id))) or 0) == before_ann_count + 1


def test_readiness_metrics_and_trusted_proxy_ip(client: TestClient, monkeypatch) -> None:
    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    rj = ready.json()
    assert rj["db_ok"] is True
    assert rj["schema_ready"] is True
    assert "jwt_secret_key" not in rj

    metrics = client.get("/api/v1/health/metrics")
    assert metrics.status_code == 200
    mj = metrics.json()
    assert mj["demo_announcements"] >= 1
    assert mj["total_positions"] >= 1

    # Güvensiz istemciden gelen sahte X-Forwarded-For yok sayılmalı
    from app.security import rate_limit

    monkeypatch.setattr(
        rate_limit,
        "get_settings",
        lambda: SimpleNamespace(trusted_proxy_ips=["172.16.0.0/12", "127.0.0.1"]),
    )

    def _make_req(client_ip: str, xff: str | None) -> Request:
        headers = [(b"x-forwarded-for", xff.encode())] if xff else []
        scope = {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": headers,
            "client": (client_ip, 12345),
        }
        return Request(scope)

    spoofed = _make_req("203.0.113.50", "1.1.1.1")
    assert extract_client_ip(spoofed) == "203.0.113.50"

    proxied = _make_req("172.18.0.4", "198.51.100.77, 172.18.0.4")
    assert extract_client_ip(proxied) == "198.51.100.77"
