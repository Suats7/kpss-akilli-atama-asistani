from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

from app.matching.engine import CandidateSnapshot
from app.matching.service import evaluate_all_announcements


def test_prompt_example_1_lisans_65_elektrik_elektronik(db_session: Session) -> None:
    """Örnek 1: KPSS 65, Lisans, Elektrik-Elektronik Mühendisliği."""
    candidate = CandidateSnapshot(
        kpss_score=Decimal("65.00"),
        kpss_year=2026,
        education_level="LISANS",
        diploma_type="Lisans Diploması",
        department_name="Elektrik-Elektronik Mühendisliği",
        score_type="P3",
        birth_year=1998,
    )
    feed = evaluate_all_announcements(db_session, candidate, include_demo=True, include_expired=False)
    items = feed["items"]

    # Süresi dolmuş arşiv ilanı aktif değerlendirmeye dahil edilmemeli
    assert all(item["match"].lifecycle_status != "EXPIRED" for item in items)

    # Enerji Bakanlığı Elektrik-Elektronik Mühendisi (min 60, 4611/4619) -> ELIGIBLE
    etkb_ee = next(
        i for i in items
        if i["announcement"].external_id == "DEMO-ETKB-2026-01"
        and "Elektrik-Elektronik" in i["position"].position_title
    )
    assert etkb_ee["match"].is_eligible is True
    assert etkb_ee["match"].eligibility_status == "ELIGIBLE"
    # Geçmiş taban puanı ayrı referans olarak sunulmalı (65 < 82.40 uyarısı)
    assert etkb_ee["match"].placement_reference is not None
    assert etkb_ee["match"].placement_reference.cutoff_score == 82.40
    assert etkb_ee["match"].placement_reference.score_delta < 0

    # Enerji Bakanlığı Bilgisayar Mühendisi (min 70, 4531) -> INELIGIBLE (puan + bölüm/kod nedeni)
    etkb_cs = next(
        i for i in items
        if i["announcement"].external_id == "DEMO-ETKB-2026-01"
        and "Bilgisayar" in i["position"].position_title
    )
    assert etkb_cs["match"].is_eligible is False
    assert etkb_cs["match"].eligibility_status == "INELIGIBLE"
    assert len(etkb_cs["match"].ineligibility_reasons) >= 2

    # Hazine Bakanlığı (min 70 + YDS 60) -> INELIGIBLE
    hmb = next(i for i in items if i["announcement"].external_id == "DEMO-HMB-2026-07")
    assert hmb["match"].is_eligible is False
    assert any("YDS" in r for r in hmb["match"].ineligibility_reasons)

    # VHKİ (4001 + 6225 sertifika) -> 6225 eksik olduğu için INELIGIBLE
    vhki = next(
        i for i in items
        if i["announcement"].external_id == "DEMO-OSYM-2026-2"
        and "VHKİ" in i["position"].position_title
    )
    assert vhki["match"].is_eligible is False
    assert any("6225" in r or "sertifika" in r.lower() for r in vhki["match"].ineligibility_reasons)


def test_prompt_example_2_ortaogretim_70_bilgisayar(db_session: Session) -> None:
    """Örnek 2: KPSS 70, Ortaöğretim, Bilgisayar."""
    candidate = CandidateSnapshot(
        kpss_score=Decimal("70.00"),
        kpss_year=2026,
        education_level="ORTAOGRETIM",
        diploma_type="Meslek Lisesi Diploması",
        department_name="Bilgisayar",
        score_type="P94",
        birth_year=2002,
    )
    feed = evaluate_all_announcements(db_session, candidate, include_demo=True, include_expired=False)
    items = feed["items"]

    # Ulaştırma Bakanlığı Teknisyen (2023, P94, min 65) -> ELIGIBLE
    uab = next(i for i in items if i["announcement"].external_id == "DEMO-UAB-2026-03")
    assert uab["match"].is_eligible is True
    assert uab["match"].eligibility_status == "ELIGIBLE"

    # Sağlık Bakanlığı Bilgisayar İşletmeni (2023, P94, min 60) -> ELIGIBLE
    sb = next(i for i in items if i["announcement"].external_id == "DEMO-SB-2026-06")
    assert sb["match"].is_eligible is True

    # İŞKUR Veri Kayıt (2023/2001, P94, min 60) -> ELIGIBLE
    iskur = next(i for i in items if i["announcement"].external_id == "DEMO-ISKUR-2026-08")
    assert iskur["match"].is_eligible is True

    # Gazi Üniversitesi Bilişim Destek (2023 + 6225 sertifika zorunlu) -> Sertifika yoksa INELIGIBLE
    gazi_destek = next(
        i for i in items
        if i["announcement"].external_id == "DEMO-RG-UNIV-2026-04"
        and "Destek" in i["position"].position_title
    )
    assert gazi_destek["match"].is_eligible is False

    # Lisans ilanlarına ortaöğretim adayı başvuramaz
    etkb = next(
        i for i in items
        if i["announcement"].external_id == "DEMO-ETKB-2026-01"
        and "Elektrik-Elektronik" in i["position"].position_title
    )
    assert etkb["match"].is_eligible is False
    assert any("Lisans" in r for r in etkb["match"].ineligibility_reasons)


def test_expired_announcement_is_marked_expired_and_never_eligible(db_session: Session) -> None:
    candidate = CandidateSnapshot(
        kpss_score=Decimal("90.00"),
        kpss_year=2026,
        education_level="LISANS",
        diploma_type="Lisans Diploması",
        department_name="Elektrik-Elektronik Mühendisliği",
        score_type="P3",
    )
    feed = evaluate_all_announcements(db_session, candidate, include_demo=True, include_expired=True)
    expired = next(i for i in feed["items"] if i["announcement"].external_id == "DEMO-EXPIRED-2025-10")
    assert expired["match"].lifecycle_status == "EXPIRED"
    assert expired["match"].is_eligible is False
    assert any("dolmuştur" in r for r in expired["match"].ineligibility_reasons)
