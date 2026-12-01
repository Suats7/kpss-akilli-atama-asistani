from __future__ import annotations

import hashlib
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import utc_now
from app.db.models import Announcement, AnnouncementPosition, OfficialSource, QualificationCode

OFFICIAL_SOURCES_SEED: list[dict[str, str]] = [
    {
        "code": "kariyer_kapisi",
        "name": "Cumhurbaşkanlığı SBB Kamu İlan & Kariyer Kapısı",
        "category": "ANA_MERKEZ",
        "base_url": "https://kamuilan.sbb.gov.tr",
        "feed_url": "https://kamuilan.sbb.gov.tr/",
    },
    {
        "code": "resmi_gazete",
        "name": "T.C. Resmî Gazete Çeşitli İlanlar",
        "category": "ANA_MERKEZ",
        "base_url": "https://www.resmigazete.gov.tr",
        "feed_url": "https://www.resmigazete.gov.tr/",
    },
    {
        "code": "osym",
        "name": "ÖSYM (KPSS Merkezi Yerleştirme & Duyurular)",
        "category": "ANA_MERKEZ",
        "base_url": "https://www.osym.gov.tr",
        "feed_url": "https://www.osym.gov.tr/Duyurular/Index",
    },
    {
        "code": "iskur",
        "name": "İŞKUR Kamu İşçi ve Personel Alım Duyuruları",
        "category": "ISTIHDAM",
        "base_url": "https://www.iskur.gov.tr",
        "feed_url": "https://www.iskur.gov.tr/duyurular/",
    },
    {
        "code": "bakanliklar",
        "name": "Bakanlıklar Personel Genel Müdürlükleri",
        "category": "BAKANLIK",
        "base_url": "https://www.csb.gov.tr",
        "feed_url": "https://www.csb.gov.tr/duyurular",
    },
    {
        "code": "universiteler",
        "name": "Devlet Üniversiteleri Personel Daire Başkanlıkları",
        "category": "UNIVERSITE",
        "base_url": "https://www.yok.gov.tr",
        "feed_url": "https://www.yok.gov.tr/Sayfalar/DuyuruArsivi.aspx",
    },
    {
        "code": "belediyeler",
        "name": "Belediyeler ve Mahalli İdareler İlanları",
        "category": "BELEDIYE",
        "base_url": "https://www.tbb.gov.tr",
        "feed_url": "https://www.tbb.gov.tr/TR/duyurular",
    },
]

QUALIFICATION_CODES_SEED: list[dict[str, object]] = [
    {
        "code": "2001",
        "education_level": "ORTAOGRETIM",
        "category": "GRADUATION",
        "title": "Ortaöğretim Kurumlarının Herhangi Bir Alanından Mezun Olmak",
        "description": "Herhangi bir lise veya dengi ortaöğretim kurumundan mezun olmak.",
        "matched_departments": ["Genel Lise / Tüm Ortaöğretim Alanları"],
    },
    {
        "code": "2023",
        "education_level": "ORTAOGRETIM",
        "category": "GRADUATION",
        "title": "Ortaöğretim Bilişim Teknolojileri / Bilgisayar Alanı",
        "description": "Ortaöğretim kurumlarının Bilişim Teknolojileri, Bilgisayar, Ağ İşletmenliği, Web Programcılığı veya Veri Tabanı Programcılığı alanından mezun olmak.",
        "matched_departments": [
            "Bilgisayar",
            "Bilişim Teknolojileri",
            "Web Programcılığı",
            "Ağ İşletmenliği",
        ],
    },
    {
        "code": "2047",
        "education_level": "ORTAOGRETIM",
        "category": "GRADUATION",
        "title": "Ortaöğretim Elektrik-Elektronik Teknolojisi Alanı",
        "description": "Ortaöğretim kurumlarının Elektrik-Elektronik Teknolojisi alanından mezun olmak.",
        "matched_departments": ["Elektrik-Elektronik Teknolojisi", "Elektrik", "Elektronik"],
    },
    {
        "code": "2061",
        "education_level": "ORTAOGRETIM",
        "category": "GRADUATION",
        "title": "Ortaöğretim Büro Yönetimi ve Sekreterlik Alanı",
        "description": "Büro Yönetimi veya Büro Yönetimi ve Sekreterlik lise alanından mezun olmak.",
        "matched_departments": ["Büro Yönetimi", "Sekreterlik"],
    },
    {
        "code": "2065",
        "education_level": "ORTAOGRETIM",
        "category": "GRADUATION",
        "title": "Ortaöğretim Adalet / İtfaiyecilik / Güvenlik Alanları",
        "description": "Ortaöğretim Adalet, İtfaiyecilik ve Yangın Güvenliği veya Özel Güvenlik alanlarından mezun olmak.",
        "matched_departments": ["Adalet (Ortaöğretim)", "İtfaiyecilik ve Yangın Güvenliği"],
    },
    {
        "code": "2077",
        "education_level": "ORTAOGRETIM",
        "category": "GRADUATION",
        "title": "Ortaöğretim Muhasebe ve Finansman Alanı",
        "description": "Ortaöğretim kurumlarının Muhasebe ve Finansman alanından mezun olmak.",
        "matched_departments": ["Muhasebe ve Finansman"],
    },
    {
        "code": "2111",
        "education_level": "ORTAOGRETIM",
        "category": "GRADUATION",
        "title": "Ortaöğretim Sağlık Hizmetleri / Hemşire Yardımcılığı",
        "description": "Ortaöğretim Sağlık Hizmetleri, Hemşire Yardımcılığı veya Acil Tıp Teknisyenliği mezunu olmak.",
        "matched_departments": ["Acil Tıp Teknisyenliği", "Hemşire Yardımcılığı"],
    },
    {
        "code": "3001",
        "education_level": "ONLISANS",
        "category": "GRADUATION",
        "title": "Herhangi Bir Ön Lisans Programından Mezun Olmak",
        "description": "Herhangi bir iki yıllık ön lisans programından mezun olmak.",
        "matched_departments": ["Tüm Ön Lisans Programları"],
    },
    {
        "code": "3003",
        "education_level": "ONLISANS",
        "category": "GRADUATION",
        "title": "Adalet Ön Lisans Programı",
        "description": "Adalet veya Adalet Meslek Yüksekokulu ön lisans programından mezun olmak.",
        "matched_departments": ["Adalet"],
    },
    {
        "code": "3005",
        "education_level": "ONLISANS",
        "category": "GRADUATION",
        "title": "İlk ve Acil Yardım (Paramedik) Ön Lisans",
        "description": "İlk ve Acil Yardım veya Paramedik ön lisans programından mezun olmak.",
        "matched_departments": ["İlk ve Acil Yardım"],
    },
    {
        "code": "3047",
        "education_level": "ONLISANS",
        "category": "GRADUATION",
        "title": "Tıbbi Dokümantasyon ve Sekreterlik Ön Lisans",
        "description": "Tıbbi Dokümantasyon ve Sekreterlik ön lisans programından mezun olmak.",
        "matched_departments": ["Tıbbi Dokümantasyon ve Sekreterlik"],
    },
    {
        "code": "3095",
        "education_level": "ONLISANS",
        "category": "GRADUATION",
        "title": "Özel Güvenlik ve Koruma Ön Lisans",
        "description": "Özel Güvenlik ve Koruma ön lisans programından mezun olmak.",
        "matched_departments": ["Özel Güvenlik ve Koruma"],
    },
    {
        "code": "3179",
        "education_level": "ONLISANS",
        "category": "GRADUATION",
        "title": "Büro Yönetimi ve Yönetici Asistanlığı Ön Lisans",
        "description": "Büro Yönetimi, Büro Yönetimi ve Sekreterlik veya Yönetici Asistanlığı ön lisans mezunu olmak.",
        "matched_departments": ["Büro Yönetimi ve Yönetici Asistanlığı"],
    },
    {
        "code": "3249",
        "education_level": "ONLISANS",
        "category": "GRADUATION",
        "title": "Bilgisayar Programcılığı / Bilgisayar Teknolojisi Ön Lisans",
        "description": "Bilgisayar Programcılığı, Bilgisayar Teknolojisi ve Programlama, Bilgisayar Operatörlüğü ön lisans programlarından mezun olmak.",
        "matched_departments": [
            "Bilgisayar Programcılığı",
            "Bilgisayar Teknolojisi",
            "Bilgisayar Operatörlüğü",
        ],
    },
    {
        "code": "3290",
        "education_level": "ONLISANS",
        "category": "GRADUATION",
        "title": "Makine / Mekatronik Ön Lisans",
        "description": "Makine veya Mekatronik ön lisans programından mezun olmak.",
        "matched_departments": ["Makine (Ön Lisans)", "Mekatronik"],
    },
    {
        "code": "3293",
        "education_level": "ONLISANS",
        "category": "GRADUATION",
        "title": "Elektrik / Elektrik-Elektronik Ön Lisans",
        "description": "Elektrik veya Elektrik Teknolojisi ön lisans programlarından mezun olmak.",
        "matched_departments": ["Elektrik", "Elektrik Teknolojisi"],
    },
    {
        "code": "3319",
        "education_level": "ONLISANS",
        "category": "GRADUATION",
        "title": "Muhasebe ve Vergi Uygulamaları Ön Lisans",
        "description": "Muhasebe, Bilgisayarlı Muhasebe veya Muhasebe ve Vergi Uygulamaları ön lisans mezunu olmak.",
        "matched_departments": ["Muhasebe ve Vergi Uygulamaları"],
    },
    {
        "code": "3361",
        "education_level": "ONLISANS",
        "category": "GRADUATION",
        "title": "İnşaat Teknolojisi Ön Lisans",
        "description": "İnşaat veya İnşaat Teknolojisi ön lisans programından mezun olmak.",
        "matched_departments": ["İnşaat Teknolojisi"],
    },
    {
        "code": "3366",
        "education_level": "ONLISANS",
        "category": "GRADUATION",
        "title": "Harita ve Kadastro Ön Lisans",
        "description": "Harita ve Kadastro veya Harita Teknikerliği ön lisans programından mezun olmak.",
        "matched_departments": ["Harita ve Kadastro"],
    },
    {
        "code": "4001",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "Herhangi Bir Lisans Programından Mezun Olmak",
        "description": "Dört yıllık herhangi bir fakülte veya yüksekokul lisans programından mezun olmak.",
        "matched_departments": ["Tüm Lisans Programları"],
    },
    {
        "code": "4131",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "Psikoloji Lisans",
        "description": "Psikoloji lisans programından mezun olmak.",
        "matched_departments": ["Psikoloji"],
    },
    {
        "code": "4148",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "Sosyoloji Lisans",
        "description": "Sosyoloji lisans programından mezun olmak.",
        "matched_departments": ["Sosyoloji"],
    },
    {
        "code": "4419",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "Hukuk Lisans (Avukat / Uzman)",
        "description": "Hukuk fakültesi lisans programından mezun olmak.",
        "matched_departments": ["Hukuk"],
    },
    {
        "code": "4421",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "Ekonomi / İktisat Lisans Programları",
        "description": "İktisat, Ekonomi veya İşletme-Ekonomi lisans programlarından mezun olmak.",
        "matched_departments": ["İktisat", "Ekonomi"],
    },
    {
        "code": "4429",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "Maliye Lisans",
        "description": "Maliye lisans programından mezun olmak.",
        "matched_departments": ["Maliye"],
    },
    {
        "code": "4431",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "İşletme / Kamu Yönetimi / Siyaset Bilimi Lisans",
        "description": "İşletme veya eşdeğer yönetim bilimleri lisans programlarından mezun olmak.",
        "matched_departments": ["İşletme", "Kamu Yönetimi"],
    },
    {
        "code": "4531",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "Bilgisayar Mühendisliği / Yazılım Mühendisliği Lisans",
        "description": "Bilgisayar Mühendisliği, Yazılım Mühendisliği veya Bilgisayar Bilimleri Mühendisliği lisans programından mezun olmak.",
        "matched_departments": ["Bilgisayar Mühendisliği", "Yazılım Mühendisliği"],
    },
    {
        "code": "4561",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "Matematik Lisans",
        "description": "Matematik veya Uygulamalı Matematik lisans programından mezun olmak.",
        "matched_departments": ["Matematik"],
    },
    {
        "code": "4571",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "İstatistik Lisans",
        "description": "İstatistik veya İstatistik ve Bilgisayar Bilimleri lisans programından mezun olmak.",
        "matched_departments": ["İstatistik"],
    },
    {
        "code": "4605",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "Hemşirelik Lisans",
        "description": "Hemşirelik veya Hemşirelik ve Sağlık Hizmetleri lisans programından mezun olmak.",
        "matched_departments": ["Hemşirelik"],
    },
    {
        "code": "4611",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "Elektrik-Elektronik Mühendisliği / Elektrik ve Elektronik Mühendisliği",
        "description": "Elektrik-Elektronik Mühendisliği, Elektrik ve Elektronik Mühendisliği veya Elektrik Mühendisliği lisans programlarından mezun olmak.",
        "matched_departments": [
            "Elektrik-Elektronik Mühendisliği",
            "Elektrik ve Elektronik Mühendisliği",
            "Elektrik Mühendisliği",
        ],
    },
    {
        "code": "4619",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "Elektronik / Elektronik ve Haberleşme Mühendisliği Lisans",
        "description": "Elektronik Mühendisliği veya Elektronik ve Haberleşme Mühendisliği lisans programından mezun olmak.",
        "matched_departments": ["Elektronik ve Haberleşme Mühendisliği", "Elektronik Mühendisliği"],
    },
    {
        "code": "4639",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "Makine Mühendisliği Lisans",
        "description": "Makine Mühendisliği veya Mekatronik Mühendisliği lisans programından mezun olmak.",
        "matched_departments": ["Makine Mühendisliği"],
    },
    {
        "code": "4669",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "İnşaat Mühendisliği Lisans",
        "description": "İnşaat Mühendisliği lisans programından mezun olmak.",
        "matched_departments": ["İnşaat Mühendisliği"],
    },
    {
        "code": "4689",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "Çevre Mühendisliği Lisans",
        "description": "Çevre Mühendisliği lisans programından mezun olmak.",
        "matched_departments": ["Çevre Mühendisliği"],
    },
    {
        "code": "4703",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "Endüstri Mühendisliği Lisans",
        "description": "Endüstri Mühendisliği veya Sistem Mühendisliği lisans programından mezun olmak.",
        "matched_departments": ["Endüstri Mühendisliği"],
    },
    {
        "code": "4747",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "Mimarlık Lisans",
        "description": "Mimarlık lisans programından mezun olmak.",
        "matched_departments": ["Mimarlık"],
    },
    {
        "code": "4825",
        "education_level": "LISANS",
        "category": "GRADUATION",
        "title": "Ziraat Mühendisliği Lisans",
        "description": "Ziraat Mühendisliği veya Tarımsal Yapılar lisans programlarından mezun olmak.",
        "matched_departments": ["Ziraat Mühendisliği"],
    },
    {
        "code": "6225",
        "education_level": "TUMU",
        "category": "CERTIFICATE",
        "title": "M.E.B.'den Onaylı Bilgisayar İşletmeni Sertifikası",
        "description": "M.E.B.'den onaylı Bilgisayar İşletmeni Sertifikasına sahip olmak (veya öğreniminde bilgisayar dersi aldığını belgelemek).",
        "matched_departments": [],
    },
    {
        "code": "6514",
        "education_level": "TUMU",
        "category": "LICENSE",
        "title": "En Az B Sınıfı Sürücü Belgesini En Az 2 Yıl Önce Almış Olmak",
        "description": "B sınıfı sürücü belgesine en az 2 yıldır sahip olmak.",
        "matched_departments": [],
    },
    {
        "code": "6551",
        "education_level": "TUMU",
        "category": "LICENSE",
        "title": "B Sınıfı Sürücü Belgesine Sahip Olmak",
        "description": "En az B sınıfı sürücü belgesine sahip olmak.",
        "matched_departments": [],
    },
    {
        "code": "7225",
        "education_level": "TUMU",
        "category": "SPECIAL",
        "title": "Güvenlik Tahkikatı Olumlu Sonuçlanmak",
        "description": "7315 sayılı Güvenlik Soruşturması ve Arşiv Araştırması Kanunu uyarınca olumlu sonuçlanmak.",
        "matched_departments": [],
    },
    {
        "code": "7257",
        "education_level": "TUMU",
        "category": "SPECIAL",
        "title": "Seyahat Etmeye ve Arazide Çalışmaya Elverişli Olmak",
        "description": "Kurum görev alanı gereği seyahat ve arazi çalışmasına engel durumu bulunmamak.",
        "matched_departments": [],
    },
    {
        "code": "7300",
        "education_level": "TUMU",
        "category": "SPECIAL",
        "title": "Vardiyalı ve Arazi Şartlarında Çalışmaya Engel Bulunmamak",
        "description": "Kurumca belirlenen vardiyalı veya saha görevlerinde çalışmasına engel sağlık sorunu bulunmamak.",
        "matched_departments": [],
    },
    {
        "code": "7322",
        "education_level": "TUMU",
        "category": "LICENSE",
        "title": "C veya D Sınıfı Sürücü Belgesine Sahip Olmak",
        "description": "İlgili kadro için C veya D sınıfı ağır vasıta sürücü belgesine sahip olmak.",
        "matched_departments": [],
    },
    {
        "code": "7361",
        "education_level": "TUMU",
        "category": "SPECIAL",
        "title": "5188 Sayılı Kanun Kapsamında Özel Güvenlik Görevlisi Kimlik Kartına Sahip Olmak",
        "description": "Silahlı/silahsız geçerli Özel Güvenlik Görevlisi kimlik kartına sahip olmak.",
        "matched_departments": [],
    },
]


def _hash_content(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def ensure_reference_data(db: Session) -> dict[str, OfficialSource]:
    """Resmî kaynakları ve ÖSYM nitelik kodlarını idempotent olarak oluşturur."""
    sources_by_code: dict[str, OfficialSource] = {}
    for src in OFFICIAL_SOURCES_SEED:
        existing = db.scalar(select(OfficialSource).where(OfficialSource.code == src["code"]))
        if existing is None:
            existing = OfficialSource(
                code=src["code"],
                name=src["name"],
                category=src["category"],
                base_url=src["base_url"],
                feed_url=src["feed_url"],
                is_enabled=True,
                last_status="READY",
            )
            db.add(existing)
        else:
            existing.name = src["name"]
            existing.category = src["category"]
            existing.base_url = src["base_url"]
            existing.feed_url = src["feed_url"]
        sources_by_code[src["code"]] = existing

    for q in QUALIFICATION_CODES_SEED:
        code = str(q["code"])
        existing_q = db.get(QualificationCode, code)
        if existing_q is None:
            db.add(
                QualificationCode(
                    code=code,
                    education_level=str(q["education_level"]),
                    category=str(q["category"]),
                    title=str(q["title"]),
                    description=str(q["description"]),
                    matched_departments=list(q["matched_departments"]),  # type: ignore[arg-type]
                )
            )
    db.flush()
    return sources_by_code


def seed_demo_announcements(db: Session) -> int:
    """Açıkça DEMO_SAMPLE ve is_demo=True işaretli örnek ilanları yükler."""
    sources = ensure_reference_data(db)
    now = utc_now()

    demo_specs = [
        {
            "source_code": "kariyer_kapisi",
            "external_id": "DEMO-ETKB-2026-01",
            "title": "T.C. Enerji ve Tabii Kaynaklar Bakanlığı — Sözleşmeli Mühendis Alımı (Örnek İlan)",
            "institution_name": "T.C. Enerji ve Tabii Kaynaklar Bakanlığı",
            "institution_type": "BAKANLIK",
            "recruitment_type": "SOZLESMELI_4B",
            "source_url": "https://isealimkariyerkapisi.cbiko.gov.tr/",
            "published_at": now - timedelta(days=2),
            "application_start": now - timedelta(days=2),
            "application_end": now + timedelta(days=14),
            "official_conditions_text": (
                "657 sayılı Kanun 4/B kapsamında sözleşmeli mühendis alımı yapılacaktır. "
                "Elektrik-Elektronik Mühendisliği (4611) veya Elektronik ve Haberleşme Mühendisliği (4619) "
                "mezunları için KPSS P3 puan türünden en az 60 puan almış olmak ve son başvuru tarihi "
                "itibarıyla 35 yaşını doldurmamış olmak şarttır. Bilgisayar Mühendisliği (4531) kadrosu için "
                "KPSS P3 puanından en az 70 puan aranmaktadır."
            ),
            "positions": [
                {
                    "position_title": "Elektrik-Elektronik Mühendisi (4/B Sözleşmeli)",
                    "city": "Ankara",
                    "quota": 6,
                    "education_level": "LISANS",
                    "score_type": "P3",
                    "min_kpss_score": Decimal("60.00"),
                    "required_departments": [
                        "Elektrik-Elektronik Mühendisliği",
                        "Elektrik ve Elektronik Mühendisliği",
                        "Elektronik ve Haberleşme Mühendisliği",
                    ],
                    "required_grad_codes": ["4611", "4619"],
                    "required_extra_codes": [],
                    "max_age": 35,
                    "required_licenses": [],
                    "required_certificates": [],
                    "min_yds_score": None,
                    "special_conditions": [
                        "Son başvuru tarihi itibarıyla 35 yaşını doldurmamış olmak.",
                        "Seyahat ve saha çalışmasına engel sağlık durumu bulunmamak.",
                    ],
                    "historical_cutoff_score": Decimal("82.40"),
                    "historical_cutoff_period": "KPSS 2024/2 Referansı",
                },
                {
                    "position_title": "Bilgisayar Mühendisi (4/B Sözleşmeli)",
                    "city": "İstanbul",
                    "quota": 4,
                    "education_level": "LISANS",
                    "score_type": "P3",
                    "min_kpss_score": Decimal("70.00"),
                    "required_departments": ["Bilgisayar Mühendisliği", "Yazılım Mühendisliği"],
                    "required_grad_codes": ["4531"],
                    "required_extra_codes": [],
                    "max_age": 35,
                    "required_licenses": [],
                    "required_certificates": [],
                    "min_yds_score": None,
                    "special_conditions": ["En az 70 KPSS P3 puanına sahip olmak."],
                    "historical_cutoff_score": Decimal("86.10"),
                    "historical_cutoff_period": "KPSS 2024/2 Referansı",
                },
            ],
        },
        {
            "source_code": "osym",
            "external_id": "DEMO-OSYM-2026-2",
            "title": "ÖSYM KPSS Merkezi Yerleştirme Tercih Kılavuzu — Mühendis & Memur Kadroları (Örnek)",
            "institution_name": "Devlet Su İşleri / Merkezi Kamu Kurumları",
            "institution_type": "MERKEZI_ATAMA",
            "recruitment_type": "MERKEZI_ATAMA",
            "source_url": "https://www.osym.gov.tr/TR,8797/duyurular.html",
            "published_at": now - timedelta(days=3),
            "application_start": now - timedelta(days=3),
            "application_end": now + timedelta(days=10),
            "official_conditions_text": (
                "ÖSYM merkezi yerleştirme tercih kılavuzu uyarınca Mühendis kadrosuna 4611 nitelik kodu ile "
                "KPSS P3 puanı üzerinden taban puan sınırı olmaksızın tercih alınmaktadır. Memur (4001) kadrosu "
                "için ise 4001 genel lisans mezuniyetine ek olarak 6225 (MEB Onaylı Bilgisayar İşletmenliği) "
                "sertifikası ve en az 62 P3 puanı aranmaktadır."
            ),
            "positions": [
                {
                    "position_title": "Mühendis (Elektrik-Elektronik) — Kadrolu",
                    "city": "İzmir",
                    "quota": 3,
                    "education_level": "LISANS",
                    "score_type": "P3",
                    "min_kpss_score": None,
                    "required_departments": ["Elektrik-Elektronik Mühendisliği"],
                    "required_grad_codes": ["4611"],
                    "required_extra_codes": ["7225"],
                    "max_age": None,
                    "required_licenses": [],
                    "required_certificates": [],
                    "min_yds_score": None,
                    "special_conditions": [
                        "7225: Güvenlik tahkikatı olumlu sonuçlanmak (atama aşamasında kontrol edilir)."
                    ],
                    "historical_cutoff_score": Decimal("84.15"),
                    "historical_cutoff_period": "KPSS 2025/1 Referansı",
                },
                {
                    "position_title": "Veri Hazırlama ve Kontrol İşletmeni (VHKİ)",
                    "city": "Ankara",
                    "quota": 12,
                    "education_level": "LISANS",
                    "score_type": "P3",
                    "min_kpss_score": Decimal("62.00"),
                    "required_departments": ["Tüm Lisans Programları"],
                    "required_grad_codes": ["4001"],
                    "required_extra_codes": ["6225"],
                    "max_age": None,
                    "required_licenses": [],
                    "required_certificates": ["MEB Bilgisayar İşletmenliği"],
                    "min_yds_score": None,
                    "special_conditions": [
                        "6225: MEB onaylı Bilgisayar İşletmeni sertifikasına sahip olmak."
                    ],
                    "historical_cutoff_score": Decimal("88.90"),
                    "historical_cutoff_period": "KPSS 2025/1 Referansı",
                },
            ],
        },
        {
            "source_code": "kariyer_kapisi",
            "external_id": "DEMO-UAB-2026-03",
            "title": "T.C. Ulaştırma ve Altyapı Bakanlığı — Ortaöğretim Bilişim Teknisyeni Alımı (Örnek)",
            "institution_name": "T.C. Ulaştırma ve Altyapı Bakanlığı",
            "institution_type": "BAKANLIK",
            "recruitment_type": "SOZLESMELI_4B",
            "source_url": "https://kariyerkapisi.cbiko.gov.tr/",
            "published_at": now - timedelta(days=1),
            "application_start": now - timedelta(days=1),
            "application_end": now + timedelta(days=16),
            "official_conditions_text": (
                "Ortaöğretim kurumlarının Bilgisayar / Bilişim Teknolojileri alanından mezun (2023 nitelik kodu) "
                "adaylar arasından KPSS P94 puan türünden en az 65 puan almış olmak kaydıyla 8 sözleşmeli "
                "teknisyen istihdam edilecektir."
            ),
            "positions": [
                {
                    "position_title": "Teknisyen (Bilgisayar / Bilişim Teknolojileri)",
                    "city": "Ankara",
                    "quota": 8,
                    "education_level": "ORTAOGRETIM",
                    "score_type": "P94",
                    "min_kpss_score": Decimal("65.00"),
                    "required_departments": ["Bilgisayar", "Bilişim Teknolojileri"],
                    "required_grad_codes": ["2023"],
                    "required_extra_codes": [],
                    "max_age": 35,
                    "required_licenses": [],
                    "required_certificates": [],
                    "min_yds_score": None,
                    "special_conditions": ["35 yaşını doldurmamış olmak."],
                    "historical_cutoff_score": Decimal("78.50"),
                    "historical_cutoff_period": "2024/2 Referansı",
                }
            ],
        },
        {
            "source_code": "resmi_gazete",
            "external_id": "DEMO-RG-UNIV-2026-04",
            "title": "Gazi Üniversitesi Rektörlüğü — Sözleşmeli Destek & Tekniker Alım İlanı (Örnek)",
            "institution_name": "Gazi Üniversitesi Rektörlüğü",
            "institution_type": "UNIVERSITE",
            "recruitment_type": "SOZLESMELI_4B",
            "source_url": "https://www.resmigazete.gov.tr/",
            "published_at": now - timedelta(days=4),
            "application_start": now - timedelta(days=4),
            "application_end": now + timedelta(days=9),
            "official_conditions_text": (
                "Resmî Gazete'de yayımlanan ilana göre Destek Personeli (Bilgisayar Destek) pozisyonu için "
                "Ortaöğretim (2023 veya 2001) + MEB Bilgisayar İşletmenliği Sertifikası (6225) + KPSS P94 en az 68 puan; "
                "Tekniker pozisyonu için Ön Lisans Bilgisayar Programcılığı (3249) + KPSS P93 en az 65 puan aranır."
            ),
            "positions": [
                {
                    "position_title": "Bilişim Destek Personeli (Ortaöğretim + Sertifika)",
                    "city": "Ankara",
                    "quota": 5,
                    "education_level": "ORTAOGRETIM",
                    "score_type": "P94",
                    "min_kpss_score": Decimal("68.00"),
                    "required_departments": ["Bilgisayar", "Bilişim Teknolojileri"],
                    "required_grad_codes": ["2023", "2001"],
                    "required_extra_codes": ["6225"],
                    "max_age": None,
                    "required_licenses": [],
                    "required_certificates": ["MEB Bilgisayar İşletmenliği"],
                    "min_yds_score": None,
                    "special_conditions": ["6225 sayılı bilgisayar işletmenliği sertifikası zorunludur."],
                    "historical_cutoff_score": Decimal("74.80"),
                    "historical_cutoff_period": "2024 Kurum Referansı",
                },
                {
                    "position_title": "Tekniker (Bilgisayar Programcılığı)",
                    "city": "Ankara",
                    "quota": 3,
                    "education_level": "ONLISANS",
                    "score_type": "P93",
                    "min_kpss_score": Decimal("65.00"),
                    "required_departments": ["Bilgisayar Programcılığı", "Bilgisayar Teknolojisi"],
                    "required_grad_codes": ["3249"],
                    "required_extra_codes": [],
                    "max_age": None,
                    "required_licenses": [],
                    "required_certificates": [],
                    "min_yds_score": None,
                    "special_conditions": ["Ön lisans mezuniyeti belgelendirilmelidir."],
                    "historical_cutoff_score": Decimal("79.20"),
                    "historical_cutoff_period": "2024 Kurum Referansı",
                },
            ],
        },
        {
            "source_code": "belediyeler",
            "external_id": "DEMO-ABB-2026-05",
            "title": "Ankara Büyükşehir Belediyesi — Teknik Hizmetler Mühendis Alımı (Örnek)",
            "institution_name": "Ankara Büyükşehir Belediyesi",
            "institution_type": "BELEDIYE",
            "recruitment_type": "KADROLU",
            "source_url": "https://www.tbb.gov.tr/TR/duyurular",
            "published_at": now - timedelta(days=5),
            "application_start": now - timedelta(days=5),
            "application_end": now + timedelta(days=12),
            "official_conditions_text": (
                "Mahalli İdarelere İlk Defa Atanacaklara Dair Sınav Yönetmeliği kapsamında 4611 Elektrik-Elektronik "
                "Mühendisliği mezunu, KPSS P3 puan türünden en az 60 puan almış, en az B sınıfı sürücü belgesine "
                "sahip ve sınav tarihinde 30 yaşını doldurmamış adaylar başvurabilir."
            ),
            "positions": [
                {
                    "position_title": "Mühendis (Elektrik-Elektronik — B Ehliyetli)",
                    "city": "Ankara",
                    "quota": 4,
                    "education_level": "LISANS",
                    "score_type": "P3",
                    "min_kpss_score": Decimal("60.00"),
                    "required_departments": ["Elektrik-Elektronik Mühendisliği"],
                    "required_grad_codes": ["4611"],
                    "required_extra_codes": ["6551"],
                    "max_age": 30,
                    "required_licenses": ["B"],
                    "required_certificates": [],
                    "min_yds_score": None,
                    "special_conditions": [
                        "En az B sınıfı sürücü belgesine sahip olmak.",
                        "30 yaşını doldurmamış olmak.",
                    ],
                    "historical_cutoff_score": Decimal("80.00"),
                    "historical_cutoff_period": "2024 Belediye Referansı",
                }
            ],
        },
        {
            "source_code": "bakanliklar",
            "external_id": "DEMO-SB-2026-06",
            "title": "T.C. Sağlık Bakanlığı — Taşra Teşkilatı Bilgisayar İşletmeni Alımı (Örnek)",
            "institution_name": "T.C. Sağlık Bakanlığı",
            "institution_type": "BAKANLIK",
            "recruitment_type": "SOZLESMELI_4B",
            "source_url": "https://www.csb.gov.tr/duyurular",
            "published_at": now - timedelta(days=1),
            "application_start": now - timedelta(days=1),
            "application_end": now + timedelta(days=11),
            "official_conditions_text": (
                "Ortaöğretim Bilgisayar / Bilişim Teknolojileri alanı mezunları (2023) arasından KPSS P94 "
                "puan türünden en az 60 puan ile İstanbul illerine sözleşmeli bilgisayar işletmeni alınacaktır."
            ),
            "positions": [
                {
                    "position_title": "Bilgisayar İşletmeni (Ortaöğretim)",
                    "city": "İstanbul",
                    "quota": 15,
                    "education_level": "ORTAOGRETIM",
                    "score_type": "P94",
                    "min_kpss_score": Decimal("60.00"),
                    "required_departments": ["Bilgisayar", "Bilişim Teknolojileri"],
                    "required_grad_codes": ["2023"],
                    "required_extra_codes": [],
                    "max_age": None,
                    "required_licenses": [],
                    "required_certificates": [],
                    "min_yds_score": None,
                    "special_conditions": ["Vardiyalı hastane bilgi sistemleri desteğine uygun olmak."],
                    "historical_cutoff_score": Decimal("76.20"),
                    "historical_cutoff_period": "2024/5 Referansı",
                }
            ],
        },
        {
            "source_code": "bakanliklar",
            "external_id": "DEMO-HMB-2026-07",
            "title": "T.C. Hazine ve Maliye Bakanlığı — YDS Şartlı Uzman Mühendis Alımı (Örnek)",
            "institution_name": "T.C. Hazine ve Maliye Bakanlığı",
            "institution_type": "BAKANLIK",
            "recruitment_type": "KADROLU",
            "source_url": "https://www.csb.gov.tr/duyurular",
            "published_at": now - timedelta(days=2),
            "application_start": now - timedelta(days=2),
            "application_end": now + timedelta(days=15),
            "official_conditions_text": (
                "Elektrik-Elektronik Mühendisliği (4611) mezunları arasından KPSS P3 en az 70 puan ve "
                "YDS en az 60 puan şartıyla kadrolu mühendis alımı yapılacaktır."
            ),
            "positions": [
                {
                    "position_title": "Sistem ve Enerji Altyapı Mühendisi (YDS Şartlı)",
                    "city": "Ankara",
                    "quota": 2,
                    "education_level": "LISANS",
                    "score_type": "P3",
                    "min_kpss_score": Decimal("70.00"),
                    "required_departments": ["Elektrik-Elektronik Mühendisliği"],
                    "required_grad_codes": ["4611"],
                    "required_extra_codes": [],
                    "max_age": 35,
                    "required_licenses": [],
                    "required_certificates": [],
                    "min_yds_score": Decimal("60.00"),
                    "special_conditions": ["Geçerli YDS/YÖKDİL puanı en az 60 olmalıdır."],
                    "historical_cutoff_score": Decimal("85.75"),
                    "historical_cutoff_period": "2024 Uzman Referansı",
                }
            ],
        },
        {
            "source_code": "iskur",
            "external_id": "DEMO-ISKUR-2026-08",
            "title": "İŞKUR Kamu İşçi İlanı — Bursa Devlet Hastanesi Bilişim ve Büro İşçisi (Örnek)",
            "institution_name": "İŞKUR Kamu İşçi Portalı / Bursa İl Sağlık",
            "institution_type": "KAMU_KURUMU",
            "recruitment_type": "ISCI",
            "source_url": "https://www.iskur.gov.tr/duyurular/",
            "published_at": now - timedelta(days=2),
            "application_start": now - timedelta(days=2),
            "application_end": now + timedelta(days=6),
            "official_conditions_text": (
                "Ortaöğretim düzeyinde KPSS P94 en az 60 puan ile 2023 veya 2001 kodlu adayların başvurabileceği "
                "sürekli kamu işçisi (bilgisayar kayıt destek) ilanıdır."
            ),
            "positions": [
                {
                    "position_title": "Veri Kayıt ve Bilişim Destek İşçisi",
                    "city": "Bursa",
                    "quota": 7,
                    "education_level": "ORTAOGRETIM",
                    "score_type": "P94",
                    "min_kpss_score": Decimal("60.00"),
                    "required_departments": ["Bilgisayar", "Büro Yönetimi"],
                    "required_grad_codes": ["2023", "2001"],
                    "required_extra_codes": [],
                    "max_age": None,
                    "required_licenses": [],
                    "required_certificates": [],
                    "min_yds_score": None,
                    "special_conditions": ["Bursa ilinde ikamet etme şartı ilan metninden kontrol edilmelidir."],
                    "historical_cutoff_score": None,
                    "historical_cutoff_period": None,
                }
            ],
        },
        {
            "source_code": "universiteler",
            "external_id": "DEMO-YOK-UPCOMING-09",
            "title": "Orta Doğu Teknik Üniversitesi — Yaklaşan Sözleşmeli Mühendis İlanı (Örnek)",
            "institution_name": "Orta Doğu Teknik Üniversitesi Rektörlüğü",
            "institution_type": "UNIVERSITE",
            "recruitment_type": "SOZLESMELI_4B",
            "source_url": "https://www.yok.gov.tr/Sayfalar/DuyuruArsivi.aspx",
            "published_at": now,
            "application_start": now + timedelta(days=4),
            "application_end": now + timedelta(days=19),
            "official_conditions_text": (
                "Başvurular 4 gün sonra başlayacaktır. Elektrik-Elektronik Mühendisliği (4611) mezunları "
                "KPSS P3 en az 60 puan ile başvurabilecektir."
            ),
            "positions": [
                {
                    "position_title": "Elektrik-Elektronik Mühendisi (Başvuru Yaklaşıyor)",
                    "city": "Ankara",
                    "quota": 2,
                    "education_level": "LISANS",
                    "score_type": "P3",
                    "min_kpss_score": Decimal("60.00"),
                    "required_departments": ["Elektrik-Elektronik Mühendisliği"],
                    "required_grad_codes": ["4611"],
                    "required_extra_codes": [],
                    "max_age": None,
                    "required_licenses": [],
                    "required_certificates": [],
                    "min_yds_score": None,
                    "special_conditions": ["Başvuru takvimi henüz başlamamıştır; tarih geldiğinde açılacaktır."],
                    "historical_cutoff_score": Decimal("81.00"),
                    "historical_cutoff_period": "2024 Referansı",
                }
            ],
        },
        {
            "source_code": "resmi_gazete",
            "external_id": "DEMO-EXPIRED-2025-10",
            "title": "Süresi Dolmuş Örnek İlan — 2025 Dönemi Arşiv Kaydı (Örnek)",
            "institution_name": "T.C. Sanayi ve Teknoloji Bakanlığı (Arşiv)",
            "institution_type": "BAKANLIK",
            "recruitment_type": "SOZLESMELI_4B",
            "source_url": "https://www.resmigazete.gov.tr/",
            "published_at": now - timedelta(days=35),
            "application_start": now - timedelta(days=35),
            "application_end": now - timedelta(days=12),
            "official_conditions_text": (
                "Bu ilanın başvuru süresi sona ermiştir. Sistem veri güvenilirliği kuralı gereği süresi dolan "
                "ilanlar asla aktif başvuru olarak gösterilmez."
            ),
            "positions": [
                {
                    "position_title": "Elektrik-Elektronik Mühendisi (Süresi Dolmuş Arşiv)",
                    "city": "Ankara",
                    "quota": 5,
                    "education_level": "LISANS",
                    "score_type": "P3",
                    "min_kpss_score": Decimal("60.00"),
                    "required_departments": ["Elektrik-Elektronik Mühendisliği"],
                    "required_grad_codes": ["4611"],
                    "required_extra_codes": [],
                    "max_age": None,
                    "required_licenses": [],
                    "required_certificates": [],
                    "min_yds_score": None,
                    "special_conditions": ["Başvuru süresi kapanmıştır."],
                    "historical_cutoff_score": Decimal("83.00"),
                    "historical_cutoff_period": "2025 Arşiv",
                }
            ],
        },
    ]

    inserted = 0
    for spec in demo_specs:
        content_hash = _hash_content(f"demo::{spec['external_id']}")
        existing = db.scalar(select(Announcement).where(Announcement.content_hash == content_hash))
        if existing is not None:
            continue

        source = sources[str(spec["source_code"])]
        ann = Announcement(
            source_id=source.id,
            external_id=str(spec["external_id"]),
            title=str(spec["title"]),
            institution_name=str(spec["institution_name"]),
            institution_type=str(spec["institution_type"]),
            recruitment_type=str(spec["recruitment_type"]),
            source_url=str(spec["source_url"]),
            content_hash=content_hash,
            verification_status="DEMO_SAMPLE",
            is_demo=True,
            published_at=spec["published_at"],  # type: ignore[arg-type]
            application_start=spec["application_start"],  # type: ignore[arg-type]
            application_end=spec["application_end"],  # type: ignore[arg-type]
            last_checked_at=now,
            official_conditions_text=str(spec["official_conditions_text"]),
            ai_summary=None,
        )
        for pos in spec["positions"]:  # type: ignore[attr-defined]
            ann.positions.append(
                AnnouncementPosition(
                    position_title=str(pos["position_title"]),
                    city=str(pos["city"]),
                    quota=int(pos["quota"]),
                    education_level=str(pos["education_level"]),
                    score_type=str(pos["score_type"]),
                    min_kpss_score=pos["min_kpss_score"],
                    required_departments=list(pos["required_departments"]),
                    required_grad_codes=list(pos["required_grad_codes"]),
                    required_extra_codes=list(pos["required_extra_codes"]),
                    max_age=pos["max_age"],
                    required_licenses=list(pos["required_licenses"]),
                    required_certificates=list(pos["required_certificates"]),
                    min_yds_score=pos["min_yds_score"],
                    special_conditions=list(pos["special_conditions"]),
                    historical_cutoff_score=pos["historical_cutoff_score"],
                    historical_cutoff_period=pos["historical_cutoff_period"],
                )
            )
        db.add(ann)
        inserted += 1

    db.commit()
    return inserted
