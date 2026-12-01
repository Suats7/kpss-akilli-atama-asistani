# KPSS Akıllı Atama Asistanı (V4 Prodüksiyon)

[![CI](https://github.com/Suats7/kpss-akilli-atama-asistani/actions/workflows/ci.yml/badge.svg)](https://github.com/Suats7/kpss-akilli-atama-asistani/actions/workflows/ci.yml)

KPSS adaylarının puanlarını, öğrenim düzeylerini (`Ortaöğretim`, `Ön Lisans`, `Lisans`), mezun oldukları bölümleri, ÖSYM nitelik kodlarını, ehliyet/sertifika ve YDS bilgilerini analiz ederek başvurabilecekleri kamu personeli alımlarını otomatik olarak bulan, şartları karşılaştıran ve tercih sürecini yöneten akıllı kariyer platformu.

## Öne Çıkan Yetenekler

- **3 Ana Resmî Merkezden Canlı Veri Toplama:** SBB Kamu İlan / Kariyer Kapısı (`kamuilan.sbb.gov.tr`), Resmî Gazete PDF ilanları (`resmigazete.gov.tr`) ve ÖSYM duyuruları (`osym.gov.tr`) SSRF ve XXE korumalı toplayıcılarla izlenir. Ulaşılamayan kaynaklarda asla sahte ilan üretilmez; örnek veriler `DEMO ÖRNEK İLAN` olarak ayrılır.
- **8 Kriterli Deterministik Eşleştirme Motoru:** KPSS puanı, sınav seviyesi, puan türü, mezuniyet bölümü, ÖSYM nitelik kodları, YDS & özel şartlar, yaş/ehliyet/sertifika ve başvuru tarihlerini tek tek doğrular. Geçmiş taban puanları yalnızca referans olarak gösterilir.
- **Çoklu Kadro Ayrıştırıcı & Güven Skoru:** Tek ilanın içindeki birden fazla kadroyu ayrı pozisyonlara böler ve ayrıştırıcı güven skorunu (`0–100`) şeffaflık notlarıyla raporlar.
- **Kariyer Stratejisi & "Puanım Kaç Olsaydı?" Simülatörü:** `50–95` puan hassasiyet eğrisi, `+2 / +5 / +10` puan veya `6225` / `6551` / `YDS 70` / `7361` ile kilidi açılacak ek kadrolar ve kurum/şehir/aciliyet analizleri sunar.
- **Tercih & Başvuru Takip Panosu:** ÖSYM kuralına paralel 30 kadro sırası, 5 adımlı belge kontrol listesi, kişisel notlar, RFC 5545 `.ics` takvim hatırlatıcıları (`-PT48H`, `-PT6H`) ve formül enjeksiyonu korumalı `.csv` raporu.
- **Özel İlan, PDF & ÖSYM Kılavuz Tablosu (CSV/TSV) Analizörü:** Kullanıcının kendi yüklediği PDF veya ÖSYM kılavuz tablosunu genel veritabanını kirletmeden bellek içinde analiz eder.
- **Çok Kanallı Bildirim Merkezi & Worker:** Uygulama içi bildirimlerin yanında e-posta (SMTP), Telegram Bot ve yaklaşan son başvuru hatırlatıcıları; maskeli teslimat günlüğü ile takip edilir.

## Mimari Yapı

- **Backend:** Python, FastAPI, SQLAlchemy 2, Alembic (`0001`–`0003`), `pypdf`, `defusedxml`, `httpx`, `google-genai` (Interactions API), APScheduler (`app.worker`).
- **Frontend:** React 19, TypeScript 7, Tailwind CSS v4, Vite 8, Vitest.
- **Prodüksiyon Altyapısı:** PostgreSQL 17, Redis 7 (dağıtık rate limiting), Nginx ters vekil + sıkıştırma + güvenlik başlıkları, GitHub Actions CI/CD.

## Languages and Tools

[![Languages and Tools](https://skillicons.dev/icons?i=py,fastapi,react,ts,tailwind,vite,vitest,postgres,sqlite,redis,docker,nginx,git,githubactions&theme=dark&perline=7)](https://skillicons.dev)

## Yerel Kurulum (Windows / PowerShell)

```powershell
# 1. Backend
cd backend
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# 2. Frontend (ikinci bir terminalde)
cd frontend
npm run dev
```

Ayrıntılı canlıya alma (Docker Compose, PostgreSQL 17, Redis, SMTP/Telegram ve güvenlik kontrol listesi) için [DEPLOYMENT.md](docs/DEPLOYMENT.md) belgesine bakabilirsiniz.

## İletişim

[![Email](https://img.shields.io/badge/Email-saribugasuat%40gmail.com-EA4335?style=flat-square&logo=gmail&logoColor=white)](mailto:saribugasuat@gmail.com)

