# Handoff: Settled (formerly PaymentTracker)

Snapshot of where the work stands, so a new session can pick it up without the old conversation.
Last updated: 2026-12-01. Branch `NewBranch`. Nothing since commit `f7888c1` is committed yet (the owner commits).

## The app
- Work log for small companies: workers enter jobs (task, date, quantity, unit price, currency, up to 20 label/value details); admins see everything per worker and mark a worker's unpaid jobs as paid (undo possible).
- Vue 3 + Vite + Bootstrap frontend (`frontend/`), FastAPI + SQLModel + SQLite backend (`backend/`), Alembic migrations.
- Languages en/de/hu (`frontend/src/i18n.js`, keys must match in all three), dark/light theme.
- `README.md` has setup, production guide, email guide, and the security checklist (open items).

## Owner preferences (keep following)
- **Never test on the real database** (`backend/paymenttracker.db`): copy it to a scratch folder and point the backend at it with `PAYMENTTRACKER_DB=...`, `EMAIL_SENDER=0`, `SETTLED_ENV_FILE=/nonexistent`. "Mark as paid" affects everyone.
- JS/Python brace style: multi-line blocks, `catch` / `else` on their own line, always braces.
- Secrets (SMTP password etc.) stay out of git: they go in `backend/.env` (gitignored).
- Plain, short explanations; recommend one option rather than listing many.

## Hosting (decided)
- Self-hosted on the owner's machine + **Cloudflare Tunnel**; domain planned: **settled.com** (not bought yet; currently a temporary `trycloudflare.com` Quick Tunnel). Cloudflare Free plan.
- `./start.sh` builds the frontend, installs backend packages, runs migrations, starts uvicorn on `127.0.0.1:8000` (one process, `--no-proxy-headers`). `./start.sh --tunnel` adds a Quick Tunnel (address changes on restart; better to run `cloudflared tunnel --url http://localhost:8000` in its own terminal).
- Production mode: `APP_ENV=production` in `backend/.env` (template: `backend/.env.example`). Backend then serves `frontend/dist`, turns off `/docs`, adds HSTS. Security headers + CSP header on every response (`backend/app/web.py`).
- Rate limits use the real visitor IP from `CF-Connecting-IP`, trusted only from localhost (`client_ip` in `backend/app/auth.py`).
- Updates are manual: stop server, update code, `./start.sh` again.
- The real database was **cleared on request** (all tables empty, migrations kept; backup was in the session scratchpad). The owner has since created one company on the live site.

## Email (built, not live)
- `backend/app/emails.py` (texts, queue, digests), `backend/app/mailer.py` (SMTP or log mode), `backend/app/account.py` (My account API).
- Default `MAIL_MODE=log`: nothing is sent, emails are printed in the server log.
- Going live needs the domain: Brevo recommended, SPF/DKIM/DMARC in Cloudflare DNS, then `MAIL_MODE=smtp` + SMTP settings + `APP_URL=https://settled.com` in `.env`. Steps in README.

## Recent work (this session, all uncommitted)
1. **Security:** hashed + rotating sign-in tokens (no expiry), scrypt passwords, rate limits, input limits, CSP.
2. **Email notifications** with confirmation links, undo delay, admin styles (each / hourly / daily at a chosen hour), unsubscribe; **My account** modal (email, notifications, password).
3. **Renamed** to Settled everywhere users see it. Internal names kept on purpose: `paymenttracker.db`, `PAYMENTTRACKER_DB`.
4. **Production mode** (see Hosting).
5. **Live updates:** pages poll `GET /api/changes` every 15 s and on tab return (`backend/app/changes.py`, in-memory counter per company, bumped on job/payment/worker changes). Lists are swapped in place (`checkForChanges` in `frontend/src/store.js`); admins get an "n new entries" note. **Mark as paid** sends `expected_count`; a mismatch returns 409 `unpaid_changed`, nothing is paid, and the list reloads.
6. **Phone bug fixed:** on iPhone (WebKit) no two-step "Confirm" button worked (delete entry, mark paid, undo, remove worker, remove email). Tapping "Confirm" blurred it first, which hid it before the click. `frontend/src/components/ConfirmButton.vue` now ignores the blur caused by pressing the button itself (`pressing` flag set on `pointerdown`). Tested with simulated WebKit behaviour at phone size; **not yet tried on a real iPhone**.

## Open / next
- Owner to check the confirm fix on a real phone after restarting with `./start.sh`.
- Buy the domain, add the tunnel's public hostname (`settled.com` → `HTTP` `localhost:8000`), then set up real email.
- Run the server as a service (systemd / launchd) and set up daily off-machine backups (`sqlite3 ... ".backup ..."`, e.g. to Cloudflare R2).
- Security items still open: see the "Still open" list in `README.md` (no password reset by email, token in localStorage, open registration, failed-email alerts, etc.).

## Testing recipe
- Backend unit-style: `cd backend && PYTHONPATH=. PAYMENTTRACKER_DB=<copy> EMAIL_SENDER=0 SETTLED_ENV_FILE=/nonexistent .venv/bin/python script.py` using FastAPI `TestClient`.
- UI: backend on port 8001 with the env above (`.venv/bin/uvicorn app.main:app --port 8001`), frontend `API_TARGET=http://127.0.0.1:8001 npx vite --port 5174 --strictPort`. The token lives in `localStorage.authToken` and is rotated on every page load.
