# Prodüksiyon Dağıtım & Canlıya Alma Kılavuzu (V4)

Bu kılavuz KPSS Akıllı Atama Asistanı'nın Docker Compose ile üretim ortamında güvenli şekilde çalıştırılmasını açıklar.

## 1. Üretim Topolojisi (`docker-compose.yml`)

Sistem 5 izole servisten oluşur:

1. **`postgres` (PostgreSQL 17 Alpine):** Kalıcı aday profili, doğrulanmış ilan, tercih takibi ve bildirim günlükleri.
2. **`redis` (Redis 7 Alpine):** Çoklu API worker süreçleri arasında paylaşılan kayan pencere (sliding window) hız sınırlaması.
3. **`backend` (FastAPI + Uvicorn `--workers 2`):** `ENABLE_SCHEDULER=false` ile yalnız HTTP API trafiğine hizmet verir; açılışta `alembic upgrade head` çalıştırır. Sağlık ucu: `GET /api/v1/health/ready`.
4. **`worker` (`python -m app.worker`):** Tek kopya olarak çalışır (`ENABLE_SCHEDULER=true`); periyodik resmî kaynak taramasını ve tercih son başvuru hatırlatıcılarını (`dispatch_tracked_deadline_reminders`) çalıştırır.
5. **`frontend` (Nginx):** Vite üretim paketini sunar, `/assets/` için uzun süreli önbellek, `gzip` ve güvenlik başlıkları (`CSP`, `X-Frame-Options`, `Permissions-Policy`) uygular, `/api/` isteklerini backend'e iletir.

## 2. Zorunlu Ortam Değişkenleri (`.env`)

`.env.example` dosyasını `.env` olarak kopyalayın ve prodüksiyonda şu değerleri mutlaka güncelleyin (**`.env` dosyasını asla git'e eklemeyin**):

```env
APP_ENV=production
COOKIE_SECURE=true
SEED_DEMO_DATA=false
POSTGRES_DB=kpss_asistan
POSTGRES_USER=kpss_user
POSTGRES_PASSWORD=<GUCLU_RASTGELE_DB_PAROLASI>
JWT_SECRET_KEY=<python -c "import secrets; print(secrets.token_urlsafe(48))">
CORS_ORIGINS=https://alanadiniz.com
TRUSTED_PROXY_IPS=172.16.0.0/12,127.0.0.1
```

### Opsiyonel Servisler
- **Gemini AI (`google-genai`):** `GEMINI_API_KEY=...` ve `GEMINI_MODEL=gemini-4-hydrogen`
- **E-posta Bildirimleri (SMTP):** `SMTP_HOST`, `SMTP_PORT=587`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS=true`
- **Telegram Bot Bildirimleri:** `TELEGRAM_BOT_TOKEN=<BotFather Token>` (Aday Chat ID değerlerini arayüzden girer; sistem veritabanında maskeli denetim günlüğü tutar.)

## 3. Başlatma ve Doğrulama Komutları

```bash
docker compose up -d --build
docker compose ps
curl -fsS http://127.0.0.1:8000/api/v1/health/ready
curl -fsS http://127.0.0.1:8000/api/v1/health/metrics
```

> [!IMPORTANT]
> HTTPS sonlandırması (TLS) üretimde bir ters vekil (Caddy / Nginx / Cloudflare) arkasında yapılmalıdır; çünkü `APP_ENV=production` durumunda `COOKIE_SECURE=true` zorunludur ve çerezler yalnızca HTTPS üzerinden iletilir.
