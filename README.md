# PaymentTracker

Vue 3 (Vite) frontend + FastAPI / SQLModel backend, SQLite database with Alembic migrations.

## First-time setup

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/alembic upgrade head
cd ../frontend
npm install
```

## Run (two terminals)

```bash
cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend && npm run dev
```

Open http://localhost:5173. Vite forwards `/api/*` to the backend on port 8000.
API docs: http://localhost:8000/docs

## Changing the database schema

Edit `backend/app/models.py`, then:

```bash
cd backend
.venv/bin/alembic revision --autogenerate -m "describe the change"
.venv/bin/alembic upgrade head
```

After pulling these changes, run `.venv/bin/alembic upgrade head` in `backend` before starting the server.

## Security

### What is in place
- **Passwords.** Everyone logs in with company name, username and password (at least 8 characters). Passwords are stored only as scrypt hashes with a random salt per password (`backend/app/passwords.py`), so a stolen database doesn't reveal them. Login gives the same error for a wrong company, username or password, and takes the same time either way.
  - The admin sets each worker's first password (Workers tab) and can set a new one if a worker forgets it; the worker is then logged out everywhere.
  - Everyone can change their own password ("Change password" at the top). Their other devices are logged out; the current one stays logged in.
  - Accounts created before passwords existed have none yet. If logged in, they see a prompt to set one. Otherwise, the first password they log in with becomes their password, so **every account should get a password soon**: until then, anyone who knows the names can claim it. Workers without a password show a "No password" badge in the Workers tab.
- **Hashed sign-in tokens.** The database stores only a SHA-256 hash of each token, so a copy of the database can't be used to log in. Tokens don't expire.
- **Token rotation.** Every time the app loads, it swaps its token for a new one (`POST /api/auth/refresh`). A replaced token keeps working for 60 seconds, so other open tabs and requests already on their way don't fail. If a replaced token is used after that, someone has a copy of it: all of that user's sign-ins are ended and they log in again.
- **Rate limiting.** Login allows 10 attempts per minute per address, changing your password 10, and creating a company 5. The counters are kept in memory and reset when the server restarts.
- **Input limits.** Task name up to 200 characters, quantity up to 1,000,000, and up to 20 custom details per job. The same limits are in `models.py` and `NewEntry.vue`.
- **Content Security Policy.** Set in `frontend/index.html`: only the site's own scripts can run.
- **Scoping.** Every request is checked on the server for role and company.

### Still open (fix before or soon after a wider launch)
- [ ] **Accounts from before passwords.** Until each one sets a password, anyone who knows the company name and username can claim it. Once all have one, remove the "first login sets the password" path in `login()` in `main.py`.
- [ ] **No password reset by email**, and admins can't recover their own forgotten password. An admin who forgets it needs the database edited by hand.
- [ ] **Rate limits behind a proxy.** Limits count by the connecting address. Behind a reverse proxy (or the Vite dev proxy), every user shares one address and therefore one limit. Read the real client address from the proxy's header, or move rate limiting into the proxy.
- [ ] **HTTPS.** Serve the app only over HTTPS and add HSTS. Without it, tokens can be read on the network.
- [ ] **Security headers.** `X-Content-Type-Options: nosniff`, `Referrer-Policy`, and `frame-ancestors 'none'` (this one only works as an HTTP header, not in the `<meta>` tag). Send the CSP as a header too.
- [ ] **API docs are public.** Disable `/docs`, `/redoc` and `/openapi.json` in production (`FastAPI(docs_url=None, redoc_url=None, openapi_url=None)`).
- [ ] **Development servers.** Production should serve the built frontend (`npm run build`) and run uvicorn without `--reload`.
- [ ] **CORS.** None is configured, so only the same origin works. If the frontend is ever served from another domain, add an explicit allowlist, never `*`.
- [ ] **Token in `localStorage`.** Readable by any script that manages to run on the page (the CSP makes this unlikely). Consider an httpOnly, Secure, SameSite cookie; that then needs CSRF protection.
- [ ] **Open company registration.** Anyone can create companies; consider an invite, approval or CAPTCHA step.
- [ ] **Registration reveals which companies exist** ("company name taken"). Login no longer does, except that a correct password for a removed user says so.
- [ ] **Emails aren't verified.** Verify them before using email for anything such as password resets.
- [ ] **Database file and backups.** `paymenttracker.db` isn't encrypted. Restrict file permissions, back it up regularly and keep backups somewhere protected.
