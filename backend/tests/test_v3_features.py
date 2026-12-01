from __future__ import annotations

import base64

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analyzer.rule_parser import extract_positions_from_announcement
from app.collectors.base import SafeHttpFetcher
from app.collectors.orchestrator import run_source_sync
from app.db.models import Announcement, AnnouncementPosition


def _build_minimal_pdf(text: str) -> bytes:
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1", errors="ignore")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("ascii") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def test_multi_position_extractor_splits_announcement_and_scores_confidence() -> None:
    body = (
        "Genel Şartlar: 35 yaşını doldurmamış olmak. Ankara ilinde çalıştırılmak üzere:\n"
        "1. Elektrik-Elektronik Mühendisi (Lisans - 4611) KPSS P3 en az 65 puan, 2 kişi.\n"
        "2. Büro Personeli (Ön Lisans - 3001, 3179) KPSS P93 en az 60 puan, 4 kişi.\n"
        "3. Bilgisayar Teknisyeni (Ortaöğretim - 2023) KPSS P94 en az 70 puan, B sınıfı sürücü belgesi, 3 kişi."
    )
    positions = extract_positions_from_announcement("Çoklu Sözleşmeli Personel Alımı", body)
    assert len(positions) == 3
    levels = {p.education_level for p in positions}
    assert levels == {"LISANS", "ONLISANS", "ORTAOGRETIM"}
    assert all(p.max_age == 35 for p in positions)
    assert all(p.parser_confidence >= 70 for p in positions)
    assert all(len(p.extraction_notes) >= 2 for p in positions)


def test_matching_insights_returns_score_curve_and_unlocks(client: TestClient) -> None:
    res = client.post(
        "/api/v1/matching/insights",
        json={
            "profile": {
                "kpss_score": 65.0,
                "kpss_year": 2026,
                "education_level": "LISANS",
                "diploma_type": "Lisans Diploması",
                "department_name": "Elektrik-Elektronik Mühendisliği",
                "score_type": "P3",
                "birth_year": 1998,
                "driver_licenses": [],
                "certificates": [],
            },
            "include_demo": True,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["baseline"]["total_positions"] >= 1
    scores = [pt["score"] for pt in body["score_curve"]]
    assert 50.0 in scores and 65.0 in scores and 95.0 in scores
    current_pts = [pt for pt in body["score_curve"] if pt["is_current"]]
    assert len(current_pts) == 1
    assert "0_3_days" in body["deadline_buckets"]
    assert len(body["by_institution_type"]) >= 1
    assert len(body["by_city"]) >= 1


def test_custom_analyzer_text_and_pdf_never_persists_to_db(
    client: TestClient,
    db_session: Session,
) -> None:
    before_ann_count = int(db_session.scalar(select(func.count(Announcement.id))) or 0)

    profile_payload = {
        "kpss_score": 70.0,
        "kpss_year": 2026,
        "education_level": "LISANS",
        "diploma_type": "Lisans Diploması",
        "department_name": "Elektrik-Elektronik Mühendisliği",
        "score_type": "P3",
        "birth_year": 1998,
    }

    # 1. Çoklu kadrolu metin analizi
    res = client.post(
        "/api/v1/analyzer/inspect-custom",
        json={
            "title": "Belediye Sözleşmeli Alım Ön İnceleme",
            "institution_name": "Örnek Belediye",
            "raw_text": (
                "1. Elektrik-Elektronik Mühendisi (Lisans - 4611) KPSS P3 en az 65 puan, 2 kişi.\n"
                "2. Bilgisayar Teknisyeni (Ortaöğretim - 2023) KPSS P94 en az 70 puan, 1 kişi."
            ),
            "profile": profile_payload,
            "use_ai": False,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert "KULLANICI YÜKLEMESİ" in data["source_notice"]
    assert data["position_count"] == 2
    assert any(p["is_eligible"] for p in data["positions"])

    # 2. Geçerli minimal PDF base64 yüklemesi
    pdf_bytes = _build_minimal_pdf("KPSS P3 en az 65 puan 4611 Elektrik-Elektronik Muhendisligi")
    pdf_b64 = base64.b64encode(pdf_bytes).decode("ascii")
    res_pdf = client.post(
        "/api/v1/analyzer/inspect-custom",
        json={
            "pdf_base64": pdf_b64,
            "profile": profile_payload,
            "use_ai": False,
        },
    )
    assert res_pdf.status_code == 200
    assert res_pdf.json()["extracted_char_count"] >= 20

    # 3. PDF olmayan içerik reddedilmeli
    bad_b64 = base64.b64encode(b"<html>not a pdf file</html>").decode("ascii")
    res_bad = client.post(
        "/api/v1/analyzer/inspect-custom",
        json={"pdf_base64": bad_b64, "profile": profile_payload},
    )
    assert res_bad.status_code == 400

    # Genel veritabanına tek bir kayıt dahi eklenmemiş olmalı
    after_ann_count = int(db_session.scalar(select(func.count(Announcement.id))) or 0)
    assert after_ann_count == before_ann_count


def test_tracked_applications_crud_idor_csrf_and_ics(
    client: TestClient,
    db_session: Session,
) -> None:
    pos = db_session.scalar(select(AnnouncementPosition).limit(1))
    assert pos is not None

    # Kullanıcı A kayıt + oturum
    csrf_a0 = client.get("/api/v1/auth/csrf").json()["csrf_token"]
    reg_a = client.post(
        "/api/v1/auth/register",
        json={
            "email": "tracker_a@example.com",
            "full_name": "Tracker A",
            "password": "TrackerPass!2026",
        },
        headers={"X-CSRF-Token": csrf_a0},
    )
    assert reg_a.status_code == 201
    csrf_a = reg_a.json()["csrf_token"]

    # CSRF olmadan reddedilmeli
    no_csrf = client.post("/api/v1/applications", json={"position_id": pos.id})
    assert no_csrf.status_code == 403

    # Tercih ekle
    created = client.post(
        "/api/v1/applications",
        json={"position_id": pos.id, "priority_rank": 1, "notes": "İlk tercihim"},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert created.status_code == 200
    tracked_id = created.json()["id"]
    assert created.json()["priority_rank"] == 1
    assert created.json()["notes"] == "İlk tercihim"

    # Listele ve güncelle
    listed = client.get("/api/v1/applications")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    updated = client.patch(
        f"/api/v1/applications/{tracked_id}",
        json={
            "status": "PREPARING",
            "checklist_state": {"kpss_sonuc": True, "diploma_mezuniyet": True},
        },
        headers={"X-CSRF-Token": csrf_a},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "PREPARING"
    assert updated.json()["checklist_state"]["kpss_sonuc"] is True

    # ICS takvim dışa aktarım kontrolü
    ics = client.get("/api/v1/applications/export.ics")
    assert ics.status_code == 200
    assert "text/calendar" in ics.headers["content-type"]
    assert "BEGIN:VCALENDAR" in ics.text
    assert "BEGIN:VALARM" in ics.text

    # Kullanıcı B oturum açar -> IDOR engellenmeli (404)
    csrf_b0 = client.get("/api/v1/auth/csrf").json()["csrf_token"]
    reg_b = client.post(
        "/api/v1/auth/register",
        json={
            "email": "tracker_b@example.com",
            "full_name": "Tracker B",
            "password": "TrackerPass!2026B",
        },
        headers={"X-CSRF-Token": csrf_b0},
    )
    assert reg_b.status_code == 201
    csrf_b = reg_b.json()["csrf_token"]

    idor_patch = client.patch(
        f"/api/v1/applications/{tracked_id}",
        json={"status": "APPLIED"},
        headers={"X-CSRF-Token": csrf_b},
    )
    assert idor_patch.status_code == 404

    idor_del = client.delete(
        f"/api/v1/applications/{tracked_id}",
        headers={"X-CSRF-Token": csrf_b},
    )
    assert idor_del.status_code == 404


def test_source_runs_and_qualification_code_usage_counts(
    client: TestClient,
    db_session: Session,
    monkeypatch,
) -> None:
    def _boom(_self, _url: str):
        raise RuntimeError("Simüle ağ kesintisi")

    monkeypatch.setattr(SafeHttpFetcher, "fetch_bytes", _boom)
    run_source_sync(db_session, source_codes=["osym"])

    runs_res = client.get("/api/v1/sources/runs")
    assert runs_res.status_code == 200
    runs_data = runs_res.json()
    assert len(runs_data) >= 1
    assert runs_data[0]["source_code"] == "osym"

    codes_res = client.get("/api/v1/catalogs/qualification-codes?q=4611")
    assert codes_res.status_code == 200
    codes_items = codes_res.json()["items"]
    assert any(item["code"] == "4611" and item["active_position_count"] >= 1 for item in codes_items)
