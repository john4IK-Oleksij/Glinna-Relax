# 📧 SPECS: Transactional Email & Brevo HTTPS Integration (`spec-mail.md`)

> **Transport:** **Brevo Transactional Email HTTPS API** (`https://api.brevo.com/v3/smtp/email`) in production (Railway — immune to SMTP port 587 blocks; free 300 emails/day). Automatic fallback to Django `console` / `locmem` backend in local dev & automated tests.

---

## 1. Environment Variables (Zero Hardcoded Secrets)

| Variable | Description |
| :--- | :--- |
| `BREVO_API_KEY` | Brevo Restricted API Key with `Transactional email: All` permission |
| `DEFAULT_FROM_EMAIL` | Verified sender email in Brevo (e.g. `alosi4ek@gmail.com`) |

---

## 2. Authoritative Email Triggers (Single Source of Truth)

Every trigger enqueues a record in `EmailOutbox` (with CR/LF header-injection stripping via `clean_email_subject`) and immediately dispatches via `process_pending_emails()` inside `transaction.on_commit()` — **regardless of whether the action came from the public site, `/manager/`, `/backstage/` Admin, or Stripe webhook**:

| Event | Trigger Points | Attachment |
| :--- | :--- | :--- |
| **1. New Reservation (`PENDING`)** | `BookingPageView` | Preliminary PDF Voucher (`Oczekuje`) |
| **2. Confirmed (`CONFIRMED`)** | `/manager/` Confirm, `/backstage/` Admin status change, Stripe Webhook | Confirmed PDF Voucher (`Potwierdzono`) |
| **3. Cancelled (`CANCELLED`)** | User self-cancel, `/manager/` Cancel, `/backstage/` Admin status change | None |
| **4. Password Reset OTP (15 min)** | `/accounts/password-reset/` | None (6-digit single-use code) |

---

## 3. Reliability & Monitoring

* Every outgoing email is logged in `EmailOutbox` (`Kolejka email` in `/backstage/`) with `status` (`PENDING`, `SENT`, `FAILED`), `attempts`, `sent_at`, and `last_error`.
* Failed emails can be inspected and retried via `python manage.py process_emails`.
