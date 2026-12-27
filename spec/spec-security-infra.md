# 🛡️ SPECS: Security, Email & Infrastructure (`spec-security-infra.md`)

---

## 1. Security Baseline

1. **Zero Hardcoded Secrets:**
   * `SECRET_KEY`, `DATABASE_URL`, `EMAIL_*`, `STRIPE_*`, and `ALLOWED_HOSTS` are loaded strictly from environment variables.
   * No default weak `SECRET_KEY` in production (`DEBUG=False` must fail fast if `SECRET_KEY` is missing).
2. **Session, Cookie & CSRF Hardening (Production):**
   * `SESSION_COOKIE_HTTPONLY = True`, `SESSION_COOKIE_SECURE = True`, `SESSION_COOKIE_SAMESITE = "Lax"`.
   * `CSRF_COOKIE_SECURE = True`, `SECURE_SSL_REDIRECT = True`, `SECURE_HSTS_SECONDS = 31536000`.
   * `X_FRAME_OPTIONS = "DENY"`, `SECURE_CONTENT_TYPE_NOSNIFF = True`.
3. **Google Password Manager Compatibility:**
   * All login/registration forms use standard `<form method="post">` with `autocomplete="username"`, `autocomplete="current-password"`, `autocomplete="new-password"` so Chrome / Google Password Manager offers seamless save & autofill.
4. **Media Upload Validation:**
   * Strict allowlist: JPEG, PNG, WebP only; max 5 MB per image; validated by both extension and Pillow image verification.
5. **Email Header Injection Protection:**
   * Strip `\r` and `\n` from all dynamic email subjects and headers before queueing in `EmailOutbox`.

---

## 2. Email Architecture (No Telegram — Pure Email)

* **Pattern:** `EmailOutbox` table + `transaction.on_commit()` enqueueing + management command `process_emails` (with retry & error logging).
* **Transport:**
  * Production: Brevo HTTPS API or Gmail SMTP (TLS port 587) configured via env vars.
  * Local dev: Console backend fallback.
  * Automated tests: Django in-memory `locmem` backend + explicit disable of external HTTP email APIs.
* **Triggers:**
  1. New booking submitted ➔ Owner alert + Guest receipt (`PENDING`).
  2. Booking confirmed (manual or Stripe webhook) ➔ Guest confirmation with **PDF Voucher** attached.
  3. Booking cancelled / expired ➔ Notification to Guest and Owner.

---

## 3. Deployment & Hosting Portability (Railway ➔ External Hosting)

* **Primary Staging/Launch:** **Railway** (PostgreSQL plugin + persistent Volume mounted at `/app/media` + `whitenoise` for static files + Gunicorn).
* **External Hosting Portability:**
  * No Railway-specific lock-in in application code.
  * All paths configured via env vars (`MEDIA_ROOT`, `STATIC_ROOT`, `DATABASE_URL`).
  * `Procfile` / `Dockerfile` ready so the project can be migrated to any VPS (Hetzner, OVH, DigitalOcean) or Polish hosting with zero code changes.
* **Pre-Deploy Verification:**
  * `uv run python manage.py check --deploy`
  * `uv run pytest`
  * `uv run ruff check .`
