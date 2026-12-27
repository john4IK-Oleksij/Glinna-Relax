# Glinna przy Puszczy Bukowej — Agent Instructions

This file defines repository-wide working rules for all coding agents working on **Glinna przy Puszczy Bukowej** (`front/` and `back/`). It is a strict workflow and discipline guide, **not** authorization to implement the entire roadmap at once.

---

## 1. Communication

- Communicate with the user in **Ukrainian** (Cyrillic or Latin transliteration; interpret both as Ukrainian).
- Write all repository instructions, code comments, commit messages, and technical documentation in **English** unless the user explicitly requests another language.
- **Zero guessing:** When a requirement is unclear, incomplete, or conflicts with another specification, **STOP and ask** before writing code. Never silently invent product, security, data, or architectural decisions.

---

## 2. Start Every Task by Checking Context

Before editing any file:
1. Read this `AGENTS.md` file.
2. Read `spec/README.md` (the specification index) and open **only** the spec files relevant to the current task.
3. For frontend work, also read `front/FRONTEND_SPECS.md`.
4. Inspect the actual current code, migrations, tests, and `git status`. Preserve all uncommitted user changes.
5. Never treat roadmap checkmarks or specification prose as proof that a feature is implemented or verified. Always verify against actual code.

---

## 3. Source of Truth & Conflict Resolution

Interpret requirements in this strict priority order:
1. The user's direct request for the current task.
2. This `AGENTS.md` file.
3. Relevant module specifications in `spec/` (with `spec/spec-security-infra.md` authoritative for security) and `front/FRONTEND_SPECS.md` for frontend standards.
4. Current implementation and migrations (as evidence of current behavior, not permission to refactor unrelated modules).

If two requirements conflict or a material decision is missing:
- Do **not** silently choose or hide the conflict.
- State the conflict, its practical consequence, and the decision needed.
- Proceed only with non-dependent work or wait for user direction.

---

## 4. Scope & Implementation Discipline

- Make the **smallest complete change** that satisfies the current iteration's acceptance criteria.
- Keep each business rule in **one authoritative place** (`services.py` on backend). Never duplicate business rules across views, models, forms, templates, or JavaScript.
- Do not add dependencies, frameworks, abstractions, or features outside the approved iteration without explicit user approval.
- Preserve existing routes, interfaces, design, data, roles, permissions, and state transitions unless explicitly asked to change them.
- **Never commit, push, merge, deploy, or start the next iteration** without explicit user approval.

### Honest Verification Vocabulary
- **Specified**: documented in `spec/`.
- **Implemented**: code/config exists in the repository.
- **Verified**: automated tests or live checks actually ran and passed on the target environment.
- **SQLite is NOT proof of PostgreSQL concurrency, `SELECT FOR UPDATE`, or DB constraint behavior.**

---

## 5. Frontend Discipline (`front/` & Django Templates)

All frontend code must strictly obey `front/FRONTEND_SPECS.md`:
- **Zero external UI/animation libraries:** No Bootstrap, Tailwind, Material UI, jQuery, or GSAP. Pure semantic HTML5, pure SCSS (`src/scss/` -> `static/css/glinna.css`), and native Vanilla JS.
- **Strict BEM + True SCSS Nesting:** `.block { &__element { &--modifier } }`. Every HTML tag must have a BEM class (no naked tag styling).
- **No images or SVG in CSS/SCSS:** All photos and SVGs must live in HTML (`<img>` / `<svg>`).
- **Sizes strictly in `px`** (no `rem`; `100svh`/`100%` allowed for viewport/fluid containers).
- **Zero inline `style="..."`**, **zero `!important`**.
- **Modern CSS-first animations:** `position: sticky`, CSS Scroll-Driven Animations (`animation-timeline: view()`), `@starting-style`, and native `IntersectionObserver` fallback.
- **XSS & UX safety:** No raw `innerHTML` or `|safe` with untrusted data; no native `alert()`, `confirm()`, or `prompt()`; every `target="_blank"` link must include `rel="noopener noreferrer"`.

---

## 6. Backend & Security Requirements (`back/` — Pure Django 5.2+)

Security-sensitive work includes authentication, RBAC, reservations, territory map state, payments (Stripe BLIK/P24), email delivery, media uploads, and `/backstage/`.

Before implementing any security-sensitive change:
1. Identify assets, trust boundaries, entry points, and actors.
2. Enumerate concrete abuse scenarios (IDOR/BOLA, mass assignment, double-booking race conditions, XSS, email header injection, payment webhook spoofing, brute force).
3. Map each threat to a verifiable server-side mitigation.
4. Add tests for **both allowed and denied** direct HTTP requests (bypassing the UI).
5. **Zero hardcoded secrets:** Never store passwords, API keys, SMTP credentials, or demo users in code, migrations, fixtures, or `.env` committed to Git.
6. **Concurrency & Data Integrity:**
   - All reservation creations and date-overlap checks must run inside `transaction.atomic()` with `select_for_update()` on the target `Cabin` row and DB-level `CheckConstraint`s.
   - Use `Decimal` with explicit rounding (`ROUND_HALF_UP`) for all prices and deposits.
   - Never use bare `except Exception: pass`.
7. **Isolated Testing:** Tests must use isolated test databases and dummy/in-memory email backends; never send real emails or touch production data.

---

## 7. Mandatory Iteration Verification & STOP Gate

At the end of **every** iteration, BEFORE stopping:

1. **Pre-PR Adversarial / Red-Team Self-Review** across the diff and adjacent files:
   - IDOR / BOLA (can Guest A view/cancel Guest B's reservation or voucher?).
   - RBAC & mass assignment (can a guest escalate to `Owner`/`Superadmin` or tamper with price/status?).
   - Double-booking race conditions (`transaction.atomic()`, `select_for_update()`, overlap checks).
   - Payment webhook signature verification & idempotency (when Stripe is active).
   - Frontend rules compliance (0 inline styles, 0 `!important`, 0 images/SVG in CSS, `px` only).
   - Secret-free logs and diff (`manage.py check --deploy` for backend).
2. Run automated checks:
   - Backend: `uv run pytest` (or `uv run python manage.py test`) and `uv run ruff check .`
   - Frontend: SCSS compilation check with zero warnings/errors.
3. Report exact command outputs, files changed, any issues found and fixed during self-review, and any open/residual risks.
4. **GitHub CI & Pull Requests (No Deploy Required):**
   - All changes destined for `main` go through a feature branch + Pull Request validated by `.github/workflows/ci.yml` (Frontend Standards Check, Secret Hygiene Scan, and Backend Ruff + Pytest starting Phase 2) and `.github/PULL_REQUEST_TEMPLATE.md`.
   - Never bypass, disable, or weaken CI checks or hooks.
5. **STOP** and wait for explicit user approval before committing, pushing, merging, or starting the next iteration.
