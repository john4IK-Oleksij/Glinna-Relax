## Summary
- What was implemented in this PR:

## Verification Evidence
- [ ] Frontend SCSS compiles cleanly (`sass src/scss/glinna.scss static/css/glinna.css`)
- [ ] Frontend rules verified (`0 !important`, `0 url()` in SCSS, `0 rem`, `0 inline style`)
- [ ] Backend checks passed (Phase 2+: `uv run ruff check .`, `uv run pytest`)
- [ ] Pre-PR Adversarial Self-Review completed (IDOR, RBAC, concurrency, XSS, secret hygiene)
- [ ] Zero secrets / `.env` / hardcoded credentials in diff
