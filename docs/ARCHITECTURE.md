# KPSS Akıllı Atama Asistanı — Teknik Mimari ve Güvenlik Tasarımı (V4.0)

## 1. Genel Bakış ve Modüler Yapı

**KPSS Akıllı Atama Asistanı**, adayların KPSS puanı, öğrenim düzeyi, puan türü, mezuniyet bölümü, ÖSYM nitelik kodları, yaş, ehliyet, sertifika ve YDS bilgilerine göre Türkiye genelindeki resmî kamu personeli alımlarını otomatik izleyen; 8 kriterli deterministik uygunluk değerlendirmesi, What-If kariyer simülasyonu, 30 tercihlik takip panosu, özel PDF / ÖSYM kılavuz tablosu analizörü ve çok kanallı bildirim dağıtımı sunan üretim sınıfı bir kariyer karar destek platformudur.

Sistem birbirinden gevşek bağlı (decoupled) katmanlardan oluşur:

```text
+-----------------------------------------------------------------------------+
|           Frontend (React 19 + TypeScript 7 + Tailwind CSS v4 + Vite 8)     |
|  - 5 Sekmeli Çalışma Alanı (Keşfet, Tercih Panosu, Analitik, Analizör, Kod) |
|  - Native <dialog> (showModal / closedby) + @container Responsive Tablo     |
|  - Temporal API (Europe/Istanbul) + .ics/.csv Dışa Aktarım (Sıfır JWT LS)   |
+--------------------------------------+--------------------------------------+
                                       | HTTPS + HttpOnly Cookie + X-CSRF-Token
                                       v
+-----------------------------------------------------------------------------+
|            FastAPI API & Güvenlik Katmanı (app/security, app/api)           |
|  - SecurityHeadersMiddleware + FetchMetadataMiddleware + Double-Submit CSRF |
|  - Argon2id + 15dk Access JWT + Refresh Token Rotation & Reuse Detection    |
|  - Redis + Bellek İçi Hibrit Rate Limiter + CIDR TRUSTED_PROXY_IPS Kontrolü |
+------+-------------------------------+-------------------------------+------+
       |                               |                               |
       v                               v                               v
+--------------+              +------------------+            +---------------+
| Collectors   |              | Matching &       |            | Notifications |
| (app/collect)|              | Analytics Engine |            | (app/notif)   |
| - 3 Ana Mrkz |              | - 8 Kriter Motor |            | - In-App +    |
| - pypdf /    |              | - What-If Eğri & |            |   SMTP TLS +  |
|   defusedxml |              |   Fırsat Kilidi  |            |   Telegram    |
+------+-------+              +--------+---------+            | - Hatırlatıcı |
       |                               ^                      +-------+-------+
       v                               |                              ^
+--------------------------------------+-------+                      |
| Analyzer (app/analyzer)                      |                      |
| - Çoklu Kadro Ayrıştırıcı + Güven Skoru      |                      |
| - ÖSYM CSV/TSV Kılavuz Tablosu Ayrıştırıcı   |                      |
| - Gemini 4 Interactions API + Fallback       |                      |
+----------------------+-----------------------+                      |
                       |                                              |
                       v                                              v
+-----------------------------------------------------------------------------+
|      PostgreSQL 17 / SQLite + Alembic (0001..0003) + Redis 7 + Worker       |
+-----------------------------------------------------------------------------+
```

---

## 2. Veritabanı Şeması (13 Normalize Tablo)

Tüm tablolar PostgreSQL 17 `JSONB` ve zaman dilimli `TIMESTAMPTZ` desteğiyle tasarlanmıştır (`PortableJSON = JSONB().with_variant(JSON(), "sqlite")`):

1. **`users`**: Kimlik, `Argon2id` parola özeti, rol (`CANDIDATE` | `ADMIN`), aktiflik durumu.
2. **`refresh_tokens`**: SHA-256 hashlenmiş refresh token'lar, `family_id`, `expires_at`, `revoked_at`, maskelenmiş `ip_hash` ve `user_agent_hash`.
3. **`candidate_profiles`**: KPSS puanı (`Numeric(5,2)`), sınav yılı, öğrenim düzeyi (`ORTAOGRETIM` | `ONLISANS` | `LISANS`), diploma türü, bölüm adı + normalize bölüm, puan türü, doğum yılı, ehliyetler, sertifikalar, YDS puanı, ÖSYM nitelik kodları, tercih edilen şehirler, bildirim tercihi.
4. **`official_sources`**: ÖSYM, SBB Kamu İlan / Kariyer Kapısı, Resmî Gazete, İŞKUR, Bakanlıklar, Üniversiteler ve Belediyeler için alan adı, URL ve son tarama durumu.
5. **`qualification_codes`**: ÖSYM nitelik kodları sözlüğü (`2001`, `2023`, `3249`, `4001`, `4611`, `6225`, `6551` vb.).
6. **`announcements`**: Resmî kaynak bağlantısı, `SHA-256` `content_hash`, `verification_status` (`VERIFIED_OFFICIAL` | `UNVERIFIED_EXTERNAL` | `DEMO_SAMPLE`), `is_demo` bayrağı, yayın/başvuru başlangıç-bitiş tarihleri, `last_checked_at`, orijinal şartlar metni.
7. **`announcement_positions`**: Kuruma bağlı alt kadrolar — kadro adı, şehir, kontenjan, öğrenim düzeyi, puan türü, taban KPSS puanı, aranan bölümler, `required_grad_codes` (VEYA grubu), `required_extra_codes` (VE grubu), azami yaş, ehliyet/sertifika, min YDS, özel şartlar, **ayrı alanlarda** `historical_cutoff_score` ve `historical_cutoff_period`.
8. **`notifications`**: Kullanıcıya özel uygulama içi uygun ilan ve yaklaşan son başvuru hatırlatma bildirimleri.
9. **`collector_runs`**: Her kaynak taramasının başlangıç/bitiş zamanı, durumu (`SUCCESS` | `FAILED` | `SKIPPED`), yeni/güncellenen kayıt sayıları ve hata detayı.
10. **`security_audit_logs`**: Başarısız giriş, token tekrar kullanım tespiti (`reuse`), SSRF/CSRF engelleri, ÖSYM kılavuz içe aktarımları ve yetkisiz erişim olayları.
11. **`candidate_tracked_applications`**: Kullanıcının en fazla 30 adetlik ÖSYM öncelik sırası, başvuru durumu (`PLANNED`..`RESULTED`), 5 adımlı belge kontrol listesi ve kişisel notları.
12. **`notification_channel_prefs`**: Kullanıcının uygulama içi, E-posta (SMTP), Telegram Chat ID, son başvuru hatırlatma günü ve asgari uyum skoru eşiği ayarları.
13. **`notification_delivery_logs`**: Dış kanallara gönderilen bildirimlerin maskelenmiş alıcı (`al***@domain`, `tg:***123`) ve redakte edilmiş teslimat denetim kayıtları.

---

## 3. Veri Akışı, Hata ve Yedekleme (Fallback) Senaryoları

### 3.1 Veri Toplama, Çoklu Kadro Ayrıştırma & Worker Akışı
1. Üretimde API sunucusundan izole çalışan **`app.worker`** süreci (`ENABLE_SCHEDULER=true`) periyodik olarak resmî kaynakları (`RunSourceSync`) ve 6 saatte bir son başvuru hatırlatıcılarını (`dispatch_tracked_deadline_reminders`) çalıştırır.
2. Her HTTP isteği ve yönlendirme (`max_redirects=3`) önce `validate_official_url()` ile denetlenir (`https://`, `.gov.tr` / `.edu.tr` / `.bel.tr` izin listesi, DNS çözünümünde private/loopback/link-local IP engeli).
3. SBB Kamu İlan, Resmî Gazete PDF (`pypdf`) ve ÖSYM duyuru sayfalarından gelen metinler `extract_positions_from_announcement()` ile birden çok kadroya ayrıştırılır; her kadroya `parser_confidence` (`0–100`) ve şeffaflık notları eklenir.
4. **ÖSYM Kılavuz Tablosu & Özel PDF Ön İncelemesi:** Adayların `POST /api/v1/analyzer/inspect-custom` veya `POST /api/v1/analyzer/inspect-osym-table` ile yüklediği dosyalar yalnızca bellekte analiz edilir ve **asla** genel `announcements` tablosuna yazılmaz. Kalıcı kılavuz içe aktarımı (`POST /api/v1/sources/import-osym-guide`) yalnızca `ADMIN` rolüne ve doğrulanmış `.gov.tr` HTTPS URL'lerine açıktır.
5. **Hata ve Yedekleme Kuralı:**
   - Canlı kaynak erişilemezse sahte ilan üretilmez; `CollectorRun(status="FAILED")` kaydedilir.
   - `GEMINI_API_KEY` yoksa veya hata verirse `deterministic_fallback` devralır.
   - `REDIS_URL` erişilemezse hız sınırlayıcı bellek içi moda düşer.
   - `SMTP_HOST` veya `TELEGRAM_BOT_TOKEN` yoksa dış bildirim denemeleri `SKIPPED_NOT_CONFIGURED` olarak loglanır.

### 3.2 8 Kriterli Eşleştirme & What-If Analitik Motoru
`app/matching/engine.py` her kadroyu 8 bağımsız adımda değerlendirir (KPSS puanı, sınav seviyesi, puan türü, mezuniyet bölümü, VEYA/VE ÖSYM nitelik kodları, YDS/özel şartlar, yaş/ehliyet/sertifika, `Europe/Istanbul` tarih penceresi). `app/matching/analytics.py` ise tek veritabanı sorgusundan aldığı verilerle `50–95` KPSS puan hassasiyet eğrisini ve ek sertifika/ehliyet/YDS ile kilidi açılacak fırsatları hesaplar.

---

## 4. Güvenlik Sınırları ve Tehdit Modeli

| Tehdit | Uygulanan Savunma Katmanı |
| :--- | :--- |
| **SSRF / İç Ağ Tarama** | `app/security/ssrf.py`: Yalnız `https://` ve resmî `.gov.tr`/`.edu.tr`/`.bel.tr` alan adları; DNS çözümlemesinde private/loopback/link-local IP engeli. |
| **XSS, CSP & CSV Enjeksiyonu** | Backend `BeautifulSoup` sanitizasyonu, Frontend sıfır `innerHTML`, Nginx/FastAPI `CSP`, CSV çıktılarında `= + - @` hücre nötralizasyonu (`sanitizeCsvCell`). |
| **CSRF & Cross-Site İstekler** | `FetchMetadataMiddleware` (`Sec-Fetch-Site` denetimi) + Double-submit `X-CSRF-Token` (`hmac.compare_digest`). |
| **Oturum, Rate Limit & Proxy Spoofing** | `HttpOnly` çerez (`__Host-` prod'da), 15dk Access JWT + Refresh Token Reuse Guard, Redis destekli sliding-window + CIDR `TRUSTED_PROXY_IPS` kontrolü. |
| **Dosya Yükleme & DoS** | `%PDF-` sihirli bayt + 4 MB bellek içi PDF sınırı; 2 MB / 500 satır ÖSYM tablo sınırı; `defusedxml` XXE koruması. |
| **Gizli Veri & PII Sızıntısı** | `dispatcher.py` hata mesajlarından bot token/SMTP parolasını `[REDACTED]` ile temizler; teslimat günlüğünde e-posta ve Telegram Chat ID maskelenir; GitHub Actions `security-hygiene` kapısı takip edilen `.env`/`*.db`/API anahtarı sızıntısını reddeder. |
