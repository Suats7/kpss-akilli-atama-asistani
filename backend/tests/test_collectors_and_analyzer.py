from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

from defusedxml.common import EntitiesForbidden
import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analyzer.rule_parser import parse_announcement_rules
from app.analyzer.service import explain_match_for_candidate
from app.collectors.base import SafeHttpFetcher, parse_rss_xml_safely
from app.collectors.kariyer_kapisi import KariyerKapisiCollector
from app.collectors.orchestrator import run_source_sync
from app.collectors.osym import OsymCollector
from app.collectors.pdf_extractor import extract_text_from_pdf_bytes
from app.collectors.resmi_gazete import ResmiGazeteCollector, _is_kpss_personnel_pdf
from app.collectors.turkish_dates import parse_turkish_date_range
from app.db.models import Announcement, CandidateProfile, CollectorRun, Notification, User
from app.matching.engine import CandidateSnapshot, evaluate_position
from app.security.password import hash_password


def test_xxe_payload_is_blocked_by_defusedxml() -> None:
    xxe = b"""<?xml version="1.0"?>
    <!DOCTYPE foo [ <!ENTITY xxe SYSTEM "file:///etc/passwd"> ]>
    <rss><channel><item><title>&xxe;</title></item></channel></rss>"""
    with pytest.raises(EntitiesForbidden):
        parse_rss_xml_safely(xxe)


def test_rule_parser_extracts_turkish_kpss_requirements() -> None:
    text = (
        "Elektrik-Elektronik Mühendisliği (4611) mezunları arasından KPSS P3 puan türünden "
        "en az 65,50 puan almış, 35 yaşını doldurmamış, B sınıfı sürücü belgesine sahip 4 mühendis alınacaktır."
    )
    parsed = parse_announcement_rules("Bakanlık Sözleşmeli Mühendis Alımı", text)
    assert parsed.education_level == "LISANS"
    assert parsed.score_type == "P3"
    assert parsed.min_kpss_score == 65.5
    assert "4611" in parsed.required_grad_codes
    assert "6551" in parsed.required_extra_codes
    assert parsed.max_age == 35
    assert parsed.licenses if hasattr(parsed, "licenses") else "B" in parsed.required_licenses
    assert parsed.quota == 4


def test_collector_sync_handles_network_failure_without_fake_data(
    db_session: Session,
    monkeypatch,
) -> None:
    before_count = len(list(db_session.scalars(select(Announcement)).all()))

    def _boom(_self, _url: str):
        raise httpx.ConnectError("Ağ erişimi kapalı")

    monkeypatch.setattr(SafeHttpFetcher, "fetch_bytes", _boom)
    summaries = run_source_sync(db_session, source_codes=["osym"])
    assert summaries[0]["status"] == "FAILED"
    assert summaries[0]["new_count"] == 0

    after_count = len(list(db_session.scalars(select(Announcement)).all()))
    assert after_count == before_count
    run_row = db_session.scalar(select(CollectorRun).order_by(CollectorRun.started_at.desc()))
    assert run_row is not None and run_row.status == "FAILED"


def test_collector_sync_persists_verified_official_and_notifies_user(
    db_session: Session,
    monkeypatch,
) -> None:
    user = User(
        email="notif_aday@example.com",
        full_name="Bildirim Adayı",
        password_hash=hash_password("Guvenli!2026C"),
        role="CANDIDATE",
    )
    db_session.add(user)
    db_session.flush()
    db_session.add(
        CandidateProfile(
            user_id=user.id,
            kpss_score=68,
            kpss_year=2026,
            education_level="LISANS",
            diploma_type="Lisans Diploması",
            department_name="Elektrik-Elektronik Mühendisliği",
            department_normalized="elektrik elektronik mühendisliği",
            score_type="P3",
            qualification_codes=["4001", "4611"],
            notifications_enabled=True,
        )
    )
    db_session.commit()

    rss_payload = b"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel>
      <item>
        <title>Enerji Kurumu Elektrik-Elektronik Muhendisligi Sozlesmeli Personel Alimi</title>
        <link>https://isealimkariyerkapisi.cbiko.gov.tr/ilan/2026-99</link>
        <guid>KK-TEST-99</guid>
        <description>Elektrik-Elektronik Muhendisligi (4611) mezunu KPSS P3 en az 60 puan ile 2 muhendis alimi.</description>
      </item>
    </channel></rss>"""

    monkeypatch.setattr(
        SafeHttpFetcher,
        "fetch_bytes",
        lambda _self, url, **_kwargs: (rss_payload, url),
    )
    summaries = run_source_sync(db_session, source_codes=["kariyer_kapisi"])
    assert summaries[0]["status"] == "SUCCESS"
    assert summaries[0]["new_count"] == 1

    verified = db_session.scalar(
        select(Announcement).where(Announcement.external_id == "KK-KK-TEST-99")
    )
    assert verified is not None
    assert verified.is_demo is False
    assert verified.verification_status == "VERIFIED_OFFICIAL"

    notif = db_session.scalar(
        select(Notification).where(
            Notification.user_id == user.id,
            Notification.announcement_id == verified.id,
        )
    )
    assert notif is not None
    assert "Elektrik-Elektronik Mühendisliği" in notif.message


def test_analyzer_explanation_fallback_and_gemini_interactions(
    db_session: Session,
    monkeypatch,
) -> None:
    ann = db_session.scalar(
        select(Announcement).where(Announcement.external_id == "DEMO-ETKB-2026-01")
    )
    assert ann is not None
    pos = ann.positions[0]
    candidate = CandidateSnapshot(
        kpss_score=pos.min_kpss_score or 65,
        kpss_year=2026,
        education_level="LISANS",
        diploma_type="Lisans Diploması",
        department_name="Elektrik-Elektronik Mühendisliği",
        score_type="P3",
        birth_year=1998,
    )
    match = evaluate_position(candidate, ann, pos)

    # API anahtarı yokken deterministik yedekleme temiz çalışır
    fallback = explain_match_for_candidate(
        announcement=ann,
        position=pos,
        match_result=match,
        use_ai=True,
    )
    assert fallback.provider == "deterministic_fallback"
    assert "uyumludur" in fallback.eligibility_summary_tr

    # Gemini Interactions API mock testi (gemini-4-hydrogen)
    from app.analyzer import gemini_analyzer

    monkeypatch.setattr(
        gemini_analyzer,
        "get_settings",
        lambda: SimpleNamespace(gemini_api_key="fake-test-key", gemini_model="gemini-4-hydrogen"),
    )

    class _FakeInteractions:
        def create(self, **_kwargs):
            return SimpleNamespace(
                output_text=(
                    '{"summary_tr":"Resmî şartlara göre 4/B mühendis alımı.",'
                    '"eligibility_summary_tr":"Aday 65 puan ile başvuru şartlarını karşılıyor.",'
                    '"checklist_highlights":["KPSS P3 sonucunu ekleyin"],'
                    '"warning_notes":["Geçmiş taban puanı garanti vermez"]}'
                )
            )

    monkeypatch.setattr(
        gemini_analyzer.genai,
        "Client",
        lambda **_kwargs: SimpleNamespace(interactions=_FakeInteractions()),
    )
    ai_res = explain_match_for_candidate(
        announcement=ann,
        position=pos,
        match_result=match,
        use_ai=True,
    )
    assert ai_res.provider == "gemini-4-hydrogen"
    assert "4/B" in ai_res.summary_tr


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


def test_sbb_html_turkish_dates_and_stable_hash() -> None:
    ref_nov = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)
    jan_range = parse_turkish_date_range("13 Ocak - 20 Ocak", reference_now=ref_nov)
    assert jan_range is not None
    assert jan_range[0].year == 2027
    assert jan_range[0].month == 1

    html_a = """
    <ul>
      <li><a class="xx" href="ilanDetay.aspx?kod=TOKEN_ONE">
        <h5><span class="black">BANDIRMA ONYEDİ EYLÜL ÜNİVERSİTESİ</span>
        <span class="patrol">7 SÖZLEŞMELİ PERSONEL ALACAK</span>
        <span class="h5date">30 Kasım - 15 Aralık</span></h5>
      </a></li>
    </ul>""".encode("utf-8")
    html_b = html_a.replace(b"TOKEN_ONE", b"TOKEN_TWO")

    collector = KariyerKapisiCollector()
    items_a = collector.parse_payload(html_a, "https://kamuilan.sbb.gov.tr/")
    items_b = collector.parse_payload(html_b, "https://kamuilan.sbb.gov.tr/")
    assert len(items_a) == 1
    assert items_a[0].external_id == items_b[0].external_id
    assert items_a[0].compute_content_hash() == items_b[0].compute_content_hash()
    assert items_a[0].source_url == "https://kamuilan.sbb.gov.tr/"


def test_resmi_gazete_pdf_extraction_and_osym_parsing(monkeypatch) -> None:
    pdf_bytes = _build_minimal_pdf("KPSS P3 en az 65 puan 4611 Elektrik-Elektronik Muhendisligi sozlesmeli personel")
    extracted = extract_text_from_pdf_bytes(pdf_bytes)
    assert "4611" in extracted
    assert _is_kpss_personnel_pdf(extracted) is True

    rg_home = b'<a href="ilanlar/eskiilanlar/2026/11/20261130-4.htm">b - \xc7e\xfe\x69tli \xddl\xe2nlar</a>'
    rg_list = '<meta charset="windows-1254"><a href="20261130-4-1.pdf">Gazi Üniversitesi Rektörlüğünden:</a>'.encode(
        "windows-1254"
    )

    def _mock_fetch(_self, url: str, **_kwargs):
        if url.endswith("20261130-4.htm"):
            return rg_list, url
        if url.endswith(".pdf"):
            return pdf_bytes, url
        return rg_home, url

    monkeypatch.setattr(SafeHttpFetcher, "fetch_bytes", _mock_fetch)
    rg_items = ResmiGazeteCollector(polite_delay=0).collect("https://www.resmigazete.gov.tr/")
    assert len(rg_items) == 1
    assert rg_items[0].source_url.endswith("20261130-4-1.pdf")
    assert "4611" in rg_items[0].official_conditions_text

    osym_html = """
    <a href="/SinavGrubu/Index/3">KPSS</a>
    <a href="/2026-kpss-merkezi-yerlestirme-tercih-kilavuzu">27 Kasım 2026 2026 KPSS Merkezi Yerleştirme Tercih Kılavuzu</a>
    """.encode("utf-8")
    osym_items = OsymCollector().parse_payload(osym_html, "https://www.osym.gov.tr/Duyurular/Index")
    assert len(osym_items) == 1
    assert osym_items[0].published_at.year == 2026
    assert osym_items[0].published_at.month == 11


def test_sync_primary_requires_admin_outside_development(client: TestClient) -> None:
    csrf = client.get("/api/v1/auth/csrf").json()["csrf_token"]
    resp = client.post("/api/v1/sources/sync-primary", headers={"X-CSRF-Token": csrf})
    assert resp.status_code == 403
